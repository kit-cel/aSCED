# pylint: disable=invalid-name
"""Review-1 task 1: Ye et al.'s beam search 'as is' (Fig. 2 'Ye et al.' curve, isit_ext_manifest variant ye_asis:
min|sum LLR| split, qbeam prune, first codeword, W = W0 = 128, hard clamp 1e6, T 155) on 5G (132,66): classify
frame errors into transmitted-bits-wrong vs state-bits-only-wrong, valid vs invalid output.
Config = the manifest row through isit_transfer_common.config_from_row (the runner chain of RESULTS/isit_extension);
frames = isit_transfer_common.frames (random codewords) with a NEW stream role 'review1' (ROLE_ID 9): fresh frames,
not the job's. Lib = whatever channel_code_lib2 .venv-isit loads (the Ye job used .venv-isit, feature/isit-ablation
off beam-cap @2961076); printed.
  .venv-isit/bin/python docs/isit/review1/scripts/task1_ye_replay.py --snr 3.0 --frames 200000
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "sweeps"))
import isit_transfer_common as itc  # noqa: E402

ROLE = "review1"
itc.ROLE_ID.setdefault(ROLE, 9)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snr", type=float, required=True)
    ap.add_argument("--frames", type=int, required=True)
    ap.add_argument("--batch", type=int, default=20000)
    ap.add_argument("--threads", type=int, default=8)
    a = ap.parse_args()
    with open(ROOT / "sweeps/isit_ext_manifest.csv") as f:
        row = next(r for r in csv.DictReader(f) if r["variant"] == "ye_asis" and abs(float(r["snr"]) - a.snr) < 1e-9)
    code, cfg = itc.config_from_row(row)
    code = dict(itc.build_code("BG2_132_66"), **{k: v for k, v in code.items() if k in ("H",)})
    H = np.asarray(code["H"], dtype=np.int64)
    assert np.array_equal(H, np.asarray(itc.build_code("BG2_132_66")["H"]))
    G = itc.generator(code)
    I = np.asarray(code["punct"])
    tx = np.setdiff1d(np.arange(H.shape[1]), I)
    c = dict(frames=0, fe=0, tx_wrong=0, state_only=0, state_only_valid=0, state_only_invalid=0, valid_out=0,
             invalid_out=0, tx_wrong_invalid=0, effort_sum=0)
    t0 = time.time()
    b = 0
    while c["frames"] < a.frames:
        bs = min(a.batch, a.frames - c["frames"])
        cw, llr, L_c = itc.frames(code, G, a.snr, ROLE, b, bs)
        r = itc.decode(cfg, cw, llr, L_c, num_threads=a.threads)
        x = np.asarray(r["dec"], dtype=np.int64)
        e = x != cw
        wrong = e.any(1)
        txw = e[:, tx].any(1)
        valid = ~((x @ H.T) % 2).any(1)
        so = wrong & ~txw
        c["frames"] += bs
        c["fe"] += int(wrong.sum())
        c["tx_wrong"] += int(txw.sum())
        c["state_only"] += int(so.sum())
        c["state_only_valid"] += int((so & valid).sum())
        c["state_only_invalid"] += int((so & ~valid).sum())
        c["valid_out"] += int((wrong & valid).sum())
        c["invalid_out"] += int((wrong & ~valid).sum())
        c["tx_wrong_invalid"] += int((txw & ~valid).sum())
        c["effort_sum"] += int(np.asarray(r["effort"]).sum())
        b += 1
    c.update(snr=a.snr, role=ROLE, seconds=round(time.time() - t0, 1), fer_all=c["fe"] / c["frames"],
             fer_tx=c["tx_wrong"] / c["frames"], effort_mean=c["effort_sum"] / c["frames"], lib=str(itc.ccl.__file__),
             manifest_tag=row["tag"])
    print(json.dumps(c))


if __name__ == "__main__":
    main()
