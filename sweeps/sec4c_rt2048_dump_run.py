# pylint: disable=invalid-name
"""Task 1 search / validation / W-study runner: compact beta = 0 / T = 155 dumps of BSD-2048 variants.

One manifest row (sweeps/sec4c_rt2048_manifest.csv) = (stage, role, snr, variant, batch range [b0, b1), batch size).
A variant is (alpha, ms_scale[, W]) (tag a1_s0.675 / a1_s0.675_W128); the dump decoder is
sec4c_rt2048_common.dump_config (bsd2048 = W0 1024 / W 64 with beta = 0, T = 155, freeze + round dumps), run by the
UNCHANGED isit_transfer_dump.run_batches (its dump_cfg is redirected to the B-2048 builder in-process).  Every beta >= 0
and T <= 155 (multiple of I = 5) is then an exact replay (isit_transfer_dump.Replayer; exactness re-verified at
B 2048 and at W 128 / 256 by sec4c_rt2048_verify.py).  Frames: itc.frames(code, G, snr, role, b, batch_size) with
role rt2048_search (9) or rt2048_valid (10) -> identical frames for every variant of a (stage, snr) (pairing by
frame id = (role, b, index); batch sha1 stored per batch).
Writes  <out>/<stage>/raw/snr<snr>/<variant>/b<b0>_<b1>.npz   (compact dump; raw, never commit)
        <out>/<stage>/raw/snr<snr>/<variant>/b<b0>_<b1>.json  (provenance, manifest row, readback, timing, diagnostics)
        <out>/<stage>/tasks/task<NNNN>.json                    (done marker)
Resumable (skips an existing npz + json).
  PYTHONPATH=<overlay pkg> PYTHONDONTWRITEBYTECODE=1 .venv-isit/bin/python sweeps/sec4c_rt2048_dump_run.py \
      --manifest sweeps/sec4c_rt2048_manifest.csv --row N
NOT `uv run`.
"""
import argparse
import csv
import os
import sys
import time
from pathlib import Path

import numpy as np

CWD0 = Path(os.getcwd())  # launch directory (the import chain below chdir's to the beam_search root)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sec4c_rt2048_common as C  # noqa: E402

itc, dm = C.itc, C.dm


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
    ap.add_argument("--manifest", default=str(C.HERE / "sec4c_rt2048_manifest.csv"))
    ap.add_argument("--row", type=int, required=True, help="manifest task id")
    ap.add_argument("--out", default=str(C.RESULTS))
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "32")))
    ap.add_argument("--max-batches", type=int, default=None, help="local smoke only")
    ap.add_argument("--batch-size", type=int, default=None, help="local smoke only")
    a = ap.parse_args()
    pv = C.provenance()
    itc.require_overlay()
    man = Path(a.manifest) if Path(a.manifest).is_absolute() else CWD0 / a.manifest
    row = next(r for r in csv.DictReader(open(man)) if int(r["task"]) == a.row)
    assert row["role"] in ("rt2048_search", "rt2048_valid") and row["code"] == C.CODE, row
    assert row["lib_commit"].startswith(itc.LIB_COMMIT[:7]) and row["lib_so_md5"] == itc.OVERLAY_SO_MD5, row
    code = itc.build_code(C.CODE)
    G = itc.generator(code)
    snr = float(row["snr"])
    b0, b1 = int(row["b0"]), int(row["b1"])
    bsz = int(row["batch_size"])
    smoke = a.max_batches is not None or a.batch_size is not None
    if a.max_batches is not None:
        b1 = min(b1, b0 + a.max_batches)
    if a.batch_size is not None:
        bsz = a.batch_size
    tag = row["variant"]
    p, W = C.parse_vtag(tag)
    C.install_dump_widths(W)
    out = Path(a.out) / (row["stage"] + ("_smoke" if smoke else ""))
    vdir = out / "raw" / f"snr{snr:g}" / tag
    vdir.mkdir(parents=True, exist_ok=True)
    (out / "tasks").mkdir(parents=True, exist_ok=True)
    npz, js = vdir / f"b{b0}_{b1}.npz", vdir / f"b{b0}_{b1}.json"
    t0 = time.time()
    if npz.exists() and js.exists():
        C.log(f"task {a.row}: {npz} exists, skipped")
    else:
        C.log(f"task {a.row}: {row['stage']} {snr} dB {tag} (W {W}) batches [{b0}, {b1}) x {bsz} ({row['role']})")
        d, meta = dm.run_batches(code, snr, p, row["role"], list(range(b0, b1)), batch_size=bsz,
                                 num_threads=a.num_threads, G=G, log=C.log if (b1 - b0) <= 20 else None)
        rb = meta["readback"]
        assert (rb["alpha"] == p["alpha"] and rb["ms_scale"] == p["ms_scale"] and not rb["ms_offset"]
                and rb["accept_max_discrepancy"] == 0.0 and rb["T"] == dm.T_MAX and rb["beam_width"] == W
                and rb["first_prune_width"] == C.W0_DEF), rb
        _r, _cfg, cmeta = C.dump_config(code, snr, p, W=W)
        tmp = vdir / f"b{b0}_{b1}.tmp.npz"
        np.savez_compressed(tmp, **d)
        R = dm.Replayer(d)
        tr = R.aggregate(5.0, 155)
        res = dict(stage=row["stage"], task=a.row, code=C.CODE, snr=snr, variant=tag, params=p, W=W, W0=C.W0_DEF,
                   role=row["role"], b0=b0, b1=b1, batch_size=bsz, frames=(b1 - b0) * bsz,
                   batch_sha1=list(d["batch_sha1"]), L_c=float(d["L_c"]), manifest_row=row, provenance=pv,
                   readback_dump=rb, readback_diff_vs_bsd2048=cmeta["readback_diff_vs_bsd2048"], dump_row=meta["row"],
                   seconds=time.time() - t0, t_decode=meta["t_decode"], t_generate=meta["t_generate"],
                   num_threads=a.num_threads, slurm=C.slurm(), smoke=smoke, diagnostics_dump_run=diagnostics(d),
                   at_beta5_T155=tr,
                   note="beta/T values are exact replays of the beta=0/T=155 dump; effort = BP effort excl. scoring")
        os.replace(tmp, npz)
        C.write_json(js, res)
        C.log(f"  {tag}: FE(b5,T155) {tr['fe']} / {tr['frames']}, effort {tr['effort_sum'] / tr['frames']:.2f}, "
              f"FE(dump) {res['diagnostics_dump_run']['dump_fe']}, {res['seconds']:.0f}s "
              f"({res['seconds'] * a.num_threads / res['frames'] * 1e3:.2f} core-ms/fr), "
              f"npz {npz.stat().st_size / 1e6:.1f} MB")
    C.write_json(out / "tasks" / f"task{a.row:04d}.json",
                 dict(task=a.row, stage=row["stage"], snr=snr, variant=tag, b0=b0, b1=b1, seconds=time.time() - t0,
                      slurm=C.slurm(), provenance=pv))


if __name__ == "__main__":
    main()
