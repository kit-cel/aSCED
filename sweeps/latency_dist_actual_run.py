# pylint: disable=invalid-name
"""Full-chunk vs actual-iteration latency of the headline ISIT beam at T = 155 (RESULTS/latency_dist/actual.json).

Headline decoder exactly as in sweeps/splitstats_run.py (S1, W 64, W0 128 -> B 256, after_chunk, max_unsat, I = 5,
esD5K5) with max_iterations T = 155 (as RESULTS/budget_cap). Lib channel-code-lib2 feature/beam-cap @2961076
(.venv-cap); the lib is NOT modified: the actual-iteration latency is reconstructed from the existing diagnostic
freeze/round dump (Beam_Search_config.freeze_dump_max_records > 0, never affects decoding).

Per frame (L = # loop rounds incl. the root chunk, R = L - 1 split rounds):
  full-chunk latency   = info["latency"] = 5 L (lib `iterations_used`; asserted)
  actual latency       = sum over rounds of max_p (iterations path p actually ran in that round)
     R = 0 (root converged in chunk 1, frame not in the dump): actual = root BP iterations = info["effort"] (0..5)
     R >= 1: every non-final round leaves >= 1 unconverged path that ran the full chunk (5); in the final round
       a = 5 if any path is still active after the freeze (Round_Event.num_active > 0, incl. budget stops),
       else a = max over the paths frozen in that round of their iterations in that chunk
       (= Freeze_Event.iters_since_split; rounds_since_split == 1 asserted). actual = 5 R + a.
This is the EC / aSCED convention (EC: sum over stages of the longest path; aSCED: sum over groups of the longest
member). Fresh frames, seed 20261210.  .venv-cap/bin/python sweeps/latency_dist_actual_run.py --threads 16
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import splitstats_run as ssr  # noqa: E402

T = 155
PLAN = {
    "H": [(3.0, 100_000), (3.5, 200_000), (4.0, 500_000), (4.5, 1_000_000)],
    "CCSDS128": [(3.0, 50_000), (3.5, 100_000), (4.0, 300_000), (4.5, 1_000_000), (5.0, 2_000_000)],
    "CCSDS256": [(2.5, 20_000), (3.0, 50_000), (3.5, 200_000), (4.0, 1_000_000)],
}


def addhist(h, x):
    b = np.bincount(np.asarray(x, np.int64), minlength=1)
    if len(b) > len(h):
        h = np.concatenate([h, np.zeros(len(b) - len(h), np.int64)])
    h[:len(b)] += b
    return h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--codes", default="H,CCSDS128,CCSDS256")
    ap.add_argument("--batch", type=int, default=50_000)
    ap.add_argument("--seed", type=int, default=20261210)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 16)))
    ap.add_argument("--out", default="RESULTS/latency_dist/actual.json")
    a = ap.parse_args()
    res = {}
    for code in a.codes.split(","):
        res[code] = {}
        for snr, nfr in PLAN[code]:
            nfr = int(nfr * a.scale)
            cfg, row, gen, ccl = ssr.setup(code, snr)
            cfg.oracle_trace = False
            cfg.max_iterations = T
            cfg.freeze_dump_max_records = 50_000_000
            H = {k: np.zeros(1, np.int64) for k in ("full_all", "act_all", "full_s", "act_s", "delta_s", "a_last_s")}
            # joint (R, a_last) for split frames: rows R = 1..30, cols a = 0..5
            joint = np.zeros((T // 5, 6), np.int64)
            tally = dict(frames=0, split=0, errors=0, no_cw=0, last_round_all_frozen=0, budget_frames=0)
            t0 = time.time()
            b = 0
            while tally["frames"] < nfr:
                nb = min(a.batch, nfr - tally["frames"])
                rng = np.random.default_rng([a.seed, int(round(snr * 1000)), b])
                cw, llr, L_c = gen(nb, rng)
                dec, conv, _, info = ccl.decode_batch(cfg, llr, num_threads=a.threads, L_c=L_c, return_info=True)
                eff = np.asarray(info["effort"], np.int64)
                full = np.asarray(info["latency"], np.int64)
                assert full.max() <= T and (full % 5 == 0).all()
                ns = np.asarray(info["split_vn_types"], np.int64).sum(axis=1)
                split = ns > 0
                act = np.where(split, -1, eff)
                assert (full[~split] == 5).all() and (eff[~split] <= 5).all()
                fe, re = info.get("freeze_events"), info.get("round_events")
                if split.any():
                    assert fe is not None and fe["dropped_frames"] == 0
                    rf = np.asarray(re["frame"], np.int64); rr = np.asarray(re["round"], np.int64)
                    rna = np.asarray(re["num_active"], np.int64)
                    ff = np.asarray(fe["frame"], np.int64); fr = np.asarray(fe["round"], np.int64)
                    fis = np.asarray(fe["iters_since_split"], np.int64)
                    frs = np.asarray(fe["rounds_since_split"], np.int64)
                    Lr = np.zeros(nb, np.int64); np.maximum.at(Lr, rf, rr)
                    na_last = np.full(nb, -1, np.int64)
                    m = rr == Lr[rf]
                    na_last[rf[m]] = rna[m]
                    fm = (fr == Lr[ff]) & (fr > 1)
                    assert (frs[fm] == 1).all(), "rounds_since_split != 1 in the final round"
                    jmax = np.zeros(nb, np.int64); np.maximum.at(jmax, ff[fm], fis[fm])
                    idx = np.nonzero(split)[0]
                    assert (Lr[idx] >= 2).all() and (full[idx] == 5 * Lr[idx]).all()
                    alast = np.where(na_last[idx] > 0, 5, jmax[idx])
                    assert (alast >= 1).all() and (alast <= 5).all()
                    act[idx] = 5 * (Lr[idx] - 1) + alast
                    np.add.at(joint, (Lr[idx] - 2, alast), 1)
                    tally["last_round_all_frozen"] += int((na_last[idx] == 0).sum())
                    H["a_last_s"] = addhist(H["a_last_s"], alast)
                    H["full_s"] = addhist(H["full_s"], full[idx]); H["act_s"] = addhist(H["act_s"], act[idx])
                    H["delta_s"] = addhist(H["delta_s"], full[idx] - act[idx])
                assert (act >= 0).all() and (act <= full).all()
                H["full_all"] = addhist(H["full_all"], full); H["act_all"] = addhist(H["act_all"], act)
                err = (dec != cw).any(axis=1)
                tally["frames"] += nb; tally["split"] += int(split.sum()); tally["errors"] += int(err.sum())
                tally["no_cw"] += int((~conv).sum()); tally["budget_frames"] += int((full == T).sum())
                b += 1
            tally["wall_seconds"] = time.time() - t0
            print(f"{code} {snr} dB {tally}", flush=True)
            res[code][str(snr)] = dict(tally=tally, hist={k: v.tolist() for k, v in H.items()},
                                       joint_R_alast=joint.tolist())
    info = dict(T=T, seed=a.seed, lib="channel-code-lib2 feature/beam-cap @2961076 (.venv-cap)",
                host=os.uname().nodename, threads=a.threads, plan={c: PLAN[c] for c in res}, scale=a.scale)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(dict(info=info, points=res)))


if __name__ == "__main__":
    main()
