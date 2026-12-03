# pylint: disable=invalid-name
"""Quick decode_batch FER check of prune_score settings on fixed frames (same frames for every setting).
  .venv-psc/bin/python sweeps/prunescore_quick.py --snr 3.0 --bw 64 --fpw 64 --frames 300000
"""
import argparse
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prunescore_common as pc  # noqa: E402

FEATS = ("unsat", "disc", "total_llr", "pm_tot", "pm_ch", "pm_ext", "ss_minabs", "soft_syn", "ss_v2c", "bethe",
         "bethe_msg", "unsat_pre", "unsat_min", "unsat_it1", "unsat_it2", "unsat_it3", "unsat_it4", "unsat_it5",
         "n_clamps", "n_clamp_agree", "n_clamp_punct", "min_abs", "mean_abs", "n_weak", "num_flips", "hash")


def weights(d):
    w = [0.0] * len(FEATS)
    for k, v in d.items():
        w[FEATS.index(k)] = float(v)
    return w


def settings(extra=None):
    S = {"base": {}, "genie_first": dict(prune_genie=True),
         "bm2pc_all": dict(prune_score="linear", prune_score_weights=weights({"bethe_msg": 1, "pm_ch": 2}),
                           prune_score_stages="all"),
         "bm2pc_first": dict(prune_score="linear", prune_score_weights=weights({"bethe_msg": 1, "pm_ch": 2}),
                             prune_score_stages="first")}
    if extra:
        S.update(extra)
    return S


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snr", type=float, default=3.0)
    ap.add_argument("--bw", type=int, default=64)
    ap.add_argument("--fpw", type=int, default=64)
    ap.add_argument("--frames", type=int, default=300000)
    ap.add_argument("--batch", type=int, default=100000)
    ap.add_argument("--seed", type=int, default=999)
    ap.add_argument("--only", default=None)
    a = ap.parse_args()
    for name, opts in settings().items():
        if a.only and name not in a.only.split(","):
            continue
        code, cfg, _ = pc.make(a.bw, a.fpw, a.snr)
        for k, v in opts.items():
            setattr(cfg, k, v)
        err = eff = 0
        t0 = time.time()
        for b in range(a.frames // a.batch):
            cw, llr, L_c = pc.frames(code, a.snr, a.batch, a.seed, b)
            dec, conv, oc, info = pc.ccl.decode_batch(cfg, llr, num_threads=32, L_c=L_c, oracle_codewords=cw,
                                                      return_info=True)
            err += int((dec != cw).any(1).sum())
            eff += int(info["effort"].sum())
        print(f"{name:14s} snr={a.snr} bw={a.bw} fpw={a.fpw}: FER={err / a.frames:.3e} ({err}) "
              f"effort={eff / a.frames:.1f} [{time.time() - t0:.0f}s]", flush=True)


if __name__ == "__main__":
    main()
