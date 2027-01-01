# pylint: disable=invalid-name
"""W5G (docs/isit/width_round/w5g): fixed-parameter 5G width study, BSD on 5G BG2 (132,66), Z_c 11.

Decoder, config builder, per-frame records, prune-step reconstruction and every assert are those of
sweeps/isit_rev_beam_run.py (the runner behind the published BSD-256 points at 3.0-4.5 dB, jobs 617202/617203),
imported unchanged; this file only registers the width variants and writes to its own output tree:
  B256         W 64,   W0 128   (headline BSD-256 = isit_rev_beam_run variant "B256", baseline of comparison 1)
  B256_W128    W 128,  W0 128   (alternative of comparison 1, same peak 256)
  B2048_W64    W 64,   W0 1024  (baseline of comparison 2)
  B2048_W1024  W 1024, W0 1024  (alternative of comparison 2, same peak 2048)
All other parameters = ablation row v00_headline (NMSA 0.75, S1 = bethe_msg + 2 pm_ch at every prune, beta 5
(accept D <= 5 L_c), K 5 / 64 distinct, T 155 incl. the root, I 5 incl. the gate, L_split 30, max_unsat split on
all VNs, inherited messages, prune after the chunk, no completion, no concurrency cap); asserted on the bound config
object by isit_rev_beam_run.build_config (readback).
Frames: isit_transfer_common.frames, MASTER_SEED 20261215, code id 1, stream role:
  "revision" (id 5)   = the stream of the published BSD-256 3.0-4.5 dB points -> batch b at (snr) is the same frame
                        set for every variant and for the stored RESULTS/isit_revision/beam results (paired);
  "w5g_pilot" (id 13) = cost pilot only (isit_w5g_verify.py; never used for a reported number).
Output per (role, snr, variant, batch range): ROOT/RESULTS/isit_w5g/raw/<role>/snr<snr>/<variant>__b<b0>_<b1>.{json,npz}
in the isit_rev_beam_run format (same Acc class). Resumable per (variant, batch range).

Location: written in the mirror tree (ROOT = parent of this sweeps/ dir, PLAN.md write-location rule); the existing
ISIT modules are imported read-only from ISIT_SWEEPS (default: the beam_search worktree's sweeps/). The import chain
may chdir, so every output path here is absolute (ROOT-based).
  PYTHONPATH=<isit-ablation noms-cp313 overlay pkg> <beam_search>/.venv-isit/bin/python sweeps/isit_w5g_run.py \
      --manifest sweeps/isit_w5g_manifest.csv --row N
NOT `uv run`.
"""
import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BS_SWEEPS = Path(os.environ.get("ISIT_SWEEPS", "/home/pj9034/aSCED/.claude/worktrees/beam_search/sweeps")).resolve()
for _p in (str(BS_SWEEPS), str(HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import numpy as np  # noqa: E402
import isit_transfer_common as itc  # noqa: E402
import isit_rev_beam_run as rbr  # noqa: E402

W5G_VARIANTS = {
    "B256_W128": dict(abl="v00_headline", W=128, W0=128),
    "B2048_W64": dict(abl="v00_headline", W=64, W0=1024),
    "B2048_W1024": dict(abl="v00_headline", W=1024, W0=1024),
}
for _k, _v in W5G_VARIANTS.items():
    assert rbr.VARIANTS.setdefault(_k, _v) == _v, _k
assert rbr.VARIANTS["B256"] == dict(abl="v00_headline")
WIDTHS = {"B256": (64, 128), "B256_W128": (128, 128), "B2048_W64": (64, 1024), "B2048_W1024": (1024, 1024)}
ROLES = {"revision": 5, "w5g_pilot": 13}
for _r, _i in ROLES.items():
    assert itc.ROLE_ID.setdefault(_r, _i) == _i, _r
assert len(set(itc.ROLE_ID.values())) == len(itc.ROLE_ID)
STAGE = "ISIT_W5G"
OUT = ROOT / "RESULTS" / "isit_w5g"


def provenance():
    pv = rbr.check_lib("abl")  # asserts channel-code-lib2 @06e3651, clean tree, .so md5 26032045..., overlay pkg
    pv["w5g_script_md5"] = {p.name: itc._md5(p) for p in sorted(HERE.glob("isit_w5g_*.py"))}  # pylint: disable=W0212
    pv["w5g_root"] = str(ROOT)
    return pv


def out_paths(out, role, snr, variant, b0, b1):
    d = Path(out) / "raw" / role / f"snr{snr:g}"
    stem = f"{variant}__b{b0:06d}_{b1:06d}"
    return d, d / f"{stem}.json", d / f"{stem}.npz"


def run_one(variant, role, snr, bsz, b0, b1, code, G, num_threads, out, pv, extra=None, gen_workers=4, save=True):
    """Decode batches [b0, b1) of `role` at `snr` with `variant`; write json + npz (atomic); return (json dict, acc)."""
    vdir, js, npz = out_paths(out, role, snr, variant, b0, b1)
    if save and js.exists():
        rbr.log(f"  {variant} {role} {snr} dB [{b0},{b1}): exists, skipped")
        with open(js) as f:
            return json.load(f), None
    rbr.ROLE = role  # isit_rev_beam_run.run_variant draws itc.frames(code, G, snr, rbr.ROLE, b, bsz)
    rbr.log(f"{variant} {role} {snr} dB batches [{b0},{b1}) x {bsz}, {num_threads} threads")
    acc, meta = rbr.run_variant(variant, snr, bsz, b0, b1, code, G, num_threads, gen_workers)
    W, W0 = WIDTHS[variant]
    assert meta["widths"] == dict(W=W, W0=W0), meta["widths"]
    res = dict(stage=STAGE, code=rbr.CODE, snr=snr, variant=variant, role=role, role_id=itc.ROLE_ID[role],
               master_seed=itc.MASTER_SEED, batches=[b0, b1], batch_size=bsz, num_threads=num_threads,
               peak_bound=2 * W0, provenance=pv,
               slurm=dict(job=os.environ.get("SLURM_JOB_ID"), array_job=os.environ.get("SLURM_ARRAY_JOB_ID"),
                          array_task=os.environ.get("SLURM_ARRAY_TASK_ID"), node=os.environ.get("SLURMD_NODENAME")),
               note=("FE over all 154 positions; effort = BP iterations summed over all paths (BP only); "
                     "effort_incl = + S1-scored candidates (D3, 1 BP-iteration equivalent per Bethe score); "
                     "outcome = Beam_Search oracle class (0 ok, 1 ML-type, 2 found-not-selected, 3 pruned, "
                     "4 survived-not-found); error_frames = [batch, index, class]; gid = batch * batch_size + index"),
               **(extra or {}), **meta, **acc.summary(bsz))
    assert res["peak_max"] <= 2 * W0, (res["peak_max"], W0)
    if save:
        vdir.mkdir(parents=True, exist_ok=True)
        arr = acc.arrays()
        tmp = npz.with_name(npz.stem + ".tmp.npz")
        np.savez_compressed(tmp, **arr)
        os.replace(tmp, npz)
        tmp = js.with_suffix(".tmp")
        with open(tmp, "w") as f:
            json.dump(res, f, indent=1, default=str)
        os.replace(tmp, js)
    rbr.log(f"  {variant} {snr} dB [{b0},{b1}): FE {res['fe']} / {res['frames']}, effort {res['effort_mean']:.3f} "
            f"(+scoring {res['effort_incl_mean']:.3f}), peak max {res['peak_max']}, latency max {res['latency_max']}, "
            f"{res['seconds']:.0f}s")
    return res, acc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=str(HERE / "isit_w5g_manifest.csv"))
    ap.add_argument("--row", type=int, required=True)
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "32")))
    ap.add_argument("--gen-workers", type=int, default=4)
    a = ap.parse_args()
    with open(a.manifest) as f:
        row = next(r for r in csv.DictReader(f) if int(r["task"]) == a.row)
    assert row["stage"] == STAGE and row["role"] == "revision", row
    pv = provenance()
    code = itc.build_code(rbr.CODE)
    G = itc.generator(code)
    snr, bsz, b0, b1 = float(row["snr"]), int(row["batch_size"]), int(row["batch0"]), int(row["batch1"])
    t0, done = time.time(), []
    for variant in row["variants"].split(";"):
        run_one(variant, row["role"], snr, bsz, b0, b1, code, G, a.num_threads, a.out, pv,
                extra=dict(task=a.row, manifest_row=row), gen_workers=a.gen_workers)
        done.append(variant)
    tdir = Path(a.out) / "tasks"
    tdir.mkdir(parents=True, exist_ok=True)
    with open(tdir / f"task{a.row:04d}.json", "w") as f:
        json.dump(dict(task=a.row, snr=snr, batches=[b0, b1], variants=done, seconds=time.time() - t0,
                       slurm_job=os.environ.get("SLURM_JOB_ID"), provenance=pv), f, indent=1)


if __name__ == "__main__":
    main()
