"""Build "A river in the sky", the California flood explainer (floods/CALIFORNIA_BRIEF.md).

Same skeleton as "How a flood is made": one big word and one question a chapter, one stage an idea. Kristjan,
31 December 2026: "a good visualisation with educational side of how the warm seas generate the prerequisite for
a flood / rains", and "how bad is it, compare to historical". Dark is what happened, white is forecast.

Words: copy/california_explainer.md, the Editor's. Data: FLO's floods/data/explainer_california_*.json.
Run:  .venv/bin/python design/make_california_explainer.py --preview
      .venv/bin/python design/make_california_explainer.py            (publish: after FLO's sign-off and Kristjan's yes)
"""
import base64
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import tokens as T                                                # noqa: E402
from run_brief import (ANALYTICS_SNIPPET, SITE_MASTHEAD_CSS,      # noqa: E402
                       SITE_NAME, h, site_masthead)
from templates.page_head import head_meta                         # noqa: E402
from templates.subscribe_band import band as sub_band, css as sub_css  # noqa: E402

SLUG = "floods/a-river-in-the-sky"
JS = ROOT / "design" / "explainer_ca"
CITIES = ["San Jose", "San Diego", "Los Angeles downtown", "San Francisco downtown"]      # FLO: San Jose leads
CA = [[228, 42], [240, 42], [240, 39], [245.4, 35], [245.8, 34.3], [245.3, 32.7], [242.9, 32.5], [228, 32.5]]
STEPS = [("2026-12-27T00:00Z", 0, 200, .6), ("2026-12-29T12:00Z", 0, 224, .6), ("2026-12-30T00:00Z", 1, 236, .9), ("2027-01-01T18:00Z", 1, 236, .5)]
RIVER = ["river-1", "river-3", "river-4", "river-6"]
# Kristjan, 31 December: "show concretely how this year the sea is abnormal with heat and how this is the foundation of the flood".
# Then, of a plot of dots: "this is very confusing, even I do not understand this". So one bar a year, in order.
SCREENS = ["bath-p", "sea-h", "sea-p", "sea-california", "sea-elnino", "thermo-h", "thermo-p", "glass-h", "glass-p", "river-h", "river-p", "river-sea", "lift-h", "lift-p",
           "mirror-h", "mirror-p", "mirror-ridge", "sponge-h", "sponge-p", "sponge-forecast"]
SLOTS = ["headline", "standfirst", "ask-rain", "rain-1", "ask-next", "next-1", "ground-3", "next-2", "next-3", "ask-elnino", "elnino-1", "elnino-2",
         "src-pictures", "src-sea", "src-river", "src-rain", "src-risk"] + SCREENS


def load(name):
    return json.loads((ROOT / "floods/data" / f"explainer_california_{name}.json").read_text())


def words():
    s = (ROOT / "copy/california_explainer.md").read_text()
    w = {k: " ".join(v.split()) for k, v in re.findall(r"^## (\S+)\n(.*?)(?=^## |\Z)", s, re.M | re.S)}
    missing = set(SLOTS) - {k for k, v in w.items() if v}
    assert not missing, missing
    return w


def prose(s):
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", h(s).replace("&#x27;", "'"))


def stamp(t):
    d = datetime.fromisoformat(t[:16].replace(" ", "T"))
    return f"{d.day} {d:%B, %H:%M} UTC"


def b64(a):
    return base64.b64encode(a.astype("u1").tobytes()).decode()


def outlines():
    """The land the El Nino map already draws, tenths of a degree, around the North Pacific."""
    m = (ROOT / "docs/elnino/index.html").read_text()
    out = []
    for r in json.JSONDecoder().raw_decode(m[m.index('"world":') + 8:])[0]:
        o = np.array(r, float).reshape(-1, 2).cumsum(0) / 10
        x, y = o[:, 0], o[:, 1]
        if x.max() - x.min() > 300:
            continue
        x = x + 360 if x.mean() < 0 else x
        if x.max() < 150 or x.min() > 286 or y.max() < -20 or y.min() > 62:
            continue
        out.append(np.round(np.c_[x, y], 1).ravel().tolist())
    return out


