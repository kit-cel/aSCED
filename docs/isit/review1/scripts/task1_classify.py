# pylint: disable=invalid-name
"""Review-1 task 1: classify every STORED BSD frame error on 5G (132,66) by
  (a) which positions are wrong: transmitted (I^c) vs untransmitted state VNs only (I = VNs 0..21), and
  (b) whether the output word is valid (H x^T = 0) or invalid (syndrome != 0).
Inputs (read only): RESULTS/isit_revision/beam/raw/snr*/<variant>__shard*.npz (fields e_cw / e_dec = sent word /
output of every error frame of that run, all 154 positions; union runs also ue_b_dec / ue_a_dec / u_*), and
RESULTS/isit_extension/trig_union/raw/snr{2,2.5}_s0.npz (i_cw / i_b_dec of the logged frames of the 2.0/2.5 dB
headline-config beam). FER over all VN positions = FE / frames; FER over transmitted positions only = (FE minus
'state-only' errors) / frames.
  .venv-isit/bin/python docs/isit/review1/scripts/task1_classify.py
"""
import glob
import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "sweeps"))
import isit_transfer_common as itc  # noqa: E402

code = itc.build_code("BG2_132_66")
H = np.asarray(code["H"], dtype=np.int64) % 2
I = np.asarray(code["punct"])
assert np.array_equal(I, np.arange(22))
Ic = np.setdiff1d(np.arange(H.shape[1]), I)


def classify(cw, dec):
    cw = np.asarray(cw, dtype=np.int64)
    dec = np.asarray(dec, dtype=np.int64)
    err = cw != dec
    wrong = err.any(1)
    tx_wrong = err[:, Ic].any(1)
    st_wrong = err[:, I].any(1)
    valid = ~((dec @ H.T) % 2).any(1)
    return dict(fe=int(wrong.sum()),
                tx_wrong=int(tx_wrong.sum()),
                state_only=int((wrong & ~tx_wrong).sum()),
                state_only_valid=int((wrong & ~tx_wrong & valid).sum()),
                state_only_invalid=int((wrong & ~tx_wrong & ~valid).sum()),
                tx_and_state=int((tx_wrong & st_wrong).sum()),
                valid_out=int((wrong & valid).sum()), invalid_out=int((wrong & ~valid).sum()),
                tx_wrong_invalid=int((tx_wrong & ~valid).sum()))


def main():
    rows = []
    for f in sorted(glob.glob(str(ROOT / "RESULTS/isit_revision/beam/raw/snr*/*__shard*.npz"))):
        if ".tmp." in f:
            continue
        z = np.load(f)
        js = json.load(open(f[:-4] + ".json"))
        snr = float(re.search(r"snr([0-9.]+)/", f).group(1))
        variant = Path(f).stem
        c = classify(z["e_cw"], z["e_dec"])
        assert c["fe"] == js["fe"] == z["e_gid"].size, (f, c["fe"], js["fe"])
        rows.append(dict(src="isit_revision/beam", run=variant, snr=snr, frames=js["frames"], **c))
        if "ue_cw" in z.files:  # union output: aSCED word iff triggered & a valid & (beam invalid | corr_a > corr_b)
            ug = z["u_gid"]
            pos = {int(g): i for i, g in enumerate(ug)}
            dec = []
            for g, bd, ad in zip(z["ue_gid"], z["ue_b_dec"], z["ue_a_dec"]):
                i = pos.get(int(g))
                pick_a = (i is not None and bool(z["u_a_valid"][i])
                          and (not bool(z["u_b_valid"][i]) or z["u_corr_a"][i] > z["u_corr_b"][i]))
                dec.append(ad if pick_a else bd)
            c = classify(z["ue_cw"], np.asarray(dec))
            assert c["fe"] + 0 >= 0 and z["ue_gid"].size == js["fe_union"], (f, js["fe_union"])
            rows.append(dict(src="isit_revision/beam", run=variant + " (union output)", snr=snr, frames=js["frames"],
                             **c))
    for f in sorted(glob.glob(str(ROOT / "RESULTS/isit_extension/trig_union/raw/snr*_s0.npz"))):
        z = np.load(f, allow_pickle=True)
        info = json.loads(str(z["info"]))
        c = classify(z["i_cw"], z["i_b_dec"])
        assert c["fe"] == info["agg"]["err_beam"], (f, c["fe"], info["agg"]["err_beam"])
        rows.append(dict(src="isit_extension/trig_union", run="beam (headline cfg, job %s)" % info["slurm_job"],
                         snr=info["snr"], frames=info["agg"]["frames"], **c))
    keys = ["src", "run", "snr", "frames", "fe", "tx_wrong", "state_only", "state_only_valid", "state_only_invalid",
            "tx_and_state", "valid_out", "invalid_out", "tx_wrong_invalid"]
    print("| " + " | ".join(keys) + " | FER_all | FER_tx |")
    print("|" + "---|" * (len(keys) + 2))
    for r in sorted(rows, key=lambda r: (r["run"], r["snr"])):
        print("| " + " | ".join(str(r[k]) for k in keys)
              + f" | {r['fe'] / r['frames']:.3e} | {r['tx_wrong'] / r['frames']:.3e} |")
    json.dump(rows, sys.stderr, indent=0)


if __name__ == "__main__":
    main()
