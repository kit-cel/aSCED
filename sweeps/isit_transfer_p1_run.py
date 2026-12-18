# pylint: disable=invalid-name
"""P1 task runner of the transfer study: one manifest row = (code, snr, variant list) on the SEARCH stream.

For every variant (alpha, ms_scale; ms_offset = 0 per the author's decision) one compact beta = 0 / T = 155 dump run
(isit_transfer_dump.run_batches) over batches 0..n_batches-1 of the search stream -> identical frames for every
variant (pairing by frame id = (search, batch, index); batch sha1 stored).  Writes
  <out>/raw/<code>/snr<snr>/<variant>.npz   compact dump (replayable for any beta >= 0, T <= 155; never commit)
  <out>/raw/<code>/snr<snr>/<variant>.json  provenance (lib commit / .so md5 / aSCED HEAD / script md5), manifest
                                            row, decoder readback, timing, dump-run diagnostics, replay grid
  <out>/tasks/task<NNN>.json                done marker
Skips variants whose .npz and .json already exist (resumable).  Aborts unless the overlay NOMS build of
channel-code-lib2 @06e3651 is loaded.
  PYTHONPATH=<overlay pkg> .venv-isit/bin/python sweeps/isit_transfer_p1_run.py --manifest \
      sweeps/isit_transfer_p1_manifest.csv --row N --out RESULTS/isit_transfer/p1
NOT `uv run`.
"""
import argparse
import csv
import json
import os
import re
import time
from pathlib import Path

import numpy as np

import isit_transfer_common as itc
import isit_transfer_dump as dm

GRID_BETAS = (0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0)
GRID_TS = (25, 55, 85, 105, 130, 155)


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def parse_variant(tag):
    m = re.fullmatch(r"a([0-9.]+)_s([0-9.]+)", tag)
    return dict(itc.TRANSFER, alpha=float(m.group(1)), ms_scale=float(m.group(2)), ms_offset=0.0)


def diagnostics(d):
    ok, conv = d["rec_ok"], d["rec_conv"]
    split = d["rec_splits"].sum(1) > 0
    sc = d["rec_scored"].astype(np.int64)
    oc, cnt = np.unique(d["rec_outcome"], return_counts=True)
    return dict(frames=int(len(d["root_eff"])), recorded=int(len(d["rec_gid"])), dump_fe=int((~ok).sum()),
                split_frames=int(split.sum()), prune_reach_frames=int((sc[:, 2] > 0).sum()),
                wrong_root=int((~split & ~ok).sum()), no_codeword=int((~conv).sum()),
                outcome_counts_recorded={int(k): int(v) for k, v in zip(oc, cnt)},
                scored_sum=int(sc[:, 0].sum() + sc[:, 1].sum()), peak_max=int(d["rec_peak"].max(initial=0)),
                latency_max=int(d["rec_latency"].max(initial=0)),
                effort_sum_dump=int(d["rec_effort"].astype(np.int64).sum() + d["root_eff"].astype(np.int64).sum()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="sweeps/isit_transfer_p1_manifest.csv")
    ap.add_argument("--row", type=int, required=True, help="1-based task id")
    ap.add_argument("--out", default="RESULTS/isit_transfer/p1")
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "32")))
    ap.add_argument("--max-batches", type=int, default=None, help="local smoke only")
    a = ap.parse_args()
    pv = itc.require_overlay()
    row = next(r for r in csv.DictReader(open(a.manifest)) if int(r["task"]) == a.row)
    assert row["lib_commit"].startswith(itc.LIB_COMMIT[:7]) and row["lib_so_md5"] == itc.OVERLAY_SO_MD5, row
    assert float(row["ms_offset"]) == 0.0
    code = itc.build_code(row["code"])
    G = itc.generator(code)
    snr = float(row["snr"])
    nb = int(row["n_batches"]) if a.max_batches is None else min(a.max_batches, int(row["n_batches"]))
    bsz = int(row["batch_size"])
    out = Path(a.out)
    vdir = out / "raw" / row["code"] / f"snr{snr:g}"
    vdir.mkdir(parents=True, exist_ok=True)
    (out / "tasks").mkdir(parents=True, exist_ok=True)
    log(f"task {a.row}: {row['code']} {snr} dB, {nb} x {bsz} frames ({row['role']}), variants {row['variants']}")
    t_task = time.time()
    done = []
    for tag in row["variants"].split(";"):
        npz, js = vdir / f"{tag}.npz", vdir / f"{tag}.json"
        if npz.exists() and js.exists():
            log(f"  {tag}: exists, skipped")
            done.append(tag)
            continue
        p = parse_variant(tag)
        t0 = time.time()
        d, meta = dm.run_batches(code, snr, p, row["role"], list(range(nb)), batch_size=bsz,
                                 num_threads=a.num_threads, G=G)
        rb = meta["readback"]
        assert (rb["alpha"] == p["alpha"] and rb["ms_scale"] == p["ms_scale"] and rb["ms_offset"] == 0.0
                and rb["accept_max_discrepancy"] == 0.0 and rb["T"] == dm.T_MAX), rb
        tmp = vdir / f"{tag}.tmp.npz"
        np.savez_compressed(tmp, **d)
        R = dm.Replayer(d)
        grid = [dict(beta=b, T=T, **R.aggregate(b, T)) for T in GRID_TS for b in GRID_BETAS]
        tr = R.aggregate(itc.TRANSFER["beta"], itc.TRANSFER["T"])
        res = dict(stage="P1", task=a.row, code=row["code"], snr=snr, variant=tag, params=p, role=row["role"],
                   batches=[0, nb - 1], batch_size=bsz, frames=nb * bsz, batch_sha1=list(d["batch_sha1"]),
                   L_c=float(d["L_c"]), manifest_row=row, provenance=pv, readback_dump=rb, dump_row=meta["row"],
                   seconds=time.time() - t0, t_decode=meta["t_decode"], t_generate=meta["t_generate"],
                   num_threads=a.num_threads, slurm=dict(job=os.environ.get("SLURM_JOB_ID"),
                                                         array_job=os.environ.get("SLURM_ARRAY_JOB_ID"),
                                                         array_task=os.environ.get("SLURM_ARRAY_TASK_ID"),
                                                         node=os.environ.get("SLURMD_NODENAME")),
                   diagnostics_dump_run=diagnostics(d), at_beta5_T155=tr, replay_grid=grid,
                   note="beta/T values are exact replays of the beta=0/T=155 dump; effort = BP effort excl. scoring")
        os.replace(tmp, npz)
        json.dump(res, open(js, "w"), indent=1, default=str)
        log(f"  {tag}: FE(b5,T155) {tr['fe']} / {tr['frames']}, effort {tr['effort_sum'] / tr['frames']:.2f}, "
            f"FE(dump) {res['diagnostics_dump_run']['dump_fe']}, {res['seconds']:.0f}s, npz {npz.stat().st_size / 1e6:.1f} MB")
        done.append(tag)
    json.dump(dict(task=a.row, code=row["code"], snr=snr, variants=done, seconds=time.time() - t_task,
                   frames=nb * bsz, provenance=pv), open(out / "tasks" / f"task{a.row:03d}.json", "w"), indent=1)
    log(f"task {a.row} done in {time.time() - t_task:.0f}s")


if __name__ == "__main__":
    main()
