# pylint: disable=invalid-name
"""Bit-identity check: decode_batch outputs (codewords, converged, oracle outcome, effort, latency) of the
default esD5K5 configs must be identical between the lib in this interpreter and a reference dump.
  <venv>/bin/python sweeps/prunescore_equiv.py --out X.npz [--dump]   (--dump: enable prune_dump, must not change decoding)
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prunescore_common as pc  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--dump", action="store_true")
ap.add_argument("--frames", type=int, default=4000)
a = ap.parse_args()
res = {}
for bw, fpw, snr in ((64, 256, 3.0), (16, 64, 3.0), (64, 64, 3.5), (64, 1024, 2.5)):
    code, cfg, _ = pc.make(bw, fpw, snr)
    if a.dump:
        cfg.prune_dump_max_records = 10**9
        cfg.prune_dump_all_stages = True
    cw, llr, L_c = pc.frames(code, snr, a.frames, 7, 0)
    dec, conv, oc, info = pc.ccl.decode_batch(cfg, llr, num_threads=32, L_c=L_c, oracle_codewords=cw,
                                              return_info=True)
    key = f"bw{bw}_fpw{fpw}_snr{snr}"
    res[key + "_dec"] = dec
    res[key + "_conv"] = conv
    res[key + "_oc"] = oc
    res[key + "_eff"] = info["effort"]
    res[key + "_lat"] = info["latency"]
    pd = info.get("prune_dump")
    print(key, "errors", int((dec != cw).any(1).sum()), "effort", info["effort"].mean(),
          "dump rows", None if pd is None else pd["rows"].shape, flush=True)
np.savez_compressed(a.out, **res)
