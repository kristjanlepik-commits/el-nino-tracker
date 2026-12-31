"""The river in the sky: vapour transport over the North Pacific, 27 Dec 2026 to 2 Jan 2027, for the
California explainer (floods/CALIFORNIA_BRIEF.md, scene 3).

Source: NOAA GFS 0.5 deg, public S3 archive. Every frame up to the newest run is that run's own
ANALYSIS (f000, NOAA's best estimate of what the air was doing); later frames are the newest run's
FORECAST and say so. ERA5 lags about five days, so it could not show a storm from 29 December.

Integrated vapour transport (IVT) = (1/g) * integral of q*V dp, 1000 to 300 hPa, trapezoid, levels
below the ground left out. Units kg per metre per second. 250 is the usual atmospheric-river threshold.

Every finished frame is cached, so a failure resumes. A frame missing any field stops the run.

Run:  .venv/bin/python floods/fetch_vapour_river.py
"""
import concurrent.futures as cf
import datetime as dt
import json
import os
import sys

import urllib.error
import urllib.request

import eccodes
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, ".gfs_cache")
OUT = os.path.join(HERE, "data", "explainer_california_river.json")
S3 = "https://noaa-gfs-bdp-pds.s3.amazonaws.com"
LEVELS = [1000, 975, 950, 925, 900, 850, 800, 750, 700, 650, 600, 550, 500, 450, 400, 350, 300]
START, END = dt.datetime(2026, 12, 27, 0), dt.datetime(2027, 1, 2, 18)
N, S, W, E = 60.0, 10.0, 160.0, 255.0          # 160E to 105W, crossing the date line
G = 9.80665


def get(url, rng=None):
    h = {"Range": "bytes=%s" % rng} if rng else {}
    for k in range(5):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=120).read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise
            if k == 4:
                raise
        except Exception:
            if k == 4:
                raise


def url_for(run, fh):
    return f"{S3}/gfs.{run:%Y%m%d}/{run:%H}/atmos/gfs.t{run:%H}z.pgrb2.0p50.f{fh:03d}"


