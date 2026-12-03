# pylint: disable=invalid-name
"""Part B diagnostic: what does the acu_maxunsat beam decoder know at the moment the FIRST path converges,
and what does continuing buy? (lib feature/beam-tc-earlystop incl. the Taipale-Pursley
freeze statistic `tp`, .venv-tce2, NOT `uv run`).

Decoder: the beamtc/beamscan acu_maxunsat config (beamrules_task_runner.row_config: after_chunk + unsat_checks,
split_policy max_unsat, 5 it/round, max_iterations 1000, MSA 0.75, warm start) with
    target_converged = 64, target_converged_distinct = 1, stop_extra_rounds = KMAX
so it keeps running KMAX rounds after the first freeze; freeze_dump_max_records > 0 dumps every freeze
(Freeze_Event: round, depth, iters/rounds since the path's last split, |LLR| stats, correlation, discrepancy D,
#active, to_oracle, ...) and every round (cumulative effort). Stop rules never change the trajectory before
they stop, so any rule that stops at round <= r1 + KMAX (r1 = round of the first freeze) is replayed EXACTLY
offline: output = min-D frozen codeword up to the stop round (first in freeze order on ties, as the lib),
effort = cumulative effort at the stop round.

Frames: random codewords, BPSK/AWGN exactly as Simulation_Env (decim_calibration.channel_frames).
Per non-trivial frame (>= 2 rounds) we keep compact per-frame arrays (no raw events):
  first-freeze-round features of the selected (min-D) codeword among the paths frozen in round r1,
  and for k = 0..KMAX (stop at round r1 + k): correct_k, effort_k, ndist_k, nfrozen_k, dbest_k, ended_k.
Runs until --target-wrong frames whose first-round selection (= tc=1 output) is a WRONG codeword.

  .venv-tce2/bin/python sweeps/beam_earlystop_diag.py --pcm H_ext --bw 64 --fpw 256 --snr 4.0
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beamrules_task_runner as br  # noqa: E402
import decim_calibration as dc  # noqa: E402

ccl = br.base.ccl
FEAT = ("r1", "n_r1", "ndist_r1", "disc", "corr", "num_flips", "min_abs_llr", "min_abs_llr_tx", "mean_abs_llr",
        "iters_since_split", "rounds_since_split", "depth", "overridden", "num_active", "prev_score",
        "effort_r1", "latency_r1", "sumabs", "L_c")


def make_cfg(pcm, bw, fpw, snr, kmax, dump):
    row = dict(tag="diag", pcm=pcm, architecture="beam", beam_width=str(bw), prune_timing="after_chunk",
               score_policy="unsat_checks", split_top_k="1", split_policy="max_unsat", mask="all",
               beam_initial_iters="0", first_prune_width=str(fpw), snr=str(snr))
    code, cfg, meta, _ = br.row_config(row)
    cfg.target_converged = 64
    cfg.target_converged_distinct = True
    cfg.stop_extra_rounds = kmax
    cfg.freeze_dump_max_records = dump
    return code, cfg, row


def summarize(fe, re, frames, kmax, llr, L_c):
    """Per non-trivial frame compact arrays (see module doc)."""
    ff = fe["frame"]
    rf = re["frame"]
    K = kmax + 1
    nf = len(frames)
    out = {f: np.full(nf, np.nan) for f in FEAT}
    for f in ("correct", "effort", "ndist", "nfrozen", "dbest", "ended"):
        out[f] = np.zeros((nf, K), dtype=np.float64)
    out["has_freeze"] = np.zeros(nf, dtype=bool)
    out["tp"] = np.full((nf, fe["tp"].shape[1] if "tp" in fe else 1), np.nan)
    out["rounds"] = np.zeros(nf, dtype=np.int32)
    fs = np.searchsorted(ff, frames, "left")
    fe_end = np.searchsorted(ff, frames, "right")
    rs = np.searchsorted(rf, frames, "left")
    re_end = np.searchsorted(rf, frames, "right")
    rnd, disc, toc, did = fe["round"], fe["disc"], fe["to_oracle"], fe["distinct_id"]
    for j, fr in enumerate(frames):
        a, b = fs[j], fe_end[j]
        ra, rb = rs[j], re_end[j]
        rr = re["round"][ra:rb]
        reff = re["cum_effort"][ra:rb]
        out["rounds"][j] = rr[-1]
        if b == a:
            continue
        out["has_freeze"][j] = True
        r = rnd[a:b]
        d = disc[a:b]
        r1 = r.min()
        sel0 = None
        for k in range(K):
            R = r1 + k
            m = r <= R
            dd = np.where(m, d, np.inf)
            s = int(np.argmin(dd))  # first index on ties = freeze order
            if k == 0:
                sel0 = s
            out["correct"][j, k] = toc[a + s] == 1
            out["dbest"][j, k] = dd[s]
            out["ndist"][j, k] = did[a:b][m].max() + 1
            out["nfrozen"][j, k] = m.sum()
            ri = np.searchsorted(rr, R, "right") - 1
            out["effort"][j, k] = reff[ri]
            out["ended"][j, k] = R >= rr[-1]
        e = a + sel0
        out["r1"][j] = r1
        out["n_r1"][j] = (r == r1).sum()
        out["ndist_r1"][j] = out["ndist"][j, 0]
        for f in ("disc", "corr", "num_flips", "min_abs_llr", "min_abs_llr_tx", "mean_abs_llr", "iters_since_split",
                  "rounds_since_split", "depth", "overridden", "num_active", "prev_score"):
            out[f][j] = fe[f][e]
        out["effort_r1"][j] = fe["cum_effort"][e]
        if "tp" in fe:
            out["tp"][j] = fe["tp"][e]
        out["latency_r1"][j] = fe["cum_latency"][e]
        out["sumabs"][j] = np.abs(llr[fr]).sum()
        out["L_c"][j] = L_c
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pcm", default="H_ext")
    ap.add_argument("--bw", type=int, default=64)
    ap.add_argument("--fpw", type=int, default=256)
    ap.add_argument("--snr", type=float, default=4.0)
    ap.add_argument("--kmax", type=int, default=15)
    ap.add_argument("--target-wrong", type=int, default=300)
    ap.add_argument("--max-frames", type=int, default=200_000_000)
    ap.add_argument("--batch", type=int, default=200_000)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--dump", type=int, default=200_000_000)
    ap.add_argument("--num-threads", type=int, default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    threads = a.num_threads or int(os.environ.get("SLURM_CPUS_PER_TASK", 8))
    code, cfg, row = make_cfg(a.pcm, a.bw, a.fpw, a.snr, a.kmax, a.dump)
    short = "Hext" if a.pcm == "H_ext" else "H"
    out = Path(a.out or br.base.RESULTS_ROOT / "beam_earlystop" /
               f"diag_{short}_bw{a.bw}_fpw{a.fpw}_snr{a.snr:g}_K{a.kmax}.npz")
    out.parent.mkdir(parents=True, exist_ok=True)
    acc = {}
    tally = dict(frames=0, trivial_frames=0, trivial_errors=0, nontrivial_frames=0, diag_errors=0, batches=0,
                 dropped_frames=0, wrong_first=0, max_effort_frame=0)
    t0 = time.time()
    b = 0

    def save(final):
        arrays = {k: np.concatenate(v) for k, v in acc.items()}
        info = dict(pcm=a.pcm, bw=a.bw, fpw=a.fpw, snr=a.snr, kmax=a.kmax, seed=a.seed, batch=a.batch,
                    config_row=row, wall_seconds=time.time() - t0, num_threads=threads, final=final, **tally)
        tmp = out.with_suffix(".tmp.npz")
        np.savez_compressed(tmp, info=json.dumps(info), **arrays)
        os.replace(tmp, out)
        return info

    while tally["wrong_first"] < a.target_wrong and tally["frames"] < a.max_frames:
        rng = np.random.default_rng([a.seed, int(a.snr * 1000), b])
        cw, llr, L_c = dc.channel_frames(code, a.snr, a.batch, rng)
        dec, conv, oc, info = ccl.decode_batch(cfg, llr, num_threads=threads, L_c=L_c, oracle_codewords=cw,
                                               return_info=True)
        err = (dec != cw).any(axis=1)
        fe, re = info.get("freeze_events"), info.get("round_events")
        if fe is None:
            fe = {k: np.zeros(0) for k in ("frame",)}
            re = {k: np.zeros(0) for k in ("frame",)}
            frames = np.zeros(0, dtype=np.int64)
        else:
            if fe["dropped_frames"]:
                tally["dropped_frames"] += int(fe["dropped_frames"])
                raise SystemExit("freeze dump cap hit: raise --dump")
            frames = np.unique(re["frame"]).astype(np.int64)
        nontriv = np.zeros(a.batch, dtype=bool)
        nontriv[frames] = True
        tally["frames"] += a.batch
        tally["trivial_frames"] += int((~nontriv).sum())
        tally["trivial_errors"] += int((err & ~nontriv).sum())
        tally["nontrivial_frames"] += len(frames)
        tally["diag_errors"] += int(err.sum())
        tally["max_effort_frame"] = max(tally["max_effort_frame"], int(info["effort"].max()))
        if len(frames):
            s = summarize(fe, re, frames, a.kmax, llr, L_c)
            s["batch"] = np.full(len(frames), b, dtype=np.int32)
            s["frame"] = frames.astype(np.int32)
            s["final_effort"] = info["effort"][frames].astype(np.float64)
            s["final_error"] = err[frames]
            s["oracle_outcome"] = oc[frames]
            s["converged"] = conv[frames]
            tally["wrong_first"] += int((s["has_freeze"] & (s["correct"][:, 0] == 0)).sum())
            for k, v in s.items():
                acc.setdefault(k, []).append(v)
        # effort of trivial frames (sum) for the per-frame average
        tally["trivial_effort_sum"] = tally.get("trivial_effort_sum", 0) + int(info["effort"][~nontriv].sum())
        tally["batches"] += 1
        b += 1
        if b % 5 == 0:
            inf = save(False)
            print(f"[{time.time() - t0:.0f}s] frames={inf['frames']} nontriv={inf['nontrivial_frames']} "
                  f"wrong_first={inf['wrong_first']} diag_err={inf['diag_errors']}", flush=True)
    inf = save(True)
    print(json.dumps(inf))


if __name__ == "__main__":
    main()
