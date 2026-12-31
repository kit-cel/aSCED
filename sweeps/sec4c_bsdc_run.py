# pylint: disable=invalid-name
"""Task 2 runner (BSD + completion on CCSDS (128,64)): decodes ONE named configuration
(sweeps/sec4c_bsdc_configs.csv, built by sec4c_bsdc_common.build_config) at one Eb/N0 on a batch plan, with the
bsdc lib overlay (feature/bsd-completion @f6c73a9, checked by sec4c_bsdc_common.check_lib).

Manifest row (sweeps/sec4c_bsdc_<stage>_manifest.csv): task, stage, role, config, snr, batch_size, plan, ext_b1,
target_fe, nshards, shard.
  plan "range:b0:b1"  batches b0 .. b1-1 of stream `role` (screening / validation; decoded completely)
  plan "paired"       the paired TEST batches of sweeps/isit_ec128_bigB_batches.json (= what EC / bsd256 /
                      bsd256rt / bsd1024 / bsd2048 decoded), all decoded; then extension batches (ids < ext_b1 not
                      in the paired set, ascending) until the POINT total of this config (all shard jsons) has
                      >= target_fe frame errors (>= 300 asserted for the test stage)
  shard k of nshards decodes plan[k::nshards] (interleaved).
Frames: itc.frames(code, G, snr, role, b, batch_size) (roles bsdc_screen 11 / bsdc_valid 12 registered in
sec4c_bsdc_common; test 3).  Every configuration sees the same frames for the same id (snr, b, index) -> paired.
Outputs (layout of isit_ec128_run.py; raw *.npz never committed):
  <out>/raw/<config>/snr<snr>/shard<k>/b<bbbbbb>.npz  per-frame arrays of every NON-TRIVIAL frame (error, > 1 path,
       or completion triggered; index `idx`): fe, is_cw, conv, D_out, D_tx, outcome, effort, latency, scored
       (post + pre), peak, splits, tx_found, bsdc (9 columns of info["bsd_completion"]: triggered, round, paths,
       pruned, found, effort, latency, cons_in, source), err_idx / err_dec (packed wrong words); trivial frames
       (decoded correctly by the root alone, no completion) only as exact effort / latency histograms.
  <out>/raw/<config>/snr<snr>/shard<k>.json            running totals + config readback + provenance
  <out>/tasks/<stage>_task<NNNN>.json                  task marker (screen1 / screen2 wrote task<NNNN>.json)
  PYTHONPATH=<bsdc pkg> .venv-isit/bin/python sweeps/sec4c_bsdc_run.py --manifest <csv> --row N --out <dir>
Smoke: --batches, --max-frames, --out <scratch>.  NOT `uv run`.
"""
import argparse
import csv
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sec4c_bsdc_common as sc  # noqa: E402
import isit_ec128_run as base  # noqa: E402  (per_frame / discrepancy / new_totals / add_totals / point_fe)

itc = sc.itc
PAIRED_FILE = sc.SWEEPS / "isit_ec128_bigB_batches.json"
log = base.log


def compact(f, D_tx, sha):
    n = len(D_tx)
    keep = f["fe"] | (f["peak"] > 1) | (f["bsdc"][:, 0] == 1)
    idx = np.flatnonzero(keep)
    arrays = dict(n_frames=np.array(n), llr_sha1=np.array(sha), idx=idx.astype(np.int32),
                  D_tx=D_tx[idx].astype(np.float32))
    for kk, v in f.items():
        arrays[kk] = v if kk in ("err_idx", "err_dec") else v[idx]
    rest = ~keep
    arrays["triv_effort_hist"] = np.bincount(f["effort"][rest].astype(np.int64), minlength=1)
    arrays["triv_latency_hist"] = np.bincount(f["latency"][rest].astype(np.int64), minlength=1)
    arrays["triv_scored_sum"] = np.array(int(f["scored"][rest].astype(np.int64).sum()))
    return arrays


