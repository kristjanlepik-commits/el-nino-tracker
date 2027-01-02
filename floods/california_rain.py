"""California rain against its own history, short and long run, for the California explainer.

Declared before looking at the long-run ranks (31 Dec 2026): the stations and the spell lengths below.
Station rain: NOAA ACIS daily gauge data (preliminary for 2026). A spell is only counted when at least
90% of its days are reported. Ranks compare the wettest spell of each length since 1 October with the
wettest 1 October to end-of-data spell of every other year, so like is compared with like.
Outlook: ECMWF's 51-member ensemble via Open-Meteo, 15 days, added to what has already fallen;
it starts the day after each gauge's last reading. It is
ECMWF's forecast, not ours, at a model grid point, so it is scaled by how that model compared with this
gauge since 1 October.

Run:  .venv/bin/python floods/california_rain.py
"""
import concurrent.futures as cf
import datetime as dt
import json
import sys
import os
import urllib.request

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "explainer_california_rain.json")
STATIONS = {  # name: (ACIS id, lat, lon)
    "Los Angeles downtown": ("CQT", 34.05, -118.24), "Los Angeles airport": ("LAXthr 9", 33.94, -118.39),
    "San Diego": ("SANthr 9", 32.73, -117.17), "Santa Barbara airport": ("SBA", 34.43, -119.84),
    "San Francisco downtown": ("USW00023272 6", 37.77, -122.43), "San Francisco airport": ("SFOthr 9", 37.62, -122.37),
    "San Jose": ("SJCthr 9", 37.36, -121.93), "Sacramento": ("SACthr 9", 38.51, -121.50),
    "Fresno": ("FATthr 9", 36.78, -119.72), "Redding": ("RDDthr 9", 40.51, -122.30), "Eureka": ("EKAthr 9", 40.81, -124.16)}
SPELLS = [1, 3, 7, 14, 21, 30]
STRONG = [1957, 1965, 1972, 1982, 1991, 1997, 2009, 2015, 2023]     # strong and very strong in data/enso_events.csv, by starting year


def post(sid):
    b = json.dumps({"sid": sid, "sdate": "1849-01-01", "edate": dt.date.today().isoformat(),
                    "elems": [{"name": "pcpn"}], "meta": ["name"]}).encode()
    for k in range(4):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(
                "https://data.rcc-acis.org/StnData", data=b, headers={"Content-Type": "application/json"}), timeout=60))
        except Exception:
            if k == 3:
                raise


def num(z):
    if z == "T":
        return 0.0
    return np.nan if z in ("M", "", "S") or "A" in z else float(z)


