"""Burnt area over the last 52 weeks, and the same 52 weeks in earlier years.

For the country page's right-hand column (Kristjan, 2027-01-01), replacing
"since 1 January", which restarts at nothing every New Year and cuts the
southern summer in half.

    from fires.rolling_area import rolling
    r = rolling("BOL")      # None when the country has no mapped area

Returned:
    year, week    the newest mapped week, and the year it belongs to
    as_of         ISO date the newest mapped week ends on
    label         "2026", or "2025-26" when the window crosses New Year
    area_ha       hectares mapped in the 52 weeks ending there
    mean_ha       mean of the same 52-week window in earlier years
    multiple      area_ha / mean_ha
    rank, of      1 is the heaviest window; `of` counts this one
    record        {"label", "area_ha"}, the heaviest EARLIER window
    axis          52 [year, week] pairs, oldest first, for the x axis
    weekly        52 hectares per week, aligned with axis
    cumulative    52 running totals, starting from zero
    earlier       {label: 52 running totals}, one line per earlier window

Hectares only. Never combine with VIIRS detections.
"""
from __future__ import annotations

import json
import os
from datetime import date, timedelta

HIST = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                    "data", "area_history")
WEEKS = 52


def _seasons(raw: dict) -> dict:
    """{year: {week: cumulative ha}}, leading uncovered years dropped.

    The source writes zero for years before its coverage starts, which
    would draw seasons without fire that nobody observed.
    """
    years = {int(y): {int(w): v for w, v in wk.items()}
             for y, wk in raw.items() if wk}
    for y in sorted(years):
        if max(years[y].values()) > 0:
            break
        del years[y]
    return years


def _window(years: dict, year: int, week: int):
    """(axis, weekly ha) for the 52 weeks ending at year/week, or None."""
    axis = ([(year - 1, w) for w in range(week + 1, WEEKS + 1)]
            + [(year, w) for w in range(1, week + 1)])
    weekly = []
    for y, w in axis:
        cum = years.get(y, {})
        if w not in cum or (w > 1 and w - 1 not in cum):
            return None
        # A revision can lower a running total; a week cannot burn less
        # than nothing.
        weekly.append(max(0, cum[w] - (cum[w - 1] if w > 1 else 0)))
    return axis, weekly


def _running(weekly: list) -> list:
    out, total = [], 0
    for v in weekly:
        total += v
        out.append(total)
    return out


def _label(year: int, week: int) -> str:
    return str(year) if week == WEEKS else f"{year - 1}-{year % 100:02d}"


def rolling(iso: str) -> dict | None:
    path = os.path.join(HIST, f"{iso}.json")
    if not os.path.exists(path):
        return None
    return from_years(json.load(open(path))["years"])


def from_years(raw: dict) -> dict | None:
    """rolling(), from an area_history file's own "years" dict."""
    years = _seasons(raw)
    if not years:
        return None
    year = max(years)
    week = max(years[year])
    now = _window(years, year, week)
    if now is None or not sum(now[1]):
        return None
    axis, weekly = now
    earlier = {}
    for y in sorted(years):
        if y < year:
            w = _window(years, y, week)
            if w:
                earlier[_label(y, week)] = _running(w[1])
    total = sum(weekly)
    finals = {k: v[-1] for k, v in earlier.items()}
    mean = sum(finals.values()) / len(finals) if finals else 0
    top = max(finals, key=finals.get) if finals else None
    return {
        "year": year, "week": week,
        "as_of": (date(year, 1, 1) + timedelta(days=7 * week - 1)).isoformat(),
        "label": _label(year, week),
        "area_ha": total,
        "mean_ha": round(mean, 1) if mean else None,
        "multiple": round(total / mean, 2) if mean else None,
        "rank": 1 + sum(v > total for v in finals.values()),
        "of": len(finals) + 1,
        "record": {"label": top, "area_ha": finals[top]} if top else None,
        "axis": [list(a) for a in axis],
        "weekly": weekly,
        "cumulative": _running(weekly),
        "earlier": earlier,
    }


if __name__ == "__main__":
    import sys
    for code in sys.argv[1:] or ["BOL"]:
        r = rolling(code)
        if r is None:
            print(code, "no mapped area")
            continue
        print(f"{code} {r['label']} to week {r['week']}: "
              f"{r['area_ha']:,} ha, {r['multiple']}x, rank {r['rank']} of "
              f"{r['of']}, record {r['record']}")