def add_bsdc_totals(t, f):
    b = t.setdefault("bsdc", dict(triggered=0, paths=0, pruned=0, found_frames=0, found=0, comp_effort=0,
                                  comp_latency_max=0, cons_in={}, source={}, trig_fe=0, trig_by_round={},
                                  fe_by_source={}, latency_hist=[]))
    bc = f["bsdc"]
    trig = bc[:, 0] == 1
    b["triggered"] += int(trig.sum())
    b["paths"] += int(bc[trig, 2].sum())
    b["pruned"] += int(bc[trig, 3].sum())
    b["found_frames"] += int((bc[trig, 4] > 0).sum())
    b["found"] += int(bc[trig, 4].sum())
    b["comp_effort"] += int(bc[trig, 5].sum())
    b["comp_latency_max"] = max(b["comp_latency_max"], int(bc[:, 6].max(initial=0)))
    b["trig_fe"] += int((trig & f["fe"]).sum())
    for col, key in ((7, "cons_in"), (8, "source")):
        sel = trig if key == "cons_in" else np.ones(len(bc), bool)
        for v, c in zip(*np.unique(bc[sel, col], return_counts=True)):
            b[key][str(int(v))] = b[key].get(str(int(v)), 0) + int(c)
    for v, c in zip(*np.unique(bc[f["fe"], 8], return_counts=True)):
        b["fe_by_source"][str(int(v))] = b["fe_by_source"].get(str(int(v)), 0) + int(c)
    for v, c in zip(*np.unique(bc[trig, 1], return_counts=True)):
        b["trig_by_round"][str(int(v))] = b["trig_by_round"].get(str(int(v)), 0) + int(c)
    h = np.bincount(f["latency"].astype(np.int64), minlength=len(b["latency_hist"]))
    old = np.asarray(b["latency_hist"] + [0] * (len(h) - len(b["latency_hist"])), dtype=np.int64)
    b["latency_hist"] = (old + h).tolist()


