# pylint: disable=invalid-name
"""ISIT baseline: plain BP with the beam's per-path iteration budget T = 155 (and BP-32 on the same frames),
FER (>= 300 FE per cap), average iterations and the exact per-frame iteration histogram.

BP = the beam's root BP = sweeps/bpdet_run.py (build_code / make_cfg): NMSA (msa, norm 0.75), flooding, syndrome
early stop, affine_offset 0; ccl.BP_config + ccl.decode_batch of .venv-qb (channel-code-lib2 prune-score-qbeam).
Codes: 5g_bg2_z11 (plain H 88 x 154, VNs 0..21 punctured, n_tx 132; asserted equal to the aSCED-48 / beam code),
ccsds_128, ccsds_256 (plain H, no puncturing).
Channel: all-zero codeword (NMSA flooding + BPSK/AWGN are symmetric), BPSK + AWGN, sigma^2 = 1/(2 R Eb/N0),
R = k/n_tx, LLR = L_c y with L_c = 2/sigma^2 = 4 R Eb/N0, punctured VNs +-1e-10 (random sign).
Frame error = any of the n decoder positions != 0 (incl. punctured). Detected = H x != 0 at stop; undetected = valid
codeword != 0 (ML-type if sum_{supp x} L_ch < 0).

Iterations per frame = info["effort"] of decode_batch, corrected for two lib quirks (found by the T6 latency
agent, sweeps/latency_dist_bp_run.py): (1) a non-converged decode reports cap + 1 -> counted as cap (iterations
actually run; `iters_raw_*` keep the lib value for comparison with [REF]/[GATED], which count cap + 1);
(2) when the channel hard decision is already a codeword BP_Flooding::decode returns immediately with a STALE
iteration_count -> counted as 0 iterations, converged (`hd_valid`).

Stop per cap: >= --target-fe frame errors (a finished cap stops decoding; its frame count freezes). Global stop:
all caps finished, or frames >= --max-frames (1e10, safety only) or --max-wall. Batch size adapts to the remaining
FE (no large overshoot). Seeds: np.random.default_rng([seed, crc32(code), round(1000 snr), batch_index]).
JSON rewritten every batch at most every 60 s, and at the end.

  /home/pj9034/aSCED/.claude/worktrees/beam_search/.venv-qb/bin/python sweeps/isit_bp155_run.py \
      --code 5g_bg2_z11 --snr 3.0 --caps 155 32
Output: RESULTS/isit_baselines/bp155/<code>_snr<snr>.json
"""
import argparse
import json
import os
import sys
import time
import zlib
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpdet_run as bd  # noqa: E402  (chdir's to the repo root, imports ccl)

