"""A crops country page: every region of it that is at a record low.

Kristjan asked for "country sub-pages for crops" and the index is
already grouped by country, so one page per country holding its regions'
detail satisfies that literally and gives the index one link per group
rather than one per row. 41 pages this dekad rather than 81.

## What is on it that the index cannot carry

The index shows a country's regions as a collapsed list of names and
z-scores, because eighty-one rows of chart would be unreadable. This
page is where the detail goes:

- **Each region against its own 26 years.** `series` is emitted per
  region as of b809f28, which is the thing this page was blocked on. It
  was built once without it and said so on its face rather than
  inventing a history to decorate a five-field row.
- **Every region of the country on one axis**, the marked one included,
  which is the only comparison the payload supports and the one that
  answers "is this region an outlier here, or is the whole country
  like this".

## The claim shapes are enumerated, not sampled

CRO signs off on the template plus every distinct claim shape it can
emit, and a new shape inside an approved template is a new sign-off
rather than a variation. That rule exists because "driest" reached a
live page inside a template that had already been approved.

This page emits: two `statement` shapes (rank-1 and not-rank-1), times
a driver line present or absent, times a qualifiers list empty or not.
Eight in total, and `claim_shapes()` prints them so the sign-off
conversation is a list rather than a page-by-page read.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import tokens as T
from templates.page_head import head_meta  # noqa: E402                                            # noqa: E402
from templates.crops_region_map import block as region_maps, CSS as MAP_CSS
from run_brief import (ANALYTICS_SNIPPET, SITE_MASTHEAD_CSS,   # noqa: E402
                       AUTHOR_NAME, PAGES_BASE_URL, SITE_NAME, h,
                       site_masthead)
from templates.crops_region import _fmt                        # noqa: E402
from templates.crops_severity import (severity_block,          # noqa: E402
                                      SEVERITY_CSS)





# The dekad history, loaded once. CRO commits it at 123 places x 12 dekads,
# 18 KB gzipped, head dekad asserted equal to stress_current across all 615
# place-instrument rows.
_HIST = None


def _history():
    global _HIST
    if _HIST is None:
        import json as _json
        f = ROOT / "crops/data/regions_at_record_history.json"
        try:
            _HIST = _json.loads(f.read_text())
        except (OSError, ValueError):
            _HIST = {}
    return _HIST


_MON3 = {"01": "Jan", "02": "Feb", "03": "Mar", "04": "Apr", "05": "May",
         "06": "Jun", "07": "Jul", "08": "Aug", "09": "Sep", "10": "Oct",
         "11": "Nov", "12": "Dec"}


_DISAGREEMENT = None


def _disagreement_clause():
    """CRO's measured figure, rendered as the string THEY emit.

    This slot held a hand-typed "roughly a quarter" that was wrong under
    every reading: 1.8% of all regions, or 19.4% of those already at a
    vegetation record. My own independent count gave 0.5% and 14.5%,
    because I had guessed `zfparc` where CRO's definition says `zfpar`.
    That disagreement was the argument for emitting rather than deriving,
    and CRO emitted it with its definition the same afternoon.

    THE STATEMENT IS PRINTED, NOT PARAPHRASED. Their payload also carries
    an `is_not` field warning that this is a share of the regions ALREADY
    at a vegetation record and not a share of all regions, which is the
    exact misreading the typed sentence invited. A paraphrase here would
    be free to lose that again; their sentence says "of the 196 regions at
    a record low" in its own words.
    """
    import json

    global _DISAGREEMENT
    if _DISAGREEMENT is None:
        try:
            raw = (ROOT / "crops/data/stress_current.json").read_text()
        except OSError:
            _DISAGREEMENT = ""
        else:
            d = (json.loads(raw).get("instrument_disagreement") or {})
            _DISAGREEMENT = (d.get("statement") or "") if d.get(
                "available") else ""
    return (" " + h(_DISAGREEMENT) + ".") if _DISAGREEMENT else ""


def _peers_heading(name, regions):
    """"Every region of Estonia" reads badly above one bar.

    42 single-unit countries were published on 2026-08-30 and this whole
    section was written for the many-region case. CRO checked the
    weighting sentence, found it correct, and told me nothing in
    templates/ needed changing; they then found this one themselves and
    said the first message had been too confident. Neither sentence is
    FALSE for a one-region country. Both are written for a country that
    has more than one.
    """
    if len(regions) == 1:
        return "The one crop region of %s" % h(name)
    return "Every region of %s, worst to least" % h(name)


def _peers_sub(regions):
    one = len(regions) == 1
    return (
        "The bar is the full spread of that region&rsquo;s previous 25 "
        "years at this point in the season. The dot is this year. A dot "
        "at the left of a wide bar and a dot at the left of a narrow bar "
        "are different findings, which is why the history is drawn "
        "rather than described."
        if one else
        "Each bar is the full spread of that region&rsquo;s previous 25 "
        "years at this point in the season. The dot is this year. A dot "
        "at the left of a wide bar and a dot at the left of a narrow bar "
        "are different findings, which is why the history is drawn "
        "rather than described.")


def _peers_note(regions):
    # The many-region sentence exists to stop one deep region reading as
    # a whole country. With one region there is no such distinction to
    # draw, and the honest thing to say instead is that the country
    # figure and the region figure are the same measurement.
    if len(regions) == 1:
        return ("A region in colour is at its worst on record. This "
                "country has one crop region in ASAP&rsquo;s mask, so "
                "the country figure above and this bar are the same "
                "measurement seen twice, not a country summarised from "
                "its parts.")
    return ("Regions in colour are at their worst on record. The rest "
            "are placed on the same scale so a single deep region inside "
            "an otherwise ordinary country reads differently from a "
            "country where the whole distribution has moved.")


def _lvl(n, of):
    """Five bands, because the digits have gone and the bands are now the
    only reading.

    THE FOUR-BAND VERSION MISLABELLED ITSELF AND THE DIGITS HID IT. Its
    swatch said "one" for everything up to a third of a country's regions,
    which is 1 to 7 of France's 22, and across all 123 countries 51% of
    the cells in that band were not one region. Nobody could see it while
    a "4" sat in the box overruling the key. Mobile has hidden the digits
    since the grid shipped, so phones have been reading the wrong legend
    all along.

    One region therefore gets a band to itself, and the rest are named by
    the fraction the cut actually makes rather than by a word that
    undersells it.

    THE "ONE REGION" BAND IS ALSO BOUNDED BY THE FRACTION, which matters
    for the small countries. Liberia has a single crop region: unbounded,
    "one region" would paint 1 of 1 in the palest shade on the ramp, so a
    country with EVERY region at its own record would read as the mildest
    thing on the page. 33 cells across 15 countries sat that way, mostly
    1 of 1 and 1 of 2. Below a third it is one region and it is a small
    share, and both readings agree; above that the fraction wins.
    """
    if not n:
        return 0
    f = n / of
    if n == 1 and f < 1 / 3:
        return 1
    return 2 if f < 1 / 3 else (3 if f <= 0.75 else 4)


def _when(dk):
    return "%s %s" % (dk[8:10].lstrip("0") or dk[8:10], _MON3.get(dk[5:7], ""))


# A cell whose instrument reported fewer than this share of the regions it
# covers at its fullest is not making a statement about extent.
COVERAGE_MIN = 0.75


def _thin(v):
    """True when this dekad's coverage is too sparse to read as extent.

    CRO's send-back, and it is the same defect I had just found, one layer
    along. `of` is per instrument PER DEKAD, not per country: the
    crop-growing class stops reporting a region once its cycle closes, so
    out of season a country can report one region out of eighteen. Under a
    pure fraction rule that one region at a record paints MOST OR ALL, the
    darkest shade on the grid. It is a statement about COVERAGE wearing
    the clothes of a statement about EXTENT.

    23 of the 33 one-region cells were this rather than genuine.

    AND IT BITES HARDER NOW THAT THE DIGITS ARE GONE, which is CRO's
    sharpest point: the count in the box was the thing that let a reader
    overrule a wrong shade, so a wrong dark cell now has nothing arguing
    with it. Removing the digits is still right; it just means the shade
    has to be right on its own.

    IT CUTS BOTH WAYS AND THAT IS WHY THIS IS NOT ONLY ABOUT DARK CELLS.
    952 sparse cells currently read "none at a record", which is the same
    overstatement pointing the other way: two regions of eighteen reported
    and neither at a record is not a country with nothing wrong.
    """
    of, om = v.get("of"), v.get("of_max")
    return bool(of and om and of / om < COVERAGE_MIN)


def _cell_says(n, of, dk):
    """Exact count for hover and for screen readers.

    The digit is gone from the face of the cell, not from the page. A
    five-band shade is a range, and this is where the number itself still
    lives.
    """
    when = _when(dk)
    if not n:
        return "%s: none of %d regions at their own record" % (when, of)
    if n == 1:
        return "%s: 1 of %d regions at its own record" % (when, of)
    return "%s: %d of %d regions at their own record" % (when, n, of)


def _sequence_block(p):
    """What moved, and when. One row per instrument, one square per dekad.

    D-180 gives the country page sub-instrument depth; this is the time
    dimension of it. The organising fact is WHEN rather than how bad, which
    is what lets the page orient a reader without the cross-channel score
    the brief forbids.

    D-182 IS WHAT MAKES IT PUBLISHABLE RATHER THAN SUGGESTIVE.

    ROW ORDER IS FIXED AND READ FROM THE PAYLOAD, never sorted by observed
    movement. CRO emits instrument_order.order, ascending by how much time
    each instrument summarises, shortest first, and each row states its own
    window. A page that sorted rows to match its own data would be the
    AUTHOR of the sequence, and a reader is right to read authorship as
    assertion. On a country where vegetation moves first, this same layout
    shows a jumble, which is what teaches a reader the order is ours rather
    than the world's.

    THE WINDOW CAVEAT RENDERS PER ROW AND ONLY WHERE IT APPLIES. CRO's rule
    is to check the FIRST column before inferring any order: an instrument
    already elevated when the window opens may have peaked before this file
    begins. As a page footnote that is a caveat; on the row it describes it
    is a fact about that line.

    ABSENT IS NOT ZERO. A dekad an instrument did not report is hatched; one
    it reported as none is flat. Soil moisture stops mid-window nearly
    everywhere because ASAP has not published since 1 July, and rendering
    that as "none at a record" would turn a gap into a reassurance.
    """
    hist = _history()
    place_key = p.get("_page_place") or p["place"]
    by_dekad = (hist.get("places") or {}).get(place_key)
    if not by_dekad:
        return ""
    deks = list(hist.get("dekads") or {})
    leg = p.get("_instrument_legend") or {}
    order = [k for k in (p.get("_instrument_order") or []) if k in leg]
    if len(deks) < 3 or not order:
        return ""

    def mon(dk):
        return _MON3.get(dk[5:7], dk[5:7])

    body = ""
    for k in order:
        cells = ""
        first = (by_dekad.get(deks[0]) or {}).get(k)
        for dk in deks:
            v = (by_dekad.get(dk) or {}).get(k)
            if not v or v.get("at_record") is None or not v.get("of"):
                cells += ('<span class="sqc none" role="img"'
                          ' aria-label="not reported"></span>')
                continue
            n, of = v["at_record"], v["of"]
            if _thin(v):
                says = ("%s: only %d of this instrument's %d regions "
                        "reported, too few to say how much of the country "
                        "was affected" % (_when(dk), of, v["of_max"]))
                cells += ('<span class="sqc thin" role="img" title="%s" '
                          'aria-label="%s"></span>' % (h(says), h(says)))
                continue
            says = _cell_says(n, of, dk)
            cells += ('<span class="sqc l%d" role="img" title="%s" '
                      'aria-label="%s"></span>'
                      % (_lvl(n, of), h(says), h(says)))
        warn = ('<span class="sqpre">already elevated when this window opens,'
                ' so nothing here shows when it began</span>'
                if first and first.get("at_record") else "")
        body += ('<div class="sqrow"><span class="sqlab">%s<em>%s</em>%s</span>'
                 '<span class="sqcells">%s</span></div>'
                 % (h(leg[k].get("name", k)), h(leg[k].get("summarises", "")),
                    warn, cells))

    scale = "".join(
        "<span>%s</span>" % (mon(dk) if i == 0 or mon(dk) != mon(deks[i - 1])
                             else "")
        for i, dk in enumerate(deks))

    # THE NON-ATTRIBUTION AT GRID WEIGHT, never as a footnote. A time grid
    # beside our own statement that we cannot attribute it makes the
    # non-attribution part of the finding rather than a disclaimer under it.
    # Product's ruling, and it is what stops the grid reading as a cascade.
    drv = p.get("driver")
    drvblock = ""
    if drv:
        said = (("Nothing we can show. The driver is <strong>%s</strong> here"
                 % h(str(drv))) if str(drv).startswith("not")
                else ("The driver is <strong>%s</strong>" % h(str(drv))))
        drvblock = ('<div class="sqdrv"><b>What connects these rows</b><p>'
                    '%s. This section says what moved and when. It never says '
                    'because.</p></div>' % said)

    return (
        '<p class="eyebrow" style="margin-top:34px">What moved, and when</p>'
        '<p class="sqsub">Each square is one dekad, and its shade shows how many '
        'of this country&rsquo;s crop regions stood at their own worst on '
        'record for that point in the season. Rows are ordered by how much '
        'time each '
        'instrument summarises, shortest first, because a shorter window can '
        'move sooner. That order is fixed and is the same on every country '
        'page.</p>'
        '<div class="sqgrid%s">%s<div class="sqscale">%s</div></div>'
        '<div class="sqkey">'
        '<span><i class="sqsw l0"></i>none at a record</span>'
        '<span><i class="sqsw l1"></i>one region</span>'
        '<span><i class="sqsw l2"></i>fewer than a third</span>'
        '<span><i class="sqsw l3"></i>a third to three quarters</span>'
        '<span><i class="sqsw l4"></i>most or all</span>'
        '<span><i class="sqsw thin"></i>too few regions reporting to say</span>'
        '<span><i class="sqsw none"></i>not reported</span></div>'
        '%s'
        # The history file's own _window: every dekad of the calendar year up
        # to the published one, bounded at the left by the year boundary. It
        # was a picked window of 12 once, and this line outlived that. Both
        # ends are named from the file: it can lag the page's own dekad.
        '<p class="note">These %d dekads are every one from %s '
        'to %s. A season that began last year is cut at the '
        'left, and a sequence visible inside a window may not exist outside '
        'it.</p>'
        % (" dense" if len(deks) > 14 else "",
           body, scale, drvblock, len(deks), _when(deks[0]), _when(deks[-1])))


def _region_counts_block(p):
    """How many regions are at their own record, per instrument.

    THE SAME BLOCK THE INDEX CARRIES, on the page it is most needed. The
    index shows this for six pinned countries; a country page is where a
    reader goes to ask exactly this question about one country, and it was
    the one place not answering it.

    It sits directly under the standfirst rather than lower down, because
    the standfirst makes a claim about ONE instrument and this is the set
    that claim belongs to. Separating them by a screen would leave the
    negative reading alone for as long as it takes to scroll.
    """
    rr = p.get("regions_at_record") or {}
    hl = _headline_key(p)
    rows = "".join(
        f'<div class="irow"><span class="ilab{" hlrow" if k == hl else ""}">'
        f'{h(v.get("label") or k)}'
        + ('<span class="hlmark">the harvest measure</span>' if k == hl else '')
        + f'</span><span class="inum">{v.get("at_record")}</span>'
        f'<span class="iof">of {v.get("of")}</span></div>'
        for k, v in rr.items()
        if v.get("at_record") is not None and v.get("of"))
    return f'<div class="icounts">{rows}</div>' if rows else ""


def _headline_key(p):
    """Which instrument the standfirst's negative is about, by PROPERTY.

    IT WAS "WHICHEVER THE PAYLOAD PUTS FIRST", AND THAT BROKE THE HOUR CRO
    COMMITTED AN ORDER. `regions_at_record` lists cumulative vegetation
    first; the new `instrument_order.order` puts it FIFTH of six, because
    that order is ascending by how much time each number summarises. So a
    sentence saying "the first row below" was true only while two different
    orderings happened to agree, and the render is about to adopt the one
    that disagrees.

    The harvest measure is identifiable without either ordering: it is the
    one summarising the longest window, 30 dekads from sowing. Ties break
    on the legend's own display_order, which the payload marks as arbitrary
    rather than meaningful.
    """
    # The builder already rides the doc-level legend along on the place
    # dict as _instrument_legend, so this needs no new argument and no
    # second path to the same fact.
    leg = (p or {}).get("_instrument_legend") or {}
    best, best_w = None, -1
    for k, v in leg.items():
        w = v.get("window_dekads")
        if isinstance(w, (int, float)) and w > best_w:
            best, best_w = k, w
        elif isinstance(w, (int, float)) and w == best_w and best is not None:
            if (v.get("display_order") or 99) < (leg[best].get("display_order") or 99):
                best = k
    return best


def slugify(name: str) -> str:
    import re
    s = re.sub(r"[^\w\s-]", "", name.lower().replace("'", "")).strip()
    return re.sub(r"[-\s]+", "-", s)


def _series_chart(series: dict, this_year: str = "2026") -> str:
    """One region against its own record, year by year.

    Bars rather than a line: these are discrete annual observations of
    the same dekad, not a continuous signal, and a line would imply
    values between them that were never measured.

    The current year takes the channel hue ONLY when it is the lowest in
    the series. A record year drawn in crop and an ordinary year drawn
    in ink is the calibration rule applied to a bar, and it means the
    colour carries the finding rather than the recency.
    """
    if not series:
        return ""
    years = sorted(series)
    vals = [series[y] for y in years]
    lo, hi = min(vals + [0.0]), max(vals + [0.0])
    span = max(hi - lo, 0.6)
    W, H, PAD_T, PAD_B, PAD_L, PAD_R = 660, 132, 16, 24, 8, 8
    slot = (W - PAD_L - PAD_R) / len(years)
    bw = min(slot * 0.62, 15.0)
    worst = min(vals)

    def Y(v):
        return PAD_T + (hi - v) / (hi - lo + span * 0.12) * (H - PAD_T - PAD_B)

    zero = Y(0.0)
    out = [f'<line x1="{PAD_L}" y1="{zero:.1f}" x2="{W - PAD_R}" '
           f'y2="{zero:.1f}" stroke="var(--rule)" stroke-width="1"/>']
    for i, y in enumerate(years):
        v = series[y]
        cx = PAD_L + slot * (i + 0.5)
        top, bot = (Y(v), zero) if v < 0 else (zero, Y(v))
        is_now = (y == this_year)
        hue = ("var(--crop)" if (is_now and v <= worst) else
               "var(--ink)" if is_now else "var(--ink-faint)")
        out.append(f'<rect x="{cx - bw / 2:.1f}" y="{min(top, bot):.1f}" '
                   f'width="{bw:.1f}" height="{abs(bot - top):.1f}" '
                   f'fill="{hue}"/>')
    for i, y in enumerate(years):
        if y in (years[0], years[-1]):
            cx = PAD_L + slot * (i + 0.5)
            anchor = "start" if y == years[0] else "end"
            out.append(f'<text class="sc-x" x="{cx:.1f}" y="{H - 6}" '
                       f'text-anchor="{anchor}">{h(y)}</text>')
    return (f'<svg class="sc" viewBox="0 0 {W} {H}" role="img" '
            f'aria-label="This region in every year of the record for the '
            f'same point in the season">' + "".join(out) + '</svg>')


# Instruments are ordered so the two that actually dissent sit together
# and temperature does not read as an equal fifth voice. CRO measured
# it across the 80 rendered rank-1 regions: temperature is in the worst
# third 55 times and the best third 4 times, so it mostly moves with
# vegetation and will rarely disagree. The disagreement lives in water
# satisfaction and rainfall, which is the only thing that justifies
# showing five layers rather than one.
LAYER_ORDER = ["Vegetation, cumulative", "Vegetation, current",
               "Water satisfaction", "Rainfall, 3-month",
               "Soil moisture", "Temperature"]


def _tercile(rank, of):
    """Where a reading sits in its own record, in thirds.

    Thirds rather than a percentile because the sentence has to be
    readable, and because 26 observations do not support finer.
    """
    if not rank or not of:
        return None
    f = (rank - 1) / max(of - 1, 1)
    return "worst" if f < 1 / 3 else ("middle" if f < 2 / 3 else "best")


def _pattern_sentence(instruments) -> str:
    """What the layers say TOGETHER, which is the only reason to show five.

    Descriptive and never causal. "Vegetation at its lowest while
    rainfall sits in its best third" states a relationship between two
    measurements; anything with "because" in it is the line "driest"
    crossed, and five instruments on one page is precisely the invitation
    to assemble a cause from them.

    Built from ranks only. It says where each instrument sits in its own
    record and stops.
    """
    by = {i["name"]: i for i in instruments if i.get("available")}
    veg = by.get("Vegetation, cumulative") or by.get("Vegetation, current")
    if not veg:
        return ""
    water = [by[n] for n in ("Water satisfaction", "Rainfall, 3-month")
             if n in by]
    if veg.get("rank") == 1:
        lead = "The canopy is at its lowest on record here"
    else:
        t = _tercile(veg.get("rank"), veg.get("of"))
        lead = {"worst": "The canopy is in its worst third",
                "middle": "The canopy is in the middle of its range",
                "best": "The canopy is in its best third"}.get(
                    t, "The canopy is measured")
    if not water:
        return lead + "."
    ts = {_tercile(w.get("rank"), w.get("of")) for w in water}
    names = " and ".join(w["name"].split(",")[0].lower() for w in water)
    vt = _tercile(veg.get("rank"), veg.get("of"))
    BAND = {"worst": "their worst third", "middle": "mid-range",
            "best": "their best third"}
    if len(ts) == 1:
        wt = next(iter(ts))
        if veg.get("rank") == 1 and wt == "worst":
            # The Chad case: everything poor, but only the canopy at a
            # record. Saying "all bad" would lose that distinction.
            tail = (f", while {names} are also in their worst third "
                    f"without being records")
        elif wt == vt:
            # "As are" ASSERTS A MATCH and may only be used when there
            # is one. It said "the canopy is in the middle of its range,
            # as are water satisfaction and rainfall" over an Ethiopia
            # whose rainfall was the LOWEST of 26, and over a Thailand
            # whose canopy was in its best third while both water
            # instruments were in their worst. That is an inversion, not
            # a loose phrase: it told a reader the instruments agreed
            # when the disagreement was the finding.
            tail = f", as are {names}"
        else:
            tail = f", while {names} are in {BAND[wt]}"
    else:
        parts = [f"{w['name'].split(',')[0].lower()} is in "
                 f"{BAND[_tercile(w.get('rank'), w.get('of'))]}"
                 for w in water]
        tail = ", while " + " and ".join(parts)
    return lead + tail + "."


def _rank_track(rank, of, record=False) -> str:
    """Where this reading sits in its own record, drawn rather than said.

    Kristjan's ask: "how bad is it" for the five layers, visually. The
    numbers alone do not answer it, because 6th of 26 requires a reader
    to do arithmetic before it means anything, and five rows of that is
    five sums.

    Country instruments carry no series, so this cannot draw a history
    the way the region rows do. What it can draw is POSITION: the track
    is the instrument's own 26 observations, worst at the left, and the
    mark is where this year falls. That is honest about being a rank
    rather than a magnitude, which matters because this channel has
    already confused the two once.

    Direction comes from `rank`, which is rank-by-worseness, so it is
    correct for temperature where high is bad even while the statement
    text beside it currently is not.
    """
    if not rank or not of or of < 2:
        return ""
    W, H = 96, 12
    x = 2 + (rank - 1) / (of - 1) * (W - 4)
    hue = "var(--crop)" if record else "var(--ink)"
    return (f'<svg class="rt" viewBox="0 0 {W} {H}" role="img" '
            f'aria-label="{rank} of {of}, worst at left">'
            f'<line x1="2" y1="{H/2}" x2="{W-2}" y2="{H/2}" '
            f'stroke="var(--rule)" stroke-width="3" stroke-linecap="round"/>'
            f'<circle cx="{x:.1f}" cy="{H/2}" r="3.6" fill="{hue}" '
            f'stroke="var(--paper)" stroke-width="1.4"/></svg>')


def _layers_block(instruments) -> str:
    """All five, plus any absent one, as a grid under the pattern.

    Kristjan asked for all five visible. Showing everything and
    weighting everything equally are different decisions, so the
    pattern sentence above carries the finding and this is the receipt.

    An ABSENT instrument is rendered with the channel's own
    `absent_because` verbatim, never a string mapped from a code here.
    "Has not reported for this dekad yet" and "is not defined for this
    region at this point in the season" are opposite claims about
    whether the number will ever arrive, and a reader given the wrong
    one concludes something about the instrument rather than the place.
    """
    if not instruments:
        return ""
    order = {n: i for i, n in enumerate(LAYER_ORDER)}
    rows = []
    for ins in sorted(instruments, key=lambda i: order.get(i["name"], 99)):
        name = h(ins["name"])
        if not ins.get("available"):
            rows.append(
                f'<div class="ly ly-out"><span class="lyn">{name}</span>'
                f'<span class="lyv">not reported</span><span></span>'
                f'<span class="lys">{h(ins.get("absent_because", ""))}</span>'
                f'</div>')
            continue
        val = _fmt(ins.get("value"), ins.get("unit"))
        # The channel hue marks a record, nothing else. A rank of 6 of
        # 26 is poor and is not news, and colouring it would spend the
        # hue on the thing the page spent all day learning not to.
        cls = " ly-rec" if ins.get("rank") == 1 else ""
        rows.append(
            f'<div class="ly{cls}"><span class="lyn">{name}</span>'
            f'<span class="lyv">{h(val)}</span>'
            f'{_rank_track(ins.get("rank"), ins.get("of"), ins.get("rank") == 1)}'
            f'<span class="lys">{h(ins.get("statement", ""))}</span></div>')
    return ('<p class="lyleg">Each track is that instrument&rsquo;s own 26 '
            'years, worst on the left.</p>'
            '<div class="lys-wrap">' + "".join(rows) + '</div>')


def _range_rows(regions, unit="z-score") -> str:
    """Every region: its own 26-year range, with this year marked on it.

    REPLACES a single-axis dot strip that Kristjan could not read, and
    he was right about all three faults. It had no axis, so the numbers
    meant nothing. It used filled versus open dots to carry rank-1
    membership with nothing on the page saying so. And it answered
    "which region is lowest" when the question a reader actually has is
    "how bad is that".

    So each region gets its own row: the light bar is the full spread of
    its 25 previous years, and the mark is this year against it. A mark
    sitting at the left end of a wide bar and a mark at the left end of a
    narrow bar are different findings, and the old strip could not show
    the difference because it drew no history at all.

    Same device as the null envelope and the chance baseline: draw the
    range, then put the observation inside it. Without the range a value
    is a magnitude; inside it, it is a result.
    """
    rows = []
    for r in regions:
        ser = r.get("series") or {}
        if not ser:
            continue
        prior = [v for y, v in ser.items() if y != "2026"]
        if not prior:
            continue
        rows.append((r, min(prior), max(prior), r.get("value")))
    if not rows:
        return ""
    lo = min(min(x[1] for x in rows), min(x[3] for x in rows))
    hi = max(max(x[2] for x in rows), max(x[3] for x in rows))
    pad = max((hi - lo) * 0.06, 0.15)
    lo, hi = lo - pad, hi + pad

    W, RH, PAD_L, PAD_R, TOP = 660, 21.0, 150, 16, 26
    H = TOP + RH * len(rows) + 26

    def X(v):
        return PAD_L + (v - lo) / (hi - lo) * (W - PAD_L - PAD_R)

    out = []
    # Axis first, and labelled, because the old one had none.
    zx = X(0.0)
    if lo <= 0 <= hi:
        out.append(f'<line x1="{zx:.1f}" y1="{TOP - 8:.1f}" x2="{zx:.1f}" '
                   f'y2="{H - 22:.1f}" stroke="var(--rule)" stroke-width="1"/>')
        out.append(f'<text class="rr-ax" x="{zx:.1f}" y="{TOP - 13:.1f}" '
                   f'text-anchor="middle">its normal</text>')
    out.append(f'<text class="rr-ax" x="{PAD_L}" y="{H - 6:.1f}">worse</text>')
    out.append(f'<text class="rr-ax" x="{W - PAD_R}" y="{H - 6:.1f}" '
               f'text-anchor="end">better</text>')

    for i, (r, mn, mx, v) in enumerate(rows):
        y = TOP + RH * i + RH / 2
        out.append(f'<text class="rr-n" x="0" y="{y + 3.5:.1f}">'
                   f'{h(r["region"])}</text>')
        out.append(f'<rect x="{X(mn):.1f}" y="{y - 4:.1f}" '
                   f'width="{max(X(mx) - X(mn), 1.5):.1f}" height="8" '
                   f'fill="var(--paper-sunk)"/>')
        rec = (r.get("rank") == 1)
        hue = "var(--crop)" if rec else "var(--ink)"
        out.append(f'<circle cx="{X(v):.1f}" cy="{y:.1f}" r="4.2" '
                   f'fill="{hue}" stroke="var(--paper)" stroke-width="1.6"/>')
    return (f'<svg class="rr" viewBox="0 0 {W} {H:.0f}" role="img" '
            f'aria-label="Each region of this country: the spread of its '
            f'previous 25 years, with this year marked">'
            + "".join(out) + '</svg>')


def claim_shapes(country: dict) -> list:
    """Every distinct sentence shape this page can emit, for sign-off.

    CRO's gate is the template plus every claim shape, and showing them
    a list is both cheaper and closer to where the failure lives than
    showing them pages. "Driest" was a shape, not a page.
    """
    import re
    seen = {}
    # ONLY the regions this page actually renders. It iterated every
    # region of the country, including the ones the page never shows,
    # and reported "Nth lowest of N" as an emitted shape when these
    # pages carry rank-1 regions exclusively and therefore only ever
    # emit "lowest of N". That sent CRO a gate covering sentences the
    # template cannot produce, which is the opposite failure to the one
    # the gate exists for and just as useless: a sign-off is worthless
    # if it is not on the thing that ships.
    for r in [x for x in (country.get("regions") or []) if x.get("rank") == 1]:
        # Collapse the ordinal suffix too. "1st", "2nd" and "4th lowest"
        # are one shape, and leaving them distinct inflated the list
        # from four shapes to ten, which would have sent CRO a longer
        # sign-off than the template actually needs.
        st = re.sub(r"\bN(?:st|nd|rd|th)\b", "Nth",
                    re.sub(r"[-+]?\d[\d,.]*", "N",
                           re.sub(r"\b(?:19|20)\d\d\b", "YYYY",
                                  r.get("statement") or "")))
        key = (st, bool(r.get("driver") == "water"),
               bool(r.get("qualifiers")))
        seen.setdefault(key, r.get("region"))
    out = [{"statement": k[0], "driver_line": k[1], "qualifiers": k[2],
            "example": v} for k, v in seen.items()]

    # The instrument layers add their own shapes and they must be in
    # this list, because CRO verifies MY enumeration rather than
    # supplying one: a list they write is a list of what the data can
    # do, and the point of the last correction was that those differ
    # from what the page emits.
    #
    # Two, per CRO. An instrument statement, identical in construction
    # across all five layers, and an absence sentence rendered verbatim.
    for ins in (country.get("instruments") or []):
        if ins.get("available"):
            st = re.sub(r"\bN(?:st|nd|rd|th)\b", "Nth",
                        re.sub(r"[-+]?\d[\d,.]*", "N",
                               re.sub(r"\b(?:19|20)\d\d\b", "YYYY",
                                      ins.get("statement") or "")))
            key = ("instrument: " + st, False, False)
        else:
            key = ("absence: " + (ins.get("absent_because") or ""), False, False)
        if key not in seen:
            seen[key] = ins.get("name")
            out.append({"statement": key[0], "driver_line": False,
                        "qualifiers": False, "example": seen[key]})
    return out


def _region_layers(r: dict, legend: dict, absence: dict) -> str:
    """A region's own five instruments, each against its own 26 years.

    2,107 regions carried these and no page drew one. Every country page,
    not only the European ones: it is invisible on Chad because five
    record-low blocks fill the screen, and obvious on France because a
    country with nothing at a record has nothing else to show. Same gap,
    different backdrop.

    Compact rather than a copy of the country block. The country's version
    carries a name, a unit, a baseline mean and a statement per row; at
    twenty-two regions that is five hundred rows of prose. This is the
    figure, its rank, and the same track, which is what "against baseline"
    actually needs.

    NAMES AND UNITS COME FROM instrument_legend, never from a dict here.
    The payload keys them (zfpar, wsi, spi3, sm, temp) and glosses them,
    so a sixth instrument arrives named rather than as a bare code.

    AN ABSENT INSTRUMENT KEEPS ITS ROW and prints CRO's own reason. Soil
    moisture printing "not reported" with its own row rather than being
    dropped is the ragged edge done correctly, and it was named as a thing
    not to tidy away. Dropping it here would tidy it away 2,107 times.
    """
    ins = r.get("instruments") or {}
    if not ins:
        return ""
    order = {k: i for i, k in enumerate(
        ["zfparc", "zfpar", "wsi", "spi3", "sm", "temp"])}
    rows = []
    for key in sorted(ins, key=lambda k: order.get(k, 99)):
        v = ins[key] or {}
        meta = legend.get(key) or {}
        name = h(meta.get("name", key))
        # THE SENTENCE BOUND TO THE DATUM, not the glossary keyed by its
        # code. CRO's correction and the distribution proves it: sm carries
        # no_current_value 1,999 times and undefined_at_this_dekad 108
        # times, which are OPPOSITE claims about whether the reading will
        # ever arrive, on the same instrument in the same dekad.
        #
        # absence_reasons is a glossary for a consumer that needs one. It
        # is generic by construction: "the instrument has history here but
        # no value for the dekad being reported". absent_because names the
        # instrument and states this case: "Soil moisture has not reported
        # for this dekad yet." Mapping the code re-derived a sentence the
        # payload had already written, which is the composition defect this
        # whole day has been about.
        #
        # Keyed on `available` rather than a null value, matching the
        # country block, because those are two different questions.
        if not v.get("available", v.get("value") is not None):
            why = v.get("absent_because", "")
            rows.append(f'<div class="rl rl-out"><span>{name}</span>'
                        f'<span class="rlv">not reported</span><span></span>'
                        f'<span class="rls">{h(why)}</span></div>')
            continue
        rec = v.get("rank") == 1
        rows.append(
            f'<div class="rl{" rl-rec" if rec else ""}"><span>{name}</span>'
            f'<span class="rlv">{h(_fmt(v.get("value"), meta.get("unit")))}</span>'
            f'{_rank_track(v.get("rank"), v.get("of"), rec)}'
            # THE PAYLOAD'S OWN SENTENCE, not one assembled here. CRO now
            # emits `statement` on all 10,536 region instrument rows, which
            # binds the rank to the window it was computed against.
            #
            # I composed this line for one afternoon, from rank, of and
            # worse_is, and it was already wrong once: hard-coding "lowest"
            # printed Alsace's temperature rank of 7 as "7th lowest" when
            # temperature is worse high and it is the 7th WARMEST. A
            # renderer that assembles a claim will eventually assemble a
            # false one, and direction is exactly the kind of fact that
            # belongs to the datum rather than to the template.
            #
            # Falls back to the composed form only if a row somehow lacks
            # the field, so a payload regression degrades instead of
            # printing a bare number with no basis.
            f'<span class="rls">{h(v.get("statement") or (_ord(v["rank"]) + " " + ("highest" if meta.get("worse_is") == "high" else "lowest") + " of " + str(v.get("of", ""))))}</span></div>')
    return '<div class="rls-wrap">' + "".join(rows) + '</div>'


def _region_block(r: dict, all_regions: list, driver: str,
                  legend=None, absence=None) -> str:
    """One region. `driver` is the REGION's, never the country's.

    This read the country field and it is the Cairo fault one level
    down: a country property worn by a region. Namibia is water-driven
    as a country; Hardap is not, at 0.15 against the 0.30 the test
    requires, and Hardap was one of my own two named examples for this
    shape, which is how CRO found it.

    Not a stray case either: 677 of 2,122 regions, 32 percent, have a
    driver differing from their country's. A third of every region row
    would have carried a claim that does not hold there. The word in the
    sentence is "here", and it has to be true of here.
    """
    q = r.get("qualifiers") or []
    quals = ("".join(f'<li>{h(x)}</li>' for x in q)
             if q else "")
    drv = ('<p class="rgdrv">Vegetation here usually tracks water '
           'availability.</p>' if r.get("driver") == "water" else "")
    return f"""
      <section class="rg" id="{h(slugify(r['region']))}">
        <h2>{h(r['region'])}</h2>
        <p class="rgval">{h(_fmt(r.get('value'), 'z-score'))}
          <span class="rgstate">{h(r.get('statement', ''))}</span></p>
        {drv}
        {_series_chart(r.get('series') or {})}
        {_region_layers(r, legend or {}, absence or {})}
        <p class="rgbasis">{h(r.get('basis', ''))}</p>
        {f'<ul class="rgq">{quals}</ul>' if quals else ''}
      </section>"""


def _and(names) -> str:
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " and " + names[-1]


def _ord(n: int) -> str:
    """11-13 take 'th', which the naive n%10 rule gets wrong."""
    if 10 <= n % 100 <= 20:
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th') }"


def render(country: dict, root_prefix: str = "../../") -> str:
    # Column count from the data. A hardcoded 12 would squash or drop
    # columns the week CRO extends the history, silently.
    _NCOLS = max(3, len(list((_history().get("dekads") or {}))) or 12)
    regions = sorted((country.get("regions") or []),
                     key=lambda r: r.get("value", 0))
    lows = [r for r in regions if r.get("rank") == 1]
    name = country["place"]
    # THE DENOMINATOR IS WHAT WE MEASURED, NOT WHAT THE COUNTRY HAS.
    #
    # `crop_units` is ASAP's count of crop-growing units in a country.
    # `regions` is how many of them we actually hold a reading for. They
    # differ in 28 of 123 places: Liberia is 5 against 1, Gabon 9 against 5,
    # Tunisia 23 against 16.
    #
    # Every sentence below counts regions WE MEASURED, so every one of them
    # takes this denominator. Using crop_units made the negative case read
    # "None of its 5 crop regions is at a record low" on a country where one
    # region was measured, and that region WAS at its own record on
    # temperature. An absence of evidence rendered as evidence of absence,
    # in the reassuring direction, on the page a reader visits to check one
    # country. Issue #27, found by QA.
    #
    # It survived the earlier instrument fix because that fix was verified on
    # France, and France is one of the 95 where the two numbers agree. The
    # check was run against the one example that cannot fail.
    #
    # The payload settles which is right rather than product deciding:
    # aggregate.regions_averaged equals len(regions) in all 123 places and
    # crop_units in only 95, so the mean the third sentence describes is
    # taken across measured regions too. (That mean was unweighted when this
    # was written; methodology 2.0 weights it by cropland area. The
    # regions_averaged point is unchanged, which is why the note stands.)
    units = len(regions)
    cb = country.get("chance_baseline") or {}

    # The count sentence carries its own baseline or it does not appear.
    # Four channels reached the same finding today: a count of
    # threshold-crossings is not a finding on its own.
    # THE COUNT IS NOT ALWAYS THE SUBJECT, and assuming it was produced the
    # page CRO refused to sign. A pinned country is on the site because a
    # reader came looking for it, not because it qualified, so it need not
    # have a single region at a record. France opened with "0 of 22 crop
    # regions are at their worst on record" directly above five instruments
    # saying it is falling faster than in any year on record.
    #
    # Correct, and the wrong story. When the count is zero the country's own
    # condition is the subject and the count is the least interesting thing
    # about it, so it stops being the opening and becomes a closing clause.
    rate, sev = country.get("rate") or {}, country.get("severity") or {}

    # ONE COUNTRY LEADS WITH A REGION, and it is not a special case so much
    # as the honest reading of its own aggregate. Every country figure on
    # this channel is an UNWEIGHTED mean across its regions. The UK has four
    # and England is nearly all the cropland, so the national number is not
    # England slightly diluted, it is dominated by three regions holding a
    # small minority of the crop:
    #
    #     Scotland +0.376  N. Ireland +0.457  Wales +0.267
    #     England  -0.006  national   +0.273
    #
    # So the page leads with England and says why, rather than opening on a
    # figure whose construction it would then have to walk back. The reason
    # goes ON THE PAGE, not just in the ledger: a reader who sees a region
    # foregrounded is owed the explanation, and CRO and I agreeing about it
    # in messages is not an explanation anyone can read.
    #
    # Read from PINNED_REGIONS rather than testing for the UK, so the second
    # country with this shape needs no code. tls-internal#16 is open on
    # area-weighting, which would retire this entirely.
    from templates.crops_index import PINNED_REGIONS
    _lead_name = dict((c, r) for c, r in PINNED_REGIONS).get(name)
    lead_reg = next((r for r in regions if r["region"] == _lead_name), None)

    if lead_reg is not None:
        lr = lead_reg.get("rate") or {}
        bits = []
        if lead_reg.get("rank") and lead_reg.get("of"):
            bits.append(f"{_ord(lead_reg['rank'])} lowest of "
                        f"{lead_reg['of']} observations for this point in "
                        f"the season")
        # The region-level rate carries a rank without the `available`
        # flag the country-level one has. Requiring it dropped England's
        # rank 1 of 26 silently, which is the finding the page exists for.
        # CRO'S SENTENCE, NOT A FITTED RANK. This printed
        # `_start_control.adjusted_rank`, a regression residual, whenever
        # the control failed. We cite and do not author, and a rank out of
        # a fit is authored however carefully it is labelled. The public
        # form carries the real rank AND the reason it does not stand, in
        # one sentence, so no layout can separate the two halves.
        if lr.get("licensed_claim"):
            bits.append(lr["licensed_claim"])
        elif lr.get("rank"):
            bits.append(f"{_ord(lr['rank'])} steepest fall of {lr['of']}")
        stand = (f"{_lead_name} is " + ", and ".join(bits) + ". "
                 if bits else f"{_lead_name} is within its own normal range. ")
        others = [r["region"] for r in regions if r["region"] != _lead_name]
        # The formal name is right in the title and unreadable in a
        # sentence. "the U.K. of Great Britain and Northern Ireland
        # figure" is what the payload key gives you, not what a reader
        # calls it.
        short = "UK" if name.startswith("U.K.") else name
        # METHODOLOGY 2.0 REWROTE THIS PARAGRAPH BY REMOVING THE DEFECT IT
        # DESCRIBED. It used to say the UK figure was an UNWEIGHTED mean and
        # that Wales, Scotland and Northern Ireland each counted equally
        # whatever their area. Every clause went false the moment CRO shipped
        # area weighting, while the figures beside it were already the new
        # weighted ones, so the page carried correct numbers under an
        # explanation contradicting them. Worse than either alone.
        #
        # Leading with the region is now a DESCRIPTION rather than a
        # workaround: before, it compensated for a bad average; now the
        # average really is mostly that region.
        #
        # THE SHARE IS ATTRIBUTED TO "ITS LARGEST CROP REGION", NOT TO
        # ENGLAND, and that is deliberate. `one_region_carries` is a bare
        # number: the payload nowhere says WHICH region it belongs to. It is
        # England today, and CRO's message says so in prose, but a page that
        # printed "England holds 86%" would be sourcing the entity from a
        # chat message and the number from a field. That is the defect this
        # whole week has been, so the sentence claims only what the payload
        # ties together. Asked CRO to name the region in the field.
        agg = country.get("aggregate") or {}
        share = agg.get("one_region_carries")
        # THREE WAYS, NOT TWO. Written as a simple if/else, a payload that
        # was area-weighted but carried no share fell to the else and
        # printed "unweighted mean" over weighted figures: the exact defect
        # being fixed, reachable through the fallback meant to prevent it.
        # The method decides the wording; the share only decides whether a
        # number appears in it.
        if agg.get("area_weighted") and not share:
            stand += (f"This page leads with {_lead_name}. The {short} figure "
                      f"is weighted by ASAP's cropland area rather than "
                      f"averaged evenly across its {units} crop regions, so "
                      f"the regions holding most of the crop dominate it.")
        elif agg.get("area_weighted") and share:
            stand += (f"This page leads with {_lead_name}. The {short} figure "
                      f"is weighted by ASAP's cropland area rather than "
                      f"averaged evenly across its {units} crop regions, and "
                      f"its largest crop region carries {share * 100:.0f}% of "
                      f"that figure. The national number is mostly one region "
                      f"by construction, rather than {len(others)} regions "
                      f"diluting each other.")
        else:
            stand += (f"This page leads with {_lead_name} because the "
                      f"{short} figure is an unweighted mean across its "
                      f"{units} crop regions, and {_lead_name} holds almost "
                      f"all the cropland. {_and(others)} each count equally "
                      f"in that average whatever their area, so the national "
                      f"number is not {_lead_name} slightly diluted.")
    elif lows:
        stand = (f"Its single crop region is at its worst on record for "
                 f"this point in the season."
                 if units == 1 else
                 f"{len(lows)} of {units} crop regions in {name} are at "
                 f"their worst on record for this point in the season.")
        # THE INDEX'S OWN SENTENCE, not a second one (tls-internal#52). This
        # printed chance_baseline.recent_max, the worst of 2014-2025, as "its
        # highest in any previous year", and understated the record on 118 of
        # 165 countries: Sudan's page said 1 while the index said two, in
        # 2009. The index had been fixed on 28 Oct and this copy had not, so
        # there is now one sentence and it cannot be fixed in one place only.
        # Not on a single-region country, where a count of regions past its
        # worst can only be nought or one and says nothing.
        if units != 1 and (cb.get("prior_max") is not None
                           or cb.get("recent_max") is not None):
            from templates.crops_index import _previous_worst
            stand += " " + _previous_worst(cb)
            if cb.get("prior_max") and cb.get("recent_mean") is not None:
                stand += (f" The average over the last twelve years is "
                          f"{cb['recent_mean']:g}.")
    else:
        lead = []
        # The adjusted rank where the control says the raw one is inflated,
        # for the same reason the index prints it: publishing the figure the
        # control exists to discount, on the countries most likely to be
        # quoted, would be the worst place to do it.
        if sev.get("available") and sev.get("rank"):
            lead.append(f"{_ord(sev['rank'])} most stressed of {sev['of']} "
                        f"observations for this point in the season")
        # Same fix as the region lead above: the licensed sentence rather
        # than a residual rank this renderer computed a qualifier for.
        if rate.get("available") and rate.get("licensed_claim"):
            lead.append(rate["licensed_claim"])
        elif rate.get("available") and rate.get("rank"):
            lead.append(f"{_ord(rate['rank'])} steepest fall of {rate['of']}")
        head = (f"{name} is " + ", and ".join(lead) + "."
                if lead else f"{name} is within its own normal range.")
        # NAME THE INSTRUMENT, because this sentence is true of ONE of them.
        #
        # It read "None of its 22 crop regions is at a record low" on
        # France, where 19 of 22 are at their own record on current
        # vegetation and 18 of 22 on water satisfaction. Only cumulative
        # vegetation, the harvest measure, has none, and the sentence never
        # said which instrument it meant.
        #
        # D-051, the qualifier travelling with its datum, and worse than the
        # index defect that preceded it: the index UNDER-REPORTED, this
        # ASSERTS A NEGATIVE. A reader was told nothing is at a record on the
        # page where four of five instruments say otherwise. Product found
        # it; the same argument as the five-instrument call on the index,
        # which is that naming one instrument's result without naming the
        # instrument decides for the reader which one counts.
        # NAMES THE ROLE, NEVER THE POSITION. The first version said "the
        # first row below", which coupled a sentence to a render order this
        # file does not own: CRO's instrument_order puts the harvest measure
        # fifth of six, so the sentence would have gone false the moment the
        # rows were reordered, silently and on 86 pages. The row it means is
        # marked in the block instead, so the two cannot drift.
        # SINGULAR IS NOT A ROUNDING OF PLURAL. Liberia has one measured
        # region, so the plural form rendered "None of its 1 crop regions
        # is", which reads as broken rather than as precise. It appeared
        # only once the denominator became the measured count, because
        # crop_units never went below two.
        subject = ("Its single crop region is not"
                   if units == 1 else
                   f"None of its {units} crop regions is")
        stand = (f"{head} {subject} at a record "
                 f"low on the measure that adds up the whole season, marked "
                 f"below, which is also the slowest of them to move.")

    # EVERY REGION GETS A ROW. VD asked for this on the index and the same
    # argument holds one level down: sixteen of nineteen regions got a bar
    # and nothing else, so the record lows were a separate class rather than
    # the top of one list. CRO restored per-region instrument layers on all
    # 2,107 regions, which is what makes it renderable rather than a request.
    #
    # Ordered by value, worst first, so the record lows are still the top
    # rows and a calm country is drawn rather than summarised (D-043).
    _legend = country.get("_instrument_legend") or {}
    _absence = country.get("_absence_reasons") or {}
    blocks = "".join(_region_block(r, regions, r.get("driver"),
                                   _legend, _absence)
                     for r in regions)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<!-- A page that declares summary_large_image and supplies no image is
     WORSE than one that declares nothing: the platform reserves the
     slot and renders it empty. Socials measured 136 channel pages
     sharing with no image at all, heat declaring the large card and
     showing a blank one. The house card is generic and beats an
     empty slot; per-page cards wait for the citable chart, and will
     have to carry their cut date so a stale one is visibly stale. -->
<meta name="viewport" content="width=device-width, initial-scale=1">
<!-- Canonical, description and share cards come from templates/page_head.py,
     which every surface will read. Crops had none of the three on any of its
     124 pages: each template writes its own head, so a property exists
     wherever it was last thought about, and heat had them only because it was
     built most recently. The description is the standfirst this page already
     tells a reader, so a crawler and a reader get the same sentence and it
     cannot go stale separately. -->
{head_meta(title=f"{name} | Crops | {SITE_NAME}", description=stand,
           path=f"/crops/{slugify(country.get('_page_place') or name)}/")}
<!-- INDEXABLE SINCE D-172, 2026-08-17. The tag that was here arrived
     by copy from the fires template in da318b1, one day before crops
     launched, and no ledger entry ever decided it either way. It was
     not a posture on this channel, it was a contradiction: the front
     page is indexable, carries /crops/ in the main nav and links
     eleven crops country pages by absolute URL, so the tag removed
     discovery without removing exposure. Fires stays unlisted and
     that is coherent, because fires is not promoted that way. -->
<title>{h(name)} | Crops | {h(SITE_NAME)}</title>
<style>
{MAP_CSS}
{T.font_faces_css(root_prefix + "fonts/")}
:root {{ {T.css_variables()} }}
@media (prefers-color-scheme: dark) {{ :root {{ {T.css_variables(dark=True)} }} }}
* {{ box-sizing:border-box; }}
:root {{ --shell-max:800px; --shell-pad:24px; }}
body {{ margin:0; background:var(--paper); color:var(--ink);
  font-family:"{T.FONT_PROSE}",Georgia,serif; font-size:16.5px; line-height:1.55; }}
main {{ max-width:800px; margin:0 auto; padding:24px 24px 80px; }}
{SITE_MASTHEAD_CSS}
{SEVERITY_CSS}
.eyebrow, .rgval, .foot, .sc text, .rgbasis {{
  font-family:"{T.FONT_DATA}", ui-monospace, monospace; }}
.eyebrow {{ font-size:11px; letter-spacing:{T.TRACK_LABEL}em;
  text-transform:uppercase; color:var(--ink-faint); margin:22px 0 10px; }}
h1 {{ font-size:31px; font-weight:500; line-height:1.18; margin:0 0 12px;
  letter-spacing:-0.015em; }}
.sqsub {{ font-size:14.5px; line-height:1.5; color:var(--ink-soft);
  margin:6px 0 14px; max-width:62ch; }}
.sqgrid {{ margin:0; }}
.sqrow {{ display:grid; grid-template-columns:10.5rem minmax(0,1fr);
  gap:10px; align-items:center; padding:5px 0;
  border-bottom:1px solid var(--rule); }}
.sqlab {{ font-family:"{T.FONT_DATA}",monospace; font-size:11px;
  line-height:1.25; color:var(--ink); }}
.sqlab em {{ display:block; font-style:normal; font-size:9.5px;
  color:var(--ink-faint); margin-top:2px; }}
.sqpre {{ display:block; font-size:9.5px; color:var(--ink); margin-top:3px;
  border-left:2px solid var(--ink); padding-left:5px; }}
.sqcells, .sqscale {{ display:grid;
  grid-template-columns:repeat({_NCOLS},1fr); gap:2px; }}
.sqc {{ height:22px; display:block; background:#E4E2DA; }}
.sqc.l0 {{ background:#E4E2DA; }}
.sqc.l1 {{ background:#CFDCC2; }}
.sqc.l2 {{ background:#A8C193; }}
.sqc.l3 {{ background:#6E9455; }}
.sqc.l4 {{ background:#40602B; }}
.sqc.thin, .sqsw.thin {{ background:repeating-linear-gradient(-45deg,
  #E4E2DA,#E4E2DA 2px,#C4CDB6 2px,#C4CDB6 4px); }}
.sqc.none, .sqsw.none {{ background:repeating-linear-gradient(45deg,
  #EDEBE4,#EDEBE4 3px,#E0DED6 3px,#E0DED6 6px); }}
.sqscale {{ margin-top:5px; }}
.sqscale span {{ font-family:"{T.FONT_DATA}",monospace; font-size:9px;
  color:var(--ink-faint); }}
.sqkey {{ display:flex; flex-wrap:wrap; gap:6px 14px; margin:12px 0 0;
  font-family:"{T.FONT_DATA}",monospace; font-size:10px;
  color:var(--ink-faint); align-items:center; }}
.sqsw {{ width:13px; height:13px; display:inline-block; vertical-align:-2px;
  margin-right:5px; }}
.sqsw.l0 {{ background:#E4E2DA; }} .sqsw.l1 {{ background:#CFDCC2; }}
.sqsw.l2 {{ background:#A8C193; }} .sqsw.l3 {{ background:#6E9455; }}
.sqsw.l4 {{ background:#40602B; }}
.sqdrv {{ margin:14px 0 0; border:1px solid var(--ink); padding:11px 12px; }}
.sqdrv b {{ font-family:"{T.FONT_DATA}",monospace; font-size:9.5px;
  letter-spacing:.16em; text-transform:uppercase; display:block;
  color:var(--ink-faint); margin-bottom:5px; }}
.sqdrv p {{ margin:0; font-size:15px; line-height:1.5; }}
/* THE ROW STACKS ON A PHONE and the month scale is the version always
   shown. A grid whose whole claim is WHEN, with the when hidden under
   640px, is the defect this page exists to avoid. */
@media (max-width:640px) {{
  .sqrow {{ grid-template-columns:minmax(0,1fr); gap:3px; }}
  .sqlab {{ display:flex; flex-wrap:wrap; align-items:baseline; gap:0 8px; }}
  .sqlab em {{ display:inline; margin:0; }}
  .sqpre {{ flex:1 1 100%; margin-top:2px; }}
  .sqc {{ height:26px; }}
}}
/* THE DIGITS HAVE GONE FROM EVERY WIDTH, so the mobile-only rule that
   used to hide them is gone with them. It was a real fix for a real
   problem: 22 dekads on a 390px phone is 13px a cell, and a 9.5px number
   in a 13px box overflowed into its neighbours so a row read "13161919"
   with no way to tell which cell owned which digit.

   What it also did, unnoticed, was leave phones reading a legend whose
   top band said "one" and meant up to seven. Removing the digits
   everywhere makes the desktop and the phone read the same grid, which
   is the only version where fixing the key fixes it for everyone. */
.icounts {{ margin:10px 0 0; display:grid;
  grid-template-columns:minmax(0,1fr) 2.4rem 3rem; gap:1px 10px;
  font-family:"{T.FONT_DATA}",monospace; font-size:11.5px;
  color:var(--ink-faint); max-width:30rem; }}
.irow {{ display:contents; }}
.ilab {{ white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
.inum {{ text-align:right; color:var(--ink); font-variant-numeric:tabular-nums; }}
.iof {{ color:var(--ink-faint); font-variant-numeric:tabular-nums; }}
.ilab.hlrow {{ color:var(--ink); }}
.hlmark {{ margin-left:8px; font-size:10px; letter-spacing:.06em;
  text-transform:uppercase; color:var(--ink-faint); }}
.stand {{ color:var(--ink-soft); max-width:60ch; margin:0; }}
.rg {{ margin-top:38px; padding-top:14px;
  border-top:1px solid var(--rule); }}
.rg h2 {{ font-size:19px; font-weight:600; margin:0 0 4px; }}
.rgval {{ font-size:26px; color:var(--crop); margin:0; font-weight:600;
  font-variant-numeric:tabular-nums; }}
.rgstate {{ display:block; font-size:12.5px; color:var(--ink-soft);
  font-weight:400; margin-top:3px; }}
.rgdrv {{ margin:8px 0 0; font-size:13.5px; color:var(--ink-faint); }}
.sc {{ width:100%; height:auto; display:block; margin:12px 0 2px; }}
.sc-x {{ font-size:10px; fill:var(--ink-faint); }}
.rgbasis {{ margin:4px 0 0; font-size:11px; color:var(--ink-faint); }}
.rgq {{ margin:8px 0 0; padding-left:18px; font-size:13.5px;
  color:var(--ink-soft); max-width:62ch; }}
.peers {{ margin-top:14px; }}
.rr {{ width:100%; height:auto; display:block; }}
.rr text {{ font-family:"{T.FONT_DATA}",monospace; }}
.rr-n {{ font-size:11.5px; fill:var(--ink); }}
.rr-ax {{ font-size:10px; fill:var(--ink-faint); }}
.pat {{ margin:6px 0 0; font-size:18px; line-height:1.4; max-width:56ch; }}
/* The grid is the receipt, so it is quiet. The pattern sentence above
   carries the finding: showing all five and weighting all five equally
   are different decisions and Kristjan asked for the first. */
.lys-wrap {{ margin-top:16px; border-top:1px solid var(--rule); }}
.lyleg {{ margin:14px 0 0; font-size:11.5px; color:var(--ink-faint);
  font-family:"{T.FONT_DATA}",monospace; }}
.rt {{ width:96px; height:12px; display:block; align-self:center; }}
.ly {{ display:grid; grid-template-columns:11.5rem 5rem 96px 1fr; gap:12px;
  padding:9px 0; border-bottom:1px solid var(--rule); align-items:baseline; }}
.lyn {{ font-size:14px; }}
.lyv {{ font-family:"{T.FONT_DATA}",monospace; font-size:14.5px;
  font-variant-numeric:tabular-nums; text-align:right; }}
.lys {{ font-size:12.5px; color:var(--ink-faint); }}
/* Hue marks a RECORD and nothing else. 6th of 26 is poor and is not
   news; colouring it would spend the channel colour on exactly what
   this page spent the day learning not to. */
.ly-rec .lyv {{ color:var(--crop); font-weight:600; }}
/* An absent instrument is dimmed, not hidden, and carries the channel's
   own reason. Hiding it would let a reader conclude we do not measure
   it here, which is a different claim from "it has not arrived yet". */
.ly-out .lyn, .ly-out .lyv {{ color:var(--ink-faint); }}
.ly-out .lyv {{ font-style:italic; }}
@media (max-width:600px) {{
  .ly {{ grid-template-columns:1fr auto; }}
  .rt {{ grid-column:1 / -1; }}
  .lys {{ grid-column:1 / -1; }} }}
/* A REGION'S OWN FIVE, tighter than the country's. The country block
   gives each instrument a name, a unit, a baseline mean and a sentence;
   at twenty-two regions that is five hundred rows of prose. Here it is
   the figure, the rank and the same track, which is what "against its
   own baseline" actually needs. Same track component, so the two read
   as one instrument at two scales rather than as two devices. */
.rls-wrap {{ margin:12px 0 0; border-top:1px solid var(--rule); }}
.rl {{ display:grid; grid-template-columns:10.5rem 4.5rem 96px 1fr;
  gap:10px; padding:6px 0; border-bottom:1px solid var(--rule);
  align-items:baseline; font-size:13px; }}
.rlv {{ font-family:"IBM Plex Mono",monospace; font-size:13px;
  font-variant-numeric:tabular-nums; text-align:right; }}
.rls {{ font-size:11.5px; color:var(--ink-faint);
  font-family:"IBM Plex Mono",monospace; }}
.rl-rec .rlv {{ color:var(--crop); font-weight:600; }}
.rl-out span, .rl-out .rlv {{ color:var(--ink-faint); }}
.rl-out .rlv {{ font-style:italic; }}
@media (max-width:600px) {{
  .rl {{ grid-template-columns:1fr auto; }}
  .rl .rt, .rls {{ grid-column:1 / -1; }} }}
.note {{ margin:16px 0 0; font-size:13.5px; color:var(--ink-soft);
  max-width:64ch; }}
.foot {{ margin-top:46px; padding-top:14px; border-top:1px solid var(--ink);
  font-size:11.5px; color:var(--ink-faint); }}
</style>
{ANALYTICS_SNIPPET}
</head>
<body>
{site_masthead(root_prefix, active="crop")}
<main>
  <p class="eyebrow"><a href="{h(root_prefix)}crops/">Crops</a>
    &middot; dekad {h(country.get('dekad', ''))}</p>
  <h1>{h(name)}</h1>
  <p class="stand">{h(stand)}</p>
  {region_maps(country)}
  {_region_counts_block(country)}
  {_sequence_block(country)}

  <p class="eyebrow" style="margin-top:34px">How bad is it, against this
    country&rsquo;s own record</p>
  {severity_block(name, country.get("severity") or {})}

  <p class="eyebrow" style="margin-top:34px">What the instruments say</p>
  <p class="pat">{h(_pattern_sentence(country.get("instruments") or []))}</p>
  {_layers_block(country.get("instruments") or [])}
  <p class="note">Five instruments, each against its own 26 years for
    this point in the season. They are shown together because they can
    disagree: a region can sit at a record low on vegetation while water
    or rainfall sits in its best third.{_disagreement_clause()} This page
    reports where each one sits and does not say what caused what.</p>

  <p class="eyebrow" style="margin-top:34px">{_peers_heading(name, regions)}</p>
  <p class="secsub">{_peers_sub(regions)}</p>
  <div class="peers">{_range_rows(regions)}</div>
  <p class="note">{_peers_note(regions)}</p>

  {blocks}

  <p class="note">This measurement is of the crop canopy and not of what
    stressed it: heat, drought, disease and late planting are not
    separable here, which is why no claim on this page names a cause.</p>

  <div class="foot">{h(AUTHOR_NAME)} (2026). {h(SITE_NAME)}, Crops.
    <a href="{h(PAGES_BASE_URL)}/">{h(PAGES_BASE_URL.split("//")[-1])}</a>
  </div>
</main>
</body>
</html>
"""
