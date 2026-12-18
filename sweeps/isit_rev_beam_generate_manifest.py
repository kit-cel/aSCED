# pylint: disable=invalid-name
"""Writes sweeps/isit_rev_beam_manifest.csv (+ sweeps/isit_rev_beam_cost_estimate.json) for
sweeps/isit_rev_beam_run.py (ISIT revision, 5G BG2 (132,66), stream role "revision").

Frame budgets: fixed batch ranges (no error-count stopping), sized for >= ~375 expected FE (>= 300 needed, never
< 200) from the published FER of the same configuration; paired sets share batch ranges (the pair uses the common
batches, see sweeps/isit_rev_beam_collect.py):
  3.0 dB  (batch 20,000):  B256, B256_T105, B64, B32, union on batches [0, 50) = 1.0 M frames;
                           v10_tc8 on [0, 42) = 840 k (pairs with B256 on [0, 42); v10 FER 4.53e-4 -> ~380 FE)
  3.5 dB  (batch 50,000):  B256 [0, 104) = 5.2 M; B64 [0, 70) = 3.5 M; union [0, 170) = 8.5 M
  4.0 dB  (batch 200,000): B256, B256_T105, v02_nostate [0, 200) = 40 M; B64 [0, 140); B32 [0, 85);
                           union [0, 376) = 75.2 M
  4.5 dB  (batch 200,000): B256 [0, 1780) = 356 M; B64 [0, 1240) = 248 M; union [0, 2645) = 529 M
Cost model (cluster core-s per frame, decode_batch): 2 x the Simulation_Env rate of the published run of the same
configuration (job wall x 32 / trials; the inventory's "decode_batch ~ 2x"; the runner now generates frames in
parallel, so this is conservative); union = beam rate x (1 + t_asced / t_beam of the earlier union run at that SNR),
but at least the earlier union run's measured rate (RESULTS/trig_union, RESULTS/isit_extension/trig_union).
Shards keep every task <= ~32 estimated core-h (limit 64). cpus = 8 for tasks < 4 est. core-h, else 32.
  .venv-isit/bin/python sweeps/isit_rev_beam_generate_manifest.py
NOT `uv run`.
"""
import csv
import json
import math
from pathlib import Path

SWEEPS = Path(__file__).resolve().parent
LIBS = {"abl": ("06e3651", "26032045a3a0721e2de570a79ba45a33"), "union": ("6fbc291", "28856482215c33273c4f908322c1dfb9")}
BSZ = {3.0: 20_000, 3.5: 50_000, 4.0: 200_000, 4.5: 200_000}
# published FER (source) per (variant, snr)
FER = {
    ("B256", 3.0): (4.44e-4, "prune_scores 0005 (T1000; 5.00e-4 in isit_ablation 0001 T155)"),
    ("B256", 3.5): (7.28e-5, "prune_scores 0006"), ("B256", 4.0): (9.43e-6, "prune_scores 0007 (9.58e-6 abl 0012)"),
    ("B256", 4.5): (1.055e-6, "prune_scores 0008"),
    ("B64", 3.0): (7.00e-4, "peak64 0001"), ("B64", 3.5): (1.14e-4, "peak64 0002"), ("B64", 4.0): (1.37e-5, "peak64 0003"),
    ("B64", 4.5): (1.52e-6, "peak64 0004"),
    ("B32", 3.0): (1.136e-3, "prune_scores 0009"), ("B32", 4.0): (2.25e-5, "prune_scores 0011"),
    ("v10_tc8", 3.0): (4.53e-4, "isit_ablation 0011"), ("v02_nostate", 4.0): (1.12e-5, "isit_ablation 0014"),
    ("union", 3.0): (3.78e-4, "isit_extension/trig_union snr3"), ("union", 3.5): (4.47e-5, "trig_union X200"),
    ("union", 4.0): (4.99e-6, "trig_union X200"), ("union", 4.5): (7.09e-7, "trig_union X200"),
}
FER[("B256_T105", 3.0)] = FER[("B256", 3.0)]
FER[("B256_T105", 4.0)] = FER[("B256", 4.0)]
# Simulation_Env cluster core-s / frame of the published runs (max over the runs of that config)
SIMENV = {
    ("B256", 3.0): 0.0051, ("B256", 3.5): 0.00127, ("B256", 4.0): 0.000269, ("B256", 4.5): 0.000120,
    ("B64", 3.0): 0.00293, ("B64", 3.5): 0.000694, ("B64", 4.0): 0.000159, ("B64", 4.5): 0.000120,
    ("B32", 3.0): 0.00276, ("B32", 4.0): 0.000215,
    ("v10_tc8", 3.0): 0.157, ("v02_nostate", 4.0): 0.000299,
}
SIMENV[("B256_T105", 3.0)] = SIMENV[("B256", 3.0)]
SIMENV[("B256_T105", 4.0)] = SIMENV[("B256", 4.0)]
# earlier union runs (decode_batch, 32 threads): measured core-s / frame and t_asced / t_beam
UNION_PREV = {3.0: (0.00729, 156 / 286), 3.5: (0.00180, 87 / 140), 4.0: (0.00068, 85 / 162), 4.5: (0.00042, 128 / 325)}
# (snr, variants, lib, batch0, batch1, shards)
PLAN = [
    (3.0, ("B256", "B256_T105", "B64", "B32"), "abl", 0, 50, 1),
    (3.0, ("v10_tc8",), "abl", 0, 42, 3),
    (3.0, ("union",), "union", 0, 50, 1),
    (3.5, ("B256",), "abl", 0, 104, 1),
    (3.5, ("B64",), "abl", 0, 70, 1),
    (3.5, ("union",), "union", 0, 170, 1),
    (4.0, ("B256", "B256_T105", "v02_nostate"), "abl", 0, 200, 1),
    (4.0, ("B64",), "abl", 0, 140, 1),
    (4.0, ("B32",), "abl", 0, 85, 1),
    (4.0, ("union",), "union", 0, 376, 1),
    (4.5, ("B256",), "abl", 0, 1780, 2),
    (4.5, ("B64",), "abl", 0, 1240, 1),
    (4.5, ("union",), "union", 0, 2645, 4),
]
MAX_TASK_CORE_H = 64.0