def river(land):
    d, s = load("river"), load("sea")
    F, times = d["frames"], [f["time"] for f in d["frames"]]
    n, now = len(F), max(i for i, f in enumerate(F) if f["kind"] == "analysis")
    enc = lambda a: np.clip(np.round((np.sign(a) * np.sqrt(np.abs(a) / 1800) * .5 + .5) * 255), 0, 255)
    uv = np.stack([np.stack([enc(np.array(f[k], float)) for k in "uv"], -1) for f in F])
    ivt = np.stack([np.clip(np.round(np.sqrt(np.array(f["ivt"], float) / 1800) * 255), 0, 255) for f in F])
    assert uv.shape == (n, 51, 96, 2) and ivt.shape == (n, 101, 191)
    A = np.array([[np.nan if v is None else v for v in q] for q in s["anom_c"]], float)[::-1]     # north first
    # the coast's blank cells take their nearest sea, so that colour runs up to the land drawn over it
    for _ in range(3):
        P = np.pad(A, 1, constant_values=np.nan)
        nb = np.stack([P[1 + i:P.shape[0] - 1 + i, 1 + j:P.shape[1] - 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)])
        ok = np.isfinite(nb).any(0) & ~np.isfinite(A)
        A[ok] = np.nanmean(nb[:, ok], axis=0)
    sst = np.where(np.isfinite(A), np.clip(np.round(A * 20 + 128), 1, 255), 0)
    names = ["Eureka", "Near San Francisco", "Monterey", "Point Conception", "Los Angeles", "San Diego"]    # FLO's
    coast = [dict(name=nm, lat=float(k.split("N")[0]), lon=360 - float(k.split()[1][:-1]), v=[f["coast_ivt"][k] for f in F])
             for nm, k in zip(names, F[0]["coast_ivt"])]
    return dict(times=times, now=now, uv=b64(uv), ivt=b64(ivt), flow=[f["flow_130w_m3s"] for f in F], land=land,
                cal=[v for p in CA for v in p], coast=coast, sst=dict(v=b64(sst), w=A.shape[1], h=A.shape[0], lat0=s["lat"][0] - .25,
                lat1=s["lat"][-1] + .25, lon0=s["lon"][0] - .25, lon1=s["lon"][-1] + .25),
                steps=[dict(t=times.index(t), z=z, lon=lo, sst=a) for t, z, lo, a in STEPS]), d["forecast_run_utc"]


def mountains():
    G = {g["name"]: g for g in load("mountains")["transects"]["Santa Cruz to San Jose"]}
    use = [("SANTA CRUZ 0.9 WNW", 1.1), ("LIVE OAK 1.3 WNW", 2.2), ("SOQUEL 0.8 NE", 3.9), ("BEN LOMOND NO. 4", 7.9),
           ("LOS GATOS 9.6 SSE", 11.4), ("LOS GATOS 5.4 SSW", 13.7), ("SARATOGA 0.5 N", 21.3),
           ("SAN JOSE 6.2 W", 25.0), ("SAN JOSE", 28.2)]                          # miles inland, on the line to San Jose
    rain = [[x, G[n]["in"]] for n, x in use]
    ground = [[0, 0]] + [[x, G[n]["elev_ft"]] for n, x in use] + [[32, 15]]
    m = lambda n, x, name, step: dict(mi=x, name=name, step=step, **{"in": G[n]["in"]})
    return dict(ground=ground, rain=rain, marks=[m("SANTA CRUZ 0.9 WNW", 1.1, "Santa Cruz", 0), m("LOS GATOS 5.4 SSW", 13.7, "Above Los Gatos", 1),
                                                 m("SAN JOSE", 28.2, "San Jose", 1)])


def years():
    out = {}
    for n in CITIES:
        s = load("rain")["stations"][n]
        o = s["outlook"]
        now = s["cumulative_in"]["2026"]
        now = now[:next((i for i, v in enumerate(now) if v is None), len(now))]
        nd = len(now) + len(o["added_in_p10_p50_p90"])
        L = {y: v[:nd] for y, v in s["cumulative_in"].items() if y != "2026" and None not in v[:nd]}
        k = 4
        med = [round(float(np.median([v[i] for v in L.values()])) * 100) for i in range(0, nd, k)]
        top = max(L, key=lambda y: L[y][-1])
        out[n] = dict(now=now, step=k, days=nd, lines={y: [round(x * 100) for x in v[::k]] for y, v in L.items()}, median=med,
                      top=[int(top)], fc=[[round(now[-1] + a, 2) for a in q] for q in o["added_in_p10_p50_p90"]],
                      rank_now=s["rank"], of=s["years"], times=s["times_median"], rank_end=o["rank_by_end_p10_p50_p90"], since=s["first_year"])
        assert abs(now[-1] - s["since_1_oct_in"]) < .02 and abs(out[n]["fc"][-1][1] - o["season_total_by_end_p10_p50_p90"][1]) < .06, n
    return out


