# pylint: disable=invalid-name
"""Larger-beam BSD (B 1024 / 2048) on CCSDS (128,64), decoded on EXACTLY the TEST-stream batches of the EC study
(sweeps/isit_ec128_run.py, job 620252, RESULTS/isit_ec128 group "main"), so every frame is paired with EC / BSD-256 /
BSD-256 retuned by its id (snr, batch, index in batch).  Thin sibling of isit_ec128_run.py: it imports that module
and reuses its frame generation, decode call, per-frame fields, npz compaction and totals unchanged; it only adds the
decoder names below and the paired batch plan.  isit_ec128_run.py and RESULTS/isit_ec128 are not modified.

Decoders (WIDE below) = bsd256 (B256_a2_s0.75_b5_T155, the 5G parameters: alpha 2, NMSA 0.75, beta 5 (x L_c),
stop_extra_rounds K 5, target_converged 64 distinct, I 5 it./round, T 155, clamp L_split 30, max_unsat split,
S1 linear prune score at every prune, W 64) with ONLY the first prune width W0 changed -- the convention of
BSD-2048 on CCSDS (256,128) in the ISIT paper (RESULTS/isit_revision/ccsds/b2048_t155: W0 1024 / W 64 / T 155):
  bsd1024          W0 512  / W 64  (peak B = 2 W0 = 1024)
  bsd2048          W0 1024 / W 64  (peak B = 2048)
  bsd1024_w0_128   smoke / proof only (not allowed in manifest rows): bsd1024 built with W0 128 -> must equal
                   bsd256 bit for bit (proves that W0 is the only difference)
config_wide() asserts that the readback of every wide decoder differs from the bsd256 readback in
first_prune_width only.  The existing decoders (ec, bsd256, bsd256rt, ablations) can be run via --decoders for
reproduction checks against RESULTS/isit_ec128.

Paired plan: sweeps/isit_ec128_bigB_batches.json = per snr the sorted batch ids that group "main" of job 620252
decoded (union of its shard jsons' batches_done, = its npz files; written by --make-batches, sha1 of the
comma-joined list recorded in the manifest column paired_sha1 and checked).  Manifest row (sweeps/
isit_ec128_bigB_manifest.csv) = (group, snr, shard k of nshards, decoders, stop decoders, target_fe, ext_b1):
shard k decodes paired[k::nshards] with NO stop (all paired frames are decoded), then the extension batches
ext[k::nshards], ext = the batch ids in [0, ext_b1) not in the paired set, ascending (so the gaps of the paired set
first) -- before each extension batch the shard stops once the POINT total (all shard jsons of (group, snr)) of
every stop decoder is >= target_fe (>= 200 asserted; 300 in the manifest).  Extension frames are unpaired with EC
(the collector restricts paired tables to the common batches).  If ext is exhausted below target the shard json
gets "exhausted": true.
Outputs (layout of isit_ec128_run.py): <out>/raw/<group>/snr<snr>/shard<k>/b<bbbbbb>.npz, <out>/raw/<group>/
snr<snr>/shard<k>.json (+ "paired" / "batches_kind"), <out>/tasks/task<NNNN>.json.  Resumable per (shard, batch).
  PYTHONPATH=<overlay pkg> .venv-isit/bin/python sweeps/isit_ec128_bigB_run.py \\
      --manifest sweeps/isit_ec128_bigB_manifest.csv --row N --out RESULTS/isit_ec128_bigB
Smoke: --batches 0,1 (explicit batch list, overrides the plan), --max-batches, --max-frames, --decoders, --out
<scratch>.  Raw *.npz must never be committed.  Aborts unless the NOMS overlay build @06e3651 is loaded.  NOT `uv run`.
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

SWEEPS = Path(__file__).resolve().parent
sys.path.insert(0, str(SWEEPS))
import isit_ec128_run as base  # noqa: E402  (itc chdir's to the repo root)

itc, tcr = base.itc, base.tcr
CODE = base.CODE
PAIRED_FILE = SWEEPS / "isit_ec128_bigB_batches.json"
PAIRED_SRC = Path("RESULTS/isit_ec128/raw/main")  # job 620252 (read only, --make-batches)
REF = "bsd256"
BIG = {"bsd1024": ("B1024_a2_s0.75_b5_T155", 64, 512), "bsd2048": ("B2048_a2_s0.75_b5_T155", 64, 1024)}
VERIFY = {"bsd1024_w0_128": ("B1024_a2_s0.75_b5_T155", 64, 128)}
WIDE = {**BIG, **VERIFY}  # name -> (tag, W, W0)
DECODERS = tuple(base.DECODERS) + tuple(WIDE)
log = base.log


def config_wide(code, snr, name):
    """bsd256 row with first_prune_width = W0 (exactly as tcr.config builds bsd256); readback diff asserted."""
    tag, W, W0 = WIDE[name]
    B, p = tcr.parse_variant(tag)
    B_ref, p_ref = tcr.parse_variant(base.BSD[REF])
    assert p == p_ref and (B == 2 * W0 or name in VERIFY), (p, p_ref)
    row = itc.make_row(code, snr, p, variant=tag)
    row.update(beam_width=str(W), first_prune_width=str(W0))
    _, cfg = itc.config_from_row(row)
    rb = itc.readback(cfg)
    _row, _cfg, rb_ref = tcr.config(code, snr, B_ref, p_ref, base.BSD[REF])
    diff = {k: (rb.get(k), rb_ref.get(k)) for k in sorted(set(rb) | set(rb_ref)) if rb.get(k) != rb_ref.get(k)}
    assert set(diff) == ({"first_prune_width"} if W0 != tcr.WIDTHS[B_ref][1] else set()), diff
    assert (rb["beam_width"] == W and rb["first_prune_width"] == W0 and rb["alpha"] == p["alpha"]
            and rb["ms_scale"] == p["ms_scale"] and rb["T"] == p["T"]
            and abs(rb["accept_max_discrepancy"] - p["beta"] * itc.lc(code, snr)) < 1e-9), rb
    return cfg, dict(tag=tag, B=B, W=W, W0=W0, params=p, readback=rb, readback_diff_vs_bsd256=diff)


def build_decoder(code, snr, name):
    return config_wide(code, snr, name) if name in WIDE else base.build_decoder(code, snr, name)


def list_sha(bs):
    return hashlib.sha1(",".join(map(str, bs)).encode()).hexdigest()


def make_batches():
    """Paired batch sets from the finished EC study (shard jsons + npz files must agree)."""
    out = {}
    for vdir in sorted(PAIRED_SRC.glob("snr*")):
        bs = []
        for js in sorted(vdir.glob("shard*.json")):
            s = json.load(open(js))
            assert (not s["smoke"] and s["max_frames"] is None and s["batch_size"] == 20000
                    and s["decoders"] == ["ec", "bsd256", "bsd256rt"] and s["stopped"] is not None), js
            bs += s["batches_done"]
        assert len(bs) == len(set(bs))
        bs = sorted(bs)
        assert bs == sorted(int(p.stem[1:]) for p in vdir.glob("shard*/b*.npz")), vdir
        out[f"{s['snr']:g}"] = dict(n=len(bs), sha1=list_sha(bs), batches=bs)
        log(f"{vdir.name}: {len(bs)} paired batches, max {bs[-1]}, sha1 {list_sha(bs)[:12]}")
    PAIRED_FILE.write_text(json.dumps(dict(source=str(PAIRED_SRC), job=620252, points=out)) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="sweeps/isit_ec128_bigB_manifest.csv")
    ap.add_argument("--row", type=int, default=None, help="manifest 'task' id")
    ap.add_argument("--out", default="RESULTS/isit_ec128_bigB")
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "32")))
    ap.add_argument("--batches", default=None, help="smoke/repro only: explicit comma list (replaces the plan)")
    ap.add_argument("--max-batches", type=int, default=None, help="smoke only")
    ap.add_argument("--max-frames", type=int, default=None, help="smoke only: first m frames of each batch")
    ap.add_argument("--decoders", default=None, help="smoke/repro only: override the row's decoder list")
    ap.add_argument("--no-stop", action="store_true", help="never stop early (repro checks)")
    ap.add_argument("--make-batches", action="store_true", help="(re)write the paired batch file and exit")
    a = ap.parse_args()
    if a.make_batches:
        return make_batches()
    pv = itc.require_overlay()
    row = next(r for r in csv.DictReader(open(a.manifest)) if int(r["task"]) == a.row)
    assert row["role"] == "test" and row["code"] == CODE and row["lib_commit"].startswith(itc.LIB_COMMIT[:7]), row
    code = itc.build_code(CODE)
    G = itc.generator(code)
    H = np.asarray(code["H"], dtype=np.int64)
    snr, bsz, k, nsh = float(row["snr"]), int(row["batch_size"]), int(row["shard"]), int(row["nshards"])
    assert 0 <= k < nsh and bsz == 20000, row
    pf = json.load(open(PAIRED_FILE))["points"][f"{snr:g}"]
    paired = pf["batches"]
    assert (list_sha(paired) == pf["sha1"] == row["paired_sha1"] and len(paired) == pf["n"] == int(row["n_paired"])
            ), "paired batch list does not match the manifest"
    pset = set(paired)
    ext = [b for b in range(int(row["ext_b1"])) if b not in pset]
    plan = [(b, "paired") for b in paired[k::nsh]] + [(b, "ext") for b in ext[k::nsh]]
    if a.batches is not None:
        plan = [(int(b), "paired" if int(b) in pset else "ext") for b in a.batches.split(",")]
    if a.max_batches is not None:
        plan = plan[:a.max_batches]
    decoders = (a.decoders or row["decoders"]).split(";")
    stop_dec = row["stop_decoders"].split(";")
    if a.decoders is not None:  # smoke/repro: stop decoders restricted to the decoders run
        stop_dec = [d for d in stop_dec if d in decoders] or decoders
    target = int(row["target_fe"])
    assert target >= 200 and set(decoders) <= set(DECODERS) and set(stop_dec) <= set(decoders), row
    assert a.decoders is not None or set(decoders) <= set(BIG), "manifest rows: BIG decoders only"
    smoke = any(x is not None for x in (a.max_frames, a.max_batches, a.decoders, a.batches))
    out = Path(a.out)
    vdir = out / "raw" / row["group"] / f"snr{snr:g}"
    sdir = vdir / f"shard{k}"
    sdir.mkdir(parents=True, exist_ok=True)
    (out / "tasks").mkdir(parents=True, exist_ok=True)
    cfgs, meta = {}, {}
    for d in decoders:
        cfgs[d], meta[d] = build_decoder(code, snr, d)
    sjs = vdir / f"shard{k}.json"
    summ = json.load(open(sjs)) if sjs.exists() else dict(
        stage="EC128_bigB", task=a.row, group=row["group"], code=CODE, snr=snr, shard=k, role="test",
        batch_size=bsz, paired=dict(source=f"{PAIRED_SRC} (job 620252) snr{snr:g}", n=len(paired), sha1=pf["sha1"],
                                    this_shard=len(paired[k::nsh])),
        planned_batches=dict(nshards=nsh, ext_b1=int(row["ext_b1"]), count=len(plan)), decoders=decoders,
        stop_decoders=stop_dec, target_fe=target, L_c=itc.lc(code, snr), configs=meta, manifest_row=row,
        provenance=pv, smoke=smoke, max_frames=a.max_frames, batches_done=[], batches_kind={},
        totals={d: base.new_totals() for d in decoders})
    assert summ["decoders"] == decoders and summ["max_frames"] == a.max_frames, "shard json from another setup"
    done = set(summ["batches_done"])
    for npz in sdir.glob("b*.npz"):  # npz written but the shard json not updated (killed in between) -> redo
        if int(npz.stem[1:]) not in done:
            log(f"  {npz.name}: not in the shard totals, removed (re-decoded)")
            npz.unlink()
    t_task, stopped = time.time(), None
    for b, kind in plan:
        npz = sdir / f"b{b:06d}.npz"
        if b in done:
            continue
        if kind == "ext" and not a.no_stop:
            tot = base.point_fe(vdir, stop_dec)
            if min(tot.values()) >= target:
                stopped = dict(batch=b, point_fe=tot)
                log(f"  stop before extension batch {b}: point FE {tot} >= {target}")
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
            if d in base.ABLATIONS:
                f = base.ec_derived(d, f, cfgs[d])
            if d in WIDE and int(f["peak"].max(initial=0)) > 2 * WIDE[d][2]:
                raise SystemExit(f"{d}: peak {int(f['peak'].max())} > 2 W0")
            f["_D_tx"] = D_tx
            base.add_totals(summ["totals"][d], f, secs[d], d)
            del f["_D_tx"]
            full[d] = f
        arrays = base.compact(full, D_tx, sha)
        arrays.update({f"{d}__seconds": np.array(secs[d]) for d in decoders})
        tmp = sdir / f"b{b:06d}.tmp.npz"
        np.savez_compressed(tmp, **arrays)
        os.replace(tmp, npz)
        summ["batches_done"].append(b)
        summ["batches_kind"][str(b)] = kind
        summ["num_threads"] = a.num_threads
        summ["slurm"] = dict(job=os.environ.get("SLURM_JOB_ID"), array_job=os.environ.get("SLURM_ARRAY_JOB_ID"),
                             array_task=os.environ.get("SLURM_ARRAY_TASK_ID"), node=os.environ.get("SLURMD_NODENAME"))
        base.write_json(sjs, summ)
        n_f = len(D_tx)
        log(f"task {a.row} {row['group']} {snr} dB b{b} ({kind}): " + "  ".join(
            f"{d} FE {summ['totals'][d]['fe']} ({secs[d] * a.num_threads / n_f * 1e3:.2f} core-ms/fr)"
            for d in decoders))
    n_paired_done = sum(1 for v in summ["batches_kind"].values() if v == "paired")
    tot = base.point_fe(vdir, stop_dec)
    summ["stopped"] = stopped
    summ["exhausted"] = bool(stopped is None and a.batches is None and a.max_batches is None
                             and min(tot.values()) < target)
    if summ["exhausted"]:
        log(f"  WARNING: plan exhausted with point FE {tot} < {target} (raise ext_b1)")
    base.write_json(sjs, summ)
    base.write_json(out / "tasks" / f"task{a.row:04d}.json",
                    dict(task=a.row, group=row["group"], snr=snr, shard=k, batches_done=len(summ["batches_done"]),
                         paired_done=n_paired_done, paired_planned=len(paired[k::nsh]), stopped=stopped,
                         exhausted=summ["exhausted"], seconds=time.time() - t_task, provenance=pv))


if __name__ == "__main__":
    main()
