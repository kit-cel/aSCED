# pylint: disable=invalid-name
"""ISIT low-SNR extension of the effort-triggered union (RESULTS/isit_extension/trig_union/): a copy of
sweeps/trigunion_run.py (job 597513, RESULTS/trig_union) with exactly three changes:
  (1) the beam has the paper's per-path latency budget T = 155 (D6; trig_union used T = 1000, never binding there),
  (2) fresh seed 20261214 (asserted != 20261204 beam_asced_cross, != 20261207 trig_union), raw output under
      RESULTS/isit_extension/trig_union/raw,
  (3) lib channel-code-lib2 feature/isit-ablation (off feature/beam-cap @2961076; .venv-isit): S1 / qbeam /
      unsat decoding bit-identical to feature/beam-cap (3 configs x 3000 frames checked) and to b673d77 (.venv-qb)
      for S1 [CAP README].
Original docstring follows.

Effort-triggered union beam + aSCED-48 as a FIXED decoder rule, on fresh frames (RESULTS/trig_union/).

Rule (threshold X chosen a priori = 200; 100 / 400 = sensitivity, evaluated offline on the same frames):
  1. the headline beam (S1, W 64, W0 128, esD5K5; sweeps/bacross_common.beam_config, identical to
     RESULTS/beam_asced_cross) decodes EVERY frame.
  2. trigger: the beam split (root BP-5 not converged) AND spent > X BP iterations (lib effort).
  3. on triggered frames aSCED-48 (ungated ensemble, bacross_common.asced_config) also decodes; output = the valid
     candidate with the larger correlation (= min channel discrepancy); exact ties between different candidates
     count as errors (same semantics as bacross_collect's "Cheaper union").
aSCED-48 runs on every frame with split & beam effort > --trig-min (100), so thresholds >= 100 can be evaluated.
Frames: bacross_common.channel_frames, rng = default_rng([seed, round(1000 snr), shard, batch]) with
seed 20261207 (beam_asced_cross used 20261204 only) -> independent of every frame of beam_asced_cross.
Stops after --frames frames (fixed budget, no error-count stopping -> no stopping-rule bias) or, if
--target-errors is given, when the union at every threshold has >= that many errors in this shard.
Stored (RESULTS/trig_union/raw/snr<snr>_s<shard>.npz, checkpointed every 10 min, resumable):
  per triggered frame (split & b_eff > trig-min): flags, efforts, oracle class, correlations;
  per beam-wrong or triggered-and-aSCED-wrong frame: LLRs, sent word, both outputs;
  aggregates (frames, beam effort / latency sums, beam errors, split count, per threshold: union errors,
  triggered count, aSCED effort sum).
  .venv-isit/bin/python sweeps/isit_trigunion_run.py --snr 2.0 --shard 0 --frames 2e5
NOT `uv run`.
"""
import argparse
import json
import os
import time
from pathlib import Path

import numpy as np

import bacross_common as bc  # noqa: E402  (chdir's to the repo root)

OUT_ROOT = Path("RESULTS/isit_extension/trig_union/raw")
SEED = 20261214
MAX_ITERATIONS = 155  # paper budget T (D6)
THRESHOLDS = (100, 200, 400)
PER_TRIG = dict(gidx=np.int64, b_ok=bool, b_valid=bool, a_ok=bool, a_valid=bool, b_eff=np.uint32, b_lat=np.uint32,
                a_eff=np.uint32, b_oracle=np.int8, corr_truth=np.float64, corr_b=np.float64, corr_a=np.float64)
PER_INT = dict(gidx=np.int64, trig=bool, split=bool, b_eff=np.uint32, b_oracle=np.int8, llr=np.float64,
               cw=np.uint8, b_dec=np.uint8, a_dec=np.uint8)


