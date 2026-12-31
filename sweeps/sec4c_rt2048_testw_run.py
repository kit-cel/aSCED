# pylint: disable=invalid-name
"""Task 1, W study -> TEST (only if the W study found a meaningful gain): decoder bsd2048rtW = the W-study pick
(alpha, ms_scale, beta, T, W from the FROZEN RESULTS/sec4c_rt2048/w_selection.json; W0 1024, peak 2048) on the
common TEST frames, paired with the fixed-W test (sec4c_rt2048_test_run.py):
  group "pairedW": the paired batches paired[k::nshards] (= EC / BSD-256 / BSD-2048 batches), no stop
  group "extW":    exactly the extension batches decoded by the ext group of sec4c_rt2048_test_run.py at this SNR
                   (union of its shard jsons' batches_done), interleaved [k::nshards], no stop
  group "moreW":   further TEST batches b < ext_b1 that are neither paired nor in the ext group, interleaved
                   [k::nshards]; before each batch the shard stops once the W pick's combined FE at this SNR (all
                   pairedW / extW / moreW shard jsons) >= target_fe (run after pairedW / extW: sbatch dependency)
Per-batch npz / shard json format identical to sec4c_rt2048_test_run.py (same helpers); output
RESULTS/sec4c_rt2048/test/raw/{pairedW,extW}/...  The fixed-W runner is not modified (it was in use).
  PYTHONPATH=<overlay pkg> PYTHONDONTWRITEBYTECODE=1 .venv-isit/bin/python sweeps/sec4c_rt2048_testw_run.py --row N
NOT `uv run`.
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

CWD0 = Path(os.getcwd())  # launch directory (the import chain below chdir's to the beam_search root)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sec4c_rt2048_common as C  # noqa: E402
import sec4c_rt2048_test_run as tr  # noqa: E402

itc, bb, base = C.itc, C.bb, tr.base
WSEL = C.RESULTS / "w_selection.json"


def build_w(code, snr):
    s = json.load(open(WSEL))
    assert s.get("frozen_at") and s.get("take_to_test"), "w_selection.json not frozen / no test pick"
    p = dict(C.TRANSFER, alpha=s["alpha"], ms_scale=s["ms_scale"], beta=s["beta"], T=s["T"])
    _row, cfg, meta = C.config(code, snr, p, W=int(s["W"]))
    meta["w_selection_md5"], meta["w_selection_frozen_at"] = C.md5(WSEL), s["frozen_at"]
    return cfg, meta


def ext_done(out, snr):
    bs = []
    for js in sorted((out / "raw" / "ext" / f"snr{snr:g}").glob("shard*.json")):
        bs += json.load(open(js))["batches_done"]
    assert len(bs) == len(set(bs))
    return sorted(bs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=str(C.HERE / "sec4c_rt2048_testw_manifest.csv"))
    ap.add_argument("--row", type=int, required=True)
    ap.add_argument("--out", default=str(C.RESULTS / "test"))
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "32")))
    ap.add_argument("--max-frames", type=int, default=None, help="smoke only")
    ap.add_argument("--max-batches", type=int, default=None, help="smoke only")
    a = ap.parse_args()
    pv = C.provenance()
    itc.require_overlay()
    man = Path(a.manifest) if Path(a.manifest).is_absolute() else CWD0 / a.manifest
    row = next(r for r in csv.DictReader(open(man)) if int(r["task"]) == a.row)
    assert row["role"] == "test" and row["code"] == C.CODE and row["group"] in ("pairedW", "extW", "moreW"), row
    code = itc.build_code(C.CODE)
    G = itc.generator(code)
    H = np.asarray(code["H"], dtype=np.int64)
    snr, bsz, k, nsh = float(row["snr"]), int(row["batch_size"]), int(row["shard"]), int(row["nshards"])
    pf = json.load(open(bb.PAIRED_FILE))["points"][f"{snr:g}"]
    paired = pf["batches"]
    assert bb.list_sha(paired) == pf["sha1"] == row["paired_sha1"], row
    out = Path(a.out)
    if row["group"] == "pairedW":
        batches = paired
    elif row["group"] == "extW":
        batches = ext_done(out, snr)
    else:
        excl = set(paired) | set(ext_done(out, snr))
        batches = [b for b in range(int(row["ext_b1"])) if b not in excl]
    plan = batches[k::nsh]
    target = int(row["target_fe"]) if row["group"] == "moreW" else None
    smoke = a.max_frames is not None or a.max_batches is not None
    if a.max_batches is not None:
        plan = plan[:a.max_batches]
    if smoke:
        out = Path(str(out) + "_smoke")
    d = "bsd2048rtW"
    vdir = out / "raw" / row["group"] / f"snr{snr:g}"
    sdir = vdir / f"shard{k}"
    sdir.mkdir(parents=True, exist_ok=True)
    (out / "tasks").mkdir(parents=True, exist_ok=True)
    cfg, meta = build_w(code, snr)
    sjs = vdir / f"shard{k}.json"
    summ = json.load(open(sjs)) if sjs.exists() else dict(
        stage="sec4c_rt2048_testW", task=a.row, group=row["group"], code=C.CODE, snr=snr, shard=k, role="test",
        batch_size=bsz, paired=dict(source=str(bb.PAIRED_FILE), n=len(paired), sha1=pf["sha1"]),
        planned_batches=dict(nshards=nsh, count=len(plan), source=row["group"]), decoders=[d], configs={d: meta},
        manifest_row=row, provenance=pv, smoke=smoke, max_frames=a.max_frames, batches_done=[], batches_kind={},
        totals={d: base.new_totals()})
    assert summ["configs"][d]["readback"] == json.loads(json.dumps(meta["readback"], default=str))
    done = set(summ["batches_done"])
    for npz in sdir.glob("b*.npz"):
        if int(npz.stem[1:]) not in done:
            npz.unlink()
    t_task = time.time()
    for b in plan:
        if b in done:
            continue
        if target is not None:
            tot = 0
            for g in ("pairedW", "extW", "moreW"):
                for js in (out / "raw" / g / f"snr{snr:g}").glob("shard*.json"):
                    tot += json.load(open(js))["totals"][d]["fe"]
            if tot >= target:
                C.log(f"  stop before batch {b}: combined {d} FE {tot} >= {target}")
                summ["stopped"] = dict(before_batch=b, combined_fe=tot)
                break
        cw, llr, L_c = itc.frames(code, G, snr, "test", b, bsz)
        sha = hashlib.sha1(llr.tobytes()).hexdigest()
        if a.max_frames is not None:
            cw, llr = cw[:a.max_frames], llr[:a.max_frames]
        D_tx = base.discrepancy(cw, llr)
        t0 = time.time()
        r = base.decode(cfg, cw, llr, L_c, a.num_threads)
        sec = time.time() - t0
        f = base.per_frame(d, r, cw, llr, H, D_tx)
        if int(f["peak"].max(initial=0)) > meta["B"]:
            raise SystemExit(f"{d}: peak {int(f['peak'].max())} > B {meta['B']}")
        f["_D_tx"] = D_tx
        base.add_totals(summ["totals"][d], f, sec, d)
        del f["_D_tx"]
        arrays = base.compact({d: f}, D_tx, sha)
        arrays[f"{d}__seconds"] = np.array(sec)
        tmp = sdir / f"b{b:06d}.tmp.npz"
        np.savez_compressed(tmp, **arrays)
        os.replace(tmp, sdir / f"b{b:06d}.npz")
        summ["batches_done"].append(b)
        summ["batches_kind"][str(b)] = {"pairedW": "paired", "extW": "ext", "moreW": "more"}[row["group"]]
        summ["num_threads"] = a.num_threads
        summ["slurm"] = C.slurm()
        C.write_json(sjs, summ)
        C.log(f"task {a.row} {row['group']} {snr} dB b{b}: {d} FE {summ['totals'][d]['fe']} "
              f"({sec * a.num_threads / len(D_tx) * 1e3:.2f} core-ms/fr)")
    C.write_json(sjs, summ)
    C.write_json(out / "tasks" / f"taskW{a.row:04d}.json",
                 dict(task=a.row, group=row["group"], snr=snr, shard=k, batches_done=len(summ["batches_done"]),
                      seconds=time.time() - t_task, provenance=pv, slurm=C.slurm()))


if __name__ == "__main__":
    main()
