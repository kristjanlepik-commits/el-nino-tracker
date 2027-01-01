"""Fetch cumulative burnt area in hectares from Copernicus EFFIS/GWIS.

The second rung of the metrics ladder in fires/SPEC.md, and the metric
that answers "how bad has this year been" rather than "how bad is this
week". Detections and hectares disagree by design and sometimes by
direction: on 2026-07-28 Canada read 2.1x normal on weekly detections
and 0.8x on year-to-date hectares. Never convert one into the other.

Why this needs no baseline build, unlike the FIRMS side: each weekly
row ships `area_ha` next to `area_ha_avg`, `area_ha_min` and
`area_ha_max` for the same week across all prior years, computed
server-side. So the comparison is Copernicus's, not ours, which also
suits the aggregator posture.

Sources, both unauthenticated:
  EFFIS  Europe, North Africa, Middle East. History from 2006.
  GWIS   global. History from 2012.
EFFIS is preferred where it has coverage because its record is six
years longer; GWIS is the fallback and the only option outside Europe.

Guards, both from real defects:
  - The weekly series pads to 52 rows with nulls, so a stale feed
    looks like a healthy short array. Assert the reported mddate is
    recent, do not trust array length.
  - Cadence is weekly with roughly six days of lag, unlike the daily
    detections. The freshness stamp is per country and gets published.
"""
import json
import os
import sys
import time
import urllib.request
from datetime import date, datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HISTORY = os.path.join(REPO, "fires", "data", "country_history.json")
OUT = os.path.join(REPO, "fires", "data", "burnt_area.json")
BASE = "https://api2.effis.emergency.copernicus.eu/statistics/v2"
MAX_LAG_DAYS = 14          # weekly cadence plus ~6 days lag, plus slack
YEAR = date.today().year


def get(url, tries=3):
    for a in range(1, tries + 1):
        try:
            with urllib.request.urlopen(url, timeout=45) as r:
                return json.loads(r.read().decode())
        except Exception:
            if a == tries:
                raise
            time.sleep(5 * a)


def latest_cumulative(scope, iso):
    """(last populated cumulative row, its year), or (None, None).

    A NEW YEAR HAS NO ROWS UNTIL ITS FIRST WEEK CLOSES, about 7 January.
    On 2027-01-01 this asked for 2027 only, got 52 nulls per country,
    read that as "no data", and the run wrote an empty file over 97 good
    countries: every current page then said no series is published for
    the country. So an empty new year falls back to the year just ended,
    and the year travels with the row so no page can call it this year.
    """
    for year in (YEAR, YEAR - 1):
        try:
            doc = get(f"{BASE}/{scope}/weekly?country={iso}&year={year}")
        except Exception:
            return None, None
        rows = [r for r in doc.get("banfcumulative", [])
                if r.get("area_ha") is not None]
        if rows:
            return rows[-1], year
    return None, None


def as_of_date(row, year):
    """The week's close, in the year that was ASKED for.

    `mddate` carries the month and day of the week's close but stamps the
    server's current year on every year: on 2027-01-01, week 52 of 2026
    came back as 20271230.
    """
    md = str(row["mddate"])
    return date(year, int(md[4:6]), int(md[6:8]))




def _clean_avg(iso, week, year):
    """Mean prior-year burnt area at this week, ignoring a LEADING run of
    all-zero years.

    WHY WE COMPUTE THIS RATHER THAN USE EFFIS'S OWN area_ha_avg. Their
    average counts years before their coverage began as zero, so a country
    whose record starts late is divided by a mean that includes years
    nobody measured. Algeria reads 0 for 2006, 2007 and 2008 while Spain,
    Greece and Italy all carry real figures for exactly those years, so
    this is coverage starting late rather than an absence of fire. Three
    withheld values read as measurements.

    The cost, on the number we published: Algeria's multiple was 6.27x
    and is 5.33x once the three empty years come out, an 18 percent
    overstatement live on the page. 35 of 97 countries carry a leading
    zero run, Slovakia and Ukraine 14 years each.

    Found by socials while building a card, not by me, and it is the same
    error this channel has spent a fortnight catching elsewhere: absence
    rendered as a value.

    INTERIOR ZEROS ARE KEPT. A zero after coverage begins is a real
    measurement of a quiet year and belongs in the mean. Only the leading
    run is dropped, and only where it ENDS: a country that is zero
    throughout, as Luxembourg is for all 21 years, is more likely to be
    genuinely below EFFIS's minimum mapping unit than uncovered, so it
    gets no average and no multiple rather than a guess.

    Verified against EFFIS's own figure on five countries with no leading
    gap, Spain, Greece, Italy, Portugal and France: identical to the
    decimal, so this reproduces their method and differs only where the
    zeros are.
    """
    path = os.path.join(REPO, "fires", "data", "area_history", f"{iso}.json")
    if not os.path.exists(path):
        return None, {"basis": "no history file"}, {}
    try:
        raw = json.load(open(path))
        years = {k: v for k, v in (raw.get("years") or raw).items()
                 if str(k).isdigit()}
    except (OSError, ValueError):
        return None, {"basis": "history unreadable"}, {}

    wk = str(week)
    ordered = sorted(years)
    lead = 0
    for y in ordered:
        vals = years[y].values()
        if vals and max(vals) == 0:
            lead += 1
        else:
            break
    if lead == len(ordered):
        return None, {"basis": "every year reads zero; withheld rather "
                              "than averaged", "years_dropped": lead}, {}

    per_year = {y: years[y][wk] for y in ordered[lead:]
                if int(y) < year and wk in years[y]}
    used = list(per_year.values())
    if not used:
        return None, {"basis": "no prior year carries this week"}, {}
    return (sum(used) / len(used),
            {"basis": "mean of prior years at this week, leading all-zero "
                      "years dropped as uncovered rather than quiet",
             "years_used": len(used), "years_dropped": lead},
            per_year)

