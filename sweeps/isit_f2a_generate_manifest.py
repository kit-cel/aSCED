# pylint: disable=invalid-name
"""Writes sweeps/isit_f2a_manifest.csv + RESULTS/isit_f2a/cost_estimate.json for WP F2A (sweeps/isit_f2a_run.py).

Grid: 4 scores (S1, unsat, qbeam, genie) x B in {32, ..., 2048} (W0 = B / 2, W = min(W0, 64)) at 3.0 dB, ALL on the
same frames: stream role 5 ("revision"), batch size 20000, batches [0, 75) = 1.5e6 frames, as
  shard 0 = batches [0, 50)  (the frames of the plotted S1 B 32 / 64 / 256 points; S1 twins = bit-identity check)
  shard 1 = batches [50, 75) (extension of the same stream)
One task per (score, width group, shard); width groups balance wall time: {32, 64, 128, 256}, {512, 1024}, {2048}.
Cost model (core-s per frame, 32 threads): B 32 / 64 / 256 = measured on these frames by the revision run (job
617204: 116 / 157 / 223 s for 1e6 frames -> 0.0037 / 0.0050 / 0.0071); B 128 = 0.77 x B 256 (prune_scores 0001 vs
0005 wall-time ratio per frame); B 512 / 1024 / 2048 = 1.69 / 2.25 / 3.10 x B 256 (beam_fpw 0009 / 0013 / 0017 vs
0005 per-frame wall-time ratio, +7 / +14 / +28 % margin for the S1 scoring at the wide first prune; local pilot
bitid_smoke: 15-29 core-ms per frame at B 2048 on 1500-frame batches).  Same model for every score (unsat / qbeam
have no Bethe scoring: slight overestimate).
Expected FE: FER of the existing sources (beam_fpw, prune_qbeam, prune_scores, isit_ablation, isit_revision) or a
guess where none exists (marked '~').
  <beam_search>/.venv-isit/bin/python sweeps/isit_f2a_generate_manifest.py
"""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WIDTHS = (32, 64, 128, 256, 512, 1024, 2048)
SCORES = ("S1", "unsat", "qbeam", "genie")
GROUPS = ((32, 64, 128, 256), (512, 1024), (2048,))
SHARDS = ((0, 0, 50), (1, 50, 75))
BSZ = 20000
SNR = 3.0
CORE_S = {32: 0.0037, 64: 0.0050, 128: 0.0055, 256: 0.0071, 512: 0.0120, 1024: 0.0160, 2048: 0.0220}
FER = {  # 3.0 dB point estimates of the existing sources ('~' = guess)
    "S1": {32: 1.129e-3, 64: 7.10e-4, 128: 4.89e-4, 256: 4.44e-4, 512: "~4.0e-4", 1024: "~3.7e-4", 2048: "~3.5e-4"},
    "unsat": {32: 2.18e-3, 64: "~1.5e-3", 128: 9.21e-4, 256: 7.02e-4, 512: 6.32e-4, 1024: 4.84e-4, 2048: 4.25e-4},
    "qbeam": {32: "~2.2e-3", 64: "~1.5e-3", 128: 8.66e-4, 256: 7.50e-4, 512: "~6.0e-4", 1024: "~5.0e-4",
              2048: 4.52e-4},
    "genie": {32: "~4.0e-4", 64: "~3.5e-4", 128: "~3.1e-4", 256: 2.99e-4, 512: "~2.9e-4", 1024: "~2.9e-4",
              2048: "~2.9e-4"},
}
FER_SRC = {
    "S1": "B32/64/256 isit_revision (these frames); B128 prune_scores 0001 (T1000, other frames)",
    "unsat": "B32 beam_fpw 0021 (bw16 fpw16); B128-2048 beam_fpw 0001/0005/0009/0013/0017 (T1000, other frames)",
    "qbeam": "B128/256/2048 prune_qbeam 0001/0005/0009 (T1000, other frames)",
    "genie": "B256 isit_ablation 0023 (v11); B128 prune_scores 0029 is the unsat-ranked genie (GA), not v11",
}
LIB_COMMIT, LIB_MD5 = "06e3651", "26032045a3a0721e2de570a79ba45a33"


def fer(score, B):
    v = FER[score][B]
    return float(v.lstrip("~")) if isinstance(v, str) else v


def main():
    rows, per_point, task = [], {}, 0
    for k, b0, b1 in SHARDS:
        nfr = (b1 - b0) * BSZ
        for score in SCORES:
            for grp in GROUPS:
                task += 1
                vs = [f"{score}_B{B}" for B in grp]
                core_h = sum(CORE_S[B] * nfr for B in grp) / 3600
                rows.append(dict(task=task, stage="ISIT_F2A", snr=f"{SNR:.1f}", variants=";".join(vs), lib="abl",
                                 batch_size=BSZ, shard=k, batch0=b0, batch1=b1, frames=nfr,
                                 expected_fe=";".join(f"{v}:{fer(score, B) * nfr:.0f}" for v, B in zip(vs, grp)),
                                 est_core_h=f"{core_h:.2f}", cpus=32, lib_commit=LIB_COMMIT, lib_so_md5=LIB_MD5))
                for v, B in zip(vs, grp):
                    p = per_point.setdefault(v, dict(score=score, B=B, W=min(B // 2, 64), W0=B // 2, frames=0,
                                                     est_core_h=0.0, tasks=[], fer_est=FER[score][B],
                                                     core_s_per_frame=CORE_S[B]))
                    p["frames"] += nfr
                    p["est_core_h"] += CORE_S[B] * nfr / 3600
                    p["tasks"].append(task)
    for p in per_point.values():
        p["expected_fe"] = round(fer(p["score"], p["B"]) * p["frames"])
    out = HERE / "isit_f2a_manifest.csv"
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    tot = sum(float(r["est_core_h"]) for r in rows)
    est = dict(total_est_core_h=tot, tasks=len(rows), cpus_per_task=32, frames_per_point=75 * BSZ,
               wall_h_per_task_est={r["task"]: float(r["est_core_h"]) / 32 for r in rows},
               fer_sources=FER_SRC, model=__doc__.split("Cost model")[1].split("Expected FE")[0].strip(),
               per_point=per_point)
    (ROOT / "RESULTS" / "isit_f2a").mkdir(parents=True, exist_ok=True)
    with open(ROOT / "RESULTS" / "isit_f2a" / "cost_estimate.json", "w") as f:
        json.dump(est, f, indent=1)
    print(f"{out}: {len(rows)} tasks, est {tot:.1f} core-h (compute), max task "
          f"{max(float(r['est_core_h']) for r in rows):.2f} core-h")
    low = {v: p["expected_fe"] for v, p in per_point.items() if p["expected_fe"] < 350}
    print("expected FE < 350:", low)


if __name__ == "__main__":
    main()
