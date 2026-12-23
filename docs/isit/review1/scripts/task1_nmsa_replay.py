# pylint: disable=invalid-name
"""Review-1 task 1: NMSA-155 (the Fig. 2 'NMSA-155' reference) on 5G (132,66): classify frame errors into
transmitted-bits-wrong vs state-bits-only-wrong, and valid vs invalid output.
Decoder / code / channel exactly as sweeps/isit_bp155_run.py (bpdet_run.build_code('5g_bg2_z11'), make_cfg(H, 155),
all-zero codeword, punctured VNs +-1e-10 random sign, sigma^2 = 1/(2 R Eb/N0), R = 66/132). Fresh frames:
default_rng([SEED, crc32(code), round(1000 snr), b]) with SEED = 20261223 (NOT the bp155 job's frames).
  .venv-qb/bin/python docs/isit/review1/scripts/task1_nmsa_replay.py --snr 3.0 --frames 200000
"""
import argparse
import json
import sys
import time
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "sweeps"))
import bpdet_run as bd  # noqa: E402

SEED = 20261223


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snr", type=float, required=True)
    ap.add_argument("--frames", type=int, required=True)
    ap.add_argument("--batch", type=int, default=50000)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--cap", type=int, default=155)
    a = ap.parse_args()
    code = bd.build_code("5g_bg2_z11")
    H, k, n_tx, punct = code["H"], code["k"], code["n_tx"], code["punct"]
    n = H.shape[1]
    tx = np.setdiff1d(np.arange(n), punct)
    R = k / n_tx
    sigma = np.sqrt(1.0 / (2.0 * R * 10 ** (a.snr / 10)))
    L_c = 2.0 / sigma ** 2
    cfg = bd.make_cfg(H, a.cap)
    key = zlib.crc32(b"5g_bg2_z11")
    c = dict(frames=0, fe=0, tx_wrong=0, state_only=0, state_only_valid=0, state_only_invalid=0, valid_out=0,
             invalid_out=0, tx_wrong_invalid=0)
    t0 = time.time()
    b = 0
    while c["frames"] < a.frames:
        bs = min(a.batch, a.frames - c["frames"])
        rng = np.random.default_rng([SEED, key, int(round(a.snr * 1000)), b])
        llr = np.empty((bs, n))
        llr[:, tx] = (1.0 + sigma * rng.standard_normal((bs, len(tx)))) * L_c
        llr[:, punct] = np.where(rng.integers(0, 2, (bs, len(punct))) == 1, -bd.NEAR_ZERO, bd.NEAR_ZERO)
        x, _conv, _, _info = bd.ccl.decode_batch(cfg, llr, num_threads=a.threads, L_c=L_c, return_info=True)
        x = np.asarray(x, dtype=np.int64)
        wrong = x.any(1)
        txw = x[:, tx].any(1)
        valid = ~((x @ H.T) % 2).any(1)
        c["frames"] += bs
        c["fe"] += int(wrong.sum())
        c["tx_wrong"] += int(txw.sum())
        so = wrong & ~txw
        c["state_only"] += int(so.sum())
        c["state_only_valid"] += int((so & valid).sum())
        c["state_only_invalid"] += int((so & ~valid).sum())
        c["valid_out"] += int((wrong & valid).sum())
        c["invalid_out"] += int((wrong & ~valid).sum())
        c["tx_wrong_invalid"] += int((txw & ~valid).sum())
        b += 1
    c.update(snr=a.snr, cap=a.cap, seed=SEED, seconds=round(time.time() - t0, 1), fer_all=c["fe"] / c["frames"],
             fer_tx=c["tx_wrong"] / c["frames"], lib=str(bd.ccl.__file__))
    print(json.dumps(c))


if __name__ == "__main__":
    main()
