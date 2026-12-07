# pylint: disable=invalid-name
"""One shard of the beam <-> aSCED-48 shared-noise cross-test (sweeps/bacross_common.py for the decoders).

Per batch of frames (random codewords, Simulation_Env LLR convention):
  1. the headline beam (S1, W 64, W0 128, esD5K5) decodes EVERY frame (ccl.decode_batch, return_info, oracle
     codewords passed -> oracle class; decisions unaffected). Its root chunk is plain NMSA BP for 5 it.
  2. gate: frames on which the beam ever split (root BP not converged in 5 it; info['split_vn_types'] > 0).
     On a non-split frame the beam output IS the BP-5 codeword.
  3. aSCED-48 (ungated ensemble) decodes every split frame, every non-split frame whose BP-5 codeword is wrong,
     and a uniform sanity sample (prob --sample-prob) of the remaining non-split frames (expected: aSCED-48
     returns the same, correct codeword there; checks the assumption that aSCED-48 is correct whenever BP-5
     converged to the transmitted word).
Stored (RESULTS/beam_asced_cross/raw/snr<snr>_s<shard>.npz, checkpointed, resumable):
  per gated frame (split or beam wrong): flags, beam/aSCED effort, beam latency, beam oracle class;
  per "interesting" frame (beam or aSCED wrong, incl. sanity-sample misses): LLRs, sent word, both outputs,
  correlations (sum over the 132 tx positions of (1-2x) LLR) of truth / beam / aSCED;
  aggregates over the non-gated frames (count, effort / latency sums, BP-5-wrong count, sanity sample).
Stops when every combination (union/ML-select, fallback beam->aSCED, fallback aSCED->beam; gated semantics,
see sweeps/bacross_collect.py) has >= --target-errors errors in this shard, or at --max-frames (1e10).

  .venv-qb/bin/python sweeps/bacross_run.py --snr 4.5 --shard 0 --target-errors 80
NOT `uv run`.
"""
import argparse
import json
import os
import time
from pathlib import Path

import numpy as np

import bacross_common as bc  # noqa: E402  (chdir's to the repo root)

OUT_ROOT = Path("RESULTS/beam_asced_cross/raw")
PER_GATED = dict(gidx=np.int64, split=bool, b_ok=bool, b_valid=bool, a_ok=bool, a_valid=bool, b_eff=np.uint32,
                 b_lat=np.uint32, a_eff=np.uint32, b_oracle=np.int8)
PER_INT = dict(gidx=np.int64, sample=bool, llr=np.float64, cw=np.uint8, b_dec=np.uint8, a_dec=np.uint8,
               corr_truth=np.float64, corr_b=np.float64, corr_a=np.float64)
AGG = ("frames", "batches", "nongated_frames", "nongated_b_eff_sum", "nongated_b_lat_sum", "nongated_b_wrong",
       "b_eff_sum_all", "b_lat_sum_all", "sample_frames", "sample_a_wrong", "sample_a_eff_sum",
       "err_union", "err_fb_beam_first", "err_fb_asced_first", "err_beam", "err_asced")


