"""Did the warm sea feed the river in the sky near California on 29 December? FLO, 31 December 2026.

NOAA GFS six-hour forecasts from each run (the shortest that carry evaporation), over sea at
least 2 C above normal, within the river (transport 250 or more), 32 to 42N and 128 to 117W.
"Normal sea" keeps the same air and wind and swaps in the normal sea temperature. That is a
first-order test: a real cooler sea would also have changed the air.
"""
import concurrent.futures as cf
import datetime as dt
import json
import os

import eccodes
import numpy as np

import fetch_vapour_river as F

HERE = os.path.dirname(os.path.abspath(__file__))
WANT = {("LHTFL", "surface"): "lh", ("TMP", "surface"): "ts", ("SPFH", "2 m above ground"): "q2", ("TMP", "2 m above ground"): "t2",
        ("PRES", "surface"): "ps", ("UGRD", "10 m above ground"): "u", ("VGRD", "10 m above ground"): "v", ("LAND", "surface"): "land"}


def fields(run):
    base = F.url_for(run, 6)
    L = F.get(base + ".idx").decode().strip().split("\n"); off = [int(x.split(":")[1]) for x in L]; got = {}
    for i, x in enumerate(L):
        c = x.split(":"); k = WANT.get((c[3], c[4]))
        if k and k not in got:
            got[k] = f"{off[i]}-{off[i + 1] - 1}"
    assert set(got) == set(WANT.values()), set(WANT.values()) - set(got)

    def one(k):
        h = eccodes.codes_new_from_message(F.get(base, got[k]))
        a = eccodes.codes_get_values(h).reshape(361, 720); eccodes.codes_release(h)
        return k, a[int((90 - F.N) * 2):int((90 - F.S) * 2) + 1, int(F.W * 2):int(F.E * 2) + 1]
    with cf.ThreadPoolExecutor(4) as ex:
        return dict(ex.map(one, got))


def qsat(t, p):
    e = 611.2 * np.exp(17.67 * (t - 273.15) / (t - 29.65)); return .98 * .622 * e / (p - .378 * e)


def main():
    s = json.load(open(os.path.join(HERE, "data", "explainer_california_sea.json")))
    sla, slo = np.array(s["lat"]), np.array(s["lon"]); an = np.array(s["anom_c"], float); now = np.array(s["temp_c_2026"], float)
    la, lo = np.arange(F.N, F.S - .1, -.5), np.arange(F.W, F.E + .1, .5)
    i = np.abs(sla[:, None] - la).argmin(0); j = np.abs(slo[:, None] - lo).argmin(0)
    A, T = an[np.ix_(i, j)], now[np.ix_(i, j)] + 273.15; LA, LO = np.meshgrid(la, lo, indexing="ij"); out = []
    for run in [dt.datetime(2026, 12, 29, h) for h in (6, 12, 18)]:
        d = fields(run); iv = F.frame(run + dt.timedelta(hours=6), 0); I = np.hypot(iv["iu"], iv["iv"])
        M = (d["land"] < .5) & (LA >= 32) & (LA <= 42) & (LO >= 232) & (LO <= 243) & (I >= 250) & (A >= 2)
        if M.sum() < 5:
            print(run, "too few points", int(M.sum())); continue
        w = np.cos(np.radians(LA))[M]; m = lambda x: float((x[M] * w).sum() / w.sum())
        U = np.hypot(d["u"], d["v"]); g = U * (qsat(T, d["ps"]) - d["q2"]); n = U * (qsat(T - A, d["ps"]) - d["q2"])
        ev = d["lh"] / 2.5e6 * 3600
        out.append({"window_utc": f"{run:%d %b %H} to {run + dt.timedelta(hours=6):%H}", "points": int(M.sum()), "evaporation_mm_per_hour": round(m(ev), 3),
                    "share_of_points_evaporating": round(m((ev > 0).astype(float)), 2), "sea_minus_air_c": round(m(T - d["t2"]), 1), "sea_anom_c": round(m(A), 1),
                    "model_sea_minus_oisst_c": round(m(d["ts"] - T), 2), "humidity_gap_now_gkg": round(m(qsat(T, d["ps"]) - d["q2"]) * 1000, 2),
                    "humidity_gap_normal_sea_gkg": round(m(qsat(T - A, d["ps"]) - d["q2"]) * 1000, 2), "evaporation_now_vs_normal_sea": round(m(g) / m(n), 2) if m(n) > 0 else "normal sea would take water from the air",
                    "transport": round(m(I)), "added_over_200km_pct_of_river": round(100 * m(ev) / 3600 * 2e5 / m(I), 2)})
        print(out[-1])
    return out


if __name__ == "__main__":
    main()
