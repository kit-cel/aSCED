# pylint: disable=invalid-name
"""Collect sweeps/isit_ec128_run.py outputs (skeleton): per point and decoder FER / effort / error classes, paired
per-frame tables (EC vs BSD-256 / retuned; ablations vs EC on the common batches), FE-target status + extension rows.

  .venv-isit/bin/python sweeps/isit_ec128_collect.py --out RESULTS/isit_ec128 [--paired] [--manifest ...]
Writes <out>/summary.json and prints markdown tables.  Reads the shard jsons (totals) and, with --paired, the
per-batch npz (raw, never committed).  NOT `uv run`.
"""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

TARGET = 300


def load_points(out):
    pts = defaultdict(list)
    for js in sorted((out / "raw").glob("*/snr*/shard*.json")):
        s = json.load(open(js))
        pts[(s["group"], s["snr"])].append(s)
    return pts


def merge(shards):
    tot = {}
    for s in shards:
        for d, t in s["totals"].items():
            m = tot.setdefault(d, dict(frames=0, fe=0, no_cw=0, wrong_cw=0, wrong_cw_ml=0, wrong_cw_nonml=0,
                                       effort=0, scored=0, latency_sum=0, latency_max=0, peak_max=0, seconds=0.0,
                                       outcomes={}, tx_found={}, ec={}))
            for k in ("frames", "fe", "no_cw", "wrong_cw", "wrong_cw_ml", "wrong_cw_nonml", "effort", "scored",
                      "latency_sum", "seconds"):
                m[k] += t[k]
            m["latency_max"] = max(m["latency_max"], t["latency_max"])
            m["peak_max"] = max(m["peak_max"], t["peak_max"])
            for key in ("outcomes", "tx_found"):
                for k, v in t[key].items():
                    m[key][k] = m[key].get(k, 0) + v
            for k, v in t.get("ec", {}).items():
                if isinstance(v, dict):
                    dd = m["ec"].setdefault(k, {})
                    for kk, vv in v.items():
                        dd[kk] = dd.get(kk, 0) + vv
                else:
                    m["ec"][k] = m["ec"].get(k, 0) + v
    for m in tot.values():
        f = max(m["frames"], 1)
        m.update(fer=m["fe"] / f, effort_per_frame=m["effort"] / f, scored_per_frame=m["scored"] / f,
                 effort_incl_scoring=(m["effort"] + m["scored"]) / f, latency_mean=m["latency_sum"] / f,
                 core_s_per_frame=None)
    return tot


def batches_of(out, group, snr):
    d = out / "raw" / group / f"snr{snr:g}"
    return {int(p.stem[1:]): p for p in d.glob("shard*/b*.npz")}


def full_fe(z, dec):
    """Frame-error vector over the whole batch (non-stored frames are correct for every decoder)."""
    fe = np.zeros(int(z["n_frames"]), dtype=bool)
    fe[z["idx"]] = z[f"{dec}__fe"]
    return fe


def paired(out, snr, group_a, dec_a, group_b, dec_b):
    """2x2 table on the frames decoded by both (same batch, same frame index; same LLRs asserted via sha1)."""
    A, B = batches_of(out, group_a, snr), batches_of(out, group_b, snr)
    tab = np.zeros((2, 2), dtype=np.int64)  # [a error][b error]
    n_b = 0
    for b in sorted(set(A) & set(B)):
        za = np.load(A[b])
        zb = za if A[b] == B[b] else np.load(B[b])
        assert str(za["llr_sha1"]) == str(zb["llr_sha1"]) and int(za["n_frames"]) == int(zb["n_frames"])
        ea, eb = full_fe(za, dec_a), full_fe(zb, dec_b)
        for i in (0, 1):
            for j in (0, 1):
                tab[i, j] += int(((ea == i) & (eb == j)).sum())
        n_b += 1
    return dict(a=f"{group_a}:{dec_a}", b=f"{group_b}:{dec_b}", batches=n_b, both_ok=int(tab[0, 0]),
                a_only_err=int(tab[1, 0]), b_only_err=int(tab[0, 1]), both_err=int(tab[1, 1]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="RESULTS/isit_ec128")
    ap.add_argument("--manifest", default="sweeps/isit_ec128_manifest.csv")
    ap.add_argument("--paired", action="store_true")
    a = ap.parse_args()
    out = Path(a.out)
    pts = load_points(out)
    summary = {}
    print("| group | Eb/N0 | decoder | FER (FE / frames) | BP it./fr | incl. scoring | lat. mean/max | peak | "
          "no cw | wrong cw ML / non-ML | outcomes |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for (g, snr), shards in sorted(pts.items()):
        tot = merge(shards)
        summary[f"{g}_{snr:g}"] = dict(group=g, snr=snr, shards=len(shards),
                                       batches=sorted(b for s in shards for b in s["batches_done"]), totals=tot)
        for d, m in tot.items():
            print(f"| {g} | {snr:g} | {d} | {m['fer']:.3e} ({m['fe']} / {m['frames']}) | {m['effort_per_frame']:.1f} | "
                  f"{m['effort_incl_scoring']:.1f} | {m['latency_mean']:.1f} / {m['latency_max']} | {m['peak_max']} | "
                  f"{m['no_cw']} | {m['wrong_cw_ml']} / {m['wrong_cw_nonml']} | {m['outcomes']} |")
        if a.paired:
            pr = []
            if g == "main":
                for ref in ("bsd256", "bsd256rt"):
                    if "ec" in tot and ref in tot:
                        pr.append(paired(out, snr, g, "ec", g, ref))
            elif g == "abl" and ("main", snr) in pts:
                for d in tot:
                    pr.append(paired(out, snr, g, d, "main", "ec"))
            summary[f"{g}_{snr:g}"]["paired"] = pr
            for p in pr:
                print(f"  paired {p}")
    # FE-target status (stop decoders of the manifest rows) + suggested extension rows
    if Path(a.manifest).exists():
        rows = list(csv.DictReader(open(a.manifest)))
        need = defaultdict(lambda: [0, set(), 0])
        for r in rows:
            key = (r["group"], float(r["snr"]))
            need[key][0] = int(r["target_fe"])
            need[key][1] |= set(r["stop_decoders"].split(";"))
            need[key][2] = max(need[key][2], int(r["b1"]))
        for (g, snr), (target, decs, bmax) in sorted(need.items()):
            tot = summary.get(f"{g}_{snr:g}", {}).get("totals", {})
            fe = {d: tot.get(d, {}).get("fe", 0) for d in decs}
            ok = min(fe.values()) >= target
            print(f"status {g} {snr:g} dB: FE {fe} target {target} -> {'OK' if ok else 'BELOW TARGET'}"
                  + ("" if ok else f" (extend: new row with b0 = {bmax})"))
    json.dump(summary, open(out / "summary.json", "w"), indent=1)


if __name__ == "__main__":
    main()
