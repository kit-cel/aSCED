# pylint: disable=invalid-name
"""WCC TEST runner (Goal A: beta / W isolation controls; Goal B: BSD-2048 W 64 configurations at 4.25 dB).

One manifest row (sweeps/isit_wcc_manifest.csv) = (goal, group, snr, shard k of nshards, decoder set, batch source,
optional stop rule).  Batch sources:
  common  the Task 1 TEST batches holding BOTH bsd2048rt (paired + ext groups) and bsd2048rtW (pairedW + extW +
          moreW) at snr, i.e. the fixed-W TEST frames; list recomputed from the read-only Task 1 shard jsons and
          checked against the manifest (count + sha1)
  onlyW   the Task 1 TEST batches holding bsd2048rtW only (its moreW group at 3.5 dB)
  range   TEST batches 0 .. b1-1 (Goal B at 4.25 dB: never drawn before)
Shard k decodes source[k::nshards] (interleaved).  With stop_decoders, before each batch the shard stops once the
combined FE (all shard jsons of (group, snr)) of every stop decoder >= target_fe.
Per-batch decode = sec4c_rt2048_test_run.main's body (isit_wcc_common.decode_batch); npz / shard json format identical
to Task 1, plus batches_kind = Task 1 origin of each batch (paired = paired plan of sweeps/isit_ec128_bigB_batches.json,
ext = Task 1 extension, moreW = Task 1 W-pick extension, new = first use at this SNR).
Outputs <out>/raw/<group>/snr<snr>/shard<k>/b<bbbbbb>.npz (raw, never commit), <out>/raw/<group>/snr<snr>/shard<k>.json,
<out>/tasks/task<NNNN>.json; resumable per (shard, batch).
  PYTHONPATH=<overlay pkg> PYTHONDONTWRITEBYTECODE=1 .venv-isit/bin/python sweeps/isit_wcc_run.py --row N
NOT `uv run`.
"""
import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

CWD0 = Path(os.getcwd())
sys.path.insert(0, str(Path(__file__).resolve().parent))
import isit_wcc_common as W  # noqa: E402

itc, base = W.itc, W.base


def plan_of(row):
    snr = float(row["snr"])
    src = row["batch_source"]
    if src in ("common", "onlyW"):
        sets = W.goal_a_sets(snr)
        bs, kind = sets[src], sets["kind"]
    elif src == "range":
        bs, kind = list(range(int(row["b1"]))), {}
    else:
        raise KeyError(src)
    assert len(bs) == int(row["n_batches"]) and W.list_sha(bs) == row["batches_sha1"], (src, len(bs), row)
    return bs, {b: kind.get(b, "new") for b in bs}