def _week_step(iso, week, year):
    """Hectares mapped in THIS week alone, both sides from the same file.

    WHY THIS SHIPS RATHER THAN LEAVING CONSUMERS TO SUBTRACT. area_ha is
    cumulative, so the obvious way to get a weekly step is to diff it
    against last week's published value. That diff is wrong, and wrong in
    a direction that manufactures news: GWIS revises earlier weeks UPWARD
    as perimeters are mapped, so the difference contains this week's
    burning PLUS every backfill applied since. Land that burned a month
    ago and was mapped on Wednesday arrives looking like Wednesday's fire.

    Measured on 2026-09-10, the week I did exactly this and reported it:

        Ukraine     +30,394 reported     +5,705 real    81% backfill
        Montenegro  +10,115              +1,240         88%
        Italy        +3,292              +1,429         57%
        Bosnia      +23,263             +20,653         11%

    Europe's "+87,646 ha this week" was +40,810. Ukraine led that list on
    a number that was four fifths revision and a 1.4% real move. Socials
    caught it by reproducing my six figures exactly, which is the only
    way it surfaces: nothing in the pipeline knows which reference a
    subtraction used, so every check passes either way.

    Same shape as the Belgium cumulative-vs-increment error in August.
    Both are a difference taken against a stale reference rather than the
    same field in the same file.

    THIS UNDERSTATES the true step slightly, because week N is itself
    revised upward later. That is the correct direction to be wrong in:
    it errs toward saying less happened rather than more.

    Returns None when either week is missing, never 0, because "we cannot
    compute the step" and "nothing burned" are different facts.
    """
    path = os.path.join(REPO, "fires", "data", "area_history", f"{iso}.json")
    if not os.path.exists(path):
        return None
    try:
        raw = json.load(open(path))
        years = raw.get("years") or raw
    except (OSError, ValueError):
        return None
    cur_year = years.get(str(year)) or {}
    a, b = str(int(week) - 1), str(week)
    if a not in cur_year or b not in cur_year:
        return None
    return cur_year[b] - cur_year[a]


def _cycle(countries: dict) -> dict:
    """Next EFFIS weekly close, derived from the newest as_of we hold."""
    seen = sorted({c.get("as_of") for c in countries.values()
                   if c.get("as_of")})
    if not seen:
        return {"known": False,
                "why": "no as_of in any country; cadence not derivable"}
    from datetime import date, timedelta
    last = date.fromisoformat(seen[-1])
    nxt = last + timedelta(days=7)
    return {
        "known": True,
        "close_weekday": last.strftime("%A"),
        "last_close": last.isoformat(),
        "next_close": nxt.isoformat(),
        "expected_available": (nxt + timedelta(days=1)).isoformat(),
        "_note": ("EFFIS publishes weekly. A fire igniting just after a "
                  "close waits most of a week for mapped hectares; one "
                  "igniting early in the week has them almost at once. "
                  "Derived from the newest as_of held, not hardcoded."),
    }