def nino():
    s = load("rain")["stations"]["Los Angeles downtown"]
    w = s["whole_winter"]
    # every strong El Nino on the tracker's own list, so that none is left out: FLO, "eight of nine"
    E = [r.split(",") for r in (ROOT / "data/enso_events.csv").read_text().splitlines() if r[:1].isdigit()]
    E = {r[0]: s["cumulative_in"][r[0]][-1] for r in E if r[2] == "el_nino" and r[7] in ("strong", "very_strong") and r[0] != "2026"}
    assert all(abs(E[y] - v) < .02 for y, v in list(w["strong_el_nino"].items())) and len(E) == 9, E
    N, mx = w["median_in"], 32
    return ('<div class="dice" role="img" aria-label="Whole-winter rain in Los Angeles in nine strong El Ninos, against a normal of %.1f inches">' % N
            + "".join(f'<div class="{"lo" if v < N else ""}"><b>{v:.0f} in</b><i style="height:{v / mx * 100:.1f}%"></i><span><em>{y[:2]}</em>{y[2:]}-{str(int(y) + 1)[2:]}</span></div>'
                      for y, v in E.items())
            + f'<p style="bottom:calc(30px + (100% - 62px)*{N / mx:.4f})"></p></div><p class="dk"><i></i>Normal, {N:.1f} inches</p>')


def friday(land):
    x0, x1, y0, y1 = -122.3, -114.0, 31.9, 36.1
    k = math.cos(math.radians(34))
    W, H = 1000, round(1000 * (y1 - y0) / ((x1 - x0) * k))
    P = lambda lo, la: f"{(lo - x0) / (x1 - x0) * W:.1f},{(y1 - la) / (y1 - y0) * H:.1f}"
    path = lambda ring: "M" + "L".join(P(*p) for p in ring) + "Z"
    L = "".join(path([(a[i] - 360, a[i + 1]) for i in range(0, len(a), 2)]) for a in land if max(a[::2]) > 236)
    d = load("friday")["outlook"]["day2"]
    lv = "".join(f'<path class="{a["level"].split()[0].lower()}" d="{"".join(path(q[0]) for q in a["polygons"] if len(q[0]) > 5)}"/>'
                 for a in d["areas"] if a["level"].split()[0] in ("Slight", "Moderate", "High"))
    towns = "".join(f'<g><circle cx="{P(lo, la).split(",")[0]}" cy="{P(lo, la).split(",")[1]}" r="5"/><text x="{float(P(lo, la).split(",")[0]) + dx}" y="{float(P(lo, la).split(",")[1]) + dy}" text-anchor="{an}" class="{"on" if n != "Santa Barbara" else ""}">{n}</text></g>'
                    for n, lo, la, dx, dy, an in (("Los Angeles", -118.24, 34.05, 12, 6, "start"), ("San Diego", -117.16, 32.72, 12, 6, "start"), ("Santa Barbara", -119.70, 34.42, -4, -14, "middle")))
    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="NOAA flood risk for Friday 1 January: High from Santa Barbara to San Diego.">'
            f'<defs><clipPath id="ld"><path d="{L}"/></clipPath></defs><path class="ld" d="{L}"/><g clip-path="url(#ld)">{lv}</g>{towns}</svg>'), d


