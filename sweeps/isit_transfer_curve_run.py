# pylint: disable=invalid-name
"""BSD-B FER curves for the CCSDS codes = frozen TEST stage of the transfer study (author go-ahead 2026-12-17).

One manifest row = (code, snr, shard, variant list); a variant = (B, params).  B = peak concurrent BP decoders
(handoff D2): B 256 = W0 128 / W 64 (headline), B 128 = W0 64 / W 64, B 64 = W0 W 32 (= the [P64] beam).
Frames: TEST stream (role "test", disjoint from search / valid), batches [b0, b1) of the row -> every variant in a
point decodes a prefix of the same frame sequence (paired across B and vs transfer).  beta and T are fixed
(no replay): this is the frozen configuration.  Writes
  <out>/raw/<code>/snr<snr>/<variant>__shard<k>.json   FE / frames / BP effort (excl. scoring) / latency / peak /
                                                       outcome counts / split + wrong-root counts / provenance
  <out>/tasks/task<NNN>.json                           done marker
Resumable per (variant, shard).  Aborts unless the NOMS overlay build @06e3651 is loaded.
  PYTHONPATH=<overlay pkg> .venv-isit/bin/python sweeps/isit_transfer_curve_run.py --manifest \
      sweeps/isit_transfer_curve_manifest.csv --row N --out RESULTS/isit_transfer/curves
NOT `uv run`.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import time
from pathlib import Path

import numpy as np

import isit_transfer_common as itc

WIDTHS = {256: (64, 128), 128: (64, 64), 64: (32, 32)}  # B -> (beam_width W, first_prune_width W0)


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def parse_variant(tag):
    """B256_a1_s0.65_b5_T130 -> (B, params)."""
    m = re.fullmatch(r"B(\d+)_a([0-9.]+)_s([0-9.]+)_b([0-9.]+)_T(\d+)", tag)
    B = int(m.group(1))
    return B, dict(alpha=float(m.group(2)), ms_scale=float(m.group(3)), beta=float(m.group(4)), T=int(m.group(5)),
                   ms_offset=0.0)


def config(code, snr, B, p, tag):
    row = itc.make_row(code, snr, p, variant=tag)
    W, W0 = WIDTHS[B]
    row.update(beam_width=str(W), first_prune_width=str(W0))
    _, cfg = itc.config_from_row(row)
    rb = itc.readback(cfg)
    assert (rb["beam_width"] == W and rb["first_prune_width"] == W0 and rb["alpha"] == p["alpha"]
            and rb["ms_scale"] == p["ms_scale"] and rb["T"] == p["T"]
            and abs(rb["accept_max_discrepancy"] - p["beta"] * itc.lc(code, snr)) < 1e-9), rb
    return row, cfg, rb


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="sweeps/isit_transfer_curve_manifest.csv")
    ap.add_argument("--row", type=int, required=True)
    ap.add_argument("--out", default="RESULTS/isit_transfer/curves")
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "32")))
    ap.add_argument("--max-batches", type=int, default=None, help="local smoke only")
    a = ap.parse_args()
    pv = itc.require_overlay()
    row = next(r for r in csv.DictReader(open(a.manifest)) if int(r["task"]) == a.row)
    assert row["role"] == "test" and row["lib_commit"].startswith(itc.LIB_COMMIT[:7]), row
    code = itc.build_code(row["code"])
    G = itc.generator(code)
    snr, bsz, k = float(row["snr"]), int(row["batch_size"]), int(row["shard"])
    out = Path(a.out)
    vdir = out / "raw" / row["code"] / f"snr{snr:g}"
    vdir.mkdir(parents=True, exist_ok=True)
    (out / "tasks").mkdir(parents=True, exist_ok=True)
    t_task, done = time.time(), []
    for spec in row["variants"].split(";"):  # tag:b0:b1
        tag, b0, b1 = spec.split(":")
        b0, b1 = int(b0), int(b1)
        if a.max_batches is not None:
            b1 = min(b1, b0 + a.max_batches)
        js = vdir / f"{tag}__shard{k}.json"
        if js.exists():
            log(f"  {tag} shard {k}: exists, skipped")
            done.append(tag)
            continue
        B, p = parse_variant(tag)
        _, cfg, rb = config(code, snr, B, p, tag)
        log(f"task {a.row}: {row['code']} {snr} dB {tag} batches [{b0},{b1}) x {bsz}")
        t0 = time.time()
        acc = dict(fe=0, frames=0, effort=0, split=0, wrong_root=0, no_cw=0, latency_max=0, peak_max=0)
        oc_all, sha = {}, hashlib.sha1()
        for b in range(b0, b1):
            cw, llr, L_c = itc.frames(code, G, snr, "test", b, bsz)
            sha.update(llr.tobytes())
            r = itc.decode(cfg, cw, llr, L_c, num_threads=a.num_threads)
            split = r["splits"].sum(1) > 0
            acc["fe"] += int((~r["ok"]).sum())
            acc["frames"] += bsz
            acc["effort"] += int(r["effort"].astype(np.int64).sum())
            acc["split"] += int(split.sum())
            acc["wrong_root"] += int((~split & ~r["ok"]).sum())
            acc["no_cw"] += int((~r["conv"]).sum())
            acc["latency_max"] = max(acc["latency_max"], int(r["latency"].max(initial=0)))
            acc["peak_max"] = max(acc["peak_max"], int(r["peak"].max(initial=0)))
            for o, c in zip(*np.unique(r["outcome"], return_counts=True)):
                oc_all[int(o)] = oc_all.get(int(o), 0) + int(c)
        res = dict(stage="TEST_CURVE", task=a.row, code=row["code"], snr=snr, variant=tag, B=B, params=p,
                   widths=dict(zip(("W", "W0"), WIDTHS[B])), role="test", shard=k, batches=[b0, b1 - 1],
                   batch_size=bsz, llr_sha1=sha.hexdigest(), L_c=itc.lc(code, snr), outcome_counts=oc_all,
                   seconds=time.time() - t0, num_threads=a.num_threads, readback=rb, manifest_row=row,
                   provenance=pv, slurm=dict(job=os.environ.get("SLURM_JOB_ID"),
                                             array_job=os.environ.get("SLURM_ARRAY_JOB_ID"),
                                             array_task=os.environ.get("SLURM_ARRAY_TASK_ID"),
                                             node=os.environ.get("SLURMD_NODENAME")),
                   note="effort = BP iterations excl. scoring; FE over all n positions", **acc)
        tmp = js.with_suffix(".tmp")
        json.dump(res, open(tmp, "w"), indent=1, default=str)
        os.replace(tmp, js)
        log(f"  {tag} shard {k}: FE {acc['fe']} / {acc['frames']}, effort {acc['effort'] / acc['frames']:.2f}, "
            f"peak {acc['peak_max']}, {res['seconds']:.0f}s")
        done.append(tag)
    json.dump(dict(task=a.row, code=row["code"], snr=snr, shard=k, variants=done, seconds=time.time() - t_task,
                   provenance=pv), open(out / "tasks" / f"task{a.row:04d}.json", "w"), indent=1)


if __name__ == "__main__":
    main()