ccl = bd.ccl
REPO_ROOT = bd.REPO_ROOT


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", required=True)
    ap.add_argument("--snr", type=float, required=True)
    ap.add_argument("--caps", type=int, nargs="+", default=[155, 32])
    ap.add_argument("--target-fe", type=int, default=300)
    ap.add_argument("--max-frames", type=float, default=1e10)
    ap.add_argument("--max-wall", type=float, default=20 * 3600)
    ap.add_argument("--threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 8)))
    ap.add_argument("--seed", type=int, default=20261210)
    ap.add_argument("--first-batch", type=int, default=5000)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    code = bd.build_code(a.code)
    H, k, n_tx, punct = code["H"], code["k"], code["n_tx"], code["punct"]
    m, n = H.shape
    Hs = bd.sp.csr_matrix(H.astype(np.int32))
    tx = np.setdiff1d(np.arange(n), punct)
    R = k / n_tx
    sigma = np.sqrt(1.0 / (2.0 * R * 10 ** (a.snr / 10)))
    L_c = 2.0 / sigma ** 2
    max_batch = int(1.6e8 // n)
    cfgs = {c: bd.make_cfg(H, c) for c in a.caps}
    st = {c: dict(frames=0, fe=0, detected=0, undetected=0, und_ml=0, und_nonml=0, und_weights=[],
                  not_converged=0, hd_valid=0, corrected_cap_plus_1=0, iters_sum=0, iters_raw_sum=0,
                  lib_flag_mismatch=0, stop="running") for c in a.caps}
    hist = {c: np.zeros(c + 1, np.int64) for c in a.caps}
    path = Path(a.out) if a.out else REPO_ROOT / "RESULTS/isit_baselines/bp155" / f"{a.code}_snr{a.snr:.2f}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    key = zlib.crc32(a.code.encode())
    frames, b, batch, t0, last = 0, 0, a.first_batch, time.time(), 0.0

    def write(stop_all):
        out = dict(code=a.code, m=m, n=n, k=k, n_tx=n_tx, rate=R, snr=a.snr, sigma=sigma, L_c=L_c, frames=frames,
                   seed=a.seed, seed_rule="default_rng([seed, crc32(code), round(1000 snr), batch_index])",
                   wall_s=time.time() - t0, threads=a.threads, target_fe=a.target_fe, max_frames=a.max_frames,
                   stop=stop_all, python=sys.executable, host=os.uname().nodename,
                   slurm_job=os.environ.get("SLURM_JOB_ID"), slurm_task=os.environ.get("SLURM_ARRAY_TASK_ID"),
                   bp="NMSA 0.75 flooding syndrome early stop (ccl.BP_config, bpdet_run.make_cfg)",
                   codeword="all-zero (symmetric decoder/channel)",
                   iters_note="iters = iterations actually run (non-converged = cap; hd_valid = 0); "
                              "iters_raw = lib value (non-converged = cap + 1)", caps={})
        for c in a.caps:
            s = st[c]
            fr = max(s["frames"], 1)
            cdf = np.cumsum(hist[c])
            out["caps"][str(c)] = dict(s, fer=s["fe"] / fr, fer_detected=s["detected"] / fr,
                                       fer_undetected=s["undetected"] / fr, mean_iters=s["iters_sum"] / fr,
                                       mean_iters_raw=s["iters_raw_sum"] / fr,
                                       iters_pct={str(q): int(np.searchsorted(cdf, q / 100 * cdf[-1]))
                                                  for q in (50, 90, 99, 99.9, 99.99)} if cdf[-1] else {},
                                       hist=hist[c].tolist())
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(out, indent=1))
        tmp.replace(path)

    print(f"{a.code}: H {m}x{n}, k={k}, n_tx={n_tx}, R={R:.4f}, Eb/N0={a.snr}, caps={a.caps}, threads={a.threads}",
          flush=True)
    while True:
        active = [c for c in a.caps if st[c]["stop"] == "running"]
        if not active:
            stop_all = "target"
            break
        if frames >= a.max_frames or time.time() - t0 >= a.max_wall:
            stop_all = "max_frames" if frames >= a.max_frames else "max_wall"
            for c in active:
                st[c]["stop"] = stop_all
            break
        rng = np.random.default_rng([a.seed, key, int(round(a.snr * 1000)), b])
        llr = np.empty((batch, n))
        llr[:, tx] = (1.0 + sigma * rng.standard_normal((batch, len(tx)))) * L_c
        if len(punct):
            llr[:, punct] = np.where(rng.integers(0, 2, (batch, len(punct))) == 1, -bd.NEAR_ZERO, bd.NEAR_ZERO)
        hd_valid = ~np.asarray(((Hs @ (llr < 0).astype(np.int32).T) % 2).any(axis=0)).ravel()
        for c in active:
            s = st[c]
            x, conv, _, info = ccl.decode_batch(cfgs[c], llr, num_threads=a.threads, L_c=L_c, return_info=True)
            x = np.asarray(x, dtype=np.int32)
            conv = np.asarray(conv, dtype=bool) | hd_valid
            it_raw = np.asarray(info["effort"], np.int64)
            it_raw[hd_valid] = 0
            over = it_raw > c
            assert not (over & conv).any() and (it_raw[~conv] >= c).all(), "unexpected iteration count"
            it = np.minimum(it_raw, c)
            hist[c] += np.bincount(it, minlength=c + 1)[:c + 1]
            s["frames"] += batch
            s["hd_valid"] += int(hd_valid.sum())
            s["not_converged"] += int((~conv).sum())
            s["corrected_cap_plus_1"] += int(over.sum())
            s["iters_sum"] += int(it.sum())
            s["iters_raw_sum"] += int(it_raw.sum())
            err = np.flatnonzero(x.any(axis=1))
            if len(err):
                xe = x[err]
                det = np.asarray(((Hs @ xe.T).T % 2).any(axis=1)).ravel()
                s["lib_flag_mismatch"] += int((conv[err] == det).sum())
                s["fe"] += len(err)
                s["detected"] += int(det.sum())
                for j in np.flatnonzero(~det):
                    supp = np.flatnonzero(xe[j])
                    s["undetected"] += 1
                    s["und_ml" if float(llr[err[j], supp].sum()) < 0 else "und_nonml"] += 1
                    s["und_weights"].append(int(len(supp)))
            if s["fe"] >= a.target_fe:
                s["stop"] = "target"
        frames += batch
        b += 1
        # next batch: remaining FE of the slowest active cap (+15%), x2 growth if no FE yet
        act = [c for c in a.caps if st[c]["stop"] == "running"]
        if act:
            need = []
            for c in act:
                s = st[c]
                need.append((a.target_fe - s["fe"]) * s["frames"] / s["fe"] * 1.15 if s["fe"] else 2 * batch)
            batch = int(min(max_batch, max(2000, min(max(need), 4 * batch))))
        el = time.time() - t0
        print(f"  frames {frames:.3e}  " + "  ".join(f"T{c}: FE {st[c]['fe']} ({st[c]['undetected']} und)"
                                                     for c in a.caps) + f"  [{el:.0f}s] next {batch}", flush=True)
        if el - last > 60:
            write("running")
            last = el
    write(stop_all)
    print(f"-> {path}", flush=True)


if __name__ == "__main__":
    main()
