# pylint: disable=invalid-name
"""Offline prune-candidate dump with the qbeam feature (lib feature/prune-score-qbeam, .venv-qb).

Identical to sweeps/prunescore_dump.py (same config, frames for the same --seed / --batch, same decoding:
the lib is bit-identical at defaults and with the dump on) but keeps only the columns in KEEP (incl. the new
feature `qbeam` = -(sum over unclamped VNs of |sum over the chunk's iterations of LLR_total|) / iters,
Ye-Wecker-Delfosse arXiv:2512.07057 Alg. 3), so the files stay small. Original docstring:

Runs the esD5K5 acu_maxunsat beam decoder (plain H) UNPRUNED up to first_prune_width = FPW (default 1024) with
oracle_trace + prune_dump: every prune_stage() call up to and including the first prune dumps one row per
active candidate (Beam_Search_Decoder::PRUNE_DUMP_COLUMNS: meta + 26 features). Because nothing is pruned
before the first prune, the trajectory up to the stage with > F candidates is EXACTLY the one of a run with
first_prune_width = F, so the stage with n_cand > F is that run's first-prune candidate set, for every F <= FPW.
With --all-stages (and a small --fpw) every later pruning stage is dumped too (later-prune analysis).

Keeps stages with n_cand > --min-cand (float32 rows) and per-batch tallies; saves one npz.
  .venv-psc/bin/python sweeps/prunescore_dump.py --snr 3.0 --frames 1000000 --out RESULTS/prune_scores/dump_snr3.npz
  .venv-qb/bin/python sweeps/qbeam_dump.py --snr 3.0 --frames 600000 --out RESULTS/prune_qbeam/dump_fpw1024_snr3.npz
NOT `uv run`.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prunescore_common as pc  # noqa: E402

KEEP = ("frame", "stage", "round", "n_cand", "prunes", "first_prune", "consistent", "depth", "oracle_found", "unsat",
        "disc", "total_llr", "pm_ch", "bethe_msg", "unsat_min", "n_clamps", "mean_abs", "qbeam")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snr", type=float, required=True)
    ap.add_argument("--bw", type=int, default=64)
    ap.add_argument("--fpw", type=int, default=1024)
    ap.add_argument("--all-stages", action="store_true")
    ap.add_argument("--frames", type=int, default=1_000_000)
    ap.add_argument("--batch", type=int, default=100_000)
    ap.add_argument("--min-cand", type=int, default=16)
    ap.add_argument("--seed", type=int, default=4242)
    ap.add_argument("--num-threads", type=int, default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    threads = a.num_threads or int(os.environ.get("SLURM_CPUS_PER_TASK", 16))
    code, cfg, row = pc.make(a.bw, a.fpw, a.snr)
    cfg.prune_dump_max_records = 2_000_000_000
    cfg.prune_dump_all_stages = a.all_stages
    rows, cols = [], None
    tally = dict(frames=0, errors=0, effort_sum=0, frames_dumped=0)
    t0 = time.time()
    for b in range(a.frames // a.batch):
        cw, llr, L_c = pc.frames(code, a.snr, a.batch, a.seed, b)
        dec, conv, oc, info = pc.ccl.decode_batch(cfg, llr, num_threads=threads, L_c=L_c, oracle_codewords=cw,
                                                  return_info=True)
        err = (dec != cw).any(axis=1)
        tally["frames"] += a.batch
        tally["errors"] += int(err.sum())
        tally["effort_sum"] += int(info["effort"].sum())
        pd = info.get("prune_dump")
        if pd is not None:
            if pd["dropped_frames"]:
                raise SystemExit("prune dump cap hit")
            allc = list(pd["columns"])
            R = pd["rows"]
            keep = R[:, allc.index("n_cand")] > a.min_cand
            R = R[keep][:, [allc.index(c) for c in KEEP]]
            cols = list(KEEP)
            fr = R[:, 0].astype(np.int64)
            tally["frames_dumped"] += int(len(np.unique(fr)))
            # global frame id, actual-run error flag of the frame
            extra = np.stack([b * a.batch + fr, err[fr], oc[fr]], axis=1)
            rows.append(np.concatenate([R, extra], axis=1).astype(np.float32))
            del pd, R
        print(f"[{time.time() - t0:.0f}s] batch {b} frames={tally['frames']} errors={tally['errors']} "
              f"dumped_frames={tally['frames_dumped']} rows={sum(len(r) for r in rows)}", flush=True)
    allr = np.concatenate(rows) if rows else np.zeros((0, 0), np.float32)
    cols = cols + ["gframe", "run_error", "oracle_outcome"]
    meta = dict(row=row, snr=a.snr, bw=a.bw, fpw=a.fpw, all_stages=a.all_stages, seed=a.seed, batch=a.batch,
                min_cand=a.min_cand, wall_seconds=time.time() - t0, columns=cols, **tally)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(a.out, rows=allr, meta=json.dumps(meta))
    print(json.dumps({k: v for k, v in meta.items() if k != "columns"}))


if __name__ == "__main__":
    main()
