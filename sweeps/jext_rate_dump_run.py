# pylint: disable=invalid-name
"""Journal Z4: beta = 0 / T = 155 dump runs of the transfer config (a2_s0.75 = ISIT headline beam) on the 5G NR BG2
K = 66 rate family (R 1/3, 1/2, 2/3; sweeps/finetune_task_runner.build_rate_code, as RESULTS/rates_5g), so that the
post-split stop threshold beta and K <= 5 can be replayed exactly per rate (sweeps/jext_zc6_beta_replay.py logic)
and a rate-aware beta(R) fitted together with ZC6 (78,60) R 0.77 and CCSDS (128,64) / (256,128) R 1/2 (P1 dumps).

Identical machinery to the transfer study P1 (isit_transfer_dump.run_batches, lib channel-code-lib2 @06e3651 overlay,
frames from isit_transfer_common.frames with new CODE_IDs 5 = BG2_r13_66, 6 = BG2_r23_66, 1 = BG2_132_66), streams
search / valid (disjoint seeds).  One manifest row = (code, snr, role, batch range); writes
  <out>/raw/<code>/snr<snr>/<role>_b<first>-<last>.npz / .json    (npz never committed)
  PYTHONPATH=<overlay pkg> .venv-isit/bin/python sweeps/jext_rate_dump_run.py --row N
NOT `uv run`.
"""
import argparse
import csv
import json
import os
import time
from pathlib import Path

import numpy as np

import isit_transfer_common as itc
import isit_transfer_dump as dm
import finetune_task_runner  # noqa: F401  (patches base.build_code for H_r13 / H_r23 / H_r12, sets MASKS)

itc.PCM.update({"BG2_r13_66": "H_r13", "BG2_r23_66": "H_r23"})
itc.CODE_ID.update({"BG2_r13_66": 5, "BG2_r23_66": 6})
P = dict(itc.TRANSFER)  # alpha 2, beta (replayed), T 155, NMSA 0.75, offset 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="sweeps/jext_rate_manifest.csv")
    ap.add_argument("--row", type=int, required=True)
    ap.add_argument("--out", default="RESULTS/jext_rate")
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "16")))
    ap.add_argument("--max-batches", type=int, default=None)
    ap.add_argument("--batch-size", type=int, default=None, help="smoke only")
    a = ap.parse_args()
    pv = itc.require_overlay()
    row = next(r for r in csv.DictReader(open(a.manifest)) if int(r["task"]) == a.row)
    code = itc.build_code(row["code"])
    G = itc.generator(code)
    snr = float(row["snr"])
    b0, b1 = int(row["batch_first"]), int(row["batch_last"])
    if a.max_batches is not None:
        b1 = min(b1, b0 + a.max_batches - 1)
    bsz = a.batch_size or int(row["batch_size"])
    vdir = Path(a.out) / "raw" / row["code"] / f"snr{snr:g}"
    vdir.mkdir(parents=True, exist_ok=True)
    tag = f"{row['role']}_b{b0}-{b1}" + ("" if a.batch_size is None else f"_bs{bsz}")
    npz, js = vdir / f"{tag}.npz", vdir / f"{tag}.json"
    if npz.exists() and js.exists():
        print("exists", npz)
        return
    t0 = time.time()
    d, meta = dm.run_batches(code, snr, P, row["role"], list(range(b0, b1 + 1)), batch_size=bsz,
                             num_threads=a.num_threads, G=G)
    rb = meta["readback"]
    assert rb["alpha"] == 2.0 and rb["ms_scale"] == 0.75 and rb["accept_max_discrepancy"] == 0.0 and rb["T"] == 155, rb
    tmp = vdir / f"{tag}.tmp.npz"
    np.savez_compressed(tmp, **d)
    R = dm.Replayer(d)
    tr = R.aggregate(5.0, 155)
    b0r = R.aggregate(0.0, 155)
    res = dict(stage="Z4", task=a.row, code=row["code"], R=code["rate"], snr=snr, role=row["role"], batches=[b0, b1],
               batch_size=bsz, frames=(b1 - b0 + 1) * bsz, batch_sha1=list(d["batch_sha1"]), L_c=float(d["L_c"]),
               manifest_row=row, provenance=pv, readback_dump=rb, seconds=time.time() - t0,
               t_decode=meta["t_decode"], num_threads=a.num_threads, at_beta5_T155=tr, at_beta0_T155=b0r,
               slurm=dict(job=os.environ.get("SLURM_JOB_ID"), array_job=os.environ.get("SLURM_ARRAY_JOB_ID"),
                          array_task=os.environ.get("SLURM_ARRAY_TASK_ID"), node=os.environ.get("SLURMD_NODENAME")))
    os.replace(tmp, npz)
    json.dump(res, open(js, "w"), indent=1, default=str)
    print(f"{row['code']} {snr} dB {row['role']} b{b0}-{b1}: FE(b5) {tr['fe']} / {tr['frames']}, eff(b5) "
          f"{tr['effort_sum'] / tr['frames']:.3f}, FE(b0) {b0r['fe']}, eff(b0) {b0r['effort_sum'] / b0r['frames']:.3f}, "
          f"{res['seconds']:.0f}s on {a.num_threads} threads", flush=True)


if __name__ == "__main__":
    main()