def combined_fe(vdir, decoders):
    tot = {d: 0 for d in decoders}
    for js in vdir.glob("shard*.json"):
        s = json.load(open(js))
        for d in decoders:
            tot[d] += s["totals"].get(d, {}).get("fe", 0)
    return tot


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=str(W.HERE / "isit_wcc_manifest.csv"))
    ap.add_argument("--row", type=int, required=True)
    ap.add_argument("--out", default=str(W.OUT / "test"))
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "32")))
    ap.add_argument("--max-frames", type=int, default=None, help="smoke only")
    ap.add_argument("--max-batches", type=int, default=None, help="smoke only")
    a = ap.parse_args()
    pv = W.provenance()
    itc.require_overlay()
    man = Path(a.manifest) if Path(a.manifest).is_absolute() else CWD0 / a.manifest
    row = next(r for r in csv.DictReader(open(man)) if int(r["task"]) == a.row)
    assert row["code"] == W.CODE and row["role"] == "test" and row["lib_commit"].startswith(itc.LIB_COMMIT[:7]), row
    code = itc.build_code(W.CODE)
    G = itc.generator(code)
    H = np.asarray(code["H"], dtype=np.int64)
    snr, k, nsh = float(row["snr"]), int(row["shard"]), int(row["nshards"])
    assert int(row["batch_size"]) == W.BSZ and 0 <= k < nsh, row
    batches, kind = plan_of(row)
    plan = batches[k::nsh]
    smoke = a.max_frames is not None or a.max_batches is not None
    if a.max_batches is not None:
        plan = plan[:a.max_batches]
    decoders = row["decoders"].split(";")
    stop_dec = row["stop_decoders"].split(";") if row["stop_decoders"] else []
    assert set(decoders) <= set(W.DECODERS) and set(stop_dec) <= set(decoders), (decoders, stop_dec)
    target = int(row["target_fe"]) if row["target_fe"] else 0
    out = Path(a.out + "_smoke") if smoke else Path(a.out)
    vdir = out / "raw" / row["group"] / f"snr{snr:g}"
    sdir = vdir / f"shard{k}"
    sdir.mkdir(parents=True, exist_ok=True)
    (out / "tasks").mkdir(parents=True, exist_ok=True)
    cfgs, meta = {}, {}
    for d in decoders:
        cfgs[d], meta[d] = W.build(code, snr, d)
    sjs = vdir / f"shard{k}.json"
    summ = json.load(open(sjs)) if sjs.exists() else dict(
        stage="isit_wcc_test", goal=row["goal"], task=a.row, group=row["group"], code=W.CODE, snr=snr, shard=k,
        role="test", batch_size=W.BSZ, batch_source=row["batch_source"],
        planned_batches=dict(nshards=nsh, n_source=len(batches), source_sha1=row["batches_sha1"], count=len(plan)),
        decoders=decoders, labels={d: W.LABEL[d] for d in decoders}, stop_decoders=stop_dec, target_fe=target,
        L_c=itc.lc(code, snr), configs=meta, manifest_row=row, provenance=pv, smoke=smoke, max_frames=a.max_frames,
        batches_done=[], batches_kind={}, totals={d: base.new_totals() for d in decoders})
    assert summ["decoders"] == decoders and summ["max_frames"] == a.max_frames, "shard json from another setup"
    for d in decoders:  # a re-run must use the same configuration
        assert summ["configs"][d]["readback"] == json.loads(json.dumps(meta[d]["readback"], default=str)), d
    done = set(summ["batches_done"])
    for npz in sdir.glob("b*.npz"):
        if int(npz.stem[1:]) not in done:
            W.log(f"  {npz.name}: not in the shard totals, removed (re-decoded)")
            npz.unlink()
    t_task, stopped = time.time(), None
    for b in plan:
        if b in done:
            continue
        if stop_dec:
            tot = combined_fe(vdir, stop_dec)
            if min(tot.values()) >= target:
                stopped = dict(before_batch=b, point_fe=tot)
                W.log(f"  stop before batch {b}: combined FE {tot} >= {target}")
                break
        arrays, full, secs, D_tx = W.decode_batch(code, G, H, snr, b, decoders, cfgs, meta, a.num_threads,
                                                  max_frames=a.max_frames)
        for d in decoders:
            f = full[d]
            f["_D_tx"] = D_tx
            base.add_totals(summ["totals"][d], f, secs[d], d)
            del f["_D_tx"]
        tmp = sdir / f"b{b:06d}.tmp.npz"
        np.savez_compressed(tmp, **arrays)
        os.replace(tmp, sdir / f"b{b:06d}.npz")
        summ["batches_done"].append(b)
        summ["batches_kind"][str(b)] = kind[b]
        summ["num_threads"] = a.num_threads
        summ["slurm"] = W.slurm()
        W.write_json(sjs, summ)
        n_f = len(D_tx)
        W.log(f"task {a.row} {row['group']} {snr} dB b{b} ({kind[b]}): " + "  ".join(
            f"{d} FE {summ['totals'][d]['fe']} ({secs[d] * a.num_threads / n_f * 1e3:.2f} core-ms/fr)"
            for d in decoders))
    summ["stopped"] = stopped
    tot = combined_fe(vdir, stop_dec) if stop_dec else {}
    summ["exhausted"] = bool(stop_dec and stopped is None and not smoke and min(tot.values()) < target)
    if summ["exhausted"]:
        W.log(f"  WARNING: batch plan exhausted with combined FE {tot} < {target} (raise b1)")
    W.write_json(sjs, summ)
    W.write_json(out / "tasks" / f"task{a.row:04d}.json",
                 dict(task=a.row, goal=row["goal"], group=row["group"], snr=snr, shard=k,
                      batches_done=len(summ["batches_done"]), stopped=stopped, exhausted=summ["exhausted"],
                      seconds=time.time() - t_task, provenance=pv, slurm=W.slurm()))


if __name__ == "__main__":
    main()