def station(item):
    name, (sid, la, lo) = item
    d = post(sid)
    if "data" not in d:
        return name, {"error": str(d)[:100]}
    day = {dt.date.fromisoformat(a): num(b) for a, b in d["data"]}
    last = max(k for k, v in day.items() if v == v)
    seas = {}
    for y in range(min(day).year, 2027):
        a = dt.date(y, 10, 1)
        x = np.array([day.get(a + dt.timedelta(i), np.nan) for i in range(273)])     # to 30 June
        seas[y] = x
    n = (last - dt.date(2026, 10, 1)).days + 1
    ok = {y: x for y, x in seas.items() if np.isfinite(x[:n]).mean() >= 0.9}
    tot = {y: float(np.nansum(x[:n])) for y, x in ok.items()}
    order = sorted(tot, key=tot.get, reverse=True)
    med = float(np.median([v for y, v in tot.items() if y != 2026]))
    out = {"acis_name": d["meta"]["name"], "lat": la, "lon": lo, "last_day": last.isoformat(), "years": len(tot),
           "wettest_days": [[round(v, 2), k.isoformat()] for k, v in sorted(((k, v) for k, v in day.items() if v == v), key=lambda z: -z[1])[:8]],
           "first_year": min(tot), "since_1_oct_in": round(tot[2026], 2), "median_in": round(med, 2),
           "times_median": round(tot[2026] / med, 2), "rank": order.index(2026) + 1,
           "wettest": [[y, round(tot[y], 2)] for y in order[:5]],
           "strong_el_nino": {y: round(tot[y], 2) for y in STRONG if y in tot}, "spells": {}}
    for s in SPELLS:
        def best(x, m):
            return max(((float(np.nansum(x[i - s:i])), i) for i in range(s, m + 1)
                        if np.isfinite(x[i - s:i]).mean() >= 0.9), default=(np.nan, 0))
        b = {y: best(x, n)[0] for y, x in ok.items()}
        full = {y: best(x, 273)[0] for y, x in seas.items() if y < 2026 and np.isfinite(x[:182]).mean() >= 0.9}
        v, i = best(seas[2026], n)
        out["spells"][s] = {"in": round(v, 2), "ending": (dt.date(2026, 10, 1) + dt.timedelta(i - 1)).isoformat(),
                            "rank_to_date": 1 + sum(1 for y, z in b.items() if y != 2026 and z > v), "of": len(b),
                            "record_whole_winter": [max(full, key=full.get), round(max(full.values()), 2)]}
    whole = {y: float(np.nansum(x)) for y, x in seas.items() if y < 2026 and np.isfinite(x).mean() >= 0.9}
    out["whole_winter"] = {"what": "1 October to 30 June", "median_in": round(float(np.median(list(whole.values()))), 2),
                           "wettest": [[y, round(whole[y], 2)] for y in sorted(whole, key=whole.get, reverse=True)[:5]],
                           "strong_el_nino": {y: round(whole[y], 2) for y in STRONG if y in whole}}
    # A winter with gaps after mid January still gets its line, cut there. Until 31 Dec 2026 it was dropped,
    # which hid San Jose's own record, 1894-95, from the chart while the text named it.
    # The cut follows the forecast's last day, or a chart drawn to that day would run past the line.
    cut = (dt.date.today() + dt.timedelta(14) - dt.date(2026, 10, 1)).days + 1
    size = {y: 273 if np.isfinite(x).mean() >= 0.9 else cut for y, x in seas.items() if np.isfinite(x[:cut]).mean() >= 0.9}
    size[2026] = n
    out["cumulative_in"] = {str(y): [round(float(z), 2) for z in np.nancumsum(seas[y])][:size[y]] for y in sorted(size)}
    if "--history-only" in sys.argv:
        return name, out
    u = ("https://ensemble-api.open-meteo.com/v1/ensemble?models=ecmwf_ifs025&daily=precipitation_sum&forecast_days=15&past_days=5"
         f"&precipitation_unit=inch&timezone=America%2FLos_Angeles&latitude={la}&longitude={lo}")
    try:
        f = json.load(urllib.request.urlopen(u, timeout=60))["daily"]
        mem = np.array([[z if z is not None else np.nan for z in v] for k, v in f.items() if k.startswith("precipitation_sum")], float)
        keep = [i for i, t in enumerate(f["time"]) if t > last.isoformat()]
        c = np.nancumsum(mem[:, keep], axis=1)
        good = np.isfinite(mem[:, keep]).all(axis=0)
        c = c[:, good]; days = [f["time"][i] for i, g in zip(keep, good) if g]
        # A gauge that reports late must not lose the days between its last reading and today. On 2 Jan 2027
        # downtown Los Angeles had no reading for 1 January, the day of the storm: that day stays forecast.
        if days != [(last + dt.timedelta(i + 1)).isoformat() for i in range(len(days))]:
            raise ValueError(f"forecast does not follow on from the gauge: {last} then {days[:2]}")
        end = (dt.date.fromisoformat(days[-1]) - dt.date(2026, 10, 1)).days + 1
        hist = {y: float(np.nansum(x[:end])) for y, x in seas.items() if y < 2026 and np.isfinite(x[:end]).mean() >= 0.9}
        # A model grid square is not a gauge: scale by how the same model did here since 1 October
        # (31 Dec: 1.68x too wet at San Jose, 2.4x at Fresno, 0.95x at San Francisco airport).
        h = json.load(urllib.request.urlopen(
            "https://historical-forecast-api.open-meteo.com/v1/forecast?models=ecmwf_ifs025&daily=precipitation_sum"
            f"&precipitation_unit=inch&timezone=America%2FLos_Angeles&start_date=2026-10-01&end_date={last}"
            f"&latitude={la}&longitude={lo}", timeout=60))["daily"]["precipitation_sum"]
        if any(z is None for z in h):
            raise ValueError("model history has gaps; no scaling possible")
        ratio = sum(h) / tot[2026]
        c = c / ratio
        q = np.percentile(tot[2026] + c[:, -1], [10, 50, 90])
        out["outlook"] = {"source": "ECMWF ensemble via Open-Meteo; ECMWF's forecast, not ours", "members": len(mem), "days": days,
                          "model_vs_gauge_since_1_oct": round(ratio, 2), "scaled_to_gauge": True,
                          "added_in_p10_p50_p90": [[round(float(z), 2) for z in np.percentile(c[:, i], [10, 50, 90])] for i in range(c.shape[1])],
                          "season_total_by_end_p10_p50_p90": [round(float(z), 2) for z in q],
                          "rank_by_end_p10_p50_p90": [1 + sum(1 for v in hist.values() if v > z) for z in q],
                          "of": len(hist) + 1, "median_by_end": round(float(np.median(list(hist.values()))), 2),
                          "wettest_by_end": [[y, round(hist[y], 2)] for y in sorted(hist, key=hist.get, reverse=True)[:3]]}
    except Exception as e:
        out["outlook"] = {"error": str(e)[:120]}
    return name, out


