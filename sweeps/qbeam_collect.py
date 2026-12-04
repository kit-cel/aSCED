# pylint: disable=invalid-name
"""Collects RESULTS/prune_qbeam: FER of prune_score "qbeam" (sweeps/qbeam_manifest.csv) next to S1
(RESULTS/prune_scores rows 1-8) and the old unsat_checks baseline (RESULTS/beam_fpw rows 1-8, 17-20), plus the
offline tables (RESULTS/prune_qbeam/offline_{old,new}.json, S2 cross-fit from RESULTS/prune_scores/offline_pooled.json).
Writes RESULTS/prune_qbeam/prune_qbeam.json and prints markdown tables.
  .venv-qb/bin/python sweeps/qbeam_collect.py
"""
import csv
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beamfpw_collect as fc  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "RESULTS/prune_qbeam"
SNRS = (3.0, 3.5, 4.0, 4.5)
KEYS = ("F16_bw16", "F64_bw16", "F64_bw64", "F128_bw64", "F256_bw64", "F1024_bw64")


def pts_from(sub, manifest, rows, label):
    man = list(csv.DictReader(open(ROOT / manifest)))
    out = []
    for i in rows:
        d = next((ROOT / "RESULTS" / sub).glob(f"{i:04d}_*"), None)
        if d is None or not (d / "result.json").exists():
            continue
        p = fc.point(i, man[i - 1], json.load(open(d / "result.json")))
        p["label"], p["source"] = label, f"RESULTS/{sub}/{d.name}"
        out.append(p)
    return out


def fmt(p):
    if p is None:
        return "-"
    s = p["fer"] / math.sqrt(p["errors"])
    return f"{p['fer']:.3g} ± {s:.2g} ({p['errors']})"


def main():
    qb = pts_from("prune_qbeam", "sweeps/qbeam_manifest.csv", range(1, 13), "qbeam")
    s1 = pts_from("prune_scores", "sweeps/prunescore_manifest.csv", range(1, 9), "S1")
    base = pts_from("beam_fpw", "sweeps/beamfpw_manifest.csv", list(range(1, 9)) + list(range(17, 21)), "unsat_checks")
    allp = qb + s1 + base
    get = lambda lab, fpw, snr: next((p for p in allp if p["label"] == lab and p["fpw"] == fpw  # noqa: E731
                                      and p["bw"] == 64 and abs(p["snr"] - snr) < 1e-9), None)
    print("## FER (FE), ±1σ Poisson\n")
    print("| W0 | score | " + " | ".join(f"{s:g} dB" for s in SNRS) + " | effort 3.0/4.5 dB | peak max | wall 3.0/4.5 dB [s] |")
    print("|---|---|" + "---|" * len(SNRS) + "---|---|---|")
    for fpw in (64, 128, 1024):
        for lab in ("unsat_checks", "S1", "qbeam"):
            ps = [get(lab, fpw, s) for s in SNRS]
            if not any(ps):
                continue
            e = "/".join(f"{p['effort']:.1f}" if p else "-" for p in (ps[0], ps[3]))
            w = "/".join(f"{p['wall_seconds']:.0f}" if p else "-" for p in (ps[0], ps[3]))
            pk = max((p.get("peak_active_max", 0) for p in ps if p), default=0)
            print(f"| {fpw} | {lab} | " + " | ".join(fmt(p) for p in ps) + f" | {e} | {pk} | {w} |")
    print("\n## P(elim) first / later (per frame)\n")
    for fpw in (64, 128, 1024):
        for lab in ("unsat_checks", "S1", "qbeam"):
            ps = [get(lab, fpw, s) for s in SNRS]
            if any(ps):
                print(f"| {fpw} | {lab} | " + " | ".join(
                    f"{p['p_elim_first']:.2g}/{p['p_elim_later']:.2g}" if p and "p_elim_first" in p else "-" for p in ps) + " |")
    off = {}
    for w in ("old", "new"):
        f = OUT / f"offline_{w}.json"
        if f.exists():
            off[w] = json.load(open(f))
    pooled = json.load(open(ROOT / "RESULTS/prune_scores/offline_pooled.json"))["dumps"]
    for w, o in off.items():
        print(f"\n## offline ({w} dumps): lost/events (AUC)\n")
        for dn, d in o.items():
            sc = d["scores"]
            print(f"### {dn} ({d['meta']['frames']} frames)  clamp_stats {d['clamp_stats']}\n")
            if "first" in next(iter(sc.values())):
                for n, r in sc.items():
                    print(f"| {n} | {r['first']['lost']:.0f}/{r['first']['events']} | {r['later']['lost']:.0f}/{r['later']['events']} |")
                if w == "old" and dn in pooled:
                    r = pooled[dn]["scores"]["clogit_3"]
                    print(f"| S2 cross-fit | {r['first']['lost']:.0f}/{r['first']['events']} | {r['later']['lost']:.0f}/{r['later']['events']} |")
                continue
            print("| score | " + " | ".join(KEYS) + " |")
            print("|---|" + "---|" * len(KEYS))
            for n, r in sc.items():
                print(f"| {n} | " + " | ".join(f"{r[k]['lost']:.0f}/{r[k]['events']} ({r[k]['auc']:.3f})" for k in KEYS) + " |")
            if w == "old" and dn in pooled:
                r = pooled[dn]["scores"]["clogit_3"]
                print("| S2 cross-fit | " + " | ".join(f"{r[k]['lost']:.0f}/{r[k]['events']} ({r[k]['auc']:.3f})" for k in KEYS) + " |")
            print()
    json.dump(dict(fer=allp, offline=off), open(OUT / "prune_qbeam.json", "w"), indent=1)


if __name__ == "__main__":
    main()
