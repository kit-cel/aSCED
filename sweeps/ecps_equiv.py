# pylint: disable=invalid-name
"""Bit-identity check for lib feature/ec-prune-score (.venv-ecps) against its parent feature/prune-score-qbeam
(.venv-qb) and against the build of the EC reference rows (feature/beam-split-rules, .venv-bsr):
decode_batch outputs (codewords, converged, oracle outcome, effort, latency) of
  ec    the best EC config (ecsplit row 7 = RESULTS/ec_split 0007-0009 config), default ec_explore_width 0,
        at 3.0 / 3.5 / 4.0 dB x --frames frames each (default 8000 -> 24k frames)
  s1    the headline S1 beam (W 64, W0 128, esD5K5, S1 linear at every prune) at 3.0 dB x --frames
        (prune_to_beam_width() was refactored; skipped on .venv-bsr, which has no prune_score)
Run once per venv, then compare with --compare A.npz B.npz.
  .venv-ecps/bin/python sweeps/ecps_equiv.py --out X.npz [--frames 8000]
NOT `uv run`.
"""
import argparse
import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

ap = argparse.ArgumentParser()
ap.add_argument("--out")
ap.add_argument("--frames", type=int, default=8000)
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
            cw = A[k.replace("_dec", "_cw")]
            extra = f" errors {int((A[k] != cw).any(1).sum())} vs {int((B[k] != cw).any(1).sum())} / {len(cw)}"
        if k.endswith("_eff") or k.endswith("_lat"):
            extra = f" mean {A[k].mean():.4f} vs {B[k].mean():.4f}"
        print(f"{k:32s} {'IDENTICAL' if same else 'DIFFERENT'}{extra}")
    print("only in A:", sorted(set(A.files) - set(B.files)), "only in B:", sorted(set(B.files) - set(A.files)))
    print("ALL IDENTICAL" if ok else "MISMATCH")
    sys.exit(0 if ok else 1)

import prunescore_common as pc  # noqa: E402
import ecsplit_task_runner as ES  # noqa: E402

with open(Path(__file__).resolve().parent / "ecsplit_manifest.csv") as f:
    ec_row = list(csv.DictReader(f))[6]  # row 7: H_ec_R8_sg_gi8_normonly_a0.5_extr_maxunsat
assert ec_row["tag"] == "H_ec_R8_sg_gi8_normonly_a0.5_extr_maxunsat", ec_row
has_ps = hasattr(pc.ccl.Beam_Search_config([[1, 1]]), "prune_score")
res = {}
jobs = [("ec", s) for s in (3.0, 3.5, 4.0)] + ([("s1", 3.0)] if has_ps else [])
for mode, snr in jobs:
    if mode == "ec":
        code, cfg, _ = ES.row_config(dict(ec_row, snr=str(snr)))
    else:
        code, cfg, _ = pc.make(64, 128, snr)
        cfg.prune_score = "linear"
        import prunescore_task_runner as ptr  # noqa: E402
        cfg.prune_score_weights = ptr.parse_weights("bethe_msg:1;pm_ch:2")
        cfg.prune_score_stages = "all"
    cw, llr, L_c = pc.frames(code, snr, a.frames, 11, 0)
    dec, conv, oc, info = pc.ccl.decode_batch(cfg, llr, num_threads=32, L_c=L_c, oracle_codewords=cw,
                                              return_info=True)
    key = f"{mode}_snr{snr}"
    res[key + "_cw"] = cw
    res[key + "_dec"] = dec
    res[key + "_conv"] = conv
    res[key + "_oc"] = oc
    res[key + "_eff"] = info["effort"]
    res[key + "_lat"] = info["latency"]
    print(key, "errors", int((dec != cw).any(1).sum()), "effort", info["effort"].mean(), "latency",
          info["latency"].mean(), flush=True)
np.savez_compressed(a.out, **res)
