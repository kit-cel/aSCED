# pylint: disable=invalid-name
"""Task 1 final TEST runner: BSD-2048 configurations on the common TEST frames of CCSDS (128,64).

Frames: itc.frames(code, G, snr, role="test", batch_idx=b, num=20000) -- the stream of the EC study (job 620252) and of
BSD-1024/2048 (job 620686); frame id = (snr, b, index), llr_sha1 of every batch stored (pairing asserted by the
collector).  Paired plan = sweeps/isit_ec128_bigB_batches.json (read only; sha1 checked against the manifest).
Decoders:
  bsd2048        (1) transferred 5G parameters a2_s0.75 b5 T155 (= isit_ec128_bigB_run.config_wide("bsd2048"); bit
                     identity with the stored job-620686 batches verified by sec4c_rt2048_verify.py)
  bsd2048b256t   (2) BSD-256-tuned parameters a1_s0.675 b5 T130
  bsd2048rt      (3) retuned parameters, read from the FROZEN RESULTS/sec4c_rt2048/selection.json (md5 recorded)
  bsd2048rtW     optional: the W-study pick (selection.json "w_study_pick"), only if the W study found a meaningful gain
Manifest rows (sweeps/sec4c_rt2048_test_manifest.csv):
  group "paired": decoders bsd2048rt;bsd2048b256t on the paired batches paired[k::nshards] (no stop; bsd2048 exists
                  on exactly these batches in RESULTS/isit_ec128_bigB/raw/b2048 and is reused)
  group "ext":    decoders bsd2048;bsd2048b256t;bsd2048rt on extension batches ext[k::nshards], ext = the batch ids in
                  [0, ext_b1) NOT in the paired set (ascending); before each batch the shard stops once the COMBINED
                  point FE (paired + ext; bsd2048's paired FE from job 620686) of every stop decoder >= target_fe.
Outputs (layout and per-frame content of isit_ec128_run.py / isit_ec128_bigB_run.py): <out>/test/raw/<group>/
snr<snr>/shard<k>/b<bbbbbb>.npz (raw, never commit), <out>/test/raw/<group>/snr<snr>/shard<k>.json (running totals),
<out>/test/tasks/task<NNNN>.json.  Resumable per (shard, batch).
  PYTHONPATH=<overlay pkg> PYTHONDONTWRITEBYTECODE=1 .venv-isit/bin/python sweeps/sec4c_rt2048_test_run.py --row N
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

itc, bb = C.itc, C.bb
base = bb.base
SEL = C.RESULTS / "selection.json"
BIGB = C.BS_ROOT / "RESULTS/isit_ec128_bigB/raw/b2048"
DECODERS = ("bsd2048", "bsd2048b256t", "bsd2048rt", "bsd2048rtW")


def selection():
    s = json.load(open(SEL))
    assert s.get("frozen_at") and s.get("retuned"), "selection.json not frozen"
    return s, C.md5(SEL)


def params_of(name):
    if name == "bsd2048":
        return dict(C.TRANSFER), C.W_DEF
    if name == "bsd2048b256t":
        return dict(C.B256T), C.W_DEF
    s, _m = selection()
    if name == "bsd2048rt":
        r = s["retuned"]
        return dict(C.TRANSFER, alpha=r["alpha"], ms_scale=r["ms_scale"], beta=r["beta"], T=r["T"]), C.W_DEF
    if name == "bsd2048rtW":
        r = s["w_study_pick"]
        assert r and r.get("take_to_test"), "no W-study pick for test"
        return dict(C.TRANSFER, alpha=r["alpha"], ms_scale=r["ms_scale"], beta=r["beta"], T=r["T"]), int(r["W"])
    raise KeyError(name)


def build(code, snr, name):
    p, W = params_of(name)
    _row, cfg, meta = C.config(code, snr, p, W=W)
    if name == "bsd2048":
        _c, mref = bb.config_wide(code, snr, "bsd2048")
        assert meta["readback"] == mref["readback"]
    if name.startswith("bsd2048rt"):
        s, m = selection()
        meta["selection_md5"], meta["selection_frozen_at"] = m, s["frozen_at"]
    return cfg, meta


def shard_fe(vdir, decoders):
    tot = {d: 0 for d in decoders}
    for js in vdir.glob("shard*.json"):
        s = json.load(open(js))
        for d in decoders:
            tot[d] += s["totals"].get(d, {}).get("fe", 0)
    return tot


def combined_fe(out, snr, decoders):
    """paired + ext FE per decoder at snr (bsd2048 paired from job 620686, read only)."""
    tot = {d: 0 for d in decoders}
    for grp in ("paired", "ext"):
        t = shard_fe(out / "raw" / grp / f"snr{snr:g}", decoders)
        for d in decoders:
            tot[d] += t[d]
    if "bsd2048" in decoders:
        tot["bsd2048"] += shard_fe(BIGB / f"snr{snr:g}", ["bsd2048"])["bsd2048"]
    return tot


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=str(C.HERE / "sec4c_rt2048_test_manifest.csv"))
    ap.add_argument("--row", type=int, required=True)
    ap.add_argument("--out", default=str(C.RESULTS / "test"))
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "32")))
    ap.add_argument("--batches", default=None, help="smoke only: explicit comma list")
    ap.add_argument("--max-frames", type=int, default=None, help="smoke only")
    ap.add_argument("--decoders", default=None, help="smoke only")
    a = ap.parse_args()
    pv = C.provenance()
    itc.require_overlay()
    man = Path(a.manifest) if Path(a.manifest).is_absolute() else CWD0 / a.manifest
    row = next(r for r in csv.DictReader(open(man)) if int(r["task"]) == a.row)
    assert row["role"] == "test" and row["code"] == C.CODE and row["lib_commit"].startswith(itc.LIB_COMMIT[:7]), row
    code = itc.build_code(C.CODE)
    G = itc.generator(code)
    H = np.asarray(code["H"], dtype=np.int64)
    snr, bsz, k, nsh = float(row["snr"]), int(row["batch_size"]), int(row["shard"]), int(row["nshards"])
    assert bsz == 20000 and 0 <= k < nsh, row
    pf = json.load(open(bb.PAIRED_FILE))["points"][f"{snr:g}"]
    paired = pf["batches"]
    assert bb.list_sha(paired) == pf["sha1"] == row["paired_sha1"] and len(paired) == int(row["n_paired"]), row
    pset = set(paired)
    if row["group"] == "paired":
        plan = [(b, "paired") for b in paired[k::nsh]]
    else:
        ext = [b for b in range(int(row["ext_b1"])) if b not in pset]
        plan = [(b, "ext") for b in ext[k::nsh]]
    smoke = any(x is not None for x in (a.batches, a.max_frames, a.decoders))
    if a.batches is not None:
        plan = [(int(b), "paired" if int(b) in pset else "ext") for b in a.batches.split(",")]
    decoders = (a.decoders or row["decoders"]).split(";")
    stop_dec = [d for d in row["stop_decoders"].split(";") if d in decoders] if row["stop_decoders"] else []
    target = int(row["target_fe"]) if row["target_fe"] else 0
    assert set(decoders) <= set(DECODERS), decoders
    out = Path(a.out) if not smoke else Path(a.out + "_smoke")
    vdir = out / "raw" / row["group"] / f"snr{snr:g}"
    sdir = vdir / f"shard{k}"
    sdir.mkdir(parents=True, exist_ok=True)
    (out / "tasks").mkdir(parents=True, exist_ok=True)
    cfgs, meta = {}, {}
    for d in decoders:
        cfgs[d], meta[d] = build(code, snr, d)
    sjs = vdir / f"shard{k}.json"
    summ = json.load(open(sjs)) if sjs.exists() else dict(
        stage="sec4c_rt2048_test", task=a.row, group=row["group"], code=C.CODE, snr=snr, shard=k, role="test",
        batch_size=bsz, paired=dict(source=str(bb.PAIRED_FILE), n=len(paired), sha1=pf["sha1"]),
        planned_batches=dict(nshards=nsh, ext_b1=row.get("ext_b1"), count=len(plan)), decoders=decoders,
        stop_decoders=stop_dec, target_fe=target, L_c=itc.lc(code, snr), configs=meta, manifest_row=row,
        provenance=pv, smoke=smoke, max_frames=a.max_frames, batches_done=[], batches_kind={},
        totals={d: base.new_totals() for d in decoders})
    assert summ["decoders"] == decoders and summ["max_frames"] == a.max_frames, "shard json from another setup"
    for d in decoders:  # a re-run must use the same frozen configuration
        assert summ["configs"][d]["readback"] == json.loads(json.dumps(meta[d]["readback"], default=str)), d
    done = set(summ["batches_done"])
    for npz in sdir.glob("b*.npz"):
        if int(npz.stem[1:]) not in done:
            C.log(f"  {npz.name}: not in the shard totals, removed (re-decoded)")
            npz.unlink()
    t_task, stopped = time.time(), None
    for b, kind in plan:
        if b in done:
            continue
        if kind == "ext" and stop_dec and a.batches is None:
            tot = combined_fe(out, snr, stop_dec)
            if min(tot.values()) >= target:
                stopped = dict(batch=b, point_fe=tot)
                C.log(f"  stop before extension batch {b}: combined point FE {tot} >= {target}")
                break
        cw, llr, L_c = itc.frames(code, G, snr, "test", b, bsz)
        sha = hashlib.sha1(llr.tobytes()).hexdigest()  # of the FULL batch (as isit_ec128_run)
        if a.max_frames is not None:
            cw, llr = cw[:a.max_frames], llr[:a.max_frames]
        D_tx = base.discrepancy(cw, llr)
        secs, full = {}, {}
        for d in decoders:
            t0 = time.time()
            r = base.decode(cfgs[d], cw, llr, L_c, a.num_threads)
            secs[d] = time.time() - t0
            f = base.per_frame(d, r, cw, llr, H, D_tx)
            if int(f["peak"].max(initial=0)) > meta[d]["B"]:
                raise SystemExit(f"{d}: peak {int(f['peak'].max())} > B {meta[d]['B']}")
            f["_D_tx"] = D_tx
            base.add_totals(summ["totals"][d], f, secs[d], d)
            del f["_D_tx"]
            full[d] = f
        arrays = base.compact(full, D_tx, sha)
        arrays.update({f"{d}__seconds": np.array(secs[d]) for d in decoders})
        tmp = sdir / f"b{b:06d}.tmp.npz"
        np.savez_compressed(tmp, **arrays)
        os.replace(tmp, sdir / f"b{b:06d}.npz")
        summ["batches_done"].append(b)
        summ["batches_kind"][str(b)] = kind
        summ["num_threads"] = a.num_threads
        summ["slurm"] = C.slurm()
        C.write_json(sjs, summ)
        n_f = len(D_tx)
        C.log(f"task {a.row} {row['group']} {snr} dB b{b} ({kind}): " + "  ".join(
            f"{d} FE {summ['totals'][d]['fe']} ({secs[d] * a.num_threads / n_f * 1e3:.2f} core-ms/fr)"
            for d in decoders))
    summ["stopped"] = stopped
    tot = combined_fe(out, snr, stop_dec) if stop_dec else {}
    summ["exhausted"] = bool(row["group"] == "ext" and stopped is None and a.batches is None and stop_dec
                             and min(tot.values()) < target)
    if summ["exhausted"]:
        C.log(f"  WARNING: extension plan exhausted with combined FE {tot} < {target} (raise ext_b1)")
    C.write_json(sjs, summ)
    C.write_json(out / "tasks" / f"task{a.row:04d}.json",
                 dict(task=a.row, group=row["group"], snr=snr, shard=k, batches_done=len(summ["batches_done"]),
                      stopped=stopped, exhausted=summ["exhausted"], seconds=time.time() - t_task, provenance=pv,
                      slurm=C.slurm()))


if __name__ == "__main__":
    main()
