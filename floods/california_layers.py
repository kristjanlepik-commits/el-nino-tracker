"""The other layers of the California explainer: sea, ground, burn scars, mountains, NOAA's flood risk.

Run:  .venv/bin/python floods/california_layers.py sea|ground|burn|mountains|risk
Each writes floods/data/explainer_california_<name>.json, so one failing never blanks another.
"""
import concurrent.futures as cf
import datetime as dt
import json
import os
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, ".era5_cache")
LOCK = threading.Lock()


def get(u, data=None, tries=4):
    for k in range(tries):
        try:
            h = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"}
            return urllib.request.urlopen(urllib.request.Request(u, data=data, headers=h), timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code == 404 or k == tries - 1:
                raise
        except Exception:
            if k == tries - 1:
                raise


def save(name, d):
    f = os.path.join(HERE, "data", f"explainer_california_{name}.json")
    json.dump(d, open(f, "w"), separators=(",", ":"))
    print("wrote", os.path.basename(f), os.path.getsize(f) // 1024, "KB")


def _oisst(day):
    """NOAA OISST v2.1 for one day, Pacific 20S-60N, cached. Falls back to the preliminary file."""
    import netCDF4
    f = os.path.join(CACHE, f"oisst_wide_{day:%Y%m%d}.npz")
    if not os.path.exists(f):
        b = f"https://www.ncei.noaa.gov/data/sea-surface-temperature-optimum-interpolation/v2.1/access/avhrr/{day:%Y%m}/oisst-avhrr-v02r01.{day:%Y%m%d}"
        try:
            raw = get(b + ".nc")
        except urllib.error.HTTPError:
            raw = get(b + "_preliminary.nc")
        with LOCK:                                    # netCDF4 is not thread-safe: it segfaulted here
            d = netCDF4.Dataset("m", memory=raw)
            la, lo = np.array(d["lat"][:]), np.array(d["lon"][:])
            i = (la >= -20) & (la <= 60); j = (lo >= 120) & (lo <= 285)
            a = np.ma.filled(d["sst"][0, 0].astype(float), np.nan)[np.ix_(i, j)]
            d.close()
        np.savez_compressed(f + ".part.npz", sst=a.astype("f4"), lat=la[i], lon=lo[j])
        os.replace(f + ".part.npz", f)
    return np.load(f)


def sea():
    # Declared first: box 30-42N, 130-117W; mean of 24 to 28 December, every year since 1981.
    yrs = list(range(1981, 2027)); days = [24, 26, 28]
    with cf.ThreadPoolExecutor(8) as ex:
        R = dict(zip([(y, d) for y in yrs for d in days], ex.map(lambda x: _oisst(dt.date(x[0], 12, x[1])), [(y, d) for y in yrs for d in days])))
    la, lo = R[(2026, 28)]["lat"], R[(2026, 28)]["lon"]
    F = {y: np.mean([R[(y, d)]["sst"] for d in days], axis=0) for y in yrs}
    base = np.mean([F[y] for y in range(1991, 2021)], axis=0)
    box = ((la >= 30) & (la <= 42))[:, None] & ((lo >= 230) & (lo <= 243))[None, :] & np.isfinite(base)
    w = np.cos(np.radians(la))[:, None] * np.ones(base.shape)
    m = {y: float((F[y][box] * w[box]).sum() / w[box].sum()) for y in yrs}
    n = float(np.mean([m[y] for y in range(1991, 2021)])); o = sorted(m, key=m.get, reverse=True)
    an = F[2026] - base
    c = lambda a: [[None if not np.isfinite(z) else round(float(z), 1) for z in r] for r in a[::2, ::2]]
    save("sea", {"source": "NOAA OISST v2.1, mean of 24, 26 and 28 December; 2026 preliminary; normal is 1991-2020",
                 "box": "sea off California, 30-42N, 130-117W", "mean_c_2026": round(m[2026], 2), "normal_c": round(n, 2),
                 "above_normal_c": round(m[2026] - n, 2), "above_normal_f": round(1.8 * (m[2026] - n), 1),
                 "rank": o.index(2026) + 1, "of": len(o), "first_year": 1981, "warmest": [[y, round(m[y] - n, 2)] for y in o[:5]],
                 "by_year_anom_c": {y: round(m[y] - n, 2) for y in yrs}, "lat": [float(x) for x in la[::2]], "lon": [float(x) for x in lo[::2]],
                 "anom_c": c(an), "temp_c_2026": c(F[2026]), "temp_c_normal": c(base), "area_ranks": _ranks(la, lo, F),
                 **_under_river(la, lo, F[2026], an)})
    print("sea box", round(m[2026] - n, 2), "C, rank", o.index(2026) + 1, "of", len(o), [(y, round(m[y] - n, 2)) for y in o[:4]])


def _ranks(la, lo, F):
    """The coast box was chosen after seeing the map (31 Dec); the wide box in sea() was declared first."""
    w = np.cos(np.radians(la))[:, None] * np.ones(F[2026].shape); out = {}
    for k, (s, n, a, b) in {"coast 32-38N 124-117W": (32, 38, 236, 243), "Nino3.4": (-5, 5, 190, 240)}.items():
        M = ((la >= s) & (la <= n))[:, None] & ((lo >= a) & (lo <= b))[None, :] & np.isfinite(F[2026])
        m = {y: float((F[y][M] * w[M]).sum() / w[M].sum()) for y in F}
        nrm = np.mean([m[y] for y in range(1991, 2021)]); o = sorted(m, key=m.get, reverse=True)
        out[k] = {"rank": o.index(2026) + 1, "of": len(o), "first_year": min(F), "top": [[y, round(float(m[y] - nrm), 2)] for y in o[:4]],
                  "normal_c": round(float(nrm), 2), "by_year_anom_c": {y: round(float(m[y] - nrm), 2) for y in sorted(m)}}
    return out


def _under_river(la, lo, now, an):
    """What the sea was like beneath the river itself, not only at the coast."""
    r = json.load(open(os.path.join(HERE, "data", "explainer_california_river.json")))
    rl, rn = np.array(r["lat"]), np.array(r["lon"])
    I = np.array(next(f for f in r["frames"] if f["time"] == "2026-12-29T12:00Z")["ivt"], float)
    G = np.zeros(an.shape)
    ok = np.ix_((la >= rl.min()) & (la <= rl.max()), (lo >= rn.min()) & (lo <= rn.max()))
    ii = [int(np.argmin(abs(rl - x))) for x in la[(la >= rl.min()) & (la <= rl.max())]]
    jj = [int(np.argmin(abs(rn - x))) for x in lo[(lo >= rn.min()) & (lo <= rn.max())]]
    G[ok] = I[np.ix_(ii, jj)]
    w = np.cos(np.radians(la))[:, None] * np.ones(an.shape)
    f = lambda M, z: round(float((z[M] * w[M]).sum() / w[M].sum()), 2)
    fin = np.isfinite(an)
    box = lambda s, n, a, b: ((la >= s) & (la <= n))[:, None] & ((lo >= a) & (lo <= b))[None, :] & fin
    out = {}
    for k, M in {"under the river, 29 Dec 12 UTC, 400+ transport, east of 165W": (G >= 400) & (lo >= 195)[None, :] & (la <= 42)[:, None] & fin,
                 "within about 6 degrees of the California coast, 32-38N": box(32, 38, 236, 243),
                 "El Nino belt, 5S-5N 170-120W (Nino 3.4)": box(-5, 5, 190, 240),
                 "eastern equatorial Pacific, 5S-5N 150-90W": box(-5, 5, 210, 270)}.items():
        out[k] = {"temp_c": f(M, now), "anom_c": f(M, an), "warmest_spot_anom_c": round(float(an[M].max()), 1)}
        print(k, out[k])
    return {"areas": out}


def ground():
    import cdsapi
    import netCDF4
    f = os.path.join(CACHE, "ca_swvl1_dec21_25_1991_2026.nc")
    if not os.path.exists(f):
        cdsapi.Client(quiet=True, progress=False).retrieve("reanalysis-era5-single-levels", {
            "product_type": ["reanalysis"], "variable": ["volumetric_soil_water_layer_1"], "year": [str(y) for y in range(1991, 2027)],
            "month": ["12"], "day": ["21", "22", "23", "24", "25"], "time": ["00:00"], "area": [42, -125, 32, -114],
            "data_format": "netcdf", "download_format": "unarchived"}, f + ".part")
        os.replace(f + ".part", f)
    d = netCDF4.Dataset(f); s = np.ma.filled(d["swvl1"][:].astype(float), np.nan)
    T = [dt.datetime(1970, 1, 1) + dt.timedelta(seconds=int(x)) for x in d["valid_time"][:]]
    la, lo = np.array(d["latitude"][:]), np.array(d["longitude"][:]); d.close()
    n26 = sum(t.year == 2026 for t in T)
    assert n26 >= 3, f"only {n26} days of 2026"
    Y = {y: np.mean([s[k] for k, t in enumerate(T) if t.year == y and t.day <= 20 + n26], axis=0) for y in range(1991, 2027)}
    base = np.mean([Y[y] for y in range(1991, 2021)], axis=0); land = np.isfinite(base) & (base > 0.02)
    areas = {"Los Angeles basin": (33.7, 34.3, -118.6, -117.4), "San Diego County": (32.6, 33.4, -117.3, -116.6),
             "Santa Barbara and Ventura": (34.2, 34.8, -120.2, -118.8), "San Francisco Bay Area": (37.2, 38.3, -122.8, -121.6),
             "Santa Cruz and Monterey": (36.2, 37.2, -122.1, -121.2), "Sacramento Valley": (38.3, 39.6, -122.2, -121.2)}
    out = {}
    for k, (a, b, c, e) in areas.items():
        m = ((la >= a) & (la <= b))[:, None] & ((lo >= c) & (lo <= e))[None, :] & land
        v = {y: float(Y[y][m].mean()) for y in Y}; n = np.mean([v[y] for y in range(1991, 2021)])
        out[k] = {"pct_vs_normal": round(100 * (v[2026] / n - 1), 1), "wettest_rank": 1 + sum(z > v[2026] for z in v.values()), "of": len(v), "cells": int(m.sum())}
    save("ground", {"what": f"ERA5 topsoil (0-7 cm), 21 to {20 + n26} December, the days BEFORE the storm of 29 December; rank 1 = wettest since 1991; 2026 preliminary",
                    "areas": out, "lat": la.tolist(), "lon": lo.tolist(),
                    "pct_vs_normal": [[None if not land[i, j] else int(round(100 * (Y[2026][i, j] / base[i, j] - 1))) for j in range(len(lo))] for i in range(len(la))]})
    print("ground to", 20 + n26, {k: (v["pct_vs_normal"], v["wettest_rank"]) for k, v in out.items()})


def burn():
    """2025 and 2026 fire perimeters over 1,000 acres in California, from the interagency (WFIGS) record."""
    B = "https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/%s/FeatureServer/0/query?"
    q = {"where": "attr_POOState='US-CA' AND attr_IncidentSize>1000 AND attr_FireDiscoveryDateTime>=DATE '2025-01-01'",
         "outFields": "poly_IncidentName,attr_IncidentSize,attr_FireDiscoveryDateTime,attr_POOCounty", "geometryPrecision": "3",
         "maxAllowableOffset": "0.004", "outSR": "4326", "f": "geojson", "resultRecordCount": "1000"}
    d = json.loads(get(B % "WFIGS_Interagency_Perimeters" + urllib.parse.urlencode(q)))
    if "features" not in d:
        raise SystemExit(str(d)[:300])
    seen = {}
    for x in d["features"]:
        p = x["properties"]; when = dt.datetime.utcfromtimestamp(p["attr_FireDiscoveryDateTime"] / 1000)
        k = (p["poly_IncidentName"].strip().title(), when.year)
        if x["geometry"] and (k not in seen or p["attr_IncidentSize"] > seen[k]["acres"]):
            seen[k] = {"name": k[0], "year": k[1], "month": when.month, "acres": round(p["attr_IncidentSize"]), "county": p["attr_POOCounty"], "geometry": x["geometry"]}
    L = sorted(seen.values(), key=lambda z: -z["acres"])
    save("burn_scars", {"source": "National Interagency Fire Center, WFIGS perimeters, fires of 2025 and 2026 over 1,000 acres, simplified",
                        "truncated": bool(d.get("properties", {}).get("exceededTransferLimit")), "fires": L})
    so = {"Los Angeles", "Ventura", "Santa Barbara", "Orange", "Riverside", "San Bernardino", "San Diego"}
    print(len(L), "fires; south:", [(z["name"], z["year"], z["acres"], z["county"]) for z in L if z["county"] in so][:14])


def mountains():
    """Coast against mountain gauges on the same days. Pairs declared before looking."""
    # All reporting gauges with complete 28-30 Dec data in two boxes, with elevation; ranked by nothing.
    out = {}
    for nm, bb in {"Los Angeles coast to San Gabriel and San Bernardino Mountains": "-118.6,33.7,-116.8,34.4",
                   "Santa Cruz to San Jose": "-122.3,36.9,-121.6,37.5"}.items():
        R = json.loads(get("https://data.rcc-acis.org/MultiStnData", json.dumps({"bbox": bb, "sdate": "2026-12-28", "edate": "2026-12-30",
                       "elems": [{"name": "pcpn"}], "meta": ["name", "elev", "ll"]}).encode()))["data"]
        S = []
        for r in R:
            v = [z[0] for z in r["data"]]
            if any(z in ("M", "S", "") or "A" in z for z in v) or "elev" not in r["meta"]:
                continue
            x = [0.0 if z == "T" else float(z) for z in v]
            S.append({"name": r["meta"]["name"], "elev_ft": r["meta"]["elev"], "lon": r["meta"]["ll"][0], "lat": r["meta"]["ll"][1], "in": round(sum(x), 2)})
        S.sort(key=lambda z: z["elev_ft"]); out[nm] = S
        lo = [z["in"] for z in S if z["elev_ft"] < 500]; hi = [z["in"] for z in S if z["elev_ft"] > 1500]
        print(nm, len(S), "gauges | below 500 ft median", np.median(lo) if lo else None, len(lo), "| above 1500 ft", np.median(hi) if hi else None, len(hi), "| top", sorted(S, key=lambda z: -z["in"])[:3])
    save("mountains", {"source": "NOAA ACIS daily gauges, 28 to 30 December 2026, inches, preliminary; volunteer gauges read in the morning, airports at midnight", "transects": out})


def risk(days=(1, 2, 3), name="friday", note="High is the top of four levels. Replace with measured rain on 2 January."):
    out = {}
    for k in days:
        d = json.loads(get(f"https://www.wpc.ncep.noaa.gov/exper/eromap/geojson/Day{k}_Latest.geojson"))
        r = lambda g: [[[[round(a, 2), round(b, 2)] for a, b, *_ in ring] for ring in poly] for poly in (g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]])]
        out[f"day{k}"] = {"valid": d["features"][0]["properties"]["VALID_TIME"], "issued_utc": d["features"][0]["properties"]["ISSUE_TIME"],
                          "areas": [{"level": f["properties"]["OUTLOOK"], "polygons": r(f["geometry"])} for f in d["features"]]}
    save(name, {"source": "NOAA Weather Prediction Center, Excessive Rainfall Outlook. NOAA's forecast, not ours", "outlook": out,
                    "note": note})
    print({k: (v["valid"], v["issued_utc"], [a["level"] for a in v["areas"]]) for k, v in out.items()})


def north():
    """5 and 6 January, northern California. Saved apart from "friday", which the live page is still drawn from."""
    risk((3, 4, 5), "north", "Moderate is level 3 of 4: at least a 40% chance of rain heavy enough for flash floods within 25 miles of a point. "
         "The discussion issued with it expects 3 to 8 inches in the 24 hours from 4 a.m. on Tuesday 5 January, Pacific time. "
         "Replace with measured rain on 6 January.")


if __name__ == "__main__":
    {"sea": sea, "ground": ground, "burn": burn, "mountains": mountains, "risk": risk, "north": north}[sys.argv[1]]()