def main():
    with cf.ThreadPoolExecutor(6) as ex:
        res = dict(ex.map(station, STATIONS.items()))
    if "--history-only" in sys.argv:                 # correct the past winters without moving the forecast under review
        old = json.load(open(OUT))
        for k, v in res.items():
            s = old["stations"][k]
            s["cumulative_in"] = {**v["cumulative_in"], "2026": s["cumulative_in"]["2026"]}
            s["strong_el_nino"], s["whole_winter"] = v["strong_el_nino"], v["whole_winter"]
        json.dump(old, open(OUT, "w"), separators=(",", ":"))
        return
    meta = json.load(urllib.request.urlopen("https://ensemble-api.open-meteo.com/data/ecmwf_ifs025_ensemble/static/meta.json", timeout=30))
    run = dt.datetime.utcfromtimestamp(meta["last_run_initialisation_time"])
    bad = {k: v for k, v in res.items() if "error" in v or "error" in v.get("outlook", {})}
    json.dump({"_about": __doc__.strip(), "unit": "inches", "year_means": "the year the winter starts",
               "ensemble_run_utc": f"{run:%Y-%m-%dT%H:%MZ}", "stations": res}, open(OUT, "w"), separators=(",", ":"))
    print("run", run, "| problems:", {k: v.get("error") or v["outlook"]["error"] for k, v in bad.items()})
    for k, v in res.items():
        if "error" in v:
            continue
        o = v["outlook"]
        print(f"\n{k} ({v['first_year']}, {v['years']} yrs) to {v['last_day']}: {v['since_1_oct_in']} in, {v['times_median']}x, rank {v['rank']}; top {v['wettest'][:3]}")
        print("  spells", {s: (z["in"], z["rank_to_date"], z["record_whole_winter"]) for s, z in v["spells"].items()})
        if "days" in o:
            print("  by", o["days"][-1], "adds", o["added_in_p10_p50_p90"][-1], "-> total", o["season_total_by_end_p10_p50_p90"], "rank", o["rank_by_end_p10_p50_p90"], "of", o["of"], "top", o["wettest_by_end"])
        print("  whole winter", v["whole_winter"]["median_in"], v["whole_winter"]["wettest"][:3], v["whole_winter"]["strong_el_nino"])


if __name__ == "__main__":
    main()
