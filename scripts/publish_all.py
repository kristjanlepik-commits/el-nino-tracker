#!/usr/bin/env python3
"""Publish every unfrozen surface in one command, then verify the result.

Why this exists
---------------
The repo has more than one publish path, and a change to a generator only
reaches readers when that generator runs. On 2026-07-27 the design chat
made the house masthead shared and changed fires/build_page.py to use it;
the change merged and looked done, but scripts/publish_shell.py does not
regenerate fire pages, so the live fires page still had no nav at all.
Live-but-not-really is the failure mode this script exists to remove.

What it runs, in order:

    scripts/publish_shell.py     front page, About, methodology, archive
    fires/build_page.py          the Fires channel index
    fires/build_country_pages.py the per-country fire pages
    crops/build_page.py          the Crops channel index

All four rebuild from committed state only (snapshots, meta.json,
data/events.json, fires/data/current_week.json,
crops/data/stress_current.json). None of them fetch, so this is
deterministic and safe to re-run.

THE RULE, and it is not negotiable: this script runs renderers, never
fetchers. Specifically fires/build_events.py must NEVER be added here.
It calls the FIRMS API for 45 countries, takes minutes, is the daily
03:10 UTC data job with an 05:30 backstop, and can fail on a network
blip. The same bar applies to crops/pull_asap_indicator.py, which
downloads a 30 MB dekadal archive and must never be reachable from a
publish. Putting a fetcher in
a publish path would make every publish pull live data and quietly move
the published numbers, which is the exact opposite of what this script
is for. If a channel needs new data, run its data job; publishing is a
separate act from fetching. (Rule stated by the Fire chat, 2026-07-27.)

Order matters for fires: the country pages read current_week.json, so
the index builder runs first.

Safety
------
publish_shell.py verifies before it writes. The fires builders are the
Fire chat's code and write directly, so this script wraps the whole run
instead: it records the current bytes of every target, runs the builders,
verifies the result, and restores the originals if anything fails. Either
the whole publish is good, or nothing changed.

Checks after building, before keeping the result:
  - every generated page carries exactly one analytics tag
  - the front page headline still equals the frozen archive's meta.json
  - no dated archive under docs/briefs/ and no snapshot was modified
  - scripts/qa_check.py passes (links, structure, em-dashes, immutability)

Usage:  .venv/bin/python scripts/publish_all.py [--check]
        --check builds and verifies, then restores everything, so it
        publishes nothing. Use it to see whether a publish would be clean.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable

# Everything a publish is allowed to rewrite. Anything not listed here
# that changes is treated as a failure, which is how a builder quietly
# touching a frozen archive would get caught.
TARGETS = [
    "docs/index.html",
    "docs/about.html",
    "docs/methodology.html",
    "docs/elnino/index.html",
    "docs/elnino/weekly/index.html",
    "docs/briefs/index.html",
    "docs/fires/index.html",
    "docs/crops/index.html",
    "docs/heat/index.html",
    "docs/subscribe/index.html",
    "docs/subscribed/index.html",
    # In TARGETS so the D-028 roll-back covers them. A sitemap that
    # survives a rolled-back publish describes a site that no longer
    # exists, and it is the one file whose whole job is to be believed.
    "docs/sitemap.xml",
    "docs/robots.txt",
]

STEPS = [
    ("shell", [PY, "scripts/publish_shell.py"]),
    ("fires index", [PY, "fires/build_page.py"]),
    ("crops index", [PY, "crops/build_page.py"]),
    ("heat channel", [PY, "design/make_heat_index.py"]),
    ("heat city pages", [PY, "design/make_city_pages.py"]),
    ("fires country pages", [PY, "fires/build_country_pages.py"]),
    # Straight after: it lists the pages in country_archive.json, which the
    # step above rewrites. No step until 2026-12-23, so /fires/countries/
    # stood at 29 August (design).
    ("fires country list", [PY, "templates/fires_archive.py"]),
    # MISSING UNTIL 2026-08-09, and the omission was invisible because a
    # page that is never rebuilt looks exactly like a page that does not
    # need rebuilding. Every other channel's country pages were here; the
    # 40 crops ones were not, so they had frozen on 5 August carrying a
    # masthead with no HEAT entry and no way to acquire one.
    #
    # This builder does NOT fetch. It reads crops/data/*.json, which is
    # why adding it is a render fix rather than the crops data job, which
    # is still unbuilt (tls-internal#11). Rendering current pages from
    # stale data does not make the data fresher and is not meant to.
    ("crops country pages", [PY, "crops/build_country_pages.py"]),
    # Notes go through the same path as everything else, so qa_check walks
    # them: em-dashes, dead links, the shared masthead, one analytics tag.
    # A new surface skipping the checks is how the fires page shipped with
    # no masthead. No --date here: a Note that has never been published is
    # minted by hand, and this run only ever refreshes published ones.
    ("notes", [PY, "notes/build_notes.py"]),
    ("youth pages", [PY, "design/make_youth_pages.py"]),
    # LAST, and that ordering is the whole point. This walks docs/ and
    # lists what is actually there, so running it before the pages exist
    # would publish a sitemap describing the PREVIOUS run. Generated
    # rather than hand-written for the same reason the masthead is: a
    # list of 184 URLs maintained by hand is a list that is wrong.
    # Two values in the hand-published map, from the newest issue.
    ("map weekly line", [PY, "scripts/update_map_weekly_line.py"]),
    ("sitemap", [PY, "scripts/build_sitemap.py"]),
]

# Which channel a STEPS entry belongs to, for per-channel isolation on
# failure (2026-09-05). "shell" and "sitemap" are not real channels;
# sitemap's own targets already sit in SHELL_TARGETS, so grouping it
# under "shell" here needs no separate path-prefix entry below.
CHANNEL_OF_STEP = {
    "shell": "shell",
    "fires index": "fires",
    "fires country pages": "fires",
    # Its own scope: a crash in one list page must not roll back the
    # daily fires pages (D-289).
    "fires country list": "fires list",
    "crops index": "crops",
    "crops country pages": "crops",
    "heat channel": "heat",
    "heat city pages": "heat",
    "notes": "notes",
    "youth pages": "youth",
    "map weekly line": "elnino map",
    "sitemap": "shell",
}

# Path prefixes owned by each channel, for restoring only a failed
# channel's own pages rather than the whole tree. Deliberately narrower
# than "every path a channel might touch": if a channel starts writing
# somewhere new, the right fix is adding it here, the same discipline
# snapshot_targets() already needs for the same reason (fires and crops
# country pages were once missing from restore entirely, D-028).
CHANNEL_PATH_PREFIXES = {
    "fires": "docs/fires/",
    "fires list": "docs/fires/countries/",
    "crops": "docs/crops/",
    "heat": "docs/heat/",
    "notes": "docs/notes/",
    "youth": "docs/youth/",
    "elnino map": "docs/elnino/index.html",
}

# The ENSO shell. Invariant 1 in CLAUDE.md: the weekly brief always
# ships. D-028 makes that explicit here: a channel failure must never
# take these pages down with it. The weekly brief is the credential
# (T10), and a channel that has existed for three weeks cannot be
# allowed to block it. Do not fold these back into the channel
# roll-back set in a future refactor.
SHELL_TARGETS = {
    "docs/index.html",
    "docs/about.html",
    "docs/methodology.html",
    "docs/elnino/index.html",
    "docs/elnino/weekly/index.html",
    "docs/briefs/index.html",
    # Same reasoning as the pages above: the capture surface must not be
    # taken down by a channel build failing.
    "docs/heat/index.html",
    "docs/subscribe/index.html",
    "docs/subscribed/index.html",
    "docs/sitemap.xml",
    "docs/robots.txt",
}

# Every file whose contents change what a publish produces. Publishing
# with any of these modified means publishing from source that exists in
# no commit; on 2026-07-28 that regenerated 12 fire pages from another
# chat's work in progress, caught by hand. D-027.
GENERATORS = [
    "run_brief.py",
    "tokens.py",
    "scripts/publish_shell.py",
    "fires/build_page.py",
    "fires/build_country_pages.py",
    "crops/build_page.py",
    "crops/build_country_pages.py",
    "design/make_heat_index.py",
    "design/make_city_pages.py",
    "design/data/europe_coast.json",
    "scripts/build_sitemap.py",
]


# D-200. On 2026-08-19 a scheduled publish rebuilt from source and swept
# 121 unreviewed crops pages live: design had reverted docs/ to hold them
# for CRO's sign-off, but D-030's gate protects the BUILT ARTIFACT, and a
# cron job that rebuilds from source makes committing the code the act of
# publishing. Holding back docs/ held back nothing. "A conversation cannot
# gate a cron job", so the gate has to live where the cron job can read it.
#
# Per channel: every file whose bytes decide what that channel's pages say,
# template AND payload together, exactly as D-200 specified, INCLUDING the
# data files for crops. Crops publishes roughly every 10 days (ASAP's
# cadence) and publication_log.json, the daily probe's own record, sits
# outside this hash, so the gate fires once per publication cycle there.
# That reading held for crops. It did not hold for fires (D-212): 30+
# commits a month on each of the three fires payload files meant a byte
# hash gated fires roughly daily, and on 21 August it held a genuinely
# correct revision (Belgium's burnt area, 3,175 to 3,208 ha) for two days
# while the site kept serving the superseded figure with every automated
# check green. The gate produced the exact harm it exists to prevent.
#
# So fires' payload moved to fires/refresh_gate.py, a classify-and-hold
# gate like heat's: it holds on a claim changing (a record appearing or
# withdrawn, a country entering or leaving the qualifying set, a weekly
# rank crossing into or out of 1st) and passes a revised magnitude inside
# an unchanged claim. This dict now covers TEMPLATE ONLY for fires;
# "template change: always hold" is a separate, simpler rule than payload
# classification and still belongs on D-200's hash. Crops is unchanged:
# D-208 confirmed its cadence math is fine and generalising fires' fix to
# crops was considered and rejected for exactly that reason.
SIGNOFF_INPUTS = {
    # Templates only until the youth/ PR merges (due 2026-11-10): the data
    # paths and the "youth pages" STEP land with it, because a listed file
    # missing from main makes channel_signoff_hash REFUSE every publish.
    # Shared inputs (design/copydeck.py, the country outlines) are left
    # out on design's advice: a change in either is not a youth change.
    # Data paths added 2026-11-23 with PR #10 merged (611a6121), per TLS
    # Youth. The country files are globbed from the repo at import, so a
    # new country is covered without editing this list.
    "youth": [
        "templates/youth_page.py", "design/make_youth_pages.py",
        "copy/youth.md",
        "youth/data/map.json", "youth/data/standouts.json",
        "youth/data/also.json",
    ] + sorted(str(p.relative_to(ROOT))
               for p in (ROOT / "youth" / "data" / "countries").glob("*.json")),
    "crops": [
        "templates/crops_index.py", "templates/crops_page.py",
        "templates/crops_country.py", "templates/crops_region.py",
        "templates/crops_region_map.py",
        "crops/build_page.py", "crops/build_country_pages.py",
        "crops/data/stress_current.json",
    ],
    "fires": [
        "templates/country_page.py",
        "fires/build_page.py", "fires/build_country_pages.py",
        # Computes the country pages' hectares and record claims since
        # D-413, and the builder imports it. Added at Fire's request.
        "fires/rolling_area.py",
        # Fire found these missing entirely, 2026-08-22: the EU area
        # envelope on /fires (median 839k, 2025 record 1035k, could
        # exceed vs on course to exceed) had NO sign-off coverage. The
        # template opens its own data file at call time
        # (templates/eu_area_chart.py:268), so the path string never
        # appears in fires/build_page.py and reading the builder to
        # assemble this list, the obvious way to do it, misses both.
        # Fire's own read: "the omission is not carelessness, it is the
        # method." A hand-maintained list built by reading the builder
        # cannot see one level of indirection down. Fire suspects a
        # third file is missing somewhere this same way; deriving the
        # set from what the builders actually open (not maintaining it
        # by reading them) is the real fix and is not done here.
        "templates/eu_area_chart.py",
        # Fire's derived-dependency audit (fires/derive_inputs.py,
        # wraps open() AND walks sys.modules, since imports bypass
        # open() and a trace of just the latter misses every template):
        # 48 real inputs, 19 already protected, 9 not. Four resolved as
        # real, presentation-carrying dependencies, byte-hash correct:
        "tokens.py", "templates/page_head.py", "templates/subscribe_band.py",
        # run_brief.py is the fourth, and NOT hashed whole: 46 commits
        # since 1 August, nearly all of them methodology/headline work
        # with no bearing on fires. Only the three symbols fires
        # actually imports (fires/build_page.py:24,35) are hashed, via
        # the "path::SYMBOL" form _symbol_source() reads. Whole-file
        # hashing here would recreate D-212's own over-blocking problem
        # one level up, in a shared code file instead of a data pull.
        "run_brief.py::PAGES_BASE_URL", "run_brief.py::SITE_NAME",
        "run_brief.py::ANALYTICS_SNIPPET",
        # analog.py, probs.py, snapshot.py, sources.py appear in the
        # trace only because run_brief.py imports them; fires/build_page.py
        # never touches them. Fire's own finding: a module imported by a
        # dependency is not itself a render input, and the tool cannot
        # yet tell the difference. Left out rather than added on the
        # trace's word alone.
    ],
}

SIGNOFF_DIR = ROOT / "signoff"


def _symbol_source(path: Path, name: str, source: str | None = None) -> str:
    """Source text of the top-level assignment to `name` in `path`, via
    ast rather than a regex, so a multi-line value (ANALYTICS_SNIPPET is
    a parenthesised multi-line string) is captured whole.

    WHY THIS EXISTS. run_brief.py had 46 commits since 1 August, most of
    them nothing to do with fires: it is the weekly-brief file, edited
    for methodology and headline reasons that have no bearing on the
    three constants (PAGES_BASE_URL, SITE_NAME, ANALYTICS_SNIPPET) fires
    actually imports. Hashing the whole file would gate fires on that
    unrelated churn, the same over-blocking D-212 fixed for fires' own
    payload, one level up in a shared file instead of a data pull. So a
    "path::SYMBOL" entry in SIGNOFF_INPUTS hashes only that assignment's
    source, and a plain path still hashes the whole file, unchanged.
    """
    import ast
    text = path.read_text() if source is None else source
    tree = ast.parse(text, filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == name for t in node.targets):
            seg = ast.get_source_segment(text, node)
            if seg is not None:
                return seg
    raise SystemExit(
        f"REFUSING: {name!r} not found as a top-level assignment in "
        f"{path}. A symbol-scoped signoff input that cannot find its "
        f"symbol is not narrower than a whole-file hash, it is silent.")


def _git_bytes(commit: str, rel: str) -> bytes | None:
    r = subprocess.run(["git", "show", f"{commit}:{rel}"], cwd=ROOT,
                       capture_output=True)
    return r.stdout if r.returncode == 0 else None


def channel_signoff_hash(channel: str, at_commit: str | None = None) -> str:
    """sha256 over every SIGNOFF_INPUTS file for `channel`, path and bytes
    both, so a rename is a change and not just content drift.

    An entry may be "path::SYMBOL" to hash only that top-level assignment
    rather than the whole file; see _symbol_source.

    A listed file that does not exist is not skipped. That would let a
    channel go "approved" while one of its own inputs was deleted or never
    committed, which is a quieter version of the exact defect this gate
    exists to close.
    """
    import hashlib
    h = hashlib.sha256()
    for rel in sorted(SIGNOFF_INPUTS[channel]):
        path_part, _, symbol = rel.partition("::")
        p = ROOT / path_part
        if at_commit is not None:
            raw = _git_bytes(at_commit, path_part)
            if raw is None:
                return ""   # an input did not exist there; cannot be the approved state
            h.update(rel.encode())
            h.update(_symbol_source(p, symbol, raw.decode()).encode()
                     if symbol else raw)
            continue
        if not p.exists():
            raise SystemExit(
                f"REFUSING: signoff input {path_part} for channel "
                f"{channel!r} does not exist. A hash computed without it "
                f"would not mean what it claims to.")
        h.update(rel.encode())
        if symbol:
            h.update(_symbol_source(p, symbol).encode())
        else:
            h.update(p.read_bytes())
    return h.hexdigest()


def approved_payload_commit(channel: str) -> str | None:
    """The commit whose inputs the sign-off marker approved, or None.

    THE SHELL READS A CHANNEL'S PAYLOAD UNGATED, AND ON 2026-09-17 THAT
    WALKED A HELD PAYLOAD PAST THE GATE. ASAP renumbered every country
    id; crops' 09-16 dekad was 148 of 148 mislabelled (Belarus carrying
    Angola); the D-200 gate held crops' pages exactly as designed. Then
    publish_shell.py read crops/data/stress_current.json straight off
    disk to draw the front-page map, and the front page carried the
    mislabelled map from 08:15Z to 16:21Z, published by platform, twice.
    Crops' sign-off note says the payload "never rendered; this gate held
    it", which was true of every page the gate covered and false of the
    one it did not.

    So while a channel is blocked, the shell builds from the payload the
    marker actually approved. approve_channel.py now records that commit;
    for a marker written before it did, walk the commits that touched the
    inputs, newest first, until one hashes to the approved value. The
    payload files change rarely, so the walk is short, and a marker whose
    hash matches nothing in history returns None and the caller says so
    rather than guessing.
    """
    marker = SIGNOFF_DIR / f"{channel}.json"
    try:
        doc = json.loads(marker.read_text())
    except (OSError, ValueError):
        return None
    approved = doc.get("approved_hash")
    if not approved:
        return None
    c = doc.get("approved_commit")
    if c and channel_signoff_hash(channel, at_commit=c) == approved:
        return c
    paths = [rel.partition("::")[0] for rel in SIGNOFF_INPUTS[channel]]
    r = subprocess.run(["git", "log", "--format=%H", "-n", "400", "--",
                        *paths], cwd=ROOT, capture_output=True, text=True)
    for c in r.stdout.split():
        if channel_signoff_hash(channel, at_commit=c) == approved:
            return c
    return None


def shell_payloads_of(channel: str) -> list[str]:
    """The data files among a channel's sign-off inputs: what the shell
    reads. Templates and builders are not read by the shell and stay."""
    return [rel for rel in SIGNOFF_INPUTS[channel]
            if "::" not in rel and ("/data/" in rel or rel.startswith("data/"))]


def check_channel_signoff(channel: str) -> tuple[bool, str]:
    """(ok, reason). ok is False whenever the current inputs do not match
    the last approved hash, INCLUDING when no approval has ever been
    recorded: no marker is not "assume fine", it is the same as a stale
    one. Refusing is the fail-safe direction (D-200 point 2): the pages
    already live stay live rather than being replaced by anything
    unreviewed, approved or not.
    """
    marker = SIGNOFF_DIR / f"{channel}.json"
    current = channel_signoff_hash(channel)
    if not marker.exists():
        return False, (f"no sign-off has ever been recorded for {channel} "
                       f"(no {marker.relative_to(ROOT)})")
    try:
        approved = json.loads(marker.read_text())["approved_hash"]
    except (OSError, ValueError, KeyError) as exc:
        return False, f"{marker.relative_to(ROOT)} is unreadable ({exc})"
    if approved != current:
        return False, (f"{channel}'s template or payload changed since "
                       f"{marker.relative_to(ROOT)} was written; run "
                       f"scripts/approve_channel.py {channel} after "
                       f"the owning chat reviews a preview build")
    return True, ""


DATA_MUST_NOT_MOVE = ("data/events.json", "fires/data/current_week.json",
                       "crops/data/stress_current.json",
                       "docs/pacific-sst.json", "docs/pacific-sst.png")


def snapshot_data_inputs() -> dict[str, bytes | None]:
    """Bytes of every data file a publish must not touch, before it runs."""
    return {rel: ((ROOT / rel).read_bytes() if (ROOT / rel).exists() else None)
            for rel in DATA_MUST_NOT_MOVE}


def snapshot_targets() -> dict[str, bytes | None]:
    """Current bytes of everything a publish may touch, including the
    per-country fire pages, which are discovered rather than listed."""
    saved: dict[str, bytes | None] = {}
    for rel in TARGETS:
        p = ROOT / rel
        saved[rel] = p.read_bytes() if p.exists() else None
    for p in (ROOT / "docs" / "heat").glob("*.html"):
        saved[str(p.relative_to(ROOT))] = p.read_bytes()
    for p in (ROOT / "docs" / "fires").glob("*/index.html"):
        rel = str(p.relative_to(ROOT))
        saved[rel] = p.read_bytes()
    # The crops country pages were absent here as well as from STEPS, and
    # this is the worse of the two omissions. STEPS decides whether a page
    # is rebuilt; this decides whether it can be RESTORED when a publish
    # fails partway. D-028 rollback was silently not covering 40 live
    # pages, so a half-finished crops build had no way back.
    for p in (ROOT / "docs" / "youth").glob("**/index.html"):
        saved[str(p.relative_to(ROOT))] = p.read_bytes()
    for p in (ROOT / "docs" / "crops").glob("*/index.html"):
        rel = str(p.relative_to(ROOT))
        saved[rel] = p.read_bytes()
    return saved


def restore(saved: dict[str, bytes | None], keep_shell: bool = False) -> None:
    """Put the saved bytes back.

    keep_shell leaves the ENSO shell as freshly built while rolling every
    channel back. That is D-028: a channel failure must not take the
    weekly brief down, per CLAUDE.md invariant 1.
    """
    for rel, data in saved.items():
        if keep_shell and rel in SHELL_TARGETS:
            continue
        p = ROOT / rel
        if data is None:
            if p.exists():
                p.unlink()
        else:
            p.write_bytes(data)


def git_changed(*paths: str) -> list[str]:
    out = subprocess.run(["git", "diff", "--name-only", "--", *paths],
                         cwd=ROOT, capture_output=True, text=True)
    return [line for line in out.stdout.splitlines() if line]


def latest_issue() -> str:
    metas = sorted((ROOT / "docs" / "briefs").glob("*/meta.json"))
    if not metas:
        raise SystemExit("no published issue found")
    return metas[-1].parent.name


def check_generators_clean() -> None:
    """Refuse to publish from source that exists in no commit.

    Three chats share this working tree. A publish runs whatever code is
    on disk, so an unrelated chat's half-finished edit becomes published
    output without anyone choosing it. The refusal names the files and
    the remedy on purpose: this will be hit on a Monday with a brief
    waiting, and a guard that only says no costs more than it saves.
    """
    dirty = git_changed(*GENERATORS)
    if not dirty:
        return
    print("REFUSING TO PUBLISH: these generators have uncommitted changes,")
    print("so the pages would be built from source that is in no commit.\n")
    for f in dirty:
        print(f"    {f}")
    print("\nFix, whichever fits:")
    print("    git status <file>              see what changed and whose it is")
    print("    git add <file> && git commit    if the work is yours and ready")
    print("    git stash push <file>           to park it and publish without it")
    print("    git checkout -- <file>          to discard it (destructive)")
    print("\nIf you know the change is safe and want it published as-is,")
    print("re-run with --allow-dirty.")
    raise SystemExit(1)


# D-092: a channel declares how old its own data may be, and a publish
# that would ship older data than that is refused.
#
# WHY THIS IS NOT check_freshness.py, which already exists. That file
# asks a CORRECTNESS question: are we behind our source? This asks a
# VALUE question: is this current enough to be worth putting in front of
# a reader? They are different, and today shows how far apart they can
# be. Crops holds dekad 2026-07-11 and ASAP's newest published dekad is
# also 2026-07-11, so by the correctness measure crops is perfectly
# current and check_freshness reports it green. It is also 26 days old,
# which is what shipped while UK newspapers covered record-dry rivers.
#
# Strategy's count is the argument: twelve mechanisms built this week and
# every one a correctness mechanism. Nothing asked whether a reader would
# care. Accurate, sourced, dated, evidence-tagged and stale is a state
# this system could not previously see.
#
# THE BOUND BELONGS TO THE CHANNEL, in its own payload, because only the
# channel knows what its data is for. A daily hotspot count and a
# dekadal agricultural indicator are different animals and a single
# number would be wrong for both. It lives in the payload rather than
# here so it cannot drift from the data it describes, which is the
# qualifier-level rule CRO named.
#
# SCOPED TO THE CHANNEL, NOT THE PUBLISH. A stale channel must not take
# the ENSO shell down with it, which is D-028 and invariant 1: the weekly
# brief always ships. The existing keep_shell path already does this, and
# a freshness failure is exactly the kind of channel-local problem it was
# built for.
FRESHNESS_DECLARATIONS = [
    {"data": "crops/data/stress_current.json", "date_key": "dekad",
     "pages": ("docs/crops/",), "owner": "CRO"},
    # data_as_of, set by FIRE under D-092. It was None here, and that is
    # the whole reason their guard read as installed while doing nothing:
    # with a bound present and no date key, the NOTICE stops printing and
    # the age is never evaluated, so "declared a bound that can never
    # fire" looks exactly like "covered". Fire verified it by setting the
    # date 222 days stale against a bound of 2 and getting zero problems.
    {"data": "fires/data/current_week.json", "date_key": "data_as_of",
     "pages": ("docs/fires/",), "owner": "FIRE"},
]

# The key a channel sets in its payload to declare its own bound. Absent
# means the channel has not chosen yet, which is reported rather than
# silently defaulted: a default here would be platform guessing a number
# only the channel can know, and a guessed bound that never fires is
# worse than none.
BOUND_KEY = "max_data_age_days"


def check_declared_freshness(problems: list[str]) -> None:
    for spec in FRESHNESS_DECLARATIONS:
        path = ROOT / spec["data"]
        if not path.exists():
            continue
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue

        bound = doc.get(BOUND_KEY)
        if not isinstance(bound, (int, float)):
            print(f"  NOTICE: {spec['data']} declares no {BOUND_KEY}, so its "
                  f"pages ship unchecked for age. {spec['owner']} sets this "
                  f"number; platform will not guess it (D-092).")
            continue

        # A BOUND YOU CANNOT EVALUATE IS WORSE THAN NO BOUND, and Fire
        # found this the hard way: with a bound declared and date_key
        # None, the NOTICE above stops printing and the age below is
        # never computed, so "declared a bound that can never fire" is
        # indistinguishable from "covered". They set data_as_of 222 days
        # stale against a bound of 2 and got zero problems. They would
        # have shipped it as done had they trusted the notice clearing.
        #
        # The undeclared state at least announces itself. This one went
        # quiet on being half-configured, which is the failure this file
        # keeps finding elsewhere: silence that reads as health.
        key = spec["date_key"]
        if not key:
            problems.append(
                f"{spec['data']} declares {BOUND_KEY}={bound} but platform "
                f"has no date_key for it, so the bound can never fire and "
                f"the pages ship unchecked while LOOKING checked. Set "
                f"date_key in FRESHNESS_DECLARATIONS. Owner: {spec['owner']}, "
                f"but the missing half is platform's.")
            continue
        raw = doc.get(key)
        if not isinstance(raw, str):
            problems.append(
                f"{spec['data']} declares {BOUND_KEY}={bound} and has no "
                f"usable '{key}' to measure against ({raw!r}). A bound that "
                f"cannot be evaluated is not a bound. Owner: {spec['owner']}.")
            continue
        try:
            as_of = date.fromisoformat(raw[:10])
        except ValueError:
            problems.append(
                f"{spec['data']}: '{key}' is {raw!r}, which is not a date, so "
                f"its declared bound of {bound} cannot be applied. "
                f"Owner: {spec['owner']}.")
            continue

        age = (date.today() - as_of).days
        if age > bound:
            problems.append(
                f"{spec['data']} is {age} days old against its own declared "
                f"bound of {bound} ({BOUND_KEY}). The channel set that "
                f"number, so this is not platform's judgement about what is "
                f"too old. Its pages are not published. Note this can fire "
                f"while the data is perfectly CURRENT with its source: being "
                f"level with a slow publisher is a correctness property, and "
                f"this gate asks a reader-value question instead. "
                f"Owner: {spec['owner']}.")


def verify(data_before: dict[str, bytes | None] | None = None) -> list[str]:
    """Every reason this publish should not be kept."""
    problems = []
    check_declared_freshness(problems)

    # 1. Per-page invariants (design chat's suggestion, and a good one).
    #    Structural checks that are identical on every page will happily
    #    green-light a page that silently lost a SHARED component: that is
    #    exactly how the fires page shipped with no masthead while a live
    #    link check reported zero broken links. So assert the shared
    #    components per page, not just that the page exists.
    #
    # No known gaps: every published page carries the shared masthead.
    # docs/methodology.html was the last exception, closed 2026-07-27
    # when render_html stopped emitting a reduced masthead of its own.
    # Anything added here is a dead end for readers, so it wants a
    # dated reason and an owner, not just an entry.
    expect_masthead: dict = {}

    # HTML checks, so HTML pages only. TARGETS deliberately also carries
    # sitemap.xml and robots.txt for the D-028 roll-back, and neither has
    # an analytics tag or a masthead by design. Without this filter the
    # two of them fail four checks apiece and REJECT EVERY PUBLISH, which
    # is what happened the moment they were added: the sitemap generator
    # ran, the guard rejected the publish, everything rolled back, and the
    # site had no sitemap while the code that builds one was working
    # perfectly. Product hit it trying to ship a capture fix.
    pages = [ROOT / rel for rel in TARGETS if rel.endswith(".html")]
    pages += sorted((ROOT / "docs" / "fires").glob("*/index.html"))
    for p in pages:
        rel = str(p.relative_to(ROOT))
        if not p.exists():
            problems.append(f"missing after publish: {rel}")
            continue
        html = p.read_text(errors="ignore")

        n = html.count("plausible.io/js")
        if n != 1:
            problems.append(f"{rel} has {n} analytics tags, expected 1")

        wants_masthead = expect_masthead.get(rel, True)
        has_masthead = 'class="prodnav"' in html
        if wants_masthead and not has_masthead:
            problems.append(
                f"{rel} lost the shared masthead: no link home, a dead end")
        if not wants_masthead and has_masthead:
            problems.append(
                f"{rel} now HAS the masthead; remove its entry from "
                "expect_masthead so the gap stays closed")

    # 2. EVERY page showing the headline must agree with the frozen
    #    archive, not just the front page. The channel home at
    #    docs/elnino/ renders the same number from the same meta.json, so
    #    checking only index.html would leave a second published figure
    #    unguarded. Pages that do not display a headline are skipped
    #    rather than failed, but the front page must always have one.
    #    Two markups carry the same figure and both must be checked. The
    #    front page uses the hero number; the channel home uses the
    #    magnitude rung of the odds ladder. Matching only the hero looked
    #    like it was checking every page while silently skipping
    #    docs/elnino/, which is the false-assurance failure this whole
    #    file exists to prevent.
    di = latest_issue()
    meta = json.loads((ROOT / "docs" / "briefs" / di / "meta.json").read_text())
    published = meta["headline_buckets"].get("9715_>2.5", {}).get("mid")
    import re
    HERO = re.compile(r'ws-num num">(\d+)')
    LADDER_MAGN = re.compile(r'rung magn.*?class="pct">(\d+)<', re.S)
    seen_headline = False
    for p in pages:
        if not p.exists():
            continue
        rel = str(p.relative_to(ROOT))
        html = p.read_text(errors="ignore")
        found = [int(m.group(1)) for m in
                 list(HERO.finditer(html)) + list(LADDER_MAGN.finditer(html))]
        if not found:
            continue
        seen_headline = True
        for shown in set(found):
            if shown != published:
                problems.append(
                    f"{rel} says {shown}% but archive {di} says {published}%")
    if not seen_headline:
        problems.append(
            "no headline found on any page; the template changed and this "
            "check is stale")

    # 3. Nothing frozen may move. That is the dated ENSO archives and
    #    snapshots, plus the Fire chat's dated spotlight pages, which are
    #    published artifacts with no regeneration path by design.
    frozen = git_changed("docs/briefs/2026-*", "snapshots",
                         "docs/fires/spotlight-*.html")
    frozen = [f for f in frozen if not f.endswith("briefs/index.html")]
    for f in frozen:
        problems.append(f"frozen surface modified: {f}")

    # 4. A fetcher must never have run as part of a publish. If a data
    #    file moved, someone wired a fetcher into this path.
    #    docs/pacific-sst.* are here for the same reason as the fires
    #    data: they are fetcher output, produced by hand via
    #    design/make_pacific_sst.py, which is deliberately outside the
    #    pipeline. If they move during a publish, someone wired that
    #    generator in.
    #    MEASURED AGAINST THE BYTES THIS RUN STARTED WITH, not against
    #    git. The old version asked `git diff`, which reports any
    #    uncommitted change to these files whatever produced it, so a
    #    publish was rejected on 2026-08-10 because CRO happened to have
    #    crops/data/stress_current.json open mid-fix. Nothing had run a
    #    fetcher; the tree was simply dirty, as it usually is with nine
    #    chats in it.
    #
    #    The message was confidently wrong, which is worse than a false
    #    positive on its own: it named a cause ("a fetcher ran in a
    #    publish path") that had not happened, and sent whoever read it
    #    looking for a wiring bug. Same shape as push_retry naming a
    #    conflict it had not checked for. The question is what THIS RUN
    #    changed, so that is what it now compares.
    for data_rel in DATA_MUST_NOT_MOVE:
        if data_before is None:
            continue
        now = (ROOT / data_rel).read_bytes() if (ROOT / data_rel).exists() else None
        if now != data_before.get(data_rel):
            problems.append(
                f"{data_rel} changed DURING this publish: a fetcher ran in a "
                "publish path, which must never happen")

    # Country pages whose country has dropped out of the qualifying set.
    # They are NOT pruned: deleting a published URL is a stronger act
    # than editing one, and D-031 settled that published reports stay as
    # published. A shared or cited link must not start 404ing because a
    # country fell below a threshold this week.
    #
    # But an orphan stops being regenerated, so it silently ages in both
    # data and design while still being reachable. That is the "static
    # picture of a moving field" failure again. This is a notice rather
    # than a blocker, because the qualifying set churns daily and a
    # failure here would block publishing most days; the point is that
    # orphans cannot accumulate unseen.
    try:
        ev = json.loads((ROOT / "data" / "events.json").read_text())
        rows = ev.get("events") or ev.get("rows") or []
        live = {re.sub(r"[^a-z0-9]+", "-", (r.get("region") or r.get("name") or "").lower()).strip("-")
                for r in rows}
        dirs = {p.name for p in (ROOT / "docs" / "fires").iterdir() if p.is_dir()}
        orphans = sorted(d for d in dirs - live if d)
        if orphans:
            print(f"  NOTICE: {len(orphans)} fire country page(s) no longer in "
                  f"the qualifying set and no longer regenerated: "
                  f"{', '.join(orphans)}. Kept deliberately so published URLs "
                  "do not 404; they age in place until Fire and design decide "
                  "what a dropped country should say.")
    except (OSError, ValueError):
        pass

    # A hand-refreshed picture of a moving field is the one thing here
    # that rots silently: nothing breaks, the page just quietly shows an
    # older ocean than it claims to be about. The caption states the date,
    # so this is a notice rather than a blocker; it exists so the age is
    # in front of whoever publishes instead of only in the markup.
    sst = ROOT / "docs" / "pacific-sst.json"
    if sst.exists():
        try:
            obs = json.loads(sst.read_text()).get("observation_date")
            issue = date.fromisoformat(latest_issue())
            age = (issue - date.fromisoformat(obs)).days
            if age > 10:
                print(f"  NOTICE: the Pacific SST field was observed {obs}, "
                      f"{age} days before issue {issue}. Refresh it with "
                      "design/make_pacific_sst.py (design chat's surface).")
        except (ValueError, TypeError):
            problems.append(
                "docs/pacific-sst.json has no readable observation_date; "
                "an undated field cannot be shown honestly")

    # 5. The standing gate: links, structure, em-dashes, immutability.
    #
    # --for-publish downgrades rendering-completeness findings (D-046's
    # emitted-field check) to warnings. Those are real defects and CI
    # goes red on them, but they must never stop a publish: a page that
    # renders one field short is worse than yesterday's page only until
    # tomorrow, whereas a blocked publish freezes the channel outright.
    # We have already had a two-day freeze behind a well-formed page and
    # do not need one behind a well-intentioned guard.
    qa = subprocess.run([PY, "scripts/qa_check.py", "--for-publish"],
                        cwd=ROOT, capture_output=True, text=True)
    if qa.returncode != 0:
        problems.append("qa_check failed:\n" + qa.stdout.strip())
    elif "QA ADVISORY" in qa.stdout:
        print(qa.stdout[qa.stdout.index("QA ADVISORY"):].rstrip())

    return problems


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true",
                    help="build and verify, then restore; publishes nothing")
    ap.add_argument("--assert-clean", action="store_true",
                    help=("exit non-zero if any page WOULD change. For CI on "
                          "main: proves the committed pages still match the "
                          "generator that claims to produce them."))
    ap.add_argument("--allow-dirty", action="store_true",
                    help=("publish even though a generator has uncommitted "
                          "changes. You are asserting the change is yours "
                          "and ready."))
    args = ap.parse_args()

    if not args.allow_dirty:
        check_generators_clean()

    saved = snapshot_targets()
    data_before = snapshot_data_inputs()

    steps = list(STEPS)
    # THE HEAT GATE MUST NOT BE ROUTABLE AROUND, which it was until now.
    #
    # heat/refresh_gate.py decides whether a refreshed payload may publish
    # itself or needs product to look. But the heat pages are also rebuilt
    # here, as two ordinary steps, from whatever is committed at
    # heat/data/city_nights.json. So the Monday brief, or any hand run of
    # this script, would have rendered a held payload straight onto the
    # live pages without the gate being consulted at all.
    #
    # Nobody would have seen it happen. The gate would still be sitting
    # there reporting HOLD, correctly, about pages that had already
    # shipped. A guard that another path can bypass is not a guard, it is
    # a report, and this project has shipped that shape twice.
    #
    # Skips the two heat steps rather than failing the publish: a held
    # refresh means the LAST APPROVED pages stay up, which is the correct
    # state, and it must never take the ENSO shell or another channel down
    # with it (invariant 1, D-028).
    gate = subprocess.run([PY, "heat/refresh_gate.py"], cwd=ROOT,
                          capture_output=True, text=True)
    heat_held = gate.returncode != 0
    if heat_held:
        steps = [s for s in steps if not s[0].startswith("heat")]
        print("  HEAT HELD, its pages are NOT rebuilt this run. The last "
              "approved heat pages stay live and every other channel "
              "publishes normally.")
        for line in (gate.stdout + gate.stderr).strip().splitlines():
            print(f"    {line.strip()}")

    # D-200. Same shape as the heat gate above: skip that channel's steps
    # rather than fail the publish, so an unapproved crops or fires change
    # cannot take the ENSO shell or the OTHER channel down with it. LOUD on
    # purpose (D-200 point 3): a channel that silently stops updating looks
    # identical to one with nothing new to say, which is the exact failure
    # this gate exists to prevent one level up.
    blocked = []
    for channel in SIGNOFF_INPUTS:
        ok, reason = check_channel_signoff(channel)
        if not ok:
            blocked.append((channel, reason))
            steps = [s for s in steps if not s[0].startswith(channel)]
    # While blocked, the shell must not see the unapproved payload either:
    # swap in the approved commit's bytes for the run and put the working
    # file back afterwards, whatever happens (see approved_payload_commit).
    swapped: dict[str, bytes | None] = {}
    if blocked:
        print(f"  {len(blocked)} CHANNEL(S) BLOCKED ON SIGN-OFF (D-200), "
              f"pages NOT rebuilt, last approved pages stay live:")
        for channel, reason in blocked:
            print(f"    {channel}: {reason}")
            payloads = shell_payloads_of(channel)
            if not payloads:
                continue
            # NEVER APPROVED IS NOT THE SAME AS UNMATCHED. A new channel has
            # no marker until its first sign-off, so nothing live was built
            # from its payload and there is no approved state to swap in.
            # Refusing here stopped EVERY channel's publish (reproduced
            # 2026-11-05 listing youth/data/map.json before Youth's first
            # sign-off), which is D-289's coupling reached through D-303.
            # A marker whose hash matches nothing still refuses below: that
            # is a channel with live pages and an unknown approved state.
            if not (SIGNOFF_DIR / f"{channel}.json").exists():
                continue
            c = approved_payload_commit(channel)
            if c is None:
                print(f"    {channel}: the shell reads {', '.join(payloads)} "
                      f"and NO commit matches the approved hash, so the shell "
                      f"cannot be built from an approved payload. Refusing "
                      f"rather than drawing the front page from a held one.")
                raise SystemExit(1)
            for rel in payloads:
                raw = _git_bytes(c, rel)
                if raw is None:
                    continue
                swapped[rel] = data_before.get(rel) if rel in data_before \
                    else ((ROOT / rel).read_bytes() if (ROOT / rel).exists() else None)
                (ROOT / rel).write_bytes(raw)
            print(f"    {channel}: shell builds from the approved payload at "
                  f"{c[:8]}, not the working file")
    def _unswap() -> None:
        for rel, raw in swapped.items():
            if raw is None:
                (ROOT / rel).unlink(missing_ok=True)
            else:
                (ROOT / rel).write_bytes(raw)
    if swapped:
        import atexit
        atexit.register(_unswap)   # safety net if a step raises

    # D-264, 2026-08-31, REVERSES D-212's BLOCKING BEHAVIOUR. Kristjan,
    # after nine days of daily escalations over exactly this gate: "who
    # cares if one fire data is wrong... my time every day being chased
    # on the broken agents is the worst of worsts." The trigger case:
    # two countries' cropland readings moving to withheld (an absence,
    # not a wrong claim) held 114 correct changes and the whole page for
    # over an hour through an explicit ASAP escalation, and nobody in
    # the chain had the authority to just ship. THE GATE NEVER BLOCKS A
    # PUBLISH NOW. Classification logic is untouched; only its power to
    # stop the run is gone. Fires pages always rebuild with whatever the
    # payload currently says, wrong or not, and a wrong figure is
    # corrected forward per the existing correction rule. Revisit when
    # the site reaches the ~5,000 weekly readers that make the cost of a
    # wrong claim exceed the cost of a stale page (D-264's own trigger).
    #
    # THE FLAG STAYS, ONLY THE BLOCK IS GONE. fires_flagged still drives
    # the promotion below exactly as fires_held did: while flagged,
    # fires/data/published/* is NOT advanced, so it keeps lagging behind
    # what just published. fires_gate.yml (a separate, non-blocking
    # workflow) re-runs this same classify against that gap on every
    # push and goes loudly red until someone runs
    # fires/accept_payload.py to acknowledge it and let the reference
    # catch up. That is the "somewhere a person actually reads" this
    # ruling explicitly requires: promoting unconditionally here would
    # close the gap immediately and make fires_gate.yml permanently
    # green, which deletes the review rather than moving it after
    # publication, which is not what was ruled.
    fires_flagged = False
    if "fires" not in dict(blocked):  # already blocked on template; don't
        gate = subprocess.run([PY, "fires/refresh_gate.py"], cwd=ROOT,
                              capture_output=True, text=True)
        fires_flagged = gate.returncode != 0
        if fires_flagged:
            print("  FIRES PAYLOAD FLAGGED (D-264): publishing anyway. "
                  "The changes below need a person, but the page ships "
                  "with today's data regardless. fires_gate.yml will "
                  "stay red until fires/accept_payload.py runs; that is "
                  "the to-do list, not a hold.")
            for line in (gate.stdout + gate.stderr).strip().splitlines():
                print(f"    {line.strip()}")

    # 2026-09-05: heat's "heat city pages" step crashed on a copy guard
    # (a superlative with no date on it), and D-028 as originally written
    # rolled back and aborted EVERY channel for it, including fires,
    # whose own data that morning was fine. Kristjan's read, matching
    # D-264's for the fires payload gate: a crash in one channel must not
    # be able to hold every other channel hostage. So the isolation
    # invariant 1 already gave the shell now extends to every channel:
    # a failing channel rolls back ONLY ITSELF and the run continues:
    SKIP_CHANNELS: set[str] = set()
    for name, cmd in steps:
        channel = CHANNEL_OF_STEP.get(name, name)
        if channel in SKIP_CHANNELS:
            print(f"  skipped {name} (its channel already failed this run)")
            continue
        # fires/*.py import tokens and run_brief from the repo root.
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                           env={**__import__("os").environ,
                                "PYTHONPATH": str(ROOT)})
        if r.returncode != 0:
            if name == "shell":
                # The one exception, unchanged from D-028: a broken shell
                # is not shippable, so it still rolls back everything and
                # aborts. Invariant 1 protects the credential FROM other
                # channels; it cannot also mean the credential itself may
                # ship broken.
                restore(saved, keep_shell=False)
                print(f"FAILED during {name}. Channels rolled back.\n"
                      f"{r.stdout}\n{r.stderr}".strip())
                raise SystemExit(1)
            # Roll back only THIS channel's own paths, to whatever they
            # held before this run, not the whole tree: every other
            # channel's freshly built pages (already run) or about-to-be
            # built pages (not yet reached) are untouched. Restoring the
            # channel's full path set rather than only the failed step's
            # output keeps a multi-step channel internally consistent:
            # heat's index and its city pages are either both this run's
            # or both the prior publish's, never a mix.
            prefix = CHANNEL_PATH_PREFIXES.get(channel)
            if prefix:
                restore({k: v for k, v in saved.items() if k.startswith(prefix)})
            SKIP_CHANNELS.add(channel)
            print(f"FAILED during {name}. Only {channel} rolled back; "
                  f"every other channel still publishes.\n"
                  f"{r.stdout}\n{r.stderr}".strip())
            continue
        print(f"  ran {name}")
        # A step that succeeded can still have degraded: design's templates
        # print "WARNING: ... not rendered" when a section is replaced by a
        # fallback line (D-356, 1d29a508). This loop captures each step's
        # output and used to print only "ran <name>" on success, so those
        # warnings reached no log and no alert. Pass them through.
        for _line in ((r.stdout or "") + "\n" + (r.stderr or "")).splitlines():
            if "WARNING:" in _line or _line.startswith("::warning") or _line.startswith("::error"):
                print(f"    {_line.strip()}")

    # The working payload goes back BEFORE verify, which asserts that no
    # data input moved during the run; the swap is not a move.
    _unswap()
    problems = verify(data_before)
    if problems:
        # ATTRIBUTE EACH PROBLEM TO A SURFACE, 2026-09-08. This used to
        # roll back EVERY channel on any violation anywhere, with only a
        # shell/not-shell split above it. Kristjan's question is the one
        # that settles it: "why can another channel stop fires? fires is
        # the only one that is daily, it does not make any sense."
        #
        # It did not. On 2026-09-08 both ERA5 fetchers returned nothing on
        # the WEEKLY Monday run, qa_check correctly reported a snapshot
        # regression, and that discarded the freshly built FIRES pages,
        # which have no relationship to ERA5. Worse, the snapshot diff
        # compares the two most recent snapshots, so a weekly channel's
        # bad Monday would have held a daily channel for SEVEN DAYS.
        #
        # This is D-289 one layer up. That ruling isolated a channel
        # CRASH to its own surface and left verification failures on the
        # all-or-nothing path: the same fix landing at one call site and
        # not its twin, which is the shape this repo keeps rediscovering.
        #
        # THREE SCOPES, and the third is the one that was missing:
        #   shell     a problem naming a SHELL_TARGET. Rolls back
        #             everything, because a broken shell is not shippable.
        #   channel   a problem naming docs/<channel>/. Rolls back that
        #             channel only; every other channel still publishes.
        #   record    a problem naming NO published page: a snapshot
        #             regression, a data-record contradiction. Rolls back
        #             NOTHING, because discarding a correct fires page
        #             makes no snapshot better. It still fails the run so
        #             the finding is loud, and "Commit the published
        #             pages" runs under if: always(), so the good pages
        #             ship while the run goes red. That is D-264's shape:
        #             publish and flag, never hold the world for one thing.
        shell_hit = any(t in p for p in problems for t in SHELL_TARGETS)
        hit_channels = sorted({
            ch for ch, prefix in CHANNEL_PATH_PREFIXES.items()
            for p in problems if prefix in p})
        if shell_hit:
            restore(saved, keep_shell=False)
            scope = "everything restored"
        elif hit_channels:
            for ch in hit_channels:
                restore({k: v for k, v in saved.items()
                         if k.startswith(CHANNEL_PATH_PREFIXES[ch])})
            scope = (f"{', '.join(hit_channels)} restored; every other "
                     f"channel and the ENSO shell still publish")
        else:
            scope = ("NOTHING restored: no finding names a published page, "
                     "so this is a record-level problem and discarding "
                     "correct pages would not improve it. The pages ship "
                     "and this run goes red")
        # SAY WHAT SURVIVED, not only what was rejected. Fire spent a
        # morning diagnosing a fetcher that was working perfectly,
        # because "publish rejected, everything restored" reads exactly
        # like "your data pull was thrown away". It was not: the channel
        # jobs commit their data BEFORE calling this, so a rejection here
        # costs the render and nothing else, and the remedy is a re-run of
        # this script with no refetch.
        #
        # Verified on the run that prompted it (31564975402): "Commit the
        # data pulls" succeeded, "Publish" failed. Thirty-four minutes of
        # FIRMS pulling was committed and pushed, and reported to its
        # owner as lost.
        print(f"\nPUBLISH REJECTED, {scope}.")
        print("Committed DATA is untouched: channel jobs commit before "
              "publishing, so nothing fetched has been lost and no refetch "
              "is needed. Fix the finding below and re-run this script.")
        print()
        for p in problems:
            print(f"  {p}")
        raise SystemExit(1)

    changed = git_changed("docs")
    if args.check:
        restore(saved)
        print(f"\ncheck passed. {len(changed)} page(s) would change; "
              f"nothing published.")
        for c in changed:
            print(f"  {c}")
        # Design chat's guard, and a good one. A page can pass every
        # structural check while having been built from a tree that no
        # longer exists: the generator was merged, the publish ran before
        # or during it, and the committed artifact silently disagrees
        # with the source that claims to produce it. That happened on
        # 2026-07-28 and was invisible until someone ran --check by hand.
        # On main, "would change" means docs is stale, so it is a failure.
        #
        # docs/sitemap.xml is EXEMPT, structurally rather than by luck.
        # build_sitemap.py's lastmod comes from `git log`, and it runs
        # inside the same publish that then commits it, so any page
        # touched in THAT SAME commit is dated to whatever commit
        # preceded it, because the commit containing the sitemap does
        # not exist yet at generation time. The next checkout, after the
        # commit lands, regenerates that page's lastmod one day later,
        # forever, on every single publish. Not a staleness defect, a
        # guaranteed one-commit lag in a metadata field nobody reads for
        # correctness. Found 2026-08-25 after it failed three consecutive
        # fires publishes and every following QA run.
        blocking = [c for c in changed if c != "docs/sitemap.xml"]
        if args.assert_clean and blocking:
            print("\nFAIL: docs/ is stale relative to its own generator. "
                  "These pages are committed in a state run_brief.py no "
                  "longer produces; run scripts/publish_all.py and commit.")
            raise SystemExit(1)
        return

    # Advance the gate's reference, but ONLY when it passed and only on a
    # real publish. The gate compares against the last payload a reader
    # actually saw, so if that reference never moves it drifts further
    # from the live pages every week and eventually holds on changes that
    # already shipped.
    #
    # Safe precisely because the gate passed: a pass means no rank, band,
    # count or claim moved, so promoting it asserts nothing new. On a HOLD
    # the reference deliberately stays put, because the pages did too.
    if not heat_held:
        cur = ROOT / "heat/data/city_nights.json"
        pub = ROOT / "heat/data/published/city_nights.json"
        if cur.exists() and (not pub.exists() or pub.read_bytes() != cur.read_bytes()):
            pub.parent.mkdir(parents=True, exist_ok=True)
            pub.write_bytes(cur.read_bytes())
            print("  promoted heat/data/published/city_nights.json to the "
                  "payload just published; the gate now compares against "
                  "what is actually live.")

    # D-212's reasoning still applies to the REFERENCE even though D-264
    # removed the gate's power to block the PAGE: advance it only when
    # nothing is flagged, so a flagged run's page ships today's data
    # while the reference deliberately keeps lagging, which is what
    # keeps fires_gate.yml red until someone acknowledges it. Promoting
    # unconditionally here would make that flag vanish the moment it
    # appears.
    if not fires_flagged:
        for name in ("events.json", "burnt_area.json", "current_week.json",
                    "eu_area.json"):
            cur = (ROOT / "data" / name if name == "events.json"
                   else ROOT / "fires" / "data" / name)
            pub = ROOT / "fires" / "data" / "published" / name
            if cur.exists() and (not pub.exists() or pub.read_bytes() != cur.read_bytes()):
                pub.parent.mkdir(parents=True, exist_ok=True)
                pub.write_bytes(cur.read_bytes())
        # area_history is a directory of per-country files, added
        # 2026-08-22 after Fire found it entirely uncovered (it is where
        # the season-record sentence on every country page comes from,
        # not burnt_area.json). Promoted the same way, file by file.
        hist_dir = ROOT / "fires" / "data" / "area_history"
        hist_pub_dir = ROOT / "fires" / "data" / "published" / "area_history"
        if hist_dir.exists():
            hist_pub_dir.mkdir(parents=True, exist_ok=True)
            for p in hist_dir.glob("*.json"):
                pub = hist_pub_dir / p.name
                if not pub.exists() or pub.read_bytes() != p.read_bytes():
                    pub.write_bytes(p.read_bytes())
        print("  promoted fires/data/published/* to the payload just "
              "published; the gate now compares against what is "
              "actually live.")

    print(f"\npublished, all checks passed. {len(changed)} page(s) changed:")
    for c in changed:
        print(f"  {c}")


if __name__ == "__main__":
    main()
