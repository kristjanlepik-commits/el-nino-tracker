"""
Orchestrate all fetchers. Returns a dict in the same shape sources.py
exposes, so run_brief.py works whether inputs are hand-curated or
auto-fetched.

Behavior:
  - Each fetcher runs through safe_fetch (catches exceptions, returns
    last-good cache on failure).
  - For unimplemented fetchers (return ok=False with no cache), we
    seed from sources.py so the pipeline never breaks.
  - The brief surfaces "stale" status per source in the editorial layer
    so the analyst knows what's auto-fetched vs fallback.

READ THIS BEFORE WEAKENING THE ALWAYS-SHIPS GUARANTEE.

The degrade-never-fail behaviour above is what makes invariant 1 hold,
and D-028 carves the weekly ENSO brief out of all-or-nothing publishing
for the same reason. As of D-088/D-089 that guarantee is also
reader-facing: the subscribe unit on the front page promises "The
weekly issue, including the weeks when nothing happened", which is only
truthful because a quiet week, a dead upstream, or another channel
failing still produces a brief.

So anyone narrowing the carve-out, or making a fetcher failure fatal
rather than degrading, is silently breaking a published promise. They
will be thinking about pipeline resilience and not about a subscribe
form. If that is you: ping product and editor before changing it.
Recorded here rather than only in research/spec_email_capture.md
because this is the file the change would be made in.
"""

from __future__ import annotations
from datetime import date
from typing import Any

from fetchers._common import safe_fetch, FetchResult, now_iso
from fetchers import (
    cpc_strength, oisst_weekly, heat_content, iri, bom,
    ecmwf_seas5, era5_wwe, era5_burst, oni_history, nmme,
)

import sources as S   # used as seed/fallback


def _seed_from_sources() -> dict:
    """Returns the same shape as the live fetched dict, using sources.py."""
    return {
        "roni_to_oni_offset": {
            "value": S.RONI_TO_ONI_OFFSET,
            "issued": S.PHYSICAL_STATE["issued"].isoformat(),
            "used_fallback": True,
            "fallback_note": "seeded from sources.RONI_TO_ONI_OFFSET",
            "fetched_at": now_iso(),
            "weekly_traditional": None,
            "weekly_relative": None,
        },
        "cpc_strength": {
            "ok": True, "issued": S.CPC_STRENGTH["issued"].isoformat(),
            "table": S.CPC_STRENGTH["table"],
            "fetched_at": now_iso(), "used_fallback": True,
            "fallback_note": "seeded from sources.py (no fetcher result)",
        },
        "iri": {
            "ok": True, "issued": S.IRI["issued"].isoformat(),
            "three_cat": S.IRI["three_cat"],
            "fetched_at": now_iso(), "used_fallback": True,
            "fallback_note": "seeded from sources.py",
        },
        "ecmwf_seas5": {
            "ok": True, "issued": S.ECMWF["issued"].isoformat(),
            "summary": S.ECMWF["summary"],
            "approx_p_above_2.5_oct": S.ECMWF["approx_p_above_2.5_oct"],
            "fetched_at": now_iso(), "used_fallback": True,
            "fallback_note": "seeded from sources.py (qualitative only)",
        },
        "bom": {
            "ok": True, "issued": S.BOM["issued"].isoformat(),
            "alert_status": S.BOM["alert_status"],
            "summary": S.BOM["summary"],
            "fetched_at": now_iso(), "used_fallback": True,
            "fallback_note": "seeded from sources.py",
        },
        "physical_state": {
            "ok": True, "issued": S.PHYSICAL_STATE["issued"].isoformat(),
            "nino34_weekly_traditional": S.PHYSICAL_STATE["nino34_weekly_traditional"],
            "nino34_weekly_roni": S.PHYSICAL_STATE["nino34_weekly_roni"],
            "heat_content_0_300m_estimate": S.PHYSICAL_STATE["heat_content_0_300m_estimate"],
            "wwe_count_since_mar1_estimate": S.PHYSICAL_STATE["wwe_count_since_mar1_estimate"],
            "fetched_at": now_iso(), "used_fallback": True,
            "fallback_note": "seeded from sources.py",
        },
    }