def main():
    hist = json.load(open(HISTORY))["countries"]
    out, stale, missing = {}, [], []
    for i, (iso, c) in enumerate(hist.items(), 1):
        # EFFIS first for its longer record, GWIS as the global fallback.
        (row, year), scope = latest_cumulative("effis", iso), "effis"
        if row is None:
            (row, year), scope = latest_cumulative("gwis", iso), "gwis"
        if row is None:
            missing.append(iso)
            continue
        asof = as_of_date(row, year)
        lag = (date.today() - asof).days
        if lag > MAX_LAG_DAYS:
            stale.append(f"{iso} ({lag}d)")
        avg, avg_basis, at_week = _clean_avg(iso, row["week"], year)
        step = _week_step(iso, row["week"], year)
        if avg is None:
            avg = row.get("area_ha_avg") or 0
            avg_basis = {"basis": "EFFIS area_ha_avg, unadjusted"}
        out[iso] = {
            "name": c["name"], "source": scope.upper(),
            "year": year,     # the year area_ha belongs to, not today's
            "week": row["week"], "as_of": asof.isoformat(), "lag_days": lag,
            "area_ha": row["area_ha"],
            "avg_ha": round(avg, 1) if avg else None,
            "avg_basis": avg_basis,
            # THE FOURTEEN NUMBERS THE MEAN IS MADE OF, not just the
            # mean. A mean answers "is this year high"; the series
            # answers "which year does this one resemble", and design's
            # region module needs to NAME 2015 rather than rank against
            # an average. They already existed here and were discarded
            # one line after being summed.
            #
            # THE INSTRUMENT IS NAMED INSIDE THE BLOCK, not only in the
            # file header. This file's _readme already says hectares and
            # detections measure different things and are never
            # converted; aftereffects read it, then quoted a bare "0.40x"
            # into a message where the header did not travel, and design
            # correctly refused to render it. A warning at file level does
            # not survive being quoted. One that sits beside the numbers
            # does.
            "at_this_week": {
                "instrument": ("GWIS/EFFIS cumulative burnt area in "
                               "hectares, year to date at this ISO week. "
                               "NOT comparable with VIIRS detection "
                               "counts, which measure a different thing "
                               "over a different span; never form a "
                               "ratio across the two."),
                "week": row["week"],
                "years": at_week},
            "max_ha": row.get("area_ha_max"),
            "multiple": round(row["area_ha"] / avg, 2) if avg else None,
            # The weekly step, so nobody has to subtract two files.
            "week_step_ha": step,
            "week_step_means": (
                "Hectares mapped in this ISO week alone, taken as week N "
                "minus week N-1 within THIS file so both sides carry the "
                "same revisions. Do NOT compute a weekly step by "
                "differencing area_ha against a previously published "
                "value: GWIS revises earlier weeks upward, so that "
                "difference includes backfill and reports land mapped "
                "this week as land burned this week. null means the step "
                "could not be computed, not that nothing burned."),
            "vs_max": (round(row["area_ha"] / row["area_ha_max"], 2)
                       if row.get("area_ha_max") else None),
            "fires": row.get("events"),
        }
        print(f"{i:>3}/{len(hist)} {iso} {scope:<5} wk{row['week']:>2} "
              f"{row['area_ha']:>11,} ha  x{out[iso]['multiple'] or 0:<5}",
              flush=True)
        time.sleep(0.3)

    # NEVER REPLACE A GOOD FILE WITH A THIN ONE. Exit 1 leaves the previous
    # data on disk, which fetch_area_daily and the workflow already treat
    # as "older, still valid". The 2027-01-01 run wrote 0 countries and
    # exited 0, so every step after it reported success.
    if len(out) < len(hist) * 0.9:
        raise SystemExit(f"REFUSING to write: {len(out)}/{len(hist)} "
                         f"countries have burnt area. Previous file kept.")

    doc = {
        "_readme": [
            "Cumulative burnt area, hectares, year to date, from",
            "Copernicus EFFIS (Europe, 2006+) and GWIS (global, 2012+).",
            "Baselines are computed by Copernicus at the same week of",
            "prior years, not by us. Weekly cadence, ~6 day lag, so this",
            "is deliberately staler than the daily detections and must",
            "carry its own as_of. Hectares and detections measure",
            "different things and are never converted into each other.",
        ],
        "fetched": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "year": YEAR,
        # WHEN THE NEXT HECTARE FIGURE CAN EXIST. Aftereffects asked for
        # this one field so their look-ahead can turn "0 to 6 days" into
        # a date without asking.
        #
        # EFFIS publishes on a seven-day beat, closing Wednesday and
        # appearing the next morning. Measured from our own history
        # rather than read off a spec: as_of ran 2026-07-29, 08-05,
        # 08-12, 08-19, every one a Wednesday, with lag_days sawtoothing
        # 1 to 7 in between.
        #
        # DERIVED from the newest as_of we actually hold, never
        # hardcoded, so if EFFIS changes its cadence this follows rather
        # than lying confidently. That is the difference between a
        # schedule and an assumption.
        #
        # Why it matters: a fire igniting the day after a close is six
        # days from any mapped hectares whatever anyone does. Belgium
        # was exactly that shape, and the gap read as a failure of
        # effort rather than a property of the calendar.
        "effis_cycle": _cycle(out),
        "countries": out,
    }
    with open(OUT, "w") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")
    print(f"\nwrote {len(out)} countries to {OUT}")
    if missing:
        print(f"no burnt-area data: {', '.join(missing)}")
    if stale:
        print(f"STALE beyond {MAX_LAG_DAYS}d: {', '.join(stale)}", file=sys.stderr)


if __name__ == "__main__":
    main()
