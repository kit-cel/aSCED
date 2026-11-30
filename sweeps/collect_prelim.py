# pylint: disable=invalid-name
"""Collects ALL finished points (result.json) of the current sweeps -- including
sweeps still running -- into sweeps/plot_data/prelim_results.json for the
results page. Shards of the same (sweep, label, snr) are merged (errors and
trials summed, effort/latency trial-weighted); a point is "partial" while
shards are missing and "low" while it has < 200 frame errors (hollow markers).

effort  = average TOTAL BP iterations per frame (sum over all paths / ensemble
          members / stages). For the fallback: aSCED-48 effort + (fraction of
          frames that trigger the fallback) x EC effort per triggered frame.
latency = average sequential BP depth per frame (parallel paths counted once).

  python3 sweeps/collect_prelim.py
"""
import glob
import json
import os
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "RESULTS"
CCSDS_BASE = Path("/home/pj9034/aSCED/RESULTS/fig_4_random_cw")  # main checkout, SPA/AED/SCED/aSCED baselines
MIN_FE = 200


def snr_of(d):
    return float(d["snr"])


def load(path):
    with open(path) as f:
        return json.load(f)


def eff_lat(d):
    if "fallback" in d:
        fb = d["fallback"]
        frac = fb["fallback_triggered"] / max(fb["frames"], 1)
        e = d.get("primary_average_ensemble_effort", 0) + frac * d.get(
            "secondary_average_beam_search_effort_per_triggered_frame", 0)
        l = d.get("primary_average_ensemble_latency", 0) + frac * d.get(
            "secondary_average_beam_search_latency_per_triggered_frame", 0)
        return e, l, frac
    if "average_beam_search_effort" in d:
        return d["average_beam_search_effort"], d.get("average_beam_search_latency"), None
    return d.get("average_ensemble_effort"), d.get("average_ensemble_latency"), None


def collect(sweep, pattern, label_fn, code="5G BG2 (aSCED-48 code), n=154", expected=None):
    groups = defaultdict(list)
    for rj in sorted(glob.glob(str(RES / pattern / "result.json"))):
        d = load(rj)
        groups[(label_fn(d, rj), snr_of(d))].append(d)
    pts = []
    for (label, snr), ds in sorted(groups.items()):
        errors = sum(int(d["errors"]) for d in ds)
        trials = sum(int(d["trials"]) for d in ds)
        effs = [(eff_lat(d), int(d["trials"])) for d in ds]
        eff = sum(e[0] * t for e, t in effs if e[0] is not None) / trials if trials else None
        lat = sum((e[1] or 0) * t for e, t in effs) / trials if trials else None
        fr = [e[2] for e, _ in effs if e[2] is not None]
        cpu = [d.get("cpu_ms_per_frame") for d in ds if d.get("cpu_ms_per_frame")]
        nsh = int(ds[0].get("num_shards", 1) or 1)
        pts.append(dict(sweep=sweep, code=code, label=label, snr=snr, errors=errors, trials=trials,
                        fer=errors / trials if trials else None, effort=eff, latency=lat,
                        fallback_fraction=(sum(fr) / len(fr) if fr else None),
                        cpu_ms_per_frame=(sum(cpu) / len(cpu) if cpu else None),
                        shards_done=len(ds), shards_total=nsh,
                        status=("partial" if len(ds) < nsh else "done") + ("" if errors >= MIN_FE else ", <200 FE")))
    return pts


tag = lambda d, rj: d.get("tag")
pts = []
# references
pts += collect("ref: EC alone best (R6 settle10+geo2x1.5)", "oracle_ec_settle_geo/*_ec_R6_s10_geo_f2_g1.5_snr*", tag)
pts += collect("ref: EC alone R=8", "oracle_ec_R8/*", tag)
pts += collect("ref: aSCED-48 (own simulator)", "fallback/*_asced48_*", lambda d, rj: "aSCED-48")
pts += collect("ref: aSCED-48 (own simulator)", "cross_test/collect/*_asced48_tc6_snr4.5_*", lambda d, rj: "aSCED-48")
# running / new sweeps
pts += collect("fallback R6+2 retries (SLURM 576846)", "fallback/*_fallback_*", lambda d, rj: "aSCED-48 -> EC R6+2 retries")
pts += collect("fallback R8, no retries (SLURM 576996)", "fallback_R8/*", lambda d, rj: "aSCED-48 -> EC R8, no retries")
pts += collect("TODO 6 keep exploring (SLURM 576962)", "oracle_ec_keepexp/*", tag)
pts += collect("degree norm / normal-only decimation (SLURM 577056)", "oracle_ec_degnorm/*", tag)
pts += collect("EC combination: gate + degree norm + R8 (SLURM 577110)", "oracle_ec_combo/*", tag)
pts += collect("5G no-IR (plain H) EC/beam (noir)", "noir/*", tag)  # tags H_* = plain H, Hext_* = H_ext
pts += collect("CCSDS(256,128) EC R8 + gate (+ degree norm) (SLURM 580264)", "ccsds_combo/*_256_128_*", tag, code="CCSDS(256,128)")
pts += collect("CCSDS(128,64) EC R8 + gate (+ degree norm) (SLURM 580264)", "ccsds_combo/*_128_64_*", tag, code="CCSDS(128,64)")
pts += collect("CCSDS(256,128) EC alone (SLURM 576963)", "ccsds_ec/*", tag, code="CCSDS(256,128)")
# split_policy abs_llr_percentile, q in tag (_q<q>); 5G dirs are <row>_<tag>_snr*, CCSDS dirs <row>_<code>_<tag>_snr*
pts += collect("Split percentile sweep (split_pct)", "split_pct/[0-9][0-9][0-9][0-9]_[a-z]*", tag)
pts += collect("Split percentile sweep (split_pct)", "split_pct/*_256_128_*", tag, code="CCSDS(256,128)")
pts += collect("Split percentile sweep (split_pct)", "split_pct/*_128_64_*", tag, code="CCSDS(128,64)")

