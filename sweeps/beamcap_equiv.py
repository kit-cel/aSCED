# pylint: disable=invalid-name
"""Bit-identity / sanity check for lib feature/beam-cap (.venv-cap) against its parent feature/ec-prune-score
(.venv-ecps). decode_batch outputs per frame (codewords, converged flag, oracle outcome, effort, latency) of
  s1w128_snr{2.5,3.0}  headline S1 beam (5G plain H, W 64, W0 128, esD5K5, S1 = bethe_msg + 2 pm_ch, every prune)
  s1w64_snr3.0         same with W0 64
  old_snr3.0           old unsat_checks prune score, W0 1024 (no prune_score -> no scoring)
  ec_snr3.0            best EC config (ecsplit row 7), default ec_explore_width 0
at the lib defaults (max_concurrent_decoders = 0) -> must be IDENTICAL between the two builds (the new scoring
counters never change decoding). With --cap (only on .venv-cap) additionally:
  s1w64_cap128_snr3.0  W0 64 + B = 128 (cap never binds -> must equal s1w64_snr3.0)
  s1w128_cap128_snr3.0 W0 128 + B = 128 (pre-run pruning; peak must be <= 128)
and the per-frame counters info["scored_candidates"] / info["peak_active_paths"] are stored (key suffixes _sc, _pk).
  .venv-cap/bin/python sweeps/beamcap_equiv.py --out X.npz [--frames 20000] [--cap]
  .venv-cap/bin/python sweeps/beamcap_equiv.py --compare A.npz B.npz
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
ap.add_argument("--frames", type=int, default=20000)
ap.add_argument("--cap", action="store_true")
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
import prunescore_task_runner as ptr  # noqa: E402
import ecsplit_task_runner as ES  # noqa: E402

with open(Path(__file__).resolve().parent / "ecsplit_manifest.csv") as f:
    ec_row = list(csv.DictReader(f))[6]
assert ec_row["tag"] == "H_ec_R8_sg_gi8_normonly_a0.5_extr_maxunsat", ec_row


def s1(fpw, snr, cap=0):
    code, cfg, _ = pc.make(64, fpw, snr)
    cfg.prune_score = "linear"
    cfg.prune_score_weights = ptr.parse_weights("bethe_msg:1;pm_ch:2")
    cfg.prune_score_stages = "all"
    if cap:
        cfg.max_concurrent_decoders = cap
    return code, cfg


# EC first: pc.make() patches the runner's make_config (first_prune_width etc.) for the rest of the process.
jobs = [("ec", 3.0, lambda s: ES.row_config(dict(ec_row, snr=str(s)))[:2], a.frames // 2), ("s1w128", 2.5, lambda s: s1(128, s), a.frames // 2), ("s1w128", 3.0, lambda s: s1(128, s), a.frames),
        ("s1w64", 3.0, lambda s: s1(64, s), a.frames), ("old", 3.0, lambda s: pc.make(64, 1024, s)[:2], a.frames // 2)]
if a.cap:
    jobs += [("s1w64_cap128", 3.0, lambda s: s1(64, s, 128), a.frames),
             ("s1w128_cap128", 3.0, lambda s: s1(128, s, 128), a.frames)]
res = {}
for mode, snr, mk, nfr in jobs:
    code, cfg = mk(snr)
    cw, llr, L_c = pc.frames(code, snr, nfr, 11, 0)
    dec, conv, oc, info = pc.ccl.decode_batch(cfg, llr, num_threads=32, L_c=L_c, oracle_codewords=cw,
                                              return_info=True)
    key = f"{mode}_snr{snr}"
    res[key + "_cw"] = cw
    res[key + "_dec"] = dec
    res[key + "_conv"] = conv
    res[key + "_oc"] = oc
    res[key + "_eff"] = info["effort"]
    res[key + "_lat"] = info["latency"]
    msg = ""
    if "scored_candidates" in info:
        res[key + "_sc"] = info["scored_candidates"]
        res[key + "_pk"] = info["peak_active_paths"]
        sc = info["scored_candidates"].astype(float)
        msg = (f" scored post/pre per frame {sc[:, 0].mean():.4f}/{sc[:, 1].mean():.4f} stages post/pre "
               f"{sc[:, 2].mean():.4f}/{sc[:, 3].mean():.4f} peak max {info['peak_active_paths'].max()}")
    print(key, nfr, "frames errors", int((dec != cw).any(1).sum()), "effort", info["effort"].mean(), "latency",
          info["latency"].mean(), msg, flush=True)
np.savez_compressed(a.out, **res)