def newest_run():
    """Newest run whose forecast already reaches END."""
    t = dt.datetime.utcnow().replace(minute=0, second=0, microsecond=0)
    t -= dt.timedelta(hours=t.hour % 6)
    for _ in range(8):
        fh = int((END - t).total_seconds() // 3600)
        try:
            get(url_for(t, fh) + ".idx")
            return t
        except urllib.error.HTTPError:
            t -= dt.timedelta(hours=6)
    raise SystemExit("no complete GFS run in the last 48 hours")


def frame(run, fh):
    f = os.path.join(CACHE, f"{run:%Y%m%d%H}_f{fh:03d}.npz")
    if os.path.exists(f):
        return np.load(f)
    base = url_for(run, fh)
    lines = get(base + ".idx").decode().strip().split("\n")
    off = [int(x.split(":")[1]) for x in lines]
    want = {("PWAT", "entire atmosphere (considered as a single layer)"): "pwat", ("PRES", "surface"): "ps"}
    for v in ("UGRD", "VGRD", "SPFH"):
        for p in LEVELS:
            want[(v, f"{p} mb")] = f"{v}{p}"
    got = {}
    for i, x in enumerate(lines):
        c = x.split(":")
        k = want.get((c[3], c[4]))
        if k and k not in got:
            end = str(off[i + 1] - 1) if i + 1 < len(off) else ""
            got[k] = f"{off[i]}-{end}"
    miss = set(want.values()) - set(got)
    if miss:
        raise SystemExit(f"{base}: fields missing {sorted(miss)[:5]}; nothing written")

    def one(k):
        h = eccodes.codes_new_from_message(get(base, got[k]))
        a = eccodes.codes_get_values(h).reshape(eccodes.codes_get(h, "Nj"), eccodes.codes_get(h, "Ni"))
        la0 = eccodes.codes_get(h, "latitudeOfFirstGridPointInDegrees")
        eccodes.codes_release(h)
        assert a.shape == (361, 720) and la0 == 90.0, (k, a.shape, la0)
        r0, r1 = int((90 - N) * 2), int((90 - S) * 2) + 1
        return k, a[r0:r1, int(W * 2):int(E * 2) + 1]
    with cf.ThreadPoolExecutor(12) as ex:
        d = dict(ex.map(one, got))
    p = np.array(LEVELS, float) * 100
    q = np.stack([d[f"SPFH{x}"] for x in LEVELS]); above = p[:, None, None] <= d["ps"][None]
    out = {}
    for n, v in (("iu", "UGRD"), ("iv", "VGRD")):
        y = np.where(above, q * np.stack([d[f"{v}{x}"] for x in LEVELS]), 0)
        out[n] = (0.5 * (y[1:] + y[:-1]) * (p[:-1] - p[1:])[:, None, None]).sum(axis=0) / G
    out["pwat"] = d["pwat"]
    np.savez_compressed(f + ".part.npz", **out)
    os.replace(f + ".part.npz", f)
    return np.load(f)


def main():
    os.makedirs(CACHE, exist_ok=True)
    # --run YYYYMMDDHH rebuilds from a named run, so a fix does not also change the forecast under review
    run = dt.datetime.strptime(sys.argv[2], "%Y%m%d%H") if sys.argv[1:2] == ["--run"] else newest_run()
    print("newest complete run", run, flush=True)
    lat = np.arange(N, S - 0.1, -0.5); lon = np.arange(W, E + 0.1, 0.5)
    plan, t = [], START
    while t <= END:
        plan.append((t, 0) if t <= run else (run, int((t - run).total_seconds() // 3600)))
        t += dt.timedelta(hours=6)
    with cf.ThreadPoolExecutor(4) as ex:                 # fill the cache four frames at a time
        list(ex.map(lambda x: bool(frame(*x)), plan))
    frames, t = [], START
    while t <= END:
        kind = "analysis" if t <= run else "forecast"
        d = frame(t, 0) if kind == "analysis" else frame(run, int((t - run).total_seconds() // 3600))
        ivt = np.hypot(d["iu"], d["iv"])
        assert ivt.shape == (len(lat), len(lon)) and np.isfinite(ivt).all() and 300 < ivt.max() < 3000, (t, ivt.max())
        # Water crossing 130W between 25 and 45N, where IVT is at river strength (>=250), eastward part.
        j = int((230 - W) * 2); rows = (lat >= 25) & (lat <= 45) & (ivt[:, j] >= 250) & (d["iu"][:, j] > 0)
        flow = float((d["iu"][rows, j] * 0.5 * 111195).sum() / 1000)          # m3 of water per second
        # Strongest transport reaching the California coast
        coast = [(40.5, 235.5), (38.0, 237.0), (36.5, 238.0), (34.5, 239.0), (33.5, 241.5), (32.5, 242.5)]
        frames.append({"time": f"{t:%Y-%m-%dT%H:%MZ}", "kind": kind,
                       "ivt": np.round(ivt).astype(int).tolist(),
                       "pwat_mm": np.round(d["pwat"][::2, ::2]).astype(int).tolist(),
                       "u": np.round(d["iu"][::2, ::2]).astype(int).tolist(),
                       "v": np.round(d["iv"][::2, ::2]).astype(int).tolist(),
                       "flow_130w_m3s": round(flow, -3),
                       "coast_ivt": {f"{a}N {360 - b}W": int(round(ivt[int((N - a) * 2), int((b - W) * 2)])) for a, b in coast}})
        print(f"{t:%d %b %H} {kind:8s} max {ivt.max():5.0f}  flow130W {flow:9.0f} m3/s  coast {list(frames[-1]['coast_ivt'].values())}", flush=True)
        t += dt.timedelta(hours=6)
    pk = max((f for f in frames if f["kind"] == "analysis"), key=lambda f: f["flow_130w_m3s"])
    json.dump({"_about": "Integrated vapour transport over the North Pacific, FLO from NOAA GFS 0.5 deg. Rows north "
                         "to south, columns west to east; longitudes are degrees east and run past 180.",
               "source": "NOAA GFS. kind=analysis is NOAA's estimate of what happened; kind=forecast is NOAA's "
                         "forecast, not ours.",
               "forecast_run_utc": f"{run:%Y-%m-%dT%H:%MZ}", "unit": "kg per metre per second",
               "river_threshold": 250, "lat": lat.tolist(), "lon": lon.tolist(),
               "coarse_lat": lat[::2].tolist(), "coarse_lon": lon[::2].tolist(),
               "flow_130w_note": "eastward water vapour crossing 130W between 25 and 45N where IVT >= 250, as "
                                 "cubic metres of liquid water per second",
               "peak_flow": {"time": pk["time"], "m3s": pk["flow_130w_m3s"], "million_ft3s": round(pk["flow_130w_m3s"] * 35.3147 / 1e6, 1),
                             "times_mississippi": round(pk["flow_130w_m3s"] * 35.3147 / 593000),
                             "mississippi": "average flow at the mouth, 593,000 cubic feet a second, USGS Open-File Report 87-242"},
               "frames": frames}, open(OUT, "w"), separators=(",", ":"))
    print("wrote", OUT, os.path.getsize(OUT) // 1024, "KB", len(frames), "frames")


if __name__ == "__main__":
    main()