# CCSDS baselines (SPA 32 it, ensembles), main checkout
for name in ("SPA", "AED", "SCED17", "aSCED17", "aSCED31"):
    p = CCSDS_BASE / name
    if not p.exists():
        continue
    st, ds = load(p / "stats.json"), load(p / "decoder_stats.json")
    for k in st["trials"]:
        e = ds.get("average_ensemble_effort", ds.get("avg_iterations", {})).get(k)
        l = ds.get("average_ensemble_latency", ds.get("avg_iterations", {})).get(k)
        if name in ("aSCED17", "aSCED31"):
            # slowest-path latency: the old lib stored path 0's mean iterations here. In an affine
            # ensemble every frame has a wrong-coset path that runs to the cap; the current lib
            # reports 33.0 at every SNR for the constructed CCSDS(128,64) aSCED-31 (same convention).
            l = 33.0
        fe, tr = int(st["frame_errors"][k]), int(st["trials"][k])
        pts.append(dict(sweep="ref: CCSDS(256,128) baselines (fig_4_random_cw)", code="CCSDS(256,128)", label=name,
                        snr=float(k), errors=fe, trials=tr, fer=fe / tr, effort=e, latency=l, fallback_fraction=None,
                        cpu_ms_per_frame=None, shards_done=1, shards_total=1, status="done"))

pts += collect("CCSDS(128,64) EC alone (SLURM 577092)", "ccsds128_ec/*", tag, code="CCSDS(128,64)")
# constructed aSCED-31 for CCSDS(128,64) (sweeps/ccsds128_asced31.py): Simulation_Env auto_save layout
# like fig_4_random_cw, one directory per SNR -> RESULTS/ccsds128_asced31/snr<X>/
for p in sorted((RES / "ccsds128_asced31").glob("snr*")):
    if not (p / "stats.json").exists():
        continue
    st, ds = load(p / "stats.json"), load(p / "decoder_stats.json")
    for k in st["trials"]:
        fe, tr = int(st["frame_errors"][k]), int(st["trials"][k])
        pts.append(dict(sweep="ref: CCSDS(128,64) aSCED-31 (constructed)", code="CCSDS(128,64)", label="aSCED-31",
                        snr=float(k), errors=fe, trials=tr, fer=fe / tr,
                        effort=ds.get("average_ensemble_effort", {}).get(k),
                        latency=ds.get("average_ensemble_latency", {}).get(k), fallback_fraction=None,
                        cpu_ms_per_frame=None, shards_done=1, shards_total=1,
                        status="done" + ("" if fe >= MIN_FE else ", <200 FE")))
B128 = ROOT / "sweeps" / "plot_data" / "ccsds128_baselines.json"
if B128.exists():
    for name, cur in load(B128)["curves"].items():
        for snr, fer in cur:
            pts.append(dict(sweep="ref: CCSDS(128,64) baselines (user figure)", code="CCSDS(128,64)", label=name,
                            snr=float(snr), errors=(50 if name == "ML" else 300), trials=None, fer=fer, effort=None,
                            latency=None, fallback_fraction=None, cpu_ms_per_frame=None, shards_done=1, shards_total=1,
                            status="done" if name != "ML" else "done, 50 FE (literature)"))

out = ROOT / "sweeps" / "plot_data" / "prelim_results.json"
with open(out, "w") as f:
    json.dump(dict(min_fe=MIN_FE, points=pts), f, indent=1)
print(f"{len(pts)} points -> {out}")
for p in pts:
    print(f"{p['sweep'][:44]:44s} {p['label'][:34]:34s} {p['snr']:4.1f} {p['errors']:5d}/{str(p['trials']):<11s} "
          f"FER {p['fer']:.3g}  eff {p['effort'] if p['effort'] is None else round(p['effort'],1)}  {p['status']}")
