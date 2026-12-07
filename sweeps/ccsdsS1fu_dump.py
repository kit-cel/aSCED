# pylint: disable=invalid-name
"""Offline prune-candidate dump on CCSDS (follow-up of RESULTS/ccsds_S1: why S1 W0 128 stays above old W0 1024 on
CCSDS(256,128)). Lib channel-code-lib2 feature/prune-score-qbeam @b673d77 (.venv-qb; bit-identical to .venv-psc at
defaults / S1 / with the dump on, plus the `qbeam` feature column).

Decoder = sweeps/ccsdsS1_task_runner.row_config of a ccsdsS1-style row (acu max_unsat bw64 esD5K5, MSA 0.75
flooding, 5 it/round, T 1000, warm start, clamp 30, plain CCSDS H), with prune_dump on -- the CCSDS analogue of
sweeps/prunescore_dump.py / sweeps/qbeam_dump.py (5G):
  --fpw 1024 --score old            unpruned up to the first prune: first-prune candidate set of every W0 = F <= 1024
  --fpw 64 --all-stages --score S1  real S1 W0 64 run (row B), every prune dumped (first vs later prunes)
  --fpw 64 --all-stages --score old real unsat_checks W0 64 run (5G-style later-prune dump)
Frames: random codewords from G (BPSK + AWGN, Eb/N0, R = k/n, LLR = (1 - 2c + noise) L_c, L_c = 2/sigma^2 =
4 R Eb/N0, as Simulation_Env). Rows with n_cand > --min-cand are kept (all 37 dump columns + gframe, run_error,
oracle_outcome).
  .venv-qb/bin/python sweeps/ccsdsS1fu_dump.py --pcm CCSDS256 --snr 3.0 --frames 200000 \\
      --out RESULTS/ccsds_S1_followup/dump_CCSDS256_fpw1024_snr3.npz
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
import ccsdsS1_task_runner as cr  # noqa: E402  (chdir's to the repo root)

ccl = cr.base.ccl
S1 = dict(prune_score="linear", prune_weights="bethe_msg:1;pm_ch:2", prune_stages="all", prune_genie=0)
OLD = dict(prune_score="", prune_weights="", prune_stages="", prune_genie=0)


def make_row(pcm, fpw, snr, score="old", weights=None):
    o = dict(OLD if score == "old" else S1)
    if weights:
        o["prune_weights"] = weights
    return dict(tag=f"{pcm}_bw64_fpw{fpw}_esD5K5_{score}", config="dump", pcm=pcm, architecture="beam",
                beam_width="64", prune_timing="after_chunk", score_policy="unsat_checks", split_top_k="1",
                split_policy="max_unsat", mask="all", beam_initial_iters="0", first_prune_width=str(fpw),
                target_converged="64", target_converged_distinct="1", stop_extra_rounds="5",
                accept_max_discrepancy=f"{5.0 * 2 * 10 ** (snr / 10):.6f}", snr=str(snr),
                **{k: str(v) for k, v in o.items()})


def frames(G, snr, num, seed, b):
    rng = np.random.default_rng([seed, int(round(snr * 1000)), b])
    k, n = G.shape
    cw = ((rng.integers(0, 2, (num, k)) @ G) % 2).astype(np.uint8)
    sigma = np.sqrt(1.0 / (2.0 * (k / n) * 10 ** (snr / 10)))
    L_c = 2.0 / sigma ** 2
    llr = ((1.0 - 2.0 * cw) + sigma * rng.standard_normal(cw.shape)) * L_c
    return cw, llr, L_c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pcm", default="CCSDS256")
    ap.add_argument("--snr", type=float, required=True)
    ap.add_argument("--fpw", type=int, default=1024)
    ap.add_argument("--score", default="old", choices=("old", "S1"))
    ap.add_argument("--all-stages", action="store_true")
    ap.add_argument("--frames", type=int, default=200_000)
    ap.add_argument("--batch", type=int, default=50_000)
    ap.add_argument("--min-cand", type=int, default=16)
    ap.add_argument("--seed", type=int, default=7373)
    ap.add_argument("--num-threads", type=int, default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    threads = a.num_threads or int(os.environ.get("SLURM_CPUS_PER_TASK", 16))
    row = make_row(a.pcm, a.fpw, a.snr, a.score)
    code, cfg, meta_, allowed = cr.row_config(row)
    cfg.oracle_trace = True
    cfg.prune_dump_max_records = 2_000_000_000
    cfg.prune_dump_all_stages = a.all_stages
    G = np.asarray(code["G"], dtype=np.int64)
    assert not ((G @ np.asarray(code["H"]).T) % 2).any()
    rows, cols = [], None
    tally = dict(frames=0, errors=0, effort_sum=0, frames_dumped=0)
    t0 = time.time()
    for b in range(a.frames // a.batch):
        cw, llr, L_c = frames(G, a.snr, a.batch, a.seed, b)
        dec, conv, oc, info = ccl.decode_batch(cfg, llr, num_threads=threads, L_c=L_c, oracle_codewords=cw,
                                               return_info=True)
        err = (dec != cw).any(axis=1)
        tally["frames"] += a.batch
        tally["errors"] += int(err.sum())
        tally["effort_sum"] += int(info["effort"].sum())
        pd = info.get("prune_dump")
        if pd is not None:
            if pd["dropped_frames"]:
                raise SystemExit("prune dump cap hit")
            cols = list(pd["columns"])
            R = pd["rows"]
            R = R[R[:, cols.index("n_cand")] > a.min_cand]
            fr = R[:, 0].astype(np.int64)
            tally["frames_dumped"] += int(len(np.unique(fr)))
            extra = np.stack([b * a.batch + fr, err[fr], oc[fr]], axis=1)
            rows.append(np.concatenate([R, extra], axis=1).astype(np.float32))
            del pd, R
        # per-frame outcome tallies (all frames, not only dumped ones)
        for v, c in zip(*np.unique(oc, return_counts=True)):
            tally[f"oc{int(v)}"] = tally.get(f"oc{int(v)}", 0) + int(c)
        print(f"[{time.time() - t0:.0f}s] batch {b} frames={tally['frames']} errors={tally['errors']} "
              f"dumped_frames={tally['frames_dumped']} rows={sum(len(r) for r in rows)}", flush=True)
    allr = np.concatenate(rows) if rows else np.zeros((0, 0), np.float32)
    cols = cols + ["gframe", "run_error", "oracle_outcome"]
    meta = dict(row=row, pcm=a.pcm, snr=a.snr, bw=64, fpw=a.fpw, score=a.score, all_stages=a.all_stages, seed=a.seed,
                batch=a.batch, min_cand=a.min_cand, wall_seconds=time.time() - t0, columns=cols, **tally)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(a.out, rows=allr, meta=json.dumps(meta))
    print(json.dumps({k: v for k, v in meta.items() if k != "columns"}))


if __name__ == "__main__":
    main()
