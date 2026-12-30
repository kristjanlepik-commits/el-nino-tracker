#!/usr/bin/env python3
"""Put the newest issue's week and Nino 3.4 figure into the map at /elnino/.

    python3 scripts/update_map_weekly_line.py

The map is an approved snapshot (D-408). Only the text inside two tags in
its static HTML may change; every other byte stays:

    <time id="weekof" datetime="2026-12-23">23 December</time>
    <b id="nino34">3.6</b>

(data-weekly-issue and data-weekly-nino34 work too.) The line says "Week
of", so the date is the week NOAA measured, the snapshot's
physical_state.issued, not the report's Monday (editor, 2026-12-29). The words, sign and unit are the page's
own, and they say "above normal", so a figure at or below zero is refused. The figure is the
snapshot's nino34_weekly_traditional, the one the front page prints.
Runs in every publish_all, so it also repairs itself. If it cannot do the
job it writes nothing and prints a WARNING, which weekly_brief.yml turns
into an alert. It always exits 0: this line must not stop the issue.
"""
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "docs" / "elnino" / "index.html"


# Two spellings were agreed on 2026-12-29 and crossed; either works.
DATE = r'(?:id="weekof"|data-weekly-issue)'
FIGURE = r'(?:id="nino34"|data-weekly-nino34)'


def fill(html, what, marker, put):
    """html with put(match) in place of the one tag carrying the marker."""
    rx = re.compile(r"(<(\w+)\b[^>]*\s%s(?=[\s>])[^>]*>)([^<]*)(</\2>)" % marker)
    n = len(rx.findall(html))
    if n != 1 or len(re.findall(marker, html)) != 1:
        raise ValueError(f"expected one {what} tag, found {n}")
    return rx.sub(put, html)


def updated(html, issue, week, nino34):
    """The page with both values set, or ValueError saying why not."""
    if not week:
        raise ValueError(f"the {issue} snapshot has no measured week")
    d = dt.date.fromisoformat(week)
    if week > issue:
        raise ValueError(f"measured week {week} is after issue {issue}")
    if not isinstance(nino34, (int, float)):
        raise ValueError(f"the {issue} snapshot has no Nino 3.4 figure")
    if round(nino34, 1) <= 0:
        raise ValueError(f"Nino 3.4 is {nino34:+.1f}, and the line says above normal")

    def date(m):
        old = re.search(r'datetime="([^"]*)"', m.group(1))
        if not old:
            raise ValueError("the date tag has no datetime attribute")
        if old.group(1) > issue:
            raise ValueError(f"the page already names {old.group(1)}, "
                             f"newer than issue {issue}")
        return (m.group(1).replace(old.group(0), f'datetime="{week}"')
                + f"{d.day} {d:%B}" + m.group(4))

    def figure(m):
        # Only the digits: a sign or unit inside the tag is the page's own.
        text, n = re.subn(r"\d+\.\d", f"{nino34:.1f}", m.group(3))
        if n != 1:
            raise ValueError(f"the figure tag holds {m.group(3)!r}, not one number")
        return m.group(1) + text + m.group(4)

    return fill(fill(html, "date", DATE, date), "figure", FIGURE, figure)


def main():
    try:
        issue = max(p.parent.name for p in
                    (ROOT / "docs" / "briefs").glob("20*/index.html"))
        snap = json.loads((ROOT / "snapshots" / f"{issue}.json").read_text())
        state = snap.get("physical_state") or {}
        week, nino34 = state.get("issued"), state.get("nino34_weekly_traditional")
        old = PAGE.read_bytes().decode("utf-8")
        new = updated(old, issue, week, nino34)
    except Exception as exc:
        print(f"WARNING: /elnino/ map line not updated: {exc}")
        return 0
    if new == old:
        print(f"map weekly line already at the week of {week}")
        return 0
    tmp = PAGE.with_suffix(".tmp")
    tmp.write_bytes(new.encode("utf-8"))
    os.replace(tmp, PAGE)
    print(f"map weekly line set to the week of {week}, {nino34:+.1f} C")
    return 0


if __name__ == "__main__":
    sys.exit(main())
