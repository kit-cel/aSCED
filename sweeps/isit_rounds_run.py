# pylint: disable=invalid-name
"""Per-frame split-round statistics of the headline 5G beam at FER ~1e-3 (RESULTS/isit_rounds/, figure "rounds
histogram"). Companion of the result.json row run by sweeps/isit_task_runner.py (sweeps/isit_rounds_manifest.csv).

Decoder = headline (S1 = bethe_msg + 2 pm_ch every prune, W 64, W0 128 -> peak B 256, after_chunk, max_unsat, I 5,
esD5K5 with accept D <= 5 L_c, T = 155): sweeps/bacross_common.beam_config(snr) (= RESULTS/prune_scores 0005-0008
config) + max_iterations 155. Frames: bacross_common.channel_frames (random codewords, punctured VNs +-1e-10).
FE = any of the 154 positions wrong.

Per frame (decode_batch return_info, freeze_dump_max_records > 0 -> per-round events, diagnostics only):
  t = R = # split rounds performed = latency / 5 - 1 (t = 0: stopped after the root BP; chunk c of the decoder loop
      runs the children of split round c - 1),
  D_t = # BP decoders that ran the chunk of round t = num_active (after freezing) + paths frozen in that chunk
      (Round_Event of loop iteration c = t + 1); D_0 = 1,
  peak = peak_active_paths (= max_t D_t, checked), effort = BP iterations (all paths), class success / error.
Output (JSON): exact histograms of R per class, D_t per t (all / error frames), joint (R, peak), effort sums.

  .venv-isit/bin/python sweeps/isit_rounds_run.py --snr 2.8 --target-errors 1000 --seed 2026121429 \
      --out RESULTS/isit_rounds/raw/perframe_snr2.8.json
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
import bacross_common as bc  # noqa: E402  (chdir's to the repo root)

T_BUDGET, CHUNK, RMAX, DMAX = 155, 5, 31, 257
CLS = ("success", "error")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snr", type=float, required=True)
    ap.add_argument("--target-errors", type=int, default=1000)
    ap.add_argument("--min-frames", type=int, default=0)
    ap.add_argument("--max-frames", type=int, default=100_000_000)
    ap.add_argument("--batch", type=int, default=100_000)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 8)))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    code, cfg, row = bc.beam_config(a.snr)
    cfg.max_iterations = T_BUDGET
    cfg.oracle_trace = False
    cfg.freeze_dump_max_records = 10 ** 12  # per-round events of every split frame (diagnostic only)
    row = dict(row, max_iterations=str(T_BUDGET))
    Gf = bc.generator(code)
    punct = np.asarray(code["puncturing"])

    hR = {c: np.zeros(RMAX, np.int64) for c in CLS}              # R histogram per class
    dec = {c: np.zeros((RMAX, DMAX), np.int64) for c in CLS}     # [t, D_t] over frames reaching round t
    pkR = {c: np.zeros((RMAX, DMAX), np.int64) for c in CLS}     # joint [R, peak]
    eff_sum = {c: 0 for c in CLS}
    nfr = {c: 0 for c in CLS}
    tally = dict(frames=0, errors=0, no_codeword=0, split_frames=0, effort_le_5D=0)
    t0 = time.time()
    b = 0
    while (tally["errors"] < a.target_errors or tally["frames"] < a.min_frames) and tally["frames"] < a.max_frames:
        nb = a.batch
        rng = np.random.default_rng([a.seed, int(round(a.snr * 1000)), b])
        cw, llr, L_c = bc.channel_frames(Gf, punct, a.snr, nb, rng)
        d, conv, _, info = bc.ccl.decode_batch(cfg, llr, num_threads=a.threads, L_c=L_c, return_info=True)
        err = (d != cw).any(axis=1)
        lat = np.asarray(info["latency"], np.int64)
        eff = np.asarray(info["effort"], np.int64)
        pk = np.asarray(info["peak_active_paths"], np.int64)
        assert (lat % CHUNK == 0).all() and lat.max() <= T_BUDGET, "latency not a multiple of the chunk"
        R = lat // CHUNK - 1
        # per-round decoder counts from the round events (frames with >= 2 loop iterations only)
        D = np.zeros((nb, RMAX), np.int64)
        D[:, 0] = 1
        re = info.get("round_events")
        if re is not None and len(re["frame"]):
            fr = np.asarray(re["frame"], np.int64)
            rd = np.asarray(re["round"], np.int64)
            na = np.asarray(re["num_active"], np.int64)
            nf = np.asarray(re["num_frozen"], np.int64)
            o = np.lexsort((rd, fr))
            fr, rd, na, nf = fr[o], rd[o], na[o], nf[o]
            first = np.ones(len(fr), bool)
            first[1:] = fr[1:] != fr[:-1]
            prev_nf = np.where(first, 0, np.roll(nf, 1))
            assert (rd[first] == 1).all(), "round events must start at loop iteration 1"
            assert (rd[~first] == np.roll(rd, 1)[~first] + 1).all(), "non-contiguous round events"
            ran = na + nf - prev_nf
            D[fr, rd - 1] = ran
            last = np.ones(len(fr), bool)
            last[:-1] = fr[:-1] != fr[1:]
            assert np.array_equal(rd[last] - 1, R[fr[last]]), "R(latency) != last round event"
            assert np.array_equal(np.unique(fr), np.nonzero(R > 0)[0]), "round events != split frames"
        assert (R[D[np.arange(nb), 0] == 1] >= 0).all()
        reach = np.arange(RMAX)[None, :] <= R[:, None]
        Dmax = np.where(reach, D, 0).max(axis=1)
        assert np.array_equal(Dmax, pk), "peak_active_paths != max_t D_t"
        assert (D[reach] >= 1).all() and D.max() <= 256
        tally["effort_le_5D"] += int((eff <= CHUNK * np.where(reach, D, 0).sum(axis=1)).sum())
        for ci, c in enumerate(CLS):
            m = err if ci else ~err
            hR[c] += np.bincount(R[m], minlength=RMAX)[:RMAX]
            tt, ff = np.nonzero(reach[m])
            np.add.at(dec[c], (ff, D[m][tt, ff]), 1)
            np.add.at(pkR[c], (R[m], pk[m]), 1)
            eff_sum[c] += int(eff[m].sum())
            nfr[c] += int(m.sum())
        tally["frames"] += nb
        tally["errors"] += int(err.sum())
        tally["no_codeword"] += int((~np.asarray(conv, bool)).sum())
        tally["split_frames"] += int((R > 0).sum())
        b += 1
        print(f"[{time.time() - t0:.0f}s] {a.snr} dB frames {tally['frames']} FE {tally['errors']} "
              f"FER {tally['errors'] / tally['frames']:.3e}", flush=True)
    tally["wall_seconds"] = time.time() - t0
    tally["fer"] = tally["errors"] / tally["frames"]
    assert tally["effort_le_5D"] == tally["frames"], "effort must be <= 5 * sum_t D_t (chunks may stop early)"
    out = dict(info=dict(snr=a.snr, seed=a.seed, batch=a.batch, threads=a.threads, T=T_BUDGET, row=row,
                         lib="channel-code-lib2 feature/isit-ablation @38c9c66 (.venv-isit)",
                         slurm_job=os.environ.get("SLURM_JOB_ID"), host=os.uname().nodename,
                         definitions=__doc__),
               tally=tally, frames_by_class=nfr, effort_sum=eff_sum,
               R_hist={c: hR[c].tolist() for c in CLS},
               decoders_hist={c: dec[c].tolist() for c in CLS},
               peak_by_R={c: pkR[c].tolist() for c in CLS})
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out))
    print("wrote", a.out, tally)


if __name__ == "__main__":
    main()