def union_err(trig, b_ok, b_valid, a_ok, a_valid, corr_b, corr_a):
    pick_a = trig & a_valid & (~b_valid | (corr_a > corr_b))
    tie = trig & a_valid & b_valid & (corr_a == corr_b) & (a_ok != b_ok)
    return ~(np.where(pick_a, a_ok, b_valid & b_ok) & ~tie)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snr", type=float, required=True)
    ap.add_argument("--shard", type=int, required=True)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--frames", type=float, default=1e10, help="fixed frame budget of this shard (cap 1e10)")
    ap.add_argument("--target-errors", type=int, default=None)
    ap.add_argument("--trig-min", type=int, default=min(THRESHOLDS))
    ap.add_argument("--batch", type=int, default=200_000)
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 8)))
    ap.add_argument("--out", default=None)
    ap.add_argument("--checkpoint-seconds", type=float, default=600)
    a = ap.parse_args()
    assert a.seed not in (20261204, 20261207), "seed of beam_asced_cross / trig_union"
    out = Path(a.out or OUT_ROOT / f"snr{a.snr:g}_s{a.shard}.npz")
    out.parent.mkdir(parents=True, exist_ok=True)

    code, bcfg, row = bc.beam_config(a.snr)
    bcfg.max_iterations = MAX_ITERATIONS
    row = dict(row, max_iterations=MAX_ITERATIONS)
    acfg, ameta = bc.asced_config(code)
    H, punct = code["H"], np.asarray(code["puncturing"])
    Gf = bc.generator(code)

    agg = dict(frames=0, batches=0, b_eff_sum_all=0, b_lat_sum_all=0, err_beam=0, n_split=0, n_trig_min=0,
               a_eff_sum_trig_min=0, t_beam=0.0, t_asced=0.0)
    for X in THRESHOLDS:
        agg.update({f"err_union_{X}": 0, f"n_trig_{X}": 0, f"a_eff_sum_{X}": 0})
    T = {k: [] for k in PER_TRIG}
    I = {k: [] for k in PER_INT}
    wall0 = 0.0
    if out.exists():
        z = np.load(out, allow_pickle=False)
        info = json.loads(str(z["info"]))
        if info.get("final"):
            print(f"{out} already final; nothing to do")
            return
        assert info["seed"] == a.seed and info["batch"] == a.batch
        agg.update(info["agg"])
        wall0 = info["wall_seconds"]
        for k in PER_TRIG:
            T[k].append(z["t_" + k])
        for k in PER_INT:
            I[k].append(z["i_" + k])
        print(f"resumed {out} at batch {agg['batches']} ({agg['frames']} frames)", flush=True)

    t0, last = time.time(), time.time()
    L_c_last = [None]

    def save(final):
        info = dict(snr=a.snr, shard=a.shard, seed=a.seed, batch=a.batch, frames_budget=a.frames,
                    target_errors=a.target_errors, trig_min=a.trig_min, thresholds=THRESHOLDS,
                    num_threads=a.num_threads, beam_row=row, asced_meta=dict(ameta), L_c=L_c_last[0],
                    wall_seconds=wall0 + time.time() - t0, final=final, agg=agg,
                    host=os.uname().nodename, slurm_job=os.environ.get("SLURM_JOB_ID"),
                    lib="channel-code-lib2 feature/isit-ablation off feature/beam-cap @2961076 (.venv-isit)",
                    max_iterations=MAX_ITERATIONS)
        arrs = {"t_" + k: (np.concatenate(v) if v else np.zeros((0,), dt)).astype(dt) for (k, dt), v in
                zip(PER_TRIG.items(), T.values())}
        arrs.update({"i_" + k: (np.concatenate(v) if v else np.zeros((0,), dt)).astype(dt) for (k, dt), v in
                     zip(PER_INT.items(), I.values())})
        tmp = out.with_name(out.stem + ".tmp.npz")
        np.savez_compressed(tmp, info=json.dumps(info, default=str), **arrs)
        os.replace(tmp, out)

    def done():
        if agg["frames"] >= min(a.frames, 1e10):
            return True
        return a.target_errors is not None and min(agg[f"err_union_{X}"] for X in THRESHOLDS) >= a.target_errors

    while not done():
        b = agg["batches"]
        rng = np.random.default_rng([a.seed, int(round(a.snr * 1000)), a.shard, b])
        cw, llr, L_c = bc.channel_frames(Gf, punct, a.snr, a.batch, rng)
        L_c_last[0] = L_c
        tb = time.time()
        dec_b, _, oc_b, info_b = bc.ccl.decode_batch(bcfg, llr, num_threads=a.num_threads, L_c=L_c,
                                                     oracle_codewords=cw, return_info=True)
        agg["t_beam"] += time.time() - tb
        b_eff = np.asarray(info_b["effort"], dtype=np.int64)
        b_lat = np.asarray(info_b["latency"], dtype=np.int64)
        split = np.asarray(info_b["split_vn_types"]).sum(axis=1) > 0
        b_ok = np.all(dec_b == cw, axis=1)
        b_valid = bc.is_codeword(H, dec_b)
        assert np.all(b_eff[~split] <= bc.ROOT_CHUNK), "non-split frame ran more than the root chunk"
        run = split & (b_eff > a.trig_min)
        idx = np.flatnonzero(run)
        dec_a = np.zeros_like(dec_b)
        a_eff = np.zeros(a.batch, np.int64)
        if idx.size:
            ta = time.time()
            da, _, _, info_a = bc.ccl.decode_batch(acfg, llr[idx], num_threads=a.num_threads, L_c=L_c,
                                                   return_info=True)
            agg["t_asced"] += time.time() - ta
            dec_a[idx] = da
            a_eff[idx] = np.asarray(info_a["effort"], dtype=np.int64)
        a_ok = np.all(dec_a == cw, axis=1) & run
        a_valid = bc.is_codeword(H, dec_a) & run
        corr_t = bc.correlation(cw, llr)
        corr_b = bc.correlation(dec_b, llr)
        corr_a = bc.correlation(dec_a, llr)
        gidx = np.int64(b) * a.batch + np.arange(a.batch)

        agg["frames"] += a.batch
        agg["batches"] += 1
        agg["b_eff_sum_all"] += int(b_eff.sum())
        agg["b_lat_sum_all"] += int(b_lat.sum())
        agg["err_beam"] += int((~b_ok).sum())
        agg["n_split"] += int(split.sum())
        agg["n_trig_min"] += int(run.sum())
        agg["a_eff_sum_trig_min"] += int(a_eff[run].sum())
        for X in THRESHOLDS:
            tX = split & (b_eff > X)
            assert not (tX & ~run).any()
            agg[f"err_union_{X}"] += int(union_err(tX, b_ok, b_valid, a_ok, a_valid, corr_b, corr_a).sum())
            agg[f"n_trig_{X}"] += int(tX.sum())
            agg[f"a_eff_sum_{X}"] += int(a_eff[tX].sum())

        vals = dict(gidx=gidx, b_ok=b_ok, b_valid=b_valid, a_ok=a_ok, a_valid=a_valid, b_eff=b_eff, b_lat=b_lat,
                    a_eff=a_eff, b_oracle=np.asarray(oc_b), corr_truth=corr_t, corr_b=corr_b, corr_a=corr_a)
        for k, dt in PER_TRIG.items():
            T[k].append(vals[k][run].astype(dt))
        inter = ~b_ok | (run & ~a_ok)
        vals = dict(gidx=gidx, trig=run, split=split, b_eff=b_eff, b_oracle=np.asarray(oc_b), llr=llr, cw=cw,
                    b_dec=dec_b, a_dec=dec_a)
        for k, dt in PER_INT.items():
            I[k].append(vals[k][inter].astype(dt))
        if time.time() - last > a.checkpoint_seconds:
            last = time.time()
            save(False)
            el = wall0 + time.time() - t0
            print(f"[{el:.0f}s] batch {agg['batches']} frames {agg['frames']:.4g} split "
                  f"{agg['n_split'] / agg['frames']:.4f} trig100 {agg['n_trig_100'] / agg['frames']:.2e} | beam "
                  f"{agg['err_beam']} union100/200/400 {agg['err_union_100']}/{agg['err_union_200']}/"
                  f"{agg['err_union_400']} | t_beam {agg['t_beam']:.0f}s t_asced {agg['t_asced']:.0f}s | "
                  f"{agg['frames'] / el:.0f} frames/s", flush=True)
    save(True)
    print(f"FINAL snr {a.snr} shard {a.shard}: {json.dumps(agg)} wall {wall0 + time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
