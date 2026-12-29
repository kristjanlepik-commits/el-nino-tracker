"""Publish the unfrozen public surfaces from already-stored state.

Platform's surface: written by the design chat as a proposal, theirs to
accept, change or reject. It deliberately does not touch run_brief.main().

## Why this exists, and why it is safe

The weekly run will not republish docs/index.html, because main() exits
early once the current issue's archive exists. That guard protects
frozen archives, but it also freezes the front page, which is not an
archive and carries no issue numbers of its own beyond one headline.

The obvious workaround, a full re-run, is NOT safe: `freshness` is
popped before the snapshot is written and meta.json stores only date,
methodology_version and headline_buckets, so a rebuild would need a live
fetch, and a refetch moves the buckets by roughly a point. The front
page would then disagree with the frozen archive copy of the same issue,
one click apart, same methodology version.

This script avoids that by rebuilding ONLY from what is already stored,
and by regenerating only pages that are not frozen:

    docs/index.html          the front page
    docs/about.html          static, no issue data
    docs/methodology.html    rendered from methodology.md
    docs/briefs/index.html   rolling index, rewritten every run anyway

It never writes docs/briefs/<date>/ or snapshots/. Verify with:

    git diff --stat -- docs/briefs/2026-* snapshots     # must be empty

The front page needs no fetch because it is no longer an issue page: it
carries the lead, the map, the event list and one headline probability,
and that probability is read straight out of the published meta.json, so
it is identical to the archive by construction rather than by luck.

Usage:  .venv/bin/python scripts/publish_shell.py [--check]
        --check writes to .publish-check/ instead of docs/.
"""

from __future__ import annotations

import argparse
import glob
import json
import re
import shutil
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Belt and braces: this script must never target a dated archive or a
# snapshot, whatever a future edit to the page list does.
FROZEN_RE = re.compile(r"(^|/)briefs/\d{4}-\d{2}-\d{2}/|^snapshots/")

import sources as S           # noqa: E402
import run_brief as R         # noqa: E402



def _first_sentence(md_text, limit=240):
    """The first real sentence of a markdown document.

    For a meta description: skips headings, blockquotes and blank lines,
    strips inline markup, and stops at the first full stop so the snippet
    is a sentence rather than a truncated paragraph.
    """
    import re
    # THE PARAGRAPH FIRST, THEN THE SENTENCE. Reading line by line cut the
    # description at a markdown line WRAP rather than at a full stop, so it
    # published "This document describes how the weekly El Nino probability
    # brief is" and stopped. A hard-wrapped file has no relationship between
    # its line ends and its sentence ends.
    para = []
    for line in (md_text or "").splitlines():
        t = line.strip()
        if not t or t.startswith(("#", ">", "-", "*", "|", "```", "<!--")):
            if para:
                break
            continue
        para.append(t)
    if not para:
        return ""
    t = " ".join(para)
    t = re.sub(r"[*_`\[\]]", "", t)
    t = re.sub(r"\(https?://[^)]+\)", "", t)
    t = " ".join(t.split())
    cut = t.find(". ")
    return (t[:cut + 1] if cut > 40 else t)[:limit].strip()