def page(w):
    """Kristjan, 31 December 2026, of the story told in objects: "it is very good in visual storytelling, the same rhythm". So the
    seven objects carry the why, and after them come the three charts he liked: past winters, Friday's risk, El Nino winters."""
    land = outlines()
    R, run = river(land)
    sea = json.loads((JS / "coast_by_year.json").read_text())
    fig, d2 = friday(land)
    S = JS / "story"
    data = "const " + ",".join(f"{k}={json.dumps(v, separators=(',', ':'))}" for k, v in
                               (("DATA", R), ("SEA", dict(normal_c=sea["normal_c"], now_c=sea["now_c"], years=sea["by_year_anom_c"])), ("MT", mountains()), ("YR", years()))) + ";"
    js = ("const SCENES={}, SLIDER_H=118; let ACTIVE='';\n" + "\n".join((S / f"{n}.js").read_text() for n in ("gl", "bath", "pacific", "thermo", "tank", "ridge", "sponge", "main"))
          + "\n{ const INK='#0d1a24', font=(c,s,w)=>c.font=(w||400)+' '+s+'px Spectral,Georgia,serif', fit=cv=>{ const b=cv.parentElement.getBoundingClientRect(), d=Math.min(devicePixelRatio||1,2); cv.width=b.width*d; cv.height=b.height*d; const c=cv.getContext('2d'); c.setTransform(d,0,0,d,0,0); return [c,b.width,b.height]; };\n"
          + (JS / "years.js").read_text() + "}")
    title = w["headline"]
    story = re.sub(r"\{([a-z-]+)\}", lambda m: prose(w[m[1]]), (S / "story.html").read_text())
    small = "".join(f'<p class="src">{prose(w[k])}</p>' for k in SLOTS if k.startswith("src-")).replace("{risk_issued}", stamp(d2["issued_utc"]))
    assert "{" not in story + small
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{h(title)} | {SITE_NAME}</title>
{head_meta(title=f"{title} | {SITE_NAME}", description=w["standfirst"].replace("*", ""), path=f"/{SLUG}/", og_image=f"https://thelongswell.com/{SLUG}/card.jpg")}
<style>
{T.font_faces_css("../../fonts/")}
:root {{
{T.css_variables()}
}}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{
{T.css_variables(dark=True)}
}} }}
:root[data-theme="dark"] {{
{T.css_variables(dark=True)}
}}
{SITE_MASTHEAD_CSS}
{(JS / "page.css").read_text()}
{(S / "story.css").read_text()}
{sub_css()}
</style>
</head>
<body>
<div class="mast-over">{site_masthead("../../", active="flood")}</div>
<main>
{story}
<div id="after">
<div class="col"><h2 class="ask">{prose(w["ask-rain"])}</h2><p class="lead">{prose(w["rain-1"])}</p></div>
<section class="years" id="years"><div class="cities"></div><p class="yb"></p><p class="ys"></p><div class="plot"><canvas role="img"></canvas></div><p class="yk"><span><i class="w"></i>This winter</span><span><i class="f"></i>Forecast</span><span><i class="n"></i>Normal</span><span><i class="t"></i>x</span></p><p class="yf"></p></section>
<div class="col"><h2 class="ask">{prose(w["ask-next"])}</h2><p class="lead">{prose(w["next-1"])}</p></div>
<div class="fri">{fig}<div class="fk"><span><i class="high"></i>Highest flood risk</span><span><i class="moderate"></i>Moderate</span><span><i class="slight"></i>Slight</span></div></div>
<div class="col"><p class="lead" style="padding-top:22px">{prose(w["ground-3"])}</p><p class="lead">{prose(w["next-2"])}</p><p class="lead">{prose(w["next-3"])}</p>
<h2 class="ask">{prose(w["ask-elnino"])}</h2><p class="lead">{prose(w["elnino-1"])}</p><p class="lead">{prose(w["elnino-2"])}</p>{nino()}
<div style="padding-top:9vh">{small}</div>
{sub_band()}</div>
</div>
</main>
<script>{data}
{js}</script>
{ANALYTICS_SNIPPET}
</body>
</html>
"""


def main():
    preview = "--preview" in sys.argv
    w = words()
    html = page(w)
    assert chr(8212) not in html
    out = Path("/tmp/el_nino_preview") / SLUG if preview else ROOT / "docs" / SLUG
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(html)
    (out / "card.jpg").write_bytes((JS / "card.jpg").read_bytes())      # made by design/california_clip.py <out> card
    print("wrote", out, len(html) // 1024, "KB")


if __name__ == "__main__":
    main()