def combo_errors(split, b_ok, b_valid, a_ok, a_valid, corr_b, corr_a, corr_truth):
    """Gated semantics on the aSCED-run frames: aSCED-48 only on split frames."""
    a_val = a_valid & split
    # union / ML-select
    pick_a = a_val & (~b_valid | (corr_a > corr_b))
    tie = a_val & b_valid & (corr_a == corr_b) & (a_ok != b_ok)
    union_ok = np.where(pick_a, a_ok, b_valid & b_ok) & ~tie
    fbb_ok = np.where(b_valid, b_ok, a_val & a_ok)
    fba_ok = np.where(~split, b_ok, np.where(a_valid, a_ok, b_valid & b_ok))
    return ~union_ok, ~fbb_ok, ~fba_ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snr", type=float, required=True)
    ap.add_argument("--shard", type=int, required=True)
    ap.add_argument("--seed", type=int, default=20261204)
    ap.add_argument("--target-errors", type=int, required=True, help="per shard, every combination")
    ap.add_argument("--max-frames", type=float, default=1e10)
    ap.add_argument("--batch", type=int, default=200_000)
    ap.add_argument("--sample-prob", type=float, default=1e-3)
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 8)))
    ap.add_argument("--out", default=None)
    ap.add_argument("--checkpoint-seconds", type=float, default=600)
    a = ap.parse_args()
    out = Path(a.out or OUT_ROOT / f"snr{a.snr:g}_s{a.shard}.npz")
    out.parent.mkdir(parents=True, exist_ok=True)

    code, bcfg, row = bc.beam_config(a.snr)
    acfg, ameta = bc.asced_config(code)
    H, punct = code["H"], np.asarray(code["puncturing"])
    Gf = bc.generator(code)

    agg = {k: 0 for k in AGG}
    G = {k: [] for k in PER_GATED}
    I = {k: [] for k in PER_INT}
    wall0 = 0.0
    if out.exists():
        z = np.load(out, allow_pickle=False)
        info = json.loads(str(z["info"]))
        if info.get("final"):
            print(f"{out} already final; nothing to do")
            return
        agg.update(info["agg"])
        wall0 = info["wall_seconds"]
        for k in PER_GATED:
            G[k].append(z["g_" + k])
        for k in PER_INT:
            I[k].append(z["i_" + k])
        print(f"resumed {out} at batch {agg['batches']} ({agg['frames']} frames)", flush=True)

    t0, last = time.time(), time.time()

    def save(final):
        info = dict(snr=a.snr, shard=a.shard, seed=a.seed, batch=a.batch, sample_prob=a.sample_prob,
                    target_errors=a.target_errors, max_frames=a.max_frames, num_threads=a.num_threads,
                    beam_row=row, asced_meta={k: v for k, v in ameta.items()}, L_c=L_c_last[0],
                    wall_seconds=wall0 + time.time() - t0, final=final, agg=agg,
                    lib="channel-code-lib2 feature/prune-score-qbeam @b673d77 (.venv-qb)")
        arrs = {"g_" + k: (np.concatenate(v) if v else np.zeros((0,), dt)).astype(dt) for (k, dt), v in
                zip(PER_GATED.items(), G.values())}
        arrs.update({"i_" + k: (np.concatenate(v) if v else np.zeros((0,), dt)).astype(dt) for (k, dt), v in
                     zip(PER_INT.items(), I.values())})
        tmp = out.with_name(out.stem + ".tmp.npz")
        np.savez_compressed(tmp, info=json.dumps(info, default=str), **arrs)
        os.replace(tmp, out)

    L_c_last = [None]
    while True:
        tgt = min(agg["err_union"], agg["err_fb_beam_first"], agg["err_fb_asced_first"])
        if tgt >= a.target_errors or agg["frames"] >= a.max_frames:
            break
        b = agg["batches"]
        rng = np.random.default_rng([a.seed, int(round(a.snr * 1000)), a.shard, b])
        cw, llr, L_c = bc.channel_frames(Gf, punct, a.snr, a.batch, rng)
        L_c_last[0] = L_c
        dec_b, _, oc_b, info_b = bc.ccl.decode_batch(bcfg, llr, num_threads=a.num_threads, L_c=L_c,
                                                     oracle_codewords=cw, return_info=True)
        b_eff = np.asarray(info_b["effort"], dtype=np.int64)
        b_lat = np.asarray(info_b["latency"], dtype=np.int64)
        split = np.asarray(info_b["split_vn_types"]).sum(axis=1) > 0
        b_ok = np.all(dec_b == cw, axis=1)
        b_valid = bc.is_codeword(H, dec_b)
        assert np.all(b_eff[~split] <= bc.ROOT_CHUNK), "non-split frame ran more than the root chunk"
        sel = split | ~b_ok
        samp = ~sel & (rng.random(a.batch) < a.sample_prob)
        run = sel | samp
        idx = np.flatnonzero(run)
        dec_a = np.zeros_like(dec_b)
        a_eff = np.zeros(a.batch, np.int64)
        if idx.size:
            da, _, _, info_a = bc.ccl.decode_batch(acfg, llr[idx], num_threads=a.num_threads, L_c=L_c,
                                                   return_info=True)
            dec_a[idx] = da
            a_eff[idx] = np.asarray(info_a["effort"], dtype=np.int64)
        a_ok = np.all(dec_a == cw, axis=1)
        a_valid = bc.is_codeword(H, dec_a)
        corr_t = bc.correlation(cw, llr)
        corr_b = bc.correlation(dec_b, llr)
        corr_a = bc.correlation(dec_a, llr)
        gidx = np.int64(b) * a.batch + np.arange(a.batch)

        # aggregates
        agg["frames"] += a.batch
        agg["batches"] += 1
        ng = ~split
        agg["nongated_frames"] += int(ng.sum())
        agg["nongated_b_eff_sum"] += int(b_eff[ng].sum())
        agg["nongated_b_lat_sum"] += int(b_lat[ng].sum())
        agg["nongated_b_wrong"] += int((ng & ~b_ok).sum())
        agg["b_eff_sum_all"] += int(b_eff.sum())
        agg["b_lat_sum_all"] += int(b_lat.sum())
        agg["sample_frames"] += int(samp.sum())
        agg["sample_a_wrong"] += int((samp & ~a_ok).sum())
        agg["sample_a_eff_sum"] += int(a_eff[samp].sum())
        eu, efb, efa = combo_errors(split[sel], b_ok[sel], b_valid[sel], a_ok[sel], a_valid[sel], corr_b[sel],
                                    corr_a[sel], corr_t[sel])
        agg["err_union"] += int(eu.sum())
        agg["err_fb_beam_first"] += int(efb.sum())
        agg["err_fb_asced_first"] += int(efa.sum())
        agg["err_beam"] += int((~b_ok).sum())
        agg["err_asced"] += int((sel & ~a_ok).sum())

        vals = dict(gidx=gidx, split=split, b_ok=b_ok, b_valid=b_valid, a_ok=a_ok, a_valid=a_valid, b_eff=b_eff,
                    b_lat=b_lat, a_eff=a_eff, b_oracle=np.asarray(oc_b))
        for k, dt in PER_GATED.items():
            G[k].append(vals[k][sel].astype(dt))
        inter = run & (~b_ok | ~a_ok)
        vals = dict(gidx=gidx, sample=samp, llr=llr, cw=cw, b_dec=dec_b, a_dec=dec_a, corr_truth=corr_t,
                    corr_b=corr_b, corr_a=corr_a)
        for k, dt in PER_INT.items():
            I[k].append(vals[k][inter].astype(dt))
        if time.time() - last > a.checkpoint_seconds:
            last = time.time()
            save(False)
            el = wall0 + time.time() - t0
            print(f"[{el:.0f}s] batch {agg['batches']} frames {agg['frames']:.4g} gated "
                  f"{1 - agg['nongated_frames'] / agg['frames']:.4f} errors beam {agg['err_beam']} asced "
                  f"{agg['err_asced']} union {agg['err_union']} fbB {agg['err_fb_beam_first']} fbA "
                  f"{agg['err_fb_asced_first']} | sample {agg['sample_frames']} wrong {agg['sample_a_wrong']} "
                  f"| {agg['frames'] / el:.0f} frames/s", flush=True)
    save(True)
    print(f"FINAL snr {a.snr} shard {a.shard}: {json.dumps(agg)} wall {wall0 + time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