def rate(variant, snr):
    if variant == "union":
        prev, ratio = UNION_PREV[snr]
        return max(2 * SIMENV[("B256", snr)] * (1 + ratio), prev)
    return 2 * SIMENV[(variant, snr)]


def main():
    rows, cost = [], {}
    task = 0
    for snr, variants, lib, b0, b1, shards in PLAN:
        bsz = BSZ[snr]
        edges = [b0 + round(i * (b1 - b0) / shards) for i in range(shards + 1)]
        for k in range(shards):
            lo, hi = edges[k], edges[k + 1]
            frames = (hi - lo) * bsz
            ch = sum(rate(v, snr) * frames / 3600 for v in variants)
            assert ch <= MAX_TASK_CORE_H / 2, (snr, variants, ch)
            task += 1
            exp_fe = ";".join(f"{v}:{FER[(v, snr)][0] * frames:.0f}" for v in variants)
            rows.append(dict(task=task, stage="ISIT_REVISION", snr=f"{snr:.1f}", variants=";".join(variants), lib=lib,
                             batch_size=bsz, shard=k, batch0=lo, batch1=hi, frames=frames, expected_fe=exp_fe,
                             est_core_h=f"{ch:.2f}", cpus=8 if ch < 4 else 32, lib_commit=LIBS[lib][0],
                             lib_so_md5=LIBS[lib][1]))
            for v in variants:
                c = cost.setdefault(f"{v}@{snr:.1f}", dict(frames=0, est_core_h=0.0, tasks=[], fer_source=FER[(v, snr)][1],
                                                          fer_est=FER[(v, snr)][0], core_s_per_frame=rate(v, snr)))
                c["frames"] += frames
                c["est_core_h"] += rate(v, snr) * frames / 3600
                c["tasks"].append(task)
    for c in cost.values():
        c["expected_fe"] = c["fer_est"] * c["frames"]
        assert c["expected_fe"] >= 360, c
    with open(SWEEPS / "isit_rev_beam_manifest.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    total = sum(float(r["est_core_h"]) for r in rows)
    with open(SWEEPS / "isit_rev_beam_cost_estimate.json", "w") as f:
        json.dump(dict(total_est_core_h=total, per_point=cost, tasks=rows,
                       model="2 x Simulation_Env cluster rate of the published run; union see docstring"), f, indent=1)
    ids32 = [r["task"] for r in rows if r["cpus"] == 32]
    ids8 = [r["task"] for r in rows if r["cpus"] == 8]
    print(f"{len(rows)} tasks, total est. {total:.1f} core-h; 32-cpu tasks {ids32}; 8-cpu tasks {ids8}")
    for r in rows:
        print(f"  {r['task']:>2} {r['snr']} {r['variants']:<28} {r['lib']:<5} [{r['batch0']},{r['batch1']}) x {r['batch_size']}"
              f" = {r['frames'] / 1e6:g} M  exp FE {r['expected_fe']:<40} {r['est_core_h']:>6} core-h  cpus {r['cpus']}")
    assert math.isfinite(total)


if __name__ == "__main__":
    main()