def _cwwa_rate_14d(series, analogs) -> dict:
    """Mean daily CWWA gain over the last 14 days, current year and analogs
    at the matched calendar date. Values in m/s-days per day, one decimal.
    None for any series that does not reach the date."""
    def rate(pairs, cal_md=None):
        pts = sorted(pairs)
        if not pts:
            return None
        if cal_md is None:
            end = len(pts) - 1
        else:
            end = next((i for i, (d, _) in enumerate(pts) if d[5:] >= cal_md), None)
            if end is None:
                return None
        start = max(0, end - 14)
        if end == start:
            return None
        return round((pts[end][1] - pts[start][1]) / (end - start), 1)
    out = {}
    if not series:
        return out
    last_md = sorted(series)[-1][0][5:]
    out["current"] = rate(series)
    out["as_of"] = sorted(series)[-1][0]
    for y, pairs in (analogs or {}).items():
        out[str(y)] = rate(pairs, last_md)
    return out


def fetch_all() -> dict:
    """
    Run all fetchers, merge with seed fallback. Returns a sources-shaped
    dict plus per-source freshness metadata for the editorial layer.
    """
    seeded = _seed_from_sources()

    # Each fetcher result either fills/overwrites a seeded slot or leaves it.
    results = {
        "cpc_strength":  safe_fetch("cpc_strength", cpc_strength.fetch,
                                    required_keys=("table",)),
        "oisst_weekly":  safe_fetch("oisst_weekly", oisst_weekly.fetch,
                                    required_keys=("weekly_traditional",
                                                   "roni_to_oni_offset")),
        "heat_content":  safe_fetch("heat_content", heat_content.fetch,
                                    required_keys=("anomaly_c",)),
        "iri":           safe_fetch("iri", iri.fetch,
                                    required_keys=("three_cat",)),
        "bom":           safe_fetch("bom", bom.fetch),
        # CDS-backed fetchers get a 25-minute budget each. CDS queue waits
        # during busy periods can otherwise hang the workflow indefinitely;
        # on timeout, safe_fetch falls back to the last-good cache so the
        # brief still renders and commits.
        # 40-min budget: CDS queue waits run 20-60 min on busy days, so the
        # earlier 25-min budget timed out too often. A timeout is now
        # harmless (the merge above reuses the cached per_lead seamlessly),
        # but the larger budget reduces how often we fall back to a stale
        # SEAS5 run.
        "ecmwf_seas5":   safe_fetch("ecmwf_seas5", ecmwf_seas5.fetch,
                                    timeout_seconds=40 * 60,
                                    required_keys=("per_lead", "members_above")),
        "era5_wwe":      safe_fetch("era5_wwe", era5_wwe.fetch,
                                    timeout_seconds=25 * 60,
                                    required_keys=("cwwa_ms_days", "cwwa_series")),
        "era5_burst":    safe_fetch("era5_burst", era5_burst.fetch,
                                    timeout_seconds=30 * 60,
                                    required_keys=("events_since_mar1",)),
        "oni_history":   safe_fetch("oni_history", oni_history.fetch),
        # NMME multi-model consensus. Cold cache pulls ~200MB across 5
        # models over the CPC FTP; warm cache (same monthly init) is
        # seconds. 15-minute budget covers a cold pull with margin.
        "nmme":          safe_fetch("nmme", nmme.fetch,
                                    timeout_seconds=15 * 60,
                                    required_keys=("ensemble_frac_above",
                                                   "pooled_trajectory")),
    }

    out = dict(seeded)  # start from seed

    # All merges below use the fetched payload whenever ok, including a
    # last-good cache fallback: the cache is a full prior live payload and
    # is strictly better than the sources.py seed. _fallback_note() reports
    # which path ran so the freshness panel stays accurate.
    def _fallback_note(r):
        return (None if not r.used_fallback else
                f"live fetch failed; using last-good cache (issued {r.issued})")

    if results["cpc_strength"].ok:
        r = results["cpc_strength"]
        out["cpc_strength"].update({
            "issued": r.issued,
            "table": r.payload.get("table", out["cpc_strength"]["table"]),
            "used_fallback": r.used_fallback,
            "fallback_note": _fallback_note(r),
            "fetched_at": r.fetched_at,
        })

    if results["iri"].ok:
        r = results["iri"]
        out["iri"].update({
            "issued": r.issued,
            "three_cat": r.payload.get("three_cat", out["iri"]["three_cat"]),
            # Which seasons IRI's prose actually stated and which were
            # filled (2026-10-20); absent on payloads from before then.
            "three_cat_basis": r.payload.get("three_cat_basis"),
            "used_fallback": r.used_fallback,
            # The fetcher's own note when IRI's new site was unreachable and
            # it fell back to the old page's older issue (2026-12-07).
            "fallback_note": r.payload.get("fallback_note") or _fallback_note(r),
            "fetched_at": r.fetched_at,
        })

    if results["bom"].ok:
        r = results["bom"]
        out["bom"].update({
            "issued": r.issued,
            "alert_status": r.payload.get("alert_status", out["bom"]["alert_status"]),
            "summary": r.payload.get("summary", out["bom"]["summary"]),
            "used_fallback": r.used_fallback,
            "fallback_note": _fallback_note(r),
            "fetched_at": r.fetched_at,
        })

    # Use the fetched payload whenever the fetcher returned ok, INCLUDING a
    # last-good cache fallback (used_fallback=True). The cache holds a full
    # prior live payload (per_lead, member counts), which is strictly better
    # than the sources.py seed (qualitative only, no per_lead). The previous
    # `not used_fallback` guard discarded the cache on a timeout and left the
    # seed in place, which dropped per_lead and broke both the analog
    # forecast fan and the consensus headline's SEAS5 member counts.
    if results["ecmwf_seas5"].ok:
        r = results["ecmwf_seas5"]
        p = r.payload
        out["ecmwf_seas5"].update({
            "issued": r.issued,
            "summary": p.get("summary", out["ecmwf_seas5"].get("summary")),
            "members_above": p.get("members_above", {}),
            "member_count": p.get("member_count"),
            "median_anomaly": p.get("median_anomaly"),
            "max_lead_calendar": p.get("max_lead_calendar"),
            "max_lead_month": p.get("max_lead_month"),
            "per_lead": p.get("per_lead", []),
            "used_fallback": r.used_fallback,
            "fallback_note": (None if not r.used_fallback else
                              f"live fetch failed; using last-good cache "
                              f"(issued {r.issued})"),
            "fetched_at": r.fetched_at,
        })

    # Physical state is assembled from three weekly fetchers. The OISST
    # fetcher also drives the dynamic RONI-to-traditional-ONI offset.
    phys = out["physical_state"]
    if results["oisst_weekly"].ok:
        r = results["oisst_weekly"]
        p = r.payload
        phys["nino34_weekly_traditional"] = p.get(
            "weekly_traditional", phys["nino34_weekly_traditional"])
        if p.get("weekly_relative") is not None:
            phys["nino34_weekly_roni"] = p.get("weekly_relative")
        phys["issued"] = r.issued or phys["issued"]
        # Same-week analog values from the same CPC weekly file, so the
        # "1997 same week" column actually is the same week.
        if p.get("analogs_same_week"):
            phys["nino34_analogs_same_week"] = p["analogs_same_week"]
        # All four regions and their prior records (2026-10-18), for the
        # brief's Niño 3 and Niño 1+2 rows. Absent on a fallback, and the
        # renderer skips the rows rather than guessing.
        if p.get("regions"):
            phys["nino_regions"] = p["regions"]
        # NOTE: phys-level used_fallback/ok are set once, after all four
        # constituents have merged. This line used to set them here, from
        # oisst_weekly alone. See the block at the end of the assembly.
        if p.get("roni_to_oni_offset") is not None:
            out["roni_to_oni_offset"] = {
                "value": p["roni_to_oni_offset"],
                "issued": r.issued,
                "used_fallback": r.used_fallback,
                "fallback_note": (None if not r.used_fallback else
                                  "live fetch failed; using last-good cache"),
                "fetched_at": r.fetched_at,
                "weekly_traditional": p.get("weekly_traditional"),
                "weekly_relative": p.get("weekly_relative"),
            }
    if results["heat_content"].ok:
        hp = results["heat_content"].payload
        phys["heat_content_0_300m_estimate"] = hp.get(
            "anomaly_c", phys["heat_content_0_300m_estimate"])
        # Same-calendar-month analog values from the same CPC series, so
        # the brief's "at this stage of development" comparison is
        # like-for-like instead of comparing against fixed April seeds.
        if hp.get("analogs_same_month"):
            phys["heat_content_analogs_same_month"] = hp["analogs_same_month"]
            phys["heat_content_data_month"] = f"{hp['data_year']:04d}-{hp['data_month']:02d}"
        # The whole monthly record, 1979-01 onward, keyed "YYYY-MM".
        # The fetcher has always parsed it; it stopped here, so the
        # snapshot carried four numbers and four numbers can only be
        # drawn as bars.
        #
        # The record claim needs the series, not the value: "rank 1 of
        # 571" and "already above 1997's own October peak" are both
        # statements about the whole record, and a page that prints
        # them while holding only a July snapshot is asserting something
        # it cannot show. Emitting the series is what lets the render
        # test the claim instead of trusting it, which is the same
        # reason `series` exists in the fetcher payload at all.
        if hp.get("series"):
            phys["heat_content_series"] = hp["series"]
    if results["era5_wwe"].ok:
        wp = results["era5_wwe"].payload
        # CWWA replaces the legacy event-count metric (methodology v1.2).
        if wp.get("cwwa_ms_days") is not None:
            phys["cwwa_ms_days"] = wp["cwwa_ms_days"]
            phys["cwwa_series"] = wp.get("cwwa_series", [])
            phys["cwwa_analogs"] = wp.get("cwwa_analogs", {})
            phys["cwwa_domain"] = wp.get("domain")
            # 14-day accumulation RATE, for 2026 and each analog at the
            # same calendar date. Kristjan's monitoring rule, 2026-09-13:
            # the cumulative level says what has been delivered; the slope
            # says whether delivery is stalling, which is what a fade looks
            # like (1987). Computed here so it sits in the snapshot and the
            # weekly diff can see it move, rather than being re-derived at
            # render time where nobody would notice it drift.
            phys["cwwa_rate_14d"] = _cwwa_rate_14d(phys["cwwa_series"],
                                                   phys["cwwa_analogs"])
        elif wp.get("wwe_count_since_mar1") is not None:
            # Legacy payload from old caches.
            phys["wwe_count_since_mar1_estimate"] = wp["wwe_count_since_mar1"]

    # Spatial-peak WWB detection (methodology v1.6, complement to CWWA).
    if results["era5_burst"].ok:
        bp = results["era5_burst"].payload
        phys["wwb_events_since_mar1"] = bp.get("events_since_mar1")
        phys["wwb_events_detail"] = bp.get("events_detail", [])
        phys["wwb_analogs"] = bp.get("analogs", {})
        phys["wwb_domain"] = bp.get("domain")

    # Physical-state health, computed from ALL FOUR constituents once they
    # have merged.
    #
    # Until 2026-08-16 `ok` was seeded True and never touched again, and
    # `used_fallback` was set from oisst_weekly alone, inside that
    # fetcher's block. So both fields described one quarter of the object
    # at best and nothing at worst. Measured across two real weeks they
    # were identical: 2026-08-03, when ERA5 failed outright and the page
    # had no CWWA at all, and 2026-08-10, when everything fetched live,
    # both reported ok=True used_fallback=False. A consumer asking whether
    # physical_state could be trusted got the same answer either way.
    #
    # `sources` carries the per-constituent detail rather than collapsing
    # it, because "something in here is stale" is not actionable and
    # "era5_wwe is stale, heat_content is live" is. The collapsed booleans
    # stay for existing consumers, and are now derived rather than
    # asserted.
    _PHYS_SOURCES = ("oisst_weekly", "heat_content", "era5_wwe", "era5_burst")
    phys["sources"] = {
        name: {
            "ok": bool(results[name].ok),
            "used_fallback": bool(getattr(results[name], "used_fallback", False)),
            "issued": results[name].issued,
            "error": results[name].error,
        }
        for name in _PHYS_SOURCES if name in results
    }
    _merged = [s for s in phys["sources"].values() if s["ok"]]
    # ok means "at least one constituent delivered", which is what the
    # object's own always-ships guarantee promises. It is deliberately not
    # "all four": a week with heat content but no wind is degraded, not
    # unusable, and the page renders what it has. Which parts are missing
    # is the question `sources` answers.
    phys["ok"] = bool(_merged)
    phys["used_fallback"] = any(s["used_fallback"] for s in phys["sources"].values())
    _stale = sorted(n for n, s in phys["sources"].items()
                    if s["used_fallback"] or not s["ok"])
    phys["fallback_note"] = (
        None if not _stale else
        "not fully live: " + ", ".join(
            f"{n} ({'cache' if phys['sources'][n]['ok'] else 'failed'})"
            for n in _stale))

    # ONI history is consumed only by analog.py to keep current-year ONI
    # rows up to date with CPC's latest publication.
    if results["oni_history"].ok:
        r = results["oni_history"]
        out["oni_history"] = {
            "ok": True,
            "issued": r.issued,
            "by_year": r.payload.get("by_year", {}),
            "latest_year": r.payload.get("latest_year"),
            "latest_season": r.payload.get("latest_season"),
            "used_fallback": r.used_fallback,
            "fallback_note": _fallback_note(r),
            "fetched_at": r.fetched_at,
        }
    else:
        out["oni_history"] = {
            "ok": False, "used_fallback": True,
            "by_year": {}, "issued": None,
            "latest_year": None, "latest_season": None,
            "fallback_note": "oni_history fetch failed; chart uses CSV defaults",
            "fetched_at": now_iso(),
        }

    # NMME multi-model consensus: feeds both the section-2b panel and the
    # v1.8 consensus headline. Use the payload on a cache fallback too (the
    # cache holds the full prior payload, cfsv2_trajectory included), so a
    # timeout keeps the consensus and the chart's CFSv2 extension alive.
    if results["nmme"].ok:
        r = results["nmme"]
        np_ = r.payload
        out["nmme"] = {
            "ok": True,
            "issued": r.issued,
            "init": np_.get("init"),
            "models": np_.get("models", {}),
            "cfsv2_trajectory": np_.get("cfsv2_trajectory"),
            "pooled_trajectory": np_.get("pooled_trajectory"),
            "ensemble_mean_peak": np_.get("ensemble_mean_peak"),
            # ONI-basis mean peak, the one comparable with the ONI
            # record and with the threshold fractions. See the basis
            # map note in fetchers/nmme.py.
            "ensemble_mean_peak_oni": np_.get("ensemble_mean_peak_oni"),
            # basis: which quantity. weighting: how the five models
            # were combined. Both were undeclared and both are
            # needed to know what a figure means.
            "basis": np_.get("basis"),
            "weighting": np_.get("weighting"),
            "ensemble_frac_above": np_.get("ensemble_frac_above", {}),
            "thresholds_degC": np_.get("thresholds_degC", []),
            "peak_window": np_.get("peak_window"),
            "nino34_region": np_.get("nino34_region"),
            "n_models_ok": np_.get("n_models_ok"),
            "n_models_attempted": np_.get("n_models_attempted"),
            "used_fallback": r.used_fallback,
            "fallback_note": (None if not r.used_fallback else
                              f"live fetch failed; using last-good cache "
                              f"(issued {r.issued})"),
            "fetched_at": r.fetched_at,
        }
    else:
        out["nmme"] = {
            "ok": False, "used_fallback": True,
            "models": {}, "issued": None,
            "ensemble_mean_peak": None, "ensemble_frac_above": {},
            "fallback_note": "nmme fetch failed or unavailable; "
                             "model-consensus panel omitted this issue",
            "fetched_at": now_iso(),
        }

    # Per-source freshness summary for the brief
    out["_freshness"] = {
        name: {
            "ok": r.ok, "used_fallback": r.used_fallback,
            "error": r.error, "issued": r.issued, "fetched_at": r.fetched_at,
        }
        for name, r in results.items()
    }
    return out


if __name__ == "__main__":
    import json
    data = fetch_all()
    print(json.dumps(data["_freshness"], indent=2, default=str))