def plan_for(row, snr):
    p = row["plan"]
    if p.startswith("range:"):
        _, b0, b1 = p.split(":")
        return [(b, "range") for b in range(int(b0), int(b1))], None
    assert p == "paired" and row["role"] == "test", row
    pf = json.load(open(PAIRED_FILE))["points"][f"{snr:g}"]
    paired = pf["batches"]
    pset = set(paired)
    ext = [b for b in range(int(row["ext_b1"])) if b not in pset]
    return [(b, "paired") for b in paired] + [(b, "ext") for b in ext], pf


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--row", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "32")))
    ap.add_argument("--batches", default=None, help="smoke only: explicit comma list")
    ap.add_argument("--max-frames", type=int, default=None, help="smoke only: first m frames of each batch")
    a = ap.parse_args()
    pv = sc.check_lib("bsdc")
    row = next(r for r in csv.DictReader(open(a.manifest)) if int(r["task"]) == a.row)
    cfgs = sc.load_configs()
    spec = cfgs[row["config"]]
    code = itc.build_code(sc.CODE)
    G = itc.generator(code)
    H = np.asarray(code["H"], dtype=np.int64)
    snr, bsz = float(row["snr"]), int(row["batch_size"])
    k, nsh = int(row.get("shard") or 0), int(row.get("nshards") or 1)
    target = int(row.get("target_fe") or 0)
    if row["role"] == "test":
        assert bsz == 20000 and (row["plan"] != "paired" or target >= 300), row
    plan, pf = plan_for(row, snr)
    plan = plan[k::nsh] if row["plan"].startswith("range:") else (
        [x for x in plan if x[1] == "paired"][k::nsh] + [x for x in plan if x[1] == "ext"][k::nsh])
    if a.batches is not None:
        plan = [(int(b), "smoke") for b in a.batches.split(",")]
    smoke = a.batches is not None or a.max_frames is not None
    name = spec["name"]
    out = Path(a.out)
    vdir = out / "raw" / name / f"snr{snr:g}"
    sdir = vdir / f"shard{k}"
    sdir.mkdir(parents=True, exist_ok=True)
    (out / "tasks").mkdir(parents=True, exist_ok=True)
    cfg, meta = sc.build_config(code, snr, spec)
    sjs = vdir / f"shard{k}.json"
    summ = json.load(open(sjs)) if sjs.exists() else dict(
        stage=row["stage"], task=a.row, config=name, code=sc.CODE, snr=snr, shard=k, nshards=nsh, role=row["role"],
        batch_size=bsz, plan=row["plan"], planned=len(plan), target_fe=target, L_c=itc.lc(code, snr), configs=meta,
        manifest_row=row, provenance=pv, smoke=smoke, max_frames=a.max_frames,
        paired=dict(n=pf["n"], sha1=pf["sha1"]) if pf else None, batches_done=[], batches_kind={},
        llr_sha1={}, totals=base.new_totals())
    assert summ["config"] == name and summ["max_frames"] == a.max_frames, "shard json from another setup"
    done = set(summ["batches_done"])
    for npz in sdir.glob("b*.npz"):
        if int(npz.stem[1:]) not in done:
            log(f"  {npz.name}: not in the shard totals, removed (re-decoded)")
            npz.unlink()
    t_task, stopped = time.time(), None
    for b, kind in plan:
        if b in done:
            continue
        if kind == "ext" and target > 0:
            tot = sum(json.load(open(j))["totals"]["fe"] for j in vdir.glob("shard*.json"))
            if tot >= target:
                stopped = dict(batch=b, point_fe=tot)
                log(f"  stop before extension batch {b}: point FE {tot} >= {target}")
                break
        cw, llr, L_c = itc.frames(code, G, snr, row["role"], b, bsz)
        sha = hashlib.sha1(llr.tobytes()).hexdigest()
        if a.max_frames is not None:
            cw, llr = cw[:a.max_frames], llr[:a.max_frames]
        D_tx = base.discrepancy(cw, llr)
        t0 = time.time()
        r = sc.decode(cfg, cw, llr, L_c, a.num_threads)
        sec = time.time() - t0
        f = base.per_frame(name, r, cw, llr, H, D_tx)
        f["bsdc"] = r["bsdc"].astype(np.int32)
        if int(f["peak"].max(initial=0)) > spec["B"]:
            raise SystemExit(f"{name}: peak {int(f['peak'].max())} > B {spec['B']}")
        f["_D_tx"] = D_tx
        base.add_totals(summ["totals"], f, sec, name)
        del f["_D_tx"]
        add_bsdc_totals(summ["totals"], f)
        arrays = compact(f, D_tx, sha)
        arrays["seconds"] = np.array(sec)
        tmp = sdir / f"b{b:06d}.tmp.npz"
        np.savez_compressed(tmp, **arrays)
        os.replace(tmp, sdir / f"b{b:06d}.npz")
        summ["batches_done"].append(b)
        summ["batches_kind"][str(b)] = kind
        summ["llr_sha1"][str(b)] = sha
        summ["num_threads"] = a.num_threads
        summ["slurm"] = dict(job=os.environ.get("SLURM_JOB_ID"), array_job=os.environ.get("SLURM_ARRAY_JOB_ID"),
                             array_task=os.environ.get("SLURM_ARRAY_TASK_ID"), node=os.environ.get("SLURMD_NODENAME"))
        base.write_json(sjs, summ)
        t = summ["totals"]
        log(f"task {a.row} {name} {snr} dB b{b} ({kind}): FE {t['fe']}/{t['frames']} eff {t['effort'] / t['frames']:.1f} "
            f"trig {t['bsdc']['triggered']} ({sec * a.num_threads / len(D_tx) * 1e3:.2f} core-ms/fr)")
    summ["stopped"] = stopped
    tot_fe = sum(json.load(open(j))["totals"]["fe"] for j in vdir.glob("shard*.json"))
    summ["exhausted"] = bool(row["plan"] == "paired" and stopped is None and a.batches is None and tot_fe < target)
    base.write_json(sjs, summ)
    base.write_json(out / "tasks" / f"{row['stage']}_task{a.row:04d}.json",
                    dict(task=a.row, config=name, snr=snr, shard=k, batches_done=len(summ["batches_done"]),
                         stopped=stopped, exhausted=summ["exhausted"], seconds=time.time() - t_task, provenance=pv))


if __name__ == "__main__":
    main()
