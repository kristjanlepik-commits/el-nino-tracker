"""The El Niño channel page, rebuilt around the question it now answers.

WHY THIS EXISTS RATHER THAN MORE PATCHES TO build_public_html. That
renderer was written in April, when whether a super event was coming was
genuinely open, so it leads with a probability ladder and everything else
supports it. VD's finding: the event moved and the order did not.

I tried three times to graft the new structure onto it and each time did
the cheaper adjacent thing and reported it as the redesign. Kristjan
asked four times. The honest fix is a template, not another patch.

`build_public_html` still renders the dated brief, which is a different
artefact with a different job: the brief is the week's full record and
keeps its impact outlook and its numbered caveats. This page is the
channel front door, and its job is to answer how big this gets.

THE ORDER FOLLOWS THE QUESTION.

    finding      generated, in the reader's units, before any instrument
    01 observed  the ocean, which is now the better evidence
    02 outlook   the forecast, and where it has moved since April
    03 trajectory the analog chart
    05 provenance one register: sources, ages, caveats

D-124: the finding leads and is GENERATED, never authored. An authored
line is heat's stale-claim defect with a better view, true when written
on each of the three occasions it shipped.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

sys.path.insert(0, str(ROOT / 'design'))
import copydeck                                              # noqa: E402,F401
import tokens as T                                            # noqa: E402
from run_brief import (ANALYTICS_SNIPPET, SITE_MASTHEAD_CSS,   # noqa: E402
                       AUTHOR_NAME, PAGES_BASE_URL, SITE_NAME, h,
                       site_masthead, chart_wind, chart_prob_history, chart_heat,
                       _finding_line, _issued_with_age)

from templates.page_head import head_meta  # noqa: E402
from templates.subscribe_band import (band as _band,  # noqa: E402
                                      css as _bandcss)
_SUB_BAND = _band()
_BAND_CSS = _bandcss()

MON = ["January", "February", "March", "April", "May", "June", "July",
       "August", "September", "October", "November", "December"]

# The DESCRIPTOR for a rung, where one exists. The rungs themselves are
# not listed here any more.
#
# This was a list of three, with a comment claiming the page read the
# payload. It read this list. It would have drawn +2.0 had the list said
# so, and it omitted +4.0 because the list did not, which is the same
# defect science found in build_public_html on the night before the cron
# that would have published it. A rung list in a renderer is a condition
# written against one month's data; two rungs have topped out in two
# months.
#
# A key with no entry renders its threshold and no descriptor. Inventing
# a phrase for a rung beyond the record is a claim about how far beyond
# it lies, and that is editor's sentence rather than this file's.
from templates.rung_copy import NOTE as RUNG_NOTE  # noqa: E402


def _threshold_of(key):
    try:
        return float(key.split(">")[-1])
    except ValueError:
        return None


def _is_retired(key, bucket):
    """Retirement, with an ABSENT field read as unknown rather than false.

    Caught by rendering the current frozen payload rather than only the
    Monday shape. probs.py stamps `retired` at compute time, so buckets
    frozen before D-115 carry no such key, and `bucket.get("retired")`
    returns None for them. Taking that as "not retired" put +1.0, +1.5 and
    +2.0 back on the ladder at 99% the moment the list stopped guarding
    them: a data-driven renderer reading a field its data predates.

    So a missing field falls back to probs.RETIRED_RUNGS, which is the
    written record of when each rung went. The field wins where it exists.
    """
    if "retired" in bucket:
        return bool(bucket["retired"])
    from probs import RETIRED_RUNGS
    return key in RETIRED_RUNGS



def _plain(html_str):
    """Tags out, entities in, for a meta description.

    The finding is generated with <strong> in it and a description is plain
    text, so a raw pass would publish the markup into a search snippet.
    """
    import re as _re
    from html import unescape as _un
    return " ".join(_un(_re.sub(r"<[^>]+>", " ", html_str or "")).split())


def _clamp(v):
    """Displayed probabilities are bounded to [1, 99].

    VD's F1 and science's fix. The estimator does not express certainty,
    and a page that printed 100% breached its own retirement convention in
    the same view. The payload still carries 100 until the 08-17 recompute,
    so the display clamps rather than waiting.
    """
    return None if v is None else max(1, min(99, int(v)))


def _bar(pct, fill="var(--ink)"):
    return (f'<div class="track"><div class="fill" '
            f'style="width:{pct}%;background:{fill}"></div></div>')


def _heat_rows(phys):
    """Ocean heat as bars, and only until the series lands.

    Science ships `heat_content_series`, 571 months, in the 08-17 snapshot.
    The trajectory is the object this wants to be, and four numbers can
    only be bars. It renders itself the week the series arrives rather than
    when someone edits this file.
    """
    now = phys.get("heat_content_0_300m_estimate")
    ana = phys.get("heat_content_analogs_same_month") or {}
    if now is None:
        return ""
    rows = [("2026", now, True)] + [(y, v, False) for y, v in
                                    sorted(ana.items(), reverse=True)]
    mx = max(v for _, v, _ in rows) * 1.08
    out = ""
    for y, v, is_now in rows:
        # HUE MARKS A RECORD, NOTHING ELSE (D-101, D-118). 2026 is rank 1
        # of 571 months, so it earns it; the analogs do not.
        col = "var(--nino)" if is_now else "var(--ink-faint)"
        out += (f'<div class="r"><span class="yr">{y}</span>'
                f'{_bar(v / mx * 100, col)}'
                f'<span class="v"{" style=color:var(--nino)" if is_now else ""}>'
                f'{v:+.2f}<span class="u">°C</span></span></div>')
    return out


def _rung_rows(headline):
    """Every live rung, highest first, from the buckets themselves.

    Science's two contracts. `retired: true` takes a rung off the ladder
    and nowhere else: its history stays in meta.json and the archives, so
    the probability-history chart keeps its full line. `mid: None` means
    no publishable figure and renders as NOTHING, never as text and never
    as zero, which is what +4.0 collapses to on a cached payload where its
    CPC anchor is a tail extrapolation beyond the published bins.
    """
    rows = [(k, v) for k, v in (headline or {}).items()
            if _threshold_of(k) is not None]
    # HIGHEST FIRST. Kristjan's call, looking at the +4.0 rung: the top of
    # the ladder is where the open question is, and it puts this page in
    # the same order as the dated brief, which has always run that way.
    rows.sort(key=lambda kv: _threshold_of(kv[0]), reverse=True)
    out = ""
    for key, b in rows:
        if _is_retired(key, b):
            continue
        mid = _clamp(b.get("mid"))
        if mid is None:
            continue
        lab = f"+{_threshold_of(key):.1f} \u00b0C"
        note = RUNG_NOTE.get(key, "")
        out += (f'<div class="r wide"><span class="yr">{lab}</span>'
                f'{_bar(mid)}<span class="v">{mid}<span class="u">%</span></span>'
                f'<span class="note">{h(note)}</span></div>')
    return out


def _ladder_change(brief_date, headline):
    """Why the ladder moved since last week's issue, or "" when it did not.

    Kristjan, 2026-12-14: "we should also add a commentary if the ladder
    changes." The sentences are run_brief._ladder_change_line's, in Editor's
    wording (copy/ladder_change.md). It says "since last week", so it reads
    the snapshot exactly seven days back and stays silent if there is none.
    It also stays silent if the ladder on this page shows another figure for
    the rung it names, and an error here never takes the page down.
    """
    try:
        from datetime import timedelta
        import run_brief as _R
        prev, curr = (json.loads((ROOT / "snapshots" / f"{d.isoformat()}.json")
                                 .read_text())
                      for d in (brief_date - timedelta(days=7), brief_date))
        line = _R._ladder_change_line(curr, prev)
        m = re.search(r"above \+([\d.]+) \u00b0C is now (\d+)%", line)
        if not m:
            return ""
        shown = {f"{_threshold_of(k):.1f}": _clamp(b.get("mid"))
                 for k, b in (headline or {}).items()
                 if _threshold_of(k) is not None and not _is_retired(k, b)}
        if str(shown.get(m[1])) != m[2]:
            return ""
        line = h(line).replace(" \u00b0C", "&nbsp;\u00b0C")
        return f'<p class="lede moved">{line}</p>'
    except Exception as e:                                    # noqa: BLE001
        print(f"  elnino: ladder change line left out ({e!r})")
        return ""


# "Three rungs." was typed; the ladder now counts itself (Science,
# 2026-10-19), so the lede stays true when +3.0 retires.
_RUNG_WORDS = {2: "Two", 3: "Three", 4: "Four", 5: "Five"}


def _retired_phrase(headline):
    """The retired rungs, named from the data rather than typed.

    This register read "+1.0, +1.5 and +2.0" as a literal. It was accurate
    the day it was written and it is the same shape of thing as the rung
    list that nearly published a retired rung on Monday: a sentence about
    which rungs have gone, maintained by hand, one retirement away from
    being wrong. It now lists whatever carries `retired: true`.
    """
    keys = [k for k, v in (headline or {}).items()
            if _is_retired(k, v) and _threshold_of(k) is not None]
    if not keys:
        return "No rung has left the ladder."
    labs = [f"+{_threshold_of(k):.1f}" for k in
            sorted(keys, key=lambda k: _threshold_of(k))]
    if len(labs) == 1:
        return (f"{labs[0]} reached the bound and left the ladder. Its full "
                f"history stays in the archive.")
    joined = ", ".join(labs[:-1]) + f" and {labs[-1]}"
    return (f"{joined} reached the bound and left the ladder. Their full "
            f"history stays in the archive.")



def _editors_note(brief_date):
    """The week's editor's note from editorial_note.md, or "" if not this issue.

    Same file and same stamp rule as the brief's bottom-line slot in
    run_brief.load_editorial_note: a note stamped `<!-- issue: YYYY-MM-DD -->`
    renders only for the issue it names. Added 2026-08-31 because the note
    was reaching only the dated archive, which is the page a reader does not
    land on. The brief and this page are different artefacts and both carry
    it; the file is the single source so they cannot diverge.
    """
    import re as _re
    f = ROOT / "editorial_note.md"
    if not f.exists():
        return ""
    raw = f.read_text().strip()
    if not raw:
        return ""
    m = _re.match(r"<!--\s*issue:\s*(\d{4}-\d{2}-\d{2})\s*-->\s*", raw)
    if not m:
        # DIVERGES FROM run_brief ON PURPOSE, AND THAT IS NOT SETTLED.
        # run_brief.load_editorial_note renders an UNSTAMPED note
        # unconditionally: its `if m:` branch is skipped and the raw body is
        # returned. This returns "". So an unstamped note appears on the
        # brief and silently not here, which is the exact defect this
        # function was added to fix, reappearing in the one case nobody
        # will test: Kristjan writes every note by hand (D-093), so a
        # missing stamp is his slip to make, not a generator's.
        #
        # Kept strict rather than matched, because the two failures are not
        # equal. Missing from one surface is a visibility gap; rendering an
        # uncleared note is publishing stale editorial copy as current, and
        # that has already happened twice (2026-06-22 and 06-29 carried the
        # 06-15 note).
        #
        # THE REAL FIX IS ONE LOADER CALLED BY BOTH, deciding the unstamped
        # case once. That spans run_brief, which is not design's, so it is
        # raised rather than taken. Until then this prints rather than
        # failing silently: the shell publish is the last place a human is
        # looking.
        print("  NOTE: editorial_note.md has no `<!-- issue: YYYY-MM-DD -->` "
              "stamp, so it renders on the brief and NOT on /elnino/. "
              "Stamp it, or the two pages disagree.")
        return ""
    if m.group(1) != brief_date.isoformat():
        return ""                       # a previous issue's note
    body = raw[m.end():].strip()
    if not body:
        return ""
    import markdown as _md
    html = _md.markdown(body)
    # A NOTE'S CHART IS A FIGURE, NOT PART OF THE NOTE'S TEXT. The box is
    # capped at 62ch because that is a reading measure for prose, and no
    # note carried an image until 2026-09-28. That one rendered at its
    # natural 2108px, running off the box; capped to the box it was 491px
    # against 768px for every other chart on the page. Kristjan's call: a
    # chart is the size of the other charts. So a paragraph holding only an
    # image is lifted out and rendered after the box as a <figure>, under
    # the same figure rules as the rest of the page, phone scroll included.
    from templates.note_figures import lift_image_paragraphs
    html, figs = lift_image_paragraphs(html)
    return ('<aside class="ednote"><div class="ednote-label">Editor\'s note</div>'
            + html + '</aside>'
            + "".join(f'<figure class="ednote-fig">{i}</figure>' for i in figs))


def _rung_note(fetched, headline, briefs_root):
    """Editor's +4.0 note, from copy/elnino.md, with its figures assembled.

    THE PROSE IS EDITOR'S AND THE FIGURES ARE NOT TYPED IN IT. Three of the
    four numbers come from the payload; the fourth, +3.5 as it stood in
    July, is read from that issue's frozen meta.json rather than
    remembered.

    THE NOTE IS WITHHELD IF ITS OWN CLAIM STOPS HOLDING. Its argument is
    that the models split on POSSIBILITY rather than on likelihood: some
    put a majority of members above +4.0 and others put none there at all.
    That is a fact about today's ensemble and it will stop being one. So
    the shape is checked before the words are placed, and if the split
    closes the note does not render and the build says so. A paragraph
    arguing from a gap that has filled in is worse than no paragraph.
    """
    import json as _json
    models = ((fetched.get("nmme") or {}).get("models") or {})
    fracs = sorted((m.get("frac_above") or {}).get("4.0")
                   for m in models.values()
                   if (m.get("frac_above") or {}).get("4.0") is not None)
    if len(fracs) < 3:
        print("  +4.0 note WITHHELD: fewer than three models report >4.0")
        return "", ""
    zero = [f for f in fracs if f == 0.0]
    occupied = [f for f in fracs if f > 0.0]
    p40 = _clamp((headline.get("record_>4.0") or {}).get("mid"))
    if not zero or not occupied or p40 is None:
        print("  +4.0 note WITHHELD: the ensemble no longer splits on "
              "possibility, or +4.0 has no publishable figure")
        return "", ""
    nearest = min(occupied)
    if not (0 < p40 < nearest):
        print(f"  +4.0 note WITHHELD: {p40}% no longer falls in the gap "
              f"between 0 and {nearest:g}; the sentence would be false")
        return "", ""

    p35_now = _clamp((headline.get("record_>3.5") or {}).get("mid"))
    p35_then, then_issue = None, None
    for meta in sorted(Path(briefs_root).glob("*/meta.json")):
        try:
            m = _json.loads(meta.read_text())
        except Exception:
            continue
        v = ((m.get("headline_buckets") or {}).get("record_>3.5") or {}).get("mid")
        if v is not None:
            p35_then, then_issue = v, meta.parent.name
            break
    if p35_now is None or p35_then is None or p35_then >= p35_now:
        print("  +4.0 note WITHHELD: +3.5 has not climbed since its first "
              "published issue, so the reason given for adding the rung "
              "no longer reads")
        return "", ""

    import copydeck
    c = copydeck.render(
        "elnino",
        {"p40": p40, "nearest": f"{nearest:g}",
         "p35_then": p35_then, "p35_now": p35_now},
        wanted=["rung_note_label", "rung_note"],
        placed_elsewhere=["issue_full_lede"])
    return c["rung_note_label"], c["rung_note"]


def _issue_lede(di, briefs_href):
    """The lede over the full issue: editor's words, copy/elnino.md
    `issue_full_lede`. Copy carries no links (copydeck), so {dated_copy} is
    the link, its words fixed here as "dated copy" at the editor's request;
    {date} is the issue date in the ISO form the rest of the page uses."""
    import copydeck
    return copydeck.render(
        "elnino",
        {"date": h(di),
         "dated_copy": f'<a href="{h(briefs_href)}{h(di)}/">dated copy</a>'},
        wanted=["issue_full_lede"],
        placed_elsewhere=["rung_note_label", "rung_note"])["issue_full_lede"]


_MONTHS = ("January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December")

# Editor's to replace. Used only when the generated finding is empty.
ELNINO_FALLBACK_DESC = ("El Ni\u00f1o 2026-27, week by week: agency forecasts, "
                        "ocean observations, and the chance of each peak.")


def _heat_lede(phys):
    """The ocean-heat lede, computed from the series every build.

    It was typed, twice: "at the highest value in the 47-year record" went
    false when October (+3.36) came in under September (+3.39), and its
    replacement "near a 47-year record" (Science, 5439a5b, D-344) would go
    false the same way at the next move. "Roughly three months of seasonal
    build still ahead" was written against September. Now: the record
    month says highest; within HC_MATERIAL_MARGIN_C (0.10 C, the house
    rule for a claimable difference) says near; otherwise below. The 1997
    comparison is read from the same series."""
    import run_brief as _R
    ser = {k: v for k, v in (phys.get("heat_content_series") or {}).items()
           if isinstance(v, (int, float))}
    month = phys.get("heat_content_data_month")
    if not ser or month not in ser:
        return "<strong>Subsurface heat, 0 to 300 m.</strong>"
    keys = sorted(ser)
    span = int(keys[-1][:4]) - int(keys[0][:4])
    cur = ser[month]
    rec_k = max(ser, key=lambda k: (ser[k], k))
    rec_v = ser[rec_k]

    def mon(k):
        return f"{_MONTHS[int(k[5:7]) - 1]} {k[:4]}"
    if rec_k == month:
        lead = (f"<strong>Subsurface heat is at the highest value in the "
                f"{span}-year record:</strong> {cur:+.2f}&nbsp;°C in {mon(month)}.")
    elif rec_v - cur <= _R.HC_MATERIAL_MARGIN_C:
        lead = (f"<strong>Subsurface heat is near a {span}-year record:"
                f"</strong> {cur:+.2f}&nbsp;°C in {mon(month)}, against "
                f"{rec_v:+.2f} in {mon(rec_k)}.")
    else:
        lead = (f"<strong>Subsurface heat is {cur:+.2f}&nbsp;°C in "
                f"{mon(month)}</strong>, below the {span}-year record of "
                f"{rec_v:+.2f} set in {mon(rec_k)}.")
    y97 = {k: v for k, v in ser.items() if k.startswith("1997")}
    if y97:
        k97 = max(y97, key=lambda k: y97[k])
        lead += (f" {'Above' if cur > y97[k97] else 'Below'} 1997&rsquo;s own "
                 f"peak of {y97[k97]:+.2f}, in {mon(k97)}.")
    return lead


def _heat_rank(fetched):
    """" Rank r of n months, first to last.", computed from the series.

    This read "Rank 1 of 571 months, 1979-01 to 2026-07", typed, and
    stayed that way while the figure beside it moved to September's
    +3.39 (Science, 2026-10-19). Empty when the series is absent."""
    phys = fetched.get("physical_state") or {}
    ser = phys.get("heat_content_series") or {}
    month = phys.get("heat_content_data_month")
    vals = {k: v for k, v in ser.items() if isinstance(v, (int, float))}
    if not vals or month not in vals:
        return ""
    cur = vals[month]
    rank = 1 + sum(1 for v in vals.values() if v > cur)
    keys = sorted(vals)
    return f" Rank {rank} of {len(vals)} months, {keys[0]} to {keys[-1]}."


def _provenance(fetched, brief_date, headline=None):
    """One register. VD's 03: the caveats are not the problem, they are the
    product's honesty. The problem was three registers in the reading path,
    each doing a different job, none of them reachable from the figure it
    governs. Sources, their ages and the caveats now stand together, so a
    reader who wants to audit has one place and a reader who does not is
    never interrupted.
    """
    rows = []
    for key, label in (("cpc_strength", "CPC"), ("iri", "IRI"),
                       ("bom", "BoM"), ("ecmwf", "ECMWF SEAS5")):
        d = fetched.get(key) or {}
        iss = d.get("issued")
        if iss:
            rows.append((label, _issued_with_age(iss, brief_date)))
    src = "".join(f'<div class="k">{h(k)}</div><div>{v}</div>' for k, v in rows)
    return (
        '<div class="ledger">' + src +
        '<div class="k">Displayed probabilities</div>'
        '<div>bounded to [1, 99]; this estimator does not express certainty</div>'
        '<div class="k">Rungs retired</div>'
        f'<div>{_retired_phrase(headline)}</div>'
        '<div class="k">Ocean heat</div>'
        '<div>CPC heat content index, mean 0-300 m anomaly, 180W-100W, '
        f'1981-2010 climatology.{_heat_rank(fetched)} '
        'The figure carries hue while the record stands.</div>'
        '<div class="k">Wind forcing</div>'
        '<div>ERA5, 5N-5S, 130E-150W, m/s&middot;days, cumulative since '
        '1 March and therefore not comparable to a climatological mean at a '
        'given day.</div>'
        '</div>')


# ---------------------------------------------------------------------------
# THE FULL ISSUE ON THE LANDING PAGE (D-338, Kristjan 2026-10-19: "/elnino
# should have the full report"). The week's new material, Nino 3 and Nino
# 1+2, the records line and the Nino map, went live only on the dated issue
# and nobody landing here could see it.
#
# HOW, AND WHY THIS WAY. The issue body is rendered by the same function
# (run_brief.build_public_html) from the same inputs the dated archive is
# rebuilt from in scripts/publish_shell.py: the stored snapshot, its own
# _freshness, meta.json's headline, and the stored prior issues. Then the
# span between ISSUE_BODY_START and ISSUE_BODY_END is lifted as it stands.
# Nothing is re-derived here, so this page and the dated issue cannot
# disagree on a number, which was Science's first constraint. Images point
# into the dated issue's own folder for the same reason.
#
# The summary above it stays: the question, Observed, Outlook, Trajectory.
# The ladder and the analog chart therefore appear twice, once as the
# summary and once in full with the caveats that govern them; the
# alternative was to edit the issue into something it is not.
# ---------------------------------------------------------------------------

def _scoped_css(css, scope):
    """Prefix every selector in a stylesheet with `scope`, recursing into
    @media and @supports. Rules for html, body, :root and * are dropped:
    this page already sets them, and the issue's must not restyle the
    summary above it. Other at-rules (@font-face, @keyframes) are dropped
    too; the fonts are already loaded here."""
    # Comments first. A comment directly above a rule used to be read as
    # part of its selector, and the rule was dropped: every rule in
    # PUBLIC_CSS that follows a comment, which is most of them.
    import re
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out, i, n = [], 0, len(css)
    while i < n:
        j = css.find("{", i)
        if j < 0:
            break
        sel = css[i:j].strip()
        depth, k = 1, j + 1
        while k < n and depth:
            depth += {"{": 1, "}": -1}.get(css[k], 0)
            k += 1
        body = css[j + 1:k - 1]
        i = k
        if sel.startswith(("@media", "@supports")):
            inner = _scoped_css(body, scope)
            if inner.strip():
                out.append(f"{sel}{{{inner}}}")
            continue
        if sel.startswith("@"):
            continue
        keep = []
        for one in sel.split(","):
            one = one.strip()
            if not one or one.split()[0].split(":")[0].split("[")[0] in ("html", "body", "*", "") \
                    or one.startswith(":root"):
                continue
            keep.append(f"{scope} {one}")
        if keep:
            out.append(", ".join(keep) + "{" + body + "}")
    return "\n".join(out)


def _full_issue(fetched, meta, brief_date, briefs_href):
    """The dated issue's body, rendered from stored state; "" if it cannot be.

    A failure here must not take the landing page down with it, so it is
    caught and printed loudly rather than raised."""
    try:
        import run_brief as R
        import snapshot as _snap
        di = brief_date.isoformat()
        # The analog caption quotes 2026's latest observed ONI from
        # oni_history, which the snapshot does not store, so a stored-state
        # render printed "near 0" where the dated issue printed +2.2 (found
        # diffing the two, 2026-10-19). data/oni_full_history.csv is the
        # same CPC series, committed, and is stored state rather than a
        # fetch. Used only when the snapshot carries no history of its own.
        fetched = dict(fetched)
        if not (fetched.get("oni_history") or {}).get("by_year"):
            by_year = {}
            for line in (ROOT / "data/oni_full_history.csv").read_text().splitlines():
                parts = line.split(",")
                if len(parts) == 3 and parts[0].isdigit():
                    try:
                        by_year.setdefault(int(parts[0]), {})[parts[1]] = float(parts[2])
                    except ValueError:
                        continue
            fetched["oni_history"] = {"by_year": by_year}
        html_text = R.build_public_html(
            fetched, fetched.get("_freshness") or {}, meta["headline_buckets"],
            methodology_href="../../methodology.html", brief_date_iso=di,
            canonical_url=f"{PAGES_BASE_URL}/elnino/weekly/",
            og_image_url=f"{PAGES_BASE_URL}/card.png",
            world_map_href="../../world-map.svg",
            prev_headline=R._load_prev_headline_smoothed(brief_date),
            prev_snapshot=_snap.load_prior_snapshot(before=brief_date),
            prev_headline_month=R._load_month_prior_headline_smoothed(brief_date),
            briefs_href=briefs_href, root_prefix="../../", is_front=False,
            asset_prefix=f"{briefs_href}{di}/")
        a = html_text.index(R.ISSUE_BODY_START) + len(R.ISSUE_BODY_START)
        b = html_text.index(R.ISSUE_BODY_END)
        c = html_text.index(R.ISSUE_PROV_START) + len(R.ISSUE_PROV_START)
        d = html_text.index(R.ISSUE_PROV_END)
        return (html_text[a:b], _scoped_css(R.PUBLIC_CSS, ".issue-full"),
                html_text[c:d])
    except Exception as e:                       # noqa: BLE001
        print(f"WARNING: /elnino/ full issue not rendered: {e!r}", file=sys.stderr)
        return "", "", ""


def render(fetched, meta, brief_date, root_prefix="../../",
           briefs_href="../../briefs/", asset_prefix="../../", is_archive=False):
    phys = fetched.get("physical_state") or {}
    # THE ARCHIVE PAGE IS THE PUBLISHED VERSION and must not link to
    # itself. Found by rendering at archive depth rather than reasoning
    # about it: the link RESOLVED, which is why no dead-link guard would
    # ever catch it. A link that works and goes nowhere is invisible to
    # every check we have.
    _as_published = ("" if is_archive else
                     ' &middot; <a href="' + h(briefs_href) +
                     h(brief_date.isoformat()) + '/">as published</a>')
    headline = meta.get("headline_buckets") or {}
    di = brief_date.isoformat()
    full_body, full_css, full_prov = (("", "", "") if is_archive else
                                      _full_issue(fetched, meta, brief_date, briefs_href))
    # Computed here rather than inline: an f-string expression cannot carry
    # a backslash on 3.9, and the finding needs its markup stripped before
    # it can be a meta description.
    _og_title = "El Ni\u00f1o 2026-27 \u00b7 " + SITE_NAME
    # NEVER EMPTY (tls-internal#49). The generated finding withdraws its
    # record claim when the data stops supporting it, which is correct, and
    # it was also this page's meta description: head_meta raised on the
    # empty string and on 2 Nov every shell page rolled back. A withdrawn
    # claim now falls back to a fixed line rather than taking the page down.
    _og_desc = (_plain(_finding_line(headline, phys)).strip()
                or ELNINO_FALLBACK_DESC)

    # The curve when the series is there, the bars only until it is. The
    # series landed in the 08-10 snapshot (science, 35034e5), so the curve
    # renders today and the bar fallback becomes dead weight the moment
    # every issue carries it.
    heat_curve = chart_heat(phys)
    heat = heat_curve or _heat_rows(phys)
    wind = chart_wind(phys)
    hist = chart_prob_history(ROOT / "docs/briefs")
    n34 = phys.get("nino34_weekly_traditional")
    wwb = phys.get("wwb_events_since_mar1")

    observed = ""
    if heat:
        observed += (
            '<p class="lede">' + _heat_lede(phys) + '</p>'
            '<div class="tag">Ocean heat, 0 to 300 m &middot; equatorial '
            'Pacific &middot; °C anomaly through each development year</div>'
            + heat)
    # THE WEEK'S NEW MATERIAL LEADS (Kristjan, 23 Oct). The Nino regions
    # map and the records line went live on 19 Oct only in "04 The full
    # issue", far below a summary that looked unchanged, so a reader
    # landing here saw no update. 2026's panel and the records now open
    # Observed; 1997 and 2015 stay in the full issue. Same function and
    # same CPC values as the issue, so the two cannot disagree.
    import run_brief as _R
    _wk = str(((fetched.get("_freshness") or {}).get("oisst_weekly") or {})
              .get("issued") or phys.get("issued") or "")[:10]
    # Without section 04 the caption cannot point the reader to its table.
    _cap = (_R.NINO_MAP_TOP_CAPTION if full_body else
            _R.NINO_MAP_TOP_CAPTION.replace(", the same as the table in section 04", ""))
    _top_map = _R._nino_map_html(phys, _wk, root_prefix, years=("2026",),
                                  intro="", caption=_cap)
    if _top_map:
        # The link only when section 04 rendered: without it #issue is a dead
        # anchor, qa_check rejects the shell page and the whole publish rolls
        # back, so the fallback would have become a failed publish (platform,
        # forced 10 Nov).
        observed = ('<div class="issue-full">' + _top_map + '</div>'
                    + ('<p class="aside"><a href="#issue">The same week in 1997 '
                       'and 2015, and the full table, in section 04</a></p>'
                       if full_body else '')
                    + observed)
    _reg = phys.get("nino_regions") or {}
    _n3 = (_reg.get("nino3") or {}).get("anom")
    _n12 = (_reg.get("nino12") or {}).get("anom")
    if n34 is not None:
        _east = (f', Niño 3 at {_n3:+.1f} and Niño 1+2 at {_n12:+.1f}'
                 if _n3 is not None and _n12 is not None else '')
        observed += (f'<p class="aside">Niño 3.4 is at {n34:+.1f}&nbsp;°C this '
                     f'week{_east}' + (f', and {wwb} westerly wind bursts have been '
                                f'recorded since 1 March' if wwb else '') + '.</p>')
    if wind:
        observed += (
            '<p class="lede" style="margin-top:26px">Cumulative westerly wind '
            'anomaly since 1 March, against the same construction in the '
            'analog years. 2025 is the non-event reference, and the contrast '
            'is what makes the rest legible.</p>' + wind)

    outlook = _rung_rows(headline)
    # EDITOR'S NOTE ON THE NEW RUNG, directly under the ladder it explains.
    # It renders only while its own argument holds; see _rung_note.
    _nlab, _nbody = _rung_note(fetched, headline, ROOT / "docs/briefs")
    if _nbody:
        outlook += (f'<div class="rnote"><div class="rnk">{h(_nlab)}</div>'
                    f'{_nbody}</div>')
    if hist:
        outlook += ('<p class="lede" style="margin-top:26px">And where those '
                    'numbers have come from since April, which one week cannot '
                    'show. A line begins at the issue its rung was first '
                    'published.</p>' + hist)

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<!-- Canonical, description and share cards from templates/page_head.py.
     The description is the page's own generated finding with its markup
     stripped, so a crawler reads the sentence the reader reads and it
     regenerates with the data rather than being written once. -->
{head_meta(title=_og_title, description=_og_desc, path="/elnino/weekly/")}
<title>El Ni&ntilde;o 2026-27 &middot; {h(SITE_NAME)}</title>
<style>{_BAND_CSS}
{T.font_faces_css(root_prefix + "fonts/")}
:root {{ color-scheme: light dark; {T.css_variables()} }}
@media (prefers-color-scheme: dark) {{ :root {{ {T.css_variables(dark=True)} }} }}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--paper);color:var(--ink-soft);
 font-family:"{T.FONT_PROSE}",Georgia,serif;font-size:17px;line-height:1.62}}
main{{max-width:820px;margin:0 auto;padding:34px 26px 90px}}
{SITE_MASTHEAD_CSS}
.eyebrow:not(.issue-full *){{font-family:"{T.FONT_DATA}",monospace;font-size:9.5px;
 letter-spacing:.22em;text-transform:uppercase;color:var(--ink-faint);
 margin-top:26px}}
h1{{font-weight:400;font-size:40px;line-height:1.1;letter-spacing:-.018em;
 color:var(--ink);margin:12px 0 0;max-width:20ch;text-wrap:pretty}}
.finding{{font-size:20px;line-height:1.5;color:var(--ink);max-width:60ch;
 margin:20px 0 0;border-left:2.4px solid var(--ink);padding-left:17px;
 text-wrap:pretty}}
.finding strong{{font-weight:500}}
.sec{{margin-top:50px;border-top:3px solid var(--ink);padding-top:13px}}
.sec>h2{{font-family:"{T.FONT_DATA}",monospace;font-size:9.5px;
 letter-spacing:.22em;text-transform:uppercase;color:var(--ink);
 margin:0;font-weight:500}}
.lede{{margin:12px 0 18px;max-width:62ch;text-wrap:pretty}}
.lede.moved{{color:var(--ink)}}
.aside{{font-family:"{T.FONT_DATA}",monospace;font-size:12px;
 color:var(--ink-faint);margin:14px 0 0}}
.tag:not(.issue-full *){{font-family:"{T.FONT_DATA}",monospace;font-size:9.5px;
 letter-spacing:.16em;text-transform:uppercase;color:var(--ink-faint);
 margin-bottom:10px}}
.r{{display:grid;grid-template-columns:72px minmax(0,1fr) 104px;gap:14px;
 align-items:center;padding:6px 0}}
.r.wide{{grid-template-columns:72px minmax(0,1fr) 68px 190px}}
.yr,.v{{font-family:"{T.FONT_DATA}",monospace;font-variant-numeric:tabular-nums}}
.yr{{font-size:13px;color:var(--ink-soft)}}
.v{{font-size:19px;font-weight:500;color:var(--ink);text-align:right}}
.u{{font-size:11px;color:var(--ink-faint);margin-left:2px}}
.ednote{{margin:22px 0 26px;padding:16px 18px;background:var(--paper-sunk);border-radius:2px;max-width:62ch}}
.ednote-label{{font-family:"{T.FONT_DATA}",monospace;font-size:10.5px;font-weight:600;letter-spacing:.12em;text-transform:uppercase;color:var(--ink-faint);margin-bottom:8px}}
.ednote p{{margin:0 0 10px;font-style:italic}}
.ednote p:last-child{{margin:0}}
/* the note's chart, lifted out of the box: pulled up so it reads as the
   note's, not as the first thing in section 01 */
.ednote-fig{{margin:-12px 0 0}}
.note:not(.issue-full *){{font-family:"{T.FONT_DATA}",monospace;font-size:11px;
 color:var(--ink-faint)}}
.track:not(.issue-full *){{position:relative;height:21px;background:var(--paper-sunk)}}
.fill:not(.issue-full *){{position:absolute;left:0;top:0;height:21px}}
/* THE BAR HAD ZERO WIDTH ON A PHONE, which is worse than the 12px of
   sideways scroll it also caused. 72 + 68 + 190 of fixed columns plus
   three gaps exceed a 390px screen on their own, so the flexible track
   between them collapsed to nothing and "98%" rendered as a number
   beside an invisible instrument. Every ocean-heat and rung row on the
   page was affected. Label and figure share the top line, the bar takes
   the full width beneath them, and the note sits under the bar it
   annotates. */
.chx:not(.issue-full *){{font-family:"{T.FONT_DATA}",monospace;font-size:10px;
 fill:var(--ink-faint);font-variant-numeric:tabular-nums}}
.chnow:not(.issue-full *){{font-family:"{T.FONT_DATA}",monospace;font-size:12px;font-weight:600;
 fill:var(--ink);font-variant-numeric:tabular-nums}}
.rnote{{margin:26px 0 0;padding:15px 0 0;border-top:2px solid var(--ink)}}
.rnk{{font-family:"{T.FONT_DATA}",monospace;font-size:9.5px;letter-spacing:.2em;
 text-transform:uppercase;color:var(--ink-faint);margin-bottom:9px}}
.rnote p{{margin:0 0 10px;font-size:16px;line-height:1.55;max-width:60ch;
 color:var(--ink-soft)}}
.rnote p:last-child{{margin-bottom:0}}
.rnote strong{{color:var(--ink);font-weight:600}}
.ledger{{display:grid;grid-template-columns:200px minmax(0,1fr);gap:0 22px;
 font-family:"{T.FONT_DATA}",monospace;font-size:11.5px;line-height:1.75}}
.ledger>div{{padding:11px 0;border-top:1px solid var(--rule)}}
.ledger .k{{color:var(--ink)}}
figure:not(.issue-full *){{margin:0}}
figure:not(.issue-full *) img{{width:100%;height:auto;display:block}}
.foot:not(.issue-full *){{font-family:"{T.FONT_DATA}",monospace;font-size:11px;
 color:var(--ink-faint);margin-top:44px;padding-top:16px;
 border-top:1px solid var(--rule)}}
.foot:not(.issue-full *) a{{color:var(--ink-faint)}}

/* THE PHONE RULES GO LAST, and that placement is the whole point rather
   than tidiness. They sat above the base rules for one build: a media
   query adds no specificity, so every declaration that named the same
   property as a later rule lost, silently. The ledger stayed two columns
   and the chart text stayed at 4.4px while the block that fixed them was
   right there in the stylesheet, and both read as done. */
@media (max-width:640px) {{
  /* THE BAR HAD ZERO WIDTH ON A PHONE, which is worse than the 12px of
     sideways scroll it also caused. 72 + 68 + 190 of fixed columns plus
     three gaps exceed a 390px screen on their own, so the flexible track
     between them collapsed to nothing and "98%" rendered as a number
     beside an invisible instrument. Label and figure share the top line,
     the bar takes the full width, the note sits under what it annotates. */
  .r,.r.wide{{grid-template-columns:minmax(0,1fr) auto;
    grid-template-areas:"yr val" "bar bar" "note note";gap:5px 12px;
    padding:9px 0}}
  .yr{{grid-area:yr}} .v{{grid-area:val}}
  .track:not(.issue-full *){{grid-area:bar}} .note{{grid-area:note}}
  /* THE CHART TEXT IS LEFT ALONE, and this is a deliberate non-fix rather
     than an oversight. It renders at 4.4px on a phone, which is not
     readable, and every way of enlarging it from here makes the page
     worse: measured across sizes 10 to 20 on the live payload, anything
     past 11 units collides. At 20 the ocean-heat annotation lands on four
     month ticks and "1997 peak +2.56" lands on "2026 · +2.96, July"; at
     13 there are still three collisions. The annotations are positioned
     for a 760-unit box and no CSS reaches their coordinates.

     Overlapping labels are worse than small ones, because a reader can
     zoom past small and cannot unread a number sitting on another number.
     So this waits for the one fix that works: science emitting a narrow
     viewBox for these three charts, filed rather than bodged. The analog
     raster below gets the scroll treatment because it can; these cannot,
     since scrolling their section would carry its prose off-screen. */
  /* THE ANALOG CHART IS A RASTER, so none of the above reaches it. It is
     1748px wide with two stacked panels and a six-entry legend, and at
     334px every label in it is illegible. Squeezing it to fit produced a
     picture of a chart rather than a chart. It keeps a readable width and
     the panel scrolls: a swipe to read the axis beats a figure that
     cannot be read at all. */
  figure:not(.issue-full *){{overflow-x:auto;-webkit-overflow-scrolling:touch}}
  /* WIDTH 700, NOT AUTO. `width:auto` with `max-width:none` renders each
     image at its intrinsic pixel width, and these are 2x rasters: the
     analog chart came out 1780px wide on a 375px phone and the note chart
     2108px, three times the readable width this rule exists for. Science
     measured it on 2026-09-28 while widening the note chart (D-309). The
     comment above states the intent; this makes the rule say it. */
  figure:not(.issue-full *) img{{width:700px;max-width:none}}
  /* The provenance register held a 200px key column against 112px of
     value, so every source note wrapped to five lines beside a mostly
     empty label. One column: the key reads as a heading over what it
     names. */
  .ledger{{grid-template-columns:minmax(0,1fr)}}
  .ledger>div{{padding:0;border-top:0}}
  .ledger .k{{padding:11px 0 2px;border-top:1px solid var(--rule)}}
  .ledger>div:not(.k){{padding-bottom:11px}}
}}
{full_css}
/* This page's rules for class names the issue also uses (.eyebrow, .tag,
   .note, .track, .fill, .chx, .chnow, .foot, figure) carry :not(.issue-full *),
   so they stop at the lifted issue. Found by comparing computed styles
   element by element against the dated page; at phone width .track
   stretched the issue's ladder bars 299 px past the column. */
/* The issue's own base, measured off the dated page (17.5px, 1.62, INK):
   without it the block inherited this page's ink-soft body text. */
.issue-full{{margin-top:18px;color:var(--ink);font-size:17.5px;line-height:1.62}}
</style>
{ANALYTICS_SNIPPET}
</head>
<body>
{site_masthead(root_prefix, active="elnino",
               methodology_href=root_prefix + "methodology.html",
               briefs_href=briefs_href)}
<main>
<div class="eyebrow">El Ni&ntilde;o 2026-27 &middot; week of {h(di)} &middot;
{_as_published}</div>
<!-- "this El Nino" rather than "this one". Kristjan's diagnosis, editor's
     ruling: the title travels alone on a shared link, where "this one" has
     no antecedent. The fix is naming the subject rather than changing the
     voice, because a survey-register question promises a single answer we
     deliberately do not give. -->
<h1>How big does this El Ni&ntilde;o get?</h1>
{_finding_line(headline, phys)}
{_editors_note(brief_date)}

<div class="sec"><h2>01 &middot; Observed</h2>{observed}</div>

<div class="sec"><h2>02 &middot; Outlook</h2>
<p class="lede">{_RUNG_WORDS.get(outlook.count('class="r wide"'), "The")} rungs. A rung retires when it reaches the display
bound rather than when someone edits this page.</p>
{_ladder_change(brief_date, headline)}{outlook}</div>

<div class="sec"><h2>03 &middot; Trajectory</h2>
<p class="lede">Every event year against this one, with the forecast fan
carried forward. The bands are the spread, not a second opinion.</p>
<figure><img src="{asset_prefix}analog.png"
 alt="Two panels. Above, Nino 3.4 ONI for 2026-27 against 1997, 2015, 2023
 and 2025, with the SEAS5 forecast median and spread carried forward to
 February 2027. Below, cumulative westerly wind anomaly for the same years,
 the same series drawn in section 01."></figure>
</div>

<!-- AFTER THE TRAJECTORY, BEFORE THE REGISTER. It sat at 93% of the
     page, under the provenance section, which is the apparatus by its own
     description: sources, ages and caveats. A reader who has followed the
     finding, the ocean, the outlook and the chart has what they came for
     at exactly this line. -->
{_SUB_BAND}

{('<div class="sec" id="issue"><h2>04 &middot; The full issue</h2>'
  '<p class="lede">' + _issue_lede(di, briefs_href) + '</p>'
  '<div class="issue-full">' + full_body + '</div></div>') if full_body else ''}

<div class="sec"><h2>{"05" if full_body else "04"} &middot; Provenance</h2>
<p class="lede">What each source said, when it said it, and every caveat
that governs a figure above. One register rather than three.</p>
{_provenance(fetched, brief_date, headline)}
{('<div class="issue-full"><div class="foot">' + full_prov + '</div></div>') if full_prov else ''}</div>

<div class="foot">{h(AUTHOR_NAME)} (2026). {h(SITE_NAME)}.
 <a href="{h(PAGES_BASE_URL)}/">{h(PAGES_BASE_URL.split("//")[-1])}</a>
 &middot; <a href="{h(briefs_href)}">every issue, immutable</a></div>
</main>
</body>
</html>
"""
