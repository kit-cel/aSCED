# pylint: disable=invalid-name
"""Bethe VN-prior check (writing-agent question 2026-12-17): S1 = bethe_msg + alpha pm_ch (current, VN prior
lambda + clamp at assigned VNs) vs S1cp = bethe_msg_cp + alpha pm_ch (BP-consistent prior: clamp only), alpha 1 / 2,
on IDENTICAL frames, 5G (132,66) headline beam (B 256, esD5K5, T 155, NMSA 0.75, clamp 30), 3.0 / 4.0 dB.
Lib: channel-code-lib2 feature/bethe-clamp-prior (uncommitted, base 06e3651), overlay build/bcp-cp313/pkg
(feature 27 bethe_msg_cp; f[0..26] and all decoding bit-identical to 06e3651 when its weight is 0).
Frames: isit_transfer_common stream "sanity" (role 4), batches [b0, b1) of 20000.  Per frame: error flag and BP
effort (uint16, saturated) -> paired comparison (discordant frames).  Writes
RESULTS/bethe_cp/raw/snr<snr>/<variant>__b<b0>.npz + .json.   NOT `uv run`.
  PYTHONPATH=<bcp pkg> .venv-isit/bin/python sweeps/bethe_cp_fer.py --snr 3.0 --variant cp_a2 --b0 0 --b1 30
"""
import argparse
import json
import os
import time
from pathlib import Path

import numpy as np

import isit_transfer_common as itc

FEAT = {"cur": 10, "cp": 27}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snr", type=float, required=True)
    ap.add_argument("--variant", required=True, help="cur_a1 | cur_a2 | cp_a1 | cp_a2 | cp_a<x>")
    ap.add_argument("--b0", type=int, required=True)
    ap.add_argument("--b1", type=int, required=True)
    ap.add_argument("--batch", type=int, default=20000)
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "8")))
    ap.add_argument("--out", default="RESULTS/bethe_cp")
    a = ap.parse_args()
    assert "bethe-cp" in itc.ccl.__file__, itc.ccl.__file__
    kind, alpha = a.variant.split("_a")
    alpha = float(alpha)
    code = itc.build_code("BG2_132_66")
    G = itc.generator(code)
    _, cfg = itc.config_from_row(itc.make_row(code, a.snr, itc.TRANSFER))
    w = [0.0] * 28
    w[FEAT[kind]], w[4] = 1.0, alpha
    cfg.prune_score_weights = w
    rb = list(cfg.prune_score_weights)
    assert rb == w and cfg.prune_score == "linear" and cfg.norm_factor == 0.75 and int(cfg.max_iterations) == 155, rb
    od = Path(a.out) / "raw" / f"snr{a.snr:g}"
    od.mkdir(parents=True, exist_ok=True)
    t0, err, eff = time.time(), [], []
    for b in range(a.b0, a.b1):
        cw, llr, L_c = itc.frames(code, G, a.snr, "sanity", b, a.batch)
        r = itc.decode(cfg, cw, llr, L_c, num_threads=a.num_threads)
        err.append(~r["ok"])
        eff.append(np.minimum(r["effort"], 65535).astype(np.uint16))
    err, eff = np.concatenate(err), np.concatenate(eff)
    stem = od / f"{a.variant}__b{a.b0}"
    np.savez_compressed(f"{stem}.npz", err=err, eff=eff)
    json.dump(dict(snr=a.snr, variant=a.variant, alpha=alpha, feature=FEAT[kind], batches=[a.b0, a.b1],
                   batch=a.batch, frames=int(len(err)), fe=int(err.sum()), effort_mean=float(eff.mean()),
                   eff_saturated=int((eff == 65535).sum()), weights=w, lib=itc.ccl.__file__,
                   seconds=time.time() - t0, num_threads=a.num_threads, slurm=os.environ.get("SLURM_JOB_ID")),
              open(f"{stem}.json", "w"), indent=1)
    print(f"{a.variant} {a.snr} dB b[{a.b0},{a.b1}): FE {int(err.sum())}/{len(err)} effort {eff.mean():.3f} "
          f"{time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
