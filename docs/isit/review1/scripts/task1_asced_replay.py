# pylint: disable=invalid-name
"""Review-1 task 1: 5-it.-gated aSCED-48 (Fig. 1a / Fig. 2 'aSCED-48' reference) on 5G (132,66): classify frame
errors into transmitted-bits-wrong vs state-bits-only-wrong and valid vs invalid output (output restricted to the 154
decoder positions, as the runner does).
Decoder, code, channel and FE rule = sweeps/isit_gasced5_run.py (imported: same lib overlay bpcount-fix e756c3e,
same gate BP / ensemble builders / encoder / fast_llrs); only the per-frame classification is added. Fresh frames:
rng = default_rng([SEED, worker]) with SEED = 20261223 (NOT the job's seed 20261217).
  /home/pj9034/aSCED/.claude/worktrees/hungry-benz-b765c0/.venv/bin/python \
      docs/isit/review1/scripts/task1_asced_replay.py --snr 3.0 --frames 100000 --procs 8
"""
import argparse
import contextlib
import io
import json
import multiprocessing as mp
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "sweeps"))
import isit_gasced5_run as R  # noqa: E402  (chdir, overlay lib, soft_asced_hamming as R.M)

SEED = 20261223
H = np.asarray(R.M.base.H, dtype=np.int64)
I = np.asarray(R.M.base.message_bit_pucturing)
TX = np.setdiff1d(np.arange(R.n), I)


def worker(args):
    snr, nframes, gate_it, w = args
    rng = np.random.default_rng([SEED, w])
    cfg = R.M.path_configs("bp", 0)[0]
    cfg.max_iterations = int(gate_it)
    bp = R.ccl.build_decoder(cfg)
    with contextlib.redirect_stdout(io.StringIO()):
        ens = R.build("asced48", 0.0, 0, 0)
    c = dict(frames=0, fe=0, tx_wrong=0, state_only=0, state_only_valid=0, state_only_invalid=0, valid_out=0,
             invalid_out=0, tx_wrong_invalid=0, gated=0, bp_conv_wrong=0, ens_not_conv_fe=0)
    for _ in range(nframes):
        msg = rng.integers(0, 2, size=R.k)
        cw = (msg @ R.G_INT) % 2
        llr = R.M.fast_llrs(cw, snr, rng).tolist()
        bp.decode(llr)
        if bool(bp.converged):
            x = np.array(bp.get_codeword())[:R.n]
            econv = True
        else:
            ens.decode(llr)
            x = np.array(ens.get_codeword())[:R.n]
            econv = bool(ens.converged)
            c["gated"] += 1
        c["frames"] += 1
        e = x != cw
        if not e.any():
            continue
        valid = not ((H @ x) % 2).any()
        txw = bool(e[TX].any())
        c["fe"] += 1
        c["tx_wrong"] += int(txw)
        c["valid_out"] += int(valid)
        c["invalid_out"] += int(not valid)
        c["tx_wrong_invalid"] += int(txw and not valid)
        c["ens_not_conv_fe"] += int(not econv)
        if not txw:
            c["state_only"] += 1
            c["state_only_valid" if valid else "state_only_invalid"] += 1
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snr", type=float, required=True)
    ap.add_argument("--frames", type=int, required=True)
    ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--gate-it", type=int, default=5)
    a = ap.parse_args()
    assert H.shape == (88, 154) and np.array_equal(I, np.arange(22))
    t0 = time.time()
    per = -(-a.frames // a.procs)
    with mp.Pool(a.procs) as pool:
        parts = pool.map(worker, [(a.snr, per, a.gate_it, w) for w in range(a.procs)])
    c = {k: sum(p[k] for p in parts) for k in parts[0]}
    c.update(snr=a.snr, seed=SEED, seconds=round(time.time() - t0, 1), fer_all=c["fe"] / c["frames"],
             fer_tx=c["tx_wrong"] / c["frames"], lib=str(R.ccl.__file__))
    print(json.dumps(c))


if __name__ == "__main__":
    main()
