# pylint: disable=invalid-name
"""Phase-0 decision-reproduction check of the transfer study (docs/isit/transfer_study/PHASE0_INSPECTION.md §3).

  orig      : decoder built from the ORIGINAL manifest row (as the published runs did), current interpreter's lib
  transfer  : decoder built by isit_transfer_common.make_row() with the transfer parameters passed EXPLICITLY
              (alpha 2, beta 5, T 155, ms_scale 0.75, ms_offset 0)
  compare   : per-frame equality of decisions and counters between two npz files
Both decode the same fixed frames (isit_transfer_common.frames, role "repro") with ccl.decode_batch (1 thread).

  .venv-isit/bin/python sweeps/isit_transfer_repro_check.py orig     --case bg2_2.0 --out <dir>
  PYTHONPATH=<lib>/build/noms-cp313/pkg .venv-isit/bin/python sweeps/isit_transfer_repro_check.py transfer --case bg2_2.0 --out <dir>
  .venv-isit/bin/python sweeps/isit_transfer_repro_check.py compare  --a <npz> --b <npz>
NOT `uv run`.
"""
import argparse
import csv
import json
import time
from pathlib import Path

import numpy as np

import isit_transfer_common as itc

SW = itc.SWEEPS
# case -> (code, snr, original manifest, 1-based row, frames)
CASES = {
    "bg2_2.0": ("BG2_132_66", 2.0, "isit_ext_manifest.csv", 7, 1000),
    "bg2_3.0": ("BG2_132_66", 3.0, "isit_abl_manifest.csv", 1, 2000),
    "zc6_5.125": ("ZC6_78_60", 5.125, "isit_zc6_manifest.csv", None, 20000),  # row looked up (B256, 5.125 dB)
    "c128_3.0": ("CCSDS_128_64", 3.0, "budgetcap_manifest.csv", 14, 1000),
    "c256_3.0": ("CCSDS_256_128", 3.0, "budgetcap_manifest.csv", 24, 500),
}
FIELDS = ("ok", "dec", "conv", "outcome", "effort", "latency", "scored", "peak", "splits")


def orig_row(case):
    code_name, snr, man, idx, _ = CASES[case]
    rows = list(csv.DictReader(open(SW / man)))
    if idx is None:
        row = next(r for r in rows if r["variant"] == "zc6_n78_B256" and abs(float(r["snr"]) - snr) < 1e-9)
    else:
        row = rows[idx - 1]
    assert abs(float(row["snr"]) - snr) < 1e-9 and itc.PCM[code_name] == row["pcm"], (case, row)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("orig", "transfer", "compare"))
    ap.add_argument("--case")
    ap.add_argument("--out")
    ap.add_argument("--a")
    ap.add_argument("--b")
    ap.add_argument("--num-threads", type=int, default=1)
    ap.add_argument("--frames", type=int, default=None, help="override the case's frame count")
    a = ap.parse_args()
    if a.mode == "compare":
        A, B = np.load(a.a), np.load(a.b)
        res = {f: bool(np.array_equal(A[f], B[f])) for f in FIELDS}
        n = len(A["ok"])
        summ = lambda Z: dict(frames=n, frame_errors=int((~Z["ok"]).sum()), split_frames=int((Z["splits"].sum(1) > 0).sum()),  # noqa: E731
                              prune_frames=int((Z["scored"][:, 2] > 0).sum()), effort_sum=int(Z["effort"].sum()),
                              scored_sum=int(Z["scored"][:, 0].sum() + Z["scored"][:, 1].sum()),
                              peak_max=int(Z["peak"].max()), outcomes=np.bincount(Z["outcome"].astype(int) + 1,
                                                                                  minlength=7).tolist())
        print(json.dumps(dict(equal=res, all_equal=all(res.values()), a=summ(A), b=summ(B)), indent=1))
        return
    code_name, snr, _man, _idx, nfr = CASES[a.case]
    nfr = a.frames or nfr
    code = itc.build_code(code_name)
    if a.mode == "orig":
        row = orig_row(a.case)
    else:
        row = itc.make_row(code, snr, itc.TRANSFER, seed=1, variant="transfer")
    code2, cfg = itc.config_from_row(row)
    assert np.array_equal(np.asarray(code2["H"]), np.asarray(code["H"]))
    rb = itc.readback(cfg)
    G = itc.generator(code)
    cw, llr, L_c = itc.frames(code, G, snr, "repro", 0, nfr)
    t0 = time.time()
    r = itc.decode(cfg, cw, llr, L_c, num_threads=a.num_threads)
    wall = time.time() - t0
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out / f"{a.case}_{a.mode}.npz", **{f: r[f] for f in FIELDS})
    meta = dict(case=a.case, mode=a.mode, code=code_name, snr=snr, rate=code["rate"], L_c=L_c, frames=nfr,
                wall_seconds=wall, sec_per_frame=wall / nfr, num_threads=a.num_threads, row=row, readback=rb,
                lib=itc.ccl.__file__, provenance=itc.provenance(), frame_errors=int((~r["ok"]).sum()), effort_mean=float(r["effort"].mean()))
    json.dump(meta, open(out / f"{a.case}_{a.mode}.json", "w"), indent=1, default=str)
    print(json.dumps({k: meta[k] for k in ("case", "mode", "L_c", "frames", "wall_seconds", "frame_errors",
                                           "effort_mean", "lib")}, default=str))
    print("readback", json.dumps(rb, default=str))


if __name__ == "__main__":
    main()
