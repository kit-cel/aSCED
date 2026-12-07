# pylint: disable=invalid-name
"""Collects RESULTS/ec_prune_score/*/result.json (sweeps/ecps_array.sbatch) with the EC reference
(RESULTS/ec_split 0007-0009 at 3.5-4.5 dB, ec_prune_score 0001 at 3.0 dB) and OSD-4 (RESULTS/osd4_5g README).
Prints a markdown table: FER (FE), FER x ref and x OSD-4 (+-1 sigma, Poisson on both FE counts), effort and latency
(x ref), oracle classes wrong-decimation-clamp / initial-BP-wrong-accepted / ML / pruned (+ other).
  python3 sweeps/ecps_collect.py
"""
import glob
import json
import math
import os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "RESULTS")
OSD4 = {3.0: (2.245e-4, 301), 3.5: (2.855e-5, 300), 4.0: (2.957e-6, 300), 4.5: (3.580e-7, 300)}


def load(path):
    with open(path) as f:
        return json.load(f)


def classes(r):
    oc = r.get("oracle", {}).get("outcome_counts", {})
    main = ("CONSISTENT_DECIMATION_WRONG", "INITIAL_BP_WRONG", "ML_ERROR", "PRUNED")
    other = sum(v for k, v in oc.items() if k not in main + ("SUCCESS",))
    s = " / ".join(str(oc.get(k, 0)) for k in main)
    return s + (f" (+{other})" if other else "")


def ratio(a, fa, b, fb):
    q = a / b
    return f"{q:.2f}±{q * math.sqrt(1 / fa + 1 / fb):.2f}"


refs = {}
for d in sorted(glob.glob(os.path.join(ROOT, "ec_split", "000[789]_*"))):
    r = load(os.path.join(d, "result.json"))
    refs[float(r["snr"])] = r
rows = []
for d in sorted(glob.glob(os.path.join(ROOT, "ec_prune_score", "0*_*"))):
    p = os.path.join(d, "result.json")
    if not os.path.exists(p):
        rows.append((os.path.basename(d), None))
        continue
    r = load(p)
    if "_ec_ref_" in r["tag"]:
        refs[float(r["snr"])] = r
    rows.append((os.path.basename(d), r))

print("| variant | Eb/N0 | FER (FE) | × ref | × OSD-4 | effort (× ref) | latency (× ref) | "
      "decim-wrong / init-BP-wrong / ML / pruned | wall h |")
print("|---|---|---|---|---|---|---|---|---|")
for snr in sorted(refs):
    r = refs[snr]
    o = OSD4[snr]
    print(f"| ref EC R8 unpruned | {snr} | {r['fer']:.3g} ({r['errors']}) | 1 | {ratio(r['fer'], r['errors'], *o)} | "
          f"{r['average_beam_search_effort']:.1f} | {r['average_beam_search_latency']:.2f} | {classes(r)} | "
          f"{r['wall_seconds'] / 3600:.2f} |")
for name, r in rows:
    if r is None:
        print(f"| {name} | (running) |")
        continue
    if "_ec_ref_" in r["tag"]:
        continue
    snr = float(r["snr"])
    ref, o = refs.get(snr), OSD4[snr]
    var = r["tag"].replace("H_ec_", "").replace("_sg_gi8_normonly_a0.5_extr_maxunsat", "")
    xr = ratio(r["fer"], r["errors"], ref["fer"], ref["errors"]) if ref else "-"
    e, la = r["average_beam_search_effort"], r["average_beam_search_latency"]
    er = f" ({e / ref['average_beam_search_effort']:.2f})" if ref else ""
    lr = f" ({la / ref['average_beam_search_latency']:.2f})" if ref else ""
    print(f"| {var} | {snr} | {r['fer']:.3g} ({r['errors']}) | {xr} | {ratio(r['fer'], r['errors'], *o)} | "
          f"{e:.1f}{er} | {la:.2f}{lr} | {classes(r)} | {r['wall_seconds'] / 3600:.2f} |")
