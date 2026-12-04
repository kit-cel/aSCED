# pylint: disable=invalid-name
"""Bit-identity check for lib feature/prune-score-qbeam (.venv-qb) against feature/prune-scores (.venv-psc):
decode_batch outputs (codewords, converged, oracle outcome, effort, latency) of
  def   the default esD5K5 configs (prune_score "")
  dump  the same with the prune dump enabled (all stages; must not change decoding)
  s1    S1 = linear bethe_msg + 2 pm_ch at every prune, 26-weight vector (qbeam weight padded with 0)
on 4 configs x --frames frames. Run once per venv, then compare with --compare A.npz B.npz.
  .venv-qb/bin/python sweeps/qbeam_equiv.py --out X.npz [--frames 6000]
  .venv-qb/bin/python sweeps/qbeam_equiv.py --compare psc.npz qb.npz
NOT `uv run`.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

ap = argparse.ArgumentParser()
ap.add_argument("--out")
ap.add_argument("--frames", type=int, default=6000)
ap.add_argument("--modes", default="def,dump,s1")
ap.add_argument("--compare", nargs=2)
a = ap.parse_args()
if a.compare:
    A, B = np.load(a.compare[0]), np.load(a.compare[1])
    ok = True
    for k in sorted(set(A.files) & set(B.files)):
        same = np.array_equal(A[k], B[k])
        ok &= same
        extra = ""
        if k.endswith("_dec"):
            cw = A[k.replace("_dec", "_cw")] if k.replace("_dec", "_cw") in A.files else None
            if cw is not None:
                extra = f" errors {int((A[k] != cw).any(1).sum())} vs {int((B[k] != cw).any(1).sum())}"
        if k.endswith("_eff"):
            extra = f" effort {A[k].mean():.4f} vs {B[k].mean():.4f}"
        print(f"{k:40s} {'IDENTICAL' if same else 'DIFFERENT'}{extra}")
    print("only in A:", sorted(set(A.files) - set(B.files)), "only in B:", sorted(set(B.files) - set(A.files)))
    print("ALL IDENTICAL" if ok else "MISMATCH")
    sys.exit(0 if ok else 1)

import prunescore_common as pc  # noqa: E402
import prunescore_task_runner as ptr  # noqa: E402

res = {}
for bw, fpw, snr in ((64, 256, 3.0), (16, 64, 3.0), (64, 64, 3.5), (64, 1024, 2.5)):
    for mode in a.modes.split(","):
        code, cfg, _ = pc.make(bw, fpw, snr)
        if mode == "dump":
            cfg.prune_dump_max_records = 10**9
            cfg.prune_dump_all_stages = True
        elif mode == "s1":
            cfg.prune_score = "linear"
            cfg.prune_score_weights = ptr.parse_weights("bethe_msg:1;pm_ch:2")
            cfg.prune_score_stages = "all"
        cw, llr, L_c = pc.frames(code, snr, a.frames, 7, 0)
        dec, conv, oc, info = pc.ccl.decode_batch(cfg, llr, num_threads=32, L_c=L_c, oracle_codewords=cw,
                                                  return_info=True)
        key = f"{mode}_bw{bw}_fpw{fpw}_snr{snr}"
        res[key + "_cw"] = cw
        res[key + "_dec"] = dec
        res[key + "_conv"] = conv
        res[key + "_oc"] = oc
        res[key + "_eff"] = info["effort"]
        res[key + "_lat"] = info["latency"]
        print(key, "errors", int((dec != cw).any(1).sum()), "effort", info["effort"].mean(), flush=True)
np.savez_compressed(a.out, **res)
