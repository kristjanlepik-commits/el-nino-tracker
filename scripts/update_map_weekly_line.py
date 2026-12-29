#!/usr/bin/env python3
"""Put the newest issue's date and Nino 3.4 figure into the map at /elnino/.

    python3 scripts/update_map_weekly_line.py

The map is an approved snapshot (D-408). Only the text inside two tags in
its static HTML may change; every other byte stays:

    <time id="weekof" datetime="2026-12-28">28 December</time>
    <b id="nino34">3.6</b>

The words and the unit around them are the page's own, and they say "above
normal", so a figure at or below zero is refused. The figure is the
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


def tag(attr):
    return re.compile(r'(<(\w+)\b[^>]*\sid="%s"[^>]*>)([^<]*)(</\2>)' % attr)


def updated(html, issue, nino34):
    """The page with both values set, or ValueError saying why not."""
    d = dt.date.fromisoformat(issue)
    if not isinstance(nino34, (int, float)):
        raise ValueError(f"the {issue} snapshot has no Nino 3.4 figure")
    if round(nino34, 1) <= 0:
        raise ValueError(f"Nino 3.4 is {nino34:+.1f}, and the line says above normal")
    for attr, text in (("weekof", f"{d.day} {d:%B}"),
                       ("nino34", f"{nino34:.1f}")):
        n = len(tag(attr).findall(html))
        if n != 1 or html.count(f'id="{attr}"') != 1:
            raise ValueError(f"expected one #{attr} tag, found {n}")

        def put(m, attr=attr, text=text):
            opening = m.group(1)
            if attr == "weekof":
                old = re.search(r'datetime="([^"]*)"', opening)
                if not old:
                    raise ValueError("the date tag has no datetime attribute")
                if old.group(1) > issue:
                    raise ValueError(f"the page already names {old.group(1)}, "
                                     f"newer than issue {issue}")
                opening = opening.replace(old.group(0), f'datetime="{issue}"')
            return opening + text + m.group(4)
        html = tag(attr).sub(put, html)
    return html


def main():
    try:
        issue = max(p.parent.name for p in
                    (ROOT / "docs" / "briefs").glob("20*/index.html"))
        snap = json.loads((ROOT / "snapshots" / f"{issue}.json").read_text())
        nino34 = (snap.get("physical_state") or {}).get("nino34_weekly_traditional")
        old = PAGE.read_bytes().decode("utf-8")
        new = updated(old, issue, nino34)
    except Exception as exc:
        print(f"WARNING: /elnino/ map line not updated: {exc}")
        return 0
    if new == old:
        print(f"map weekly line already at {issue}")
        return 0
    tmp = PAGE.with_suffix(".tmp")
    tmp.write_bytes(new.encode("utf-8"))
    os.replace(tmp, PAGE)
    print(f"map weekly line set to {issue}, {nino34:+.1f} C")
    return 0


if __name__ == "__main__":
    sys.exit(main())