def latest_issue() -> str:
    metas = sorted(glob.glob(str(ROOT / "docs" / "briefs" / "*" / "meta.json")))
    if not metas:
        raise SystemExit("no published issue found")
    return Path(metas[-1]).parent.name


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true",
                    help="write to .publish-check/ instead of docs/")
    # OPT-IN, AND IT MUST STAY OPT-IN. Science flagged that the
    # archive-freeze guard lives in run_brief.main(), so a dated archive
    # rendered from here routes around it by design. They were right to
    # raise it rather than let me find out later.
    #
    # So this is a flag rather than a page in the default list: a stray or
    # scheduled shell publish can never rewrite an archive, and rewriting
    # one is an act somebody has to type. qa_check's check_frozen still
    # sees the result and will fail the commit unless run with
    # --allow-frozen-edits, which is the second gate and stays.
    ap.add_argument("--rebuild-archive", action="store_true",
                    help=("re-render docs/briefs/<latest>/index.html from the "
                          "stored snapshot. Overwrites a frozen archive: "
                          "needs Kristjan's authorisation per invariant 5. "
                          "Snapshots before 2026-10-19 hold no ONI seasons, "
                          "so a rebuild of an older issue renders the "
                          "analog caption without its latest-season value "
                          "(design, 2026-10-18; Science stores it from "
                          "e9b2d85a). Diff against the live issue first."))
    args = ap.parse_args()

    di = latest_issue()
    snap = json.loads((ROOT / "snapshots" / f"{di}.json").read_text())
    meta = json.loads((ROOT / "docs" / "briefs" / di / "meta.json").read_text())
    S.BRIEF_DATE = date.fromisoformat(di)

    fetched = dict(snap)
    fetched["ecmwf_seas5"] = snap.get("ecmwf", {})
    # THE SHELL RENDERED FROM A POORER INPUT THAN THE ARCHIVE IT LINKS TO,
    # for as long as it has existed. Both build_public_html calls below
    # passed `{}` for freshness, so the channel front door printed
    # "Sources not recorded this issue" and dropped the CWWA row while the
    # archive for the SAME issue showed 519. The page a citation lands on
    # was systematically less complete than the page it cites.
    #
    # The `{}` was deliberate once and stopped being so. Its comment said
    # the FRONT page no longer displays freshness, which was true; the
    # same call was then copied for elnino/index.html, where it is
    # displayed. A reason that applied to one page travelled to a page it
    # did not apply to, which is why it read as intentional for weeks.
    #
    # Snapshots carry _freshness as of e49e223 (science, additive). Note
    # this is empty for every issue before then, so those pages stay bare
    # on this path alone; design is separately changing the CWWA gate to
    # test the DATA rather than the freshness metadata, which is what
    # makes the past issues whole. The data was always there:
    # physical_state.cwwa_ms_days is 519.21 in the 2026-08-10 snapshot,
    # which is also why the "the snapshot carries no wind data" reading of
    # this defect was wrong. It is nested, not absent.
    shell_freshness = snap.get("_freshness", {})
    fetched["roni_to_oni_offset"] = snap.get("roni_to_oni_offset_block", {})
    for key in ("oni_history", "nmme"):
        fetched.setdefault(key, {})

    out = (ROOT / ".publish-check") if args.check else (ROOT / "docs")

    base = R.PAGES_BASE_URL
    # Build every page in memory FIRST. The checks below are worthless if
    # the file is already on disk when they run: an abort would leave a
    # bad front page live, which is exactly the failure this guards.
    # Freshness now comes from the snapshot (see shell_freshness above).
    # The comment that stood here said `{}` was on purpose because the
    # front page does not display it. That was true of THIS call and was
    # then copied to the elnino one, where it is displayed, and the
    # comment travelled with it and made the defect look deliberate.
    pages = {}
    pages["index.html"] = R.build_public_html(
        fetched, shell_freshness, meta["headline_buckets"],
        methodology_href="methodology.html", brief_date_iso=di,
        canonical_url=f"{base}/", og_image_url=f"{base}/card.png",
        world_map_href="world-map.svg", root_prefix="", is_front=True)
    pages["about.html"] = R.build_about_html()
    meth = ROOT / "methodology.md"
    if meth.exists():
        # The description is the methodology's own opening line rather than
        # a summary written for a crawler, so the two cannot diverge.
        _meth_md = meth.read_text()
        pages["methodology.html"] = R.render_html(
            _meth_md,
            title=f"Methodology, {R.PRODUCT_NAME} · {R.SITE_NAME}",
            root_prefix="", analytics=True,
            canonical_path="/methodology.html",
            description=_first_sentence(_meth_md))
    # build_archive_html, not the markdown table. The archive is now a
    # real page with the trend across issues, and main() builds it the
    # same way; calling render_html here would publish a different
    # archive depending on which path ran.
    pages["briefs/index.html"] = R.build_archive_html()

    # The El Nino channel home: the current issue, rendered live, at a
    # URL that does not move week to week. The nav used to point at the
    # newest dated archive, which made an immutable record the channel's
    # front door and meant the landing page could not be restyled
    # without editing a frozen archive. This page is not an archive, so
    # it carries the current template, and it links to the frozen copy
    # that remains the citable record. Built from the same stored state
    # as the front page, so it needs no fetch and cannot drift from the
    # published numbers.
    # THE CHANNEL PAGE HAS ITS OWN TEMPLATE NOW. build_public_html still
    # renders the dated brief, which is a different artefact with a
    # different job: the brief is the week's full record and keeps its
    # impact outlook and numbered caveats. This page answers how big it
    # gets, and its order follows that question rather than April's.
    from templates.elnino_page import render as _render_elnino
    # D-408, 2027-01-05: the weekly report lives at /elnino/weekly/. The map
    # at /elnino/ is a hand-published snapshot: only update_map_weekly_line.py
    # changes it, and only inside its two marked tags.
    (ROOT / "docs" / "elnino" / "weekly").mkdir(parents=True, exist_ok=True)
    pages["elnino/weekly/index.html"] = _render_elnino(
        fetched, meta, R.S.BRIEF_DATE if hasattr(R, "S") else None,
        root_prefix="../../", briefs_href="../../briefs/", asset_prefix="../../")
    # THE OLD build_public_html CALL FOR /elnino/ WAS HERE AND IS GONE.
    # It was assigned to _unused_elnino and read by nothing: a full page
    # rendered and discarded on every publish, left behind when the
    # channel moved to templates/elnino_page.py.
    #
    # Worth recording what its removal means, because it changes an answer
    # I gave earlier today. The reported defect was that /elnino/ showed
    # "Sources not recorded this issue" and no CWWA row while the archive
    # showed 519, and the cause was this file passing {} for freshness.
    # That plumbing is fixed above and is still right for the front page.
    # But /elnino/ no longer renders through build_public_html at all, and
    # elnino_page.py references neither freshness nor cwwa, so the fix
    # does not restore those elements to that page and I should not claim
    # it does. Whether the channel front door SHOULD carry them is now a
    # template question for design and editor, not a freshness bug.

    # THE DATED ARCHIVE, only when asked for. Kristjan authorised
    # replacing the 2026-08-10 page with the new design (D-133), and no
    # path existed to re-render a dated archive without fetching:
    # run_brief's --date/--force all refetch, which on a Tuesday would
    # stamp Tuesday values into a Monday issue and invent a _freshness
    # block that issue never had. Science's point, and the reason this
    # exists: "most likely identical" is the problem, not the reassurance.
    #
    # Built from the same stored state as everything else here, so it
    # cannot drift from the published numbers.
    if args.rebuild_archive:
        # prev_* are what make the page carry its week-over-week
        # comparisons. Omitting them would render a page that looks right
        # and is quietly missing the diff the original had, which is the
        # failure mode this whole file exists to avoid. All three come
        # from stored state; none of them fetches.
        import snapshot as _snap
        prev = _snap.load_prior_snapshot(before=S.BRIEF_DATE)
        pages[f"briefs/{di}/index.html"] = R.build_public_html(
            fetched, shell_freshness, meta["headline_buckets"],
            methodology_href="../../methodology.html", brief_date_iso=di,
            canonical_url=f"{base}/briefs/{di}/",
            og_image_url=f"{base}/briefs/{di}/card.png",
            world_map_href="../../world-map.svg",
            prev_headline=R._load_prev_headline_smoothed(S.BRIEF_DATE),
            prev_snapshot=prev,
            prev_headline_month=R._load_month_prior_headline_smoothed(
                S.BRIEF_DATE),
            briefs_href="../", root_prefix="../../", is_front=False)
        print(f"REBUILDING FROZEN ARCHIVE briefs/{di}/index.html. This "
              f"overwrites a published record under invariant 5; qa_check "
              f"will flag it and needs --allow-frozen-edits to pass.")

    # /subscribe and /subscribed. Written but wired to nothing until now:
    # templates/subscribe.py had no caller anywhere, so neither page was
    # ever published and every link pointing at them would have 404ed.
    #
    # They belong in the SHELL rather than in a channel, for the reason
    # D-028 gives about the pages above: a channel failure must not be
    # able to take down the thing that collects the reader.
    #
    # The embed is platform's, landed on main as EMAIL_CAPTURE_SNIPPET
    # (08e543c). Imported rather than copied, so there is one form id in
    # the repo and changing the provider is one edit in their file.
    from templates import subscribe as SUB       # noqa: E402
    SUB.verify_dated_findings(R._load_events())
    pages["subscribe/index.html"] = SUB.render_subscribe(
        form_embed=R.EMAIL_CAPTURE_SNIPPET, root_prefix="../")
    pages["subscribed/index.html"] = SUB.render_subscribed(
        latest_href=f"briefs/{di}/", latest_label=f"the issue of {di}",
        root_prefix="../")

    front = pages["index.html"]
    published = meta["headline_buckets"].get("9715_>2.5", {}).get("mid")
    shown = re.search(r'ws-num num">(\d+)', front)
    shown = int(shown.group(1)) if shown else None
    tags = front.count("plausible.io/js")

    print(f"issue {di}")
    print(f"  headline on front page: {shown}%")
    print(f"  frozen archive value:   {published}%")
    print(f"  analytics tags on front page: {tags}")

    # Preconditions, all checked before a single byte is written.
    if shown is None:
        raise SystemExit("ABORT: no headline found on the front page; "
                         "the template changed and this check is stale")
    if shown != published:
        raise SystemExit("ABORT: front page disagrees with the frozen archive")
    # Every page, not just the front. A refactor that swaps one page's
    # builder can silently drop or double its tag while the front page
    # still looks right; that nearly happened when the archive moved from
    # render_html(analytics=True) to build_archive_html().
    for rel, html in sorted(pages.items()):
        n = html.count("plausible.io/js")
        if n != 1:
            raise SystemExit(
                f"ABORT: {rel} has {n} analytics tags, expected exactly 1")
    if tags != 1:
        raise SystemExit(f"ABORT: expected exactly 1 analytics tag, got {tags}")
    # PERMIT EXACTLY ONE PATH, never disable the guard. With
    # --rebuild-archive the current issue's own archive may be
    # rewritten and nothing else: any other date, and every
    # snapshot, still aborts. The guard caught this flag on its
    # first run, which is the argument for writing it as an
    # exception rather than a bypass: a future edit that widens
    # the page list still hits it.
    allowed = {f"briefs/{di}/index.html"} if args.rebuild_archive else set()
    for rel in pages:
        if FROZEN_RE.search(rel) and rel not in allowed:
            raise SystemExit(f"ABORT: refusing to write a frozen surface: {rel}")
    print("  match confirmed, no drift")

    # Create each page's own parent rather than a hardcoded list of
    # them: adding docs/elnino/ to the page dict crashed the write loop
    # mid-way, which is the one place this script is not atomic.
    out.mkdir(parents=True, exist_ok=True)
    for rel, html in pages.items():
        (out / rel).parent.mkdir(parents=True, exist_ok=True)
        (out / rel).write_text(html)
    print(f"  wrote {out.relative_to(ROOT)}/: {', '.join(sorted(pages))}")


if __name__ == "__main__":
    main()
