# pylint: disable=invalid-name
"""Runs ONE row of sweeps/beamrules_manifest.csv: beam-search split rules on the 5G aSCED-48 code,
plain H (88x154) or H_ext (110x176, IR VNs) -- which VN to split, which VNs may be split, BP before the
first split, and the first-prune point (lib feature/beam-split-rules @5bfd6e1, see its BEAM_OPTIONS.md).

Decoder = sweeps/noir_task_runner.py's beam config (reused, not copied: run() is called with this module's
make_config hook): bw16, MSA 0.75, flooding, early stopping, max_iterations 1000, iters_per_round 5,
warm start, target_converged 1, clamp_llr 30, oracle_trace on, vn_type set. The manifest's
prune_timing / score_policy / split_top_k / beam_width columns are handled by noir_task_runner; this
runner additionally sets on the Beam_Search_config:
  split_policy        min_abs_llr | max_unsat (| max_unsat_ratio)
  beam_initial_iters  int (0 = iters_per_round)
  first_prune_width   int (0 = beam_width)
  mask                all     -> split_allowed / split_priority left empty (off)
                      normal  -> split_allowed = (vn_type == 0)             [H only]
                      noState -> split_allowed = (vn_type != 1)             [H_ext only]
                      irFirst -> split_allowed = (vn_type != 1),
                                 split_priority = where(vn_type == 2, 0, 1) [H_ext only]
result.json additionally records every applied beam option (beam_options), the per-VN-type split counts
(split_counts_by_vn_type from decoder_stats vn_split_counts, oracle_all_splits_by_vn_type from the
oracle summary) and forbidden_splits (= splits on a split_allowed == 0 VN; must be 0).

  .venv-bsr/bin/python sweeps/beamrules_task_runner.py --manifest sweeps/beamrules_manifest.csv \\
      --row 1 --results-subdir beam_rules --target-errors 300 --max-transmissions 10000000000
Needs .venv-bsr (lib feature/beam-split-rules @5bfd6e1); NOT `uv run`.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import noir_task_runner as base  # noqa: E402  (chdir's to the repo root)

MASKS = {"H": ("all", "normal"), "H_ext": ("all", "noState", "irFirst")}
SPLIT_POLICIES = ("min_abs_llr", "max_unsat", "max_unsat_ratio")
VN_TYPE_NAMES = ("normal", "state", "ir")


def beam_options(row, code):
    """({Beam_Search_config attr: value}, json-able meta, allowed mask or None) for one manifest row."""
    pcm = code["pcm"]
    vt = np.asarray(code["vn_type"], dtype=np.int64)
    policy = base.cell(row, "split_policy") or "min_abs_llr"
    mask = base.cell(row, "mask") or "all"
    init_iters = int(base.cell(row, "beam_initial_iters") or 0)
    fpw = int(base.cell(row, "first_prune_width") or 0)
    if policy not in SPLIT_POLICIES:
        raise ValueError(f"unknown split_policy {policy!r}")
    if mask not in MASKS[pcm]:
        raise ValueError(f"mask {mask!r} not defined for pcm {pcm}")
    attrs = dict(split_policy=policy, beam_initial_iters=init_iters, first_prune_width=fpw)
    allowed = priority = None
    if mask == "normal":
        allowed = (vt == 0).astype(np.int64)
    elif mask in ("noState", "irFirst"):
        allowed = (vt != 1).astype(np.int64)
    if mask == "irFirst":
        priority = np.where(vt == 2, 0, 1).astype(np.int64)
    if allowed is not None:
        attrs["split_allowed"] = allowed
    if priority is not None:
        attrs["split_priority"] = priority
    meta = dict(split_policy=policy, mask=mask, beam_initial_iters=init_iters, first_prune_width=fpw,
                split_allowed_count=int(allowed.sum()) if allowed is not None else int(len(vt)),
                split_allowed_by_vn_type=[int(((allowed if allowed is not None else np.ones_like(vt)) == 1)
                                              [vt == t].sum()) for t in range(3)],
                split_allowed_set=allowed is not None,
                split_priority_set=priority is not None,
                split_priority_by_vn_type=({VN_TYPE_NAMES[t]: sorted({int(p) for p in priority[vt == t]})
                                            for t in range(3) if (vt == t).any()} if priority is not None else None))
    return attrs, meta, allowed


def install(row):
    """Patch base.make_config so base.run() builds this row's decoder; returns (meta, allowed, code)."""
    code = base.build_code(base.cell(row, "pcm") or base.DEFAULT_PCM)
    attrs, meta, allowed = beam_options(row, code)
    orig = getattr(base.make_config, "_beamrules_orig", base.make_config)

    def make_config(*args, **kw):
        cfg = orig(*args, **kw)
        for attr, val in attrs.items():
            setattr(cfg, attr, val)
        return cfg

    make_config._beamrules_orig = orig  # pylint: disable=protected-access
    base.make_config = make_config
    return meta, allowed, code


def row_config(row):
    """(code, cfg, meta, allowed) exactly as base.run() builds them (for in-process smoke / equivalence)."""
    meta, allowed, code = install(row)
    prune_timing, score_policy = base.row_policies(row)
    architecture, ec = base.row_architecture(row)
    cfg = base.make_config(code["H"], base.row_beam_width(row), code["vn_type"], prune_timing, score_policy,
                           architecture, ec)
    return code, cfg, meta, allowed


def split_stats(task_dir, snr, code, allowed):
    ds = base.read_json(Path(task_dir) / "decoder_stats.json")
    vt = np.asarray(code["vn_type"], dtype=np.int64)
    out = {}
    if "vn_split_counts" in ds:
        c = np.asarray(ds["vn_split_counts"][base.key_for(ds["vn_split_counts"], snr)], dtype=np.int64)
        out["split_counts_by_vn_type"] = [int(c[vt == t].sum()) for t in range(3)]
        out["forbidden_splits"] = int(c[allowed == 0].sum()) if allowed is not None else 0
    if "oracle_trace" in ds:
        o = ds["oracle_trace"][base.key_for(ds["oracle_trace"], snr)]
        out["oracle_all_splits_by_vn_type"] = o.get("all_splits_by_vn_type")
        out["oracle_recorded_options"] = {k: o.get(k) for k in (
            "split_policy", "split_top_k", "iters_per_round", "beam_initial_iters", "first_prune_width",
            "split_allowed_count", "split_prioritized", "beam_width", "prune_timing", "score_policy") if k in o}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--row", type=int, required=True, help="1-indexed data row")
    ap.add_argument("--results-subdir", default="beam_rules")
    ap.add_argument("--results-root", default=str(base.RESULTS_ROOT))
    ap.add_argument("--target-errors", type=int, default=base.TARGET_ERRORS)
    ap.add_argument("--max-transmissions", type=int, default=base.MAX_TRANSMISSIONS)
    ap.add_argument("--num-threads", type=int, default=None)
    a = ap.parse_args()
    with open(a.manifest) as f:
        row = list(csv.DictReader(f))[a.row - 1]
    meta, allowed, code = install(row)
    snr = float(row["snr"])
    task_dir = Path(a.results_root) / a.results_subdir / f"{a.row:04d}_{row['tag']}_snr{snr:g}"
    task_dir.mkdir(parents=True, exist_ok=True)
    print(f"Row {a.row}: {row}", flush=True)
    print(f"  beam options: {json.dumps(meta)}", flush=True)
    out = base.run(row, task_dir, target_errors=a.target_errors, max_transmissions=a.max_transmissions,
                   num_threads=a.num_threads)
    out["beam_options"] = dict(meta, prune_timing=out["prune_timing"], score_policy=out["score_policy"],
                               beam_width=out["beam_width"], split_top_k=int(base.cell(row, "split_top_k") or 1))
    out.update(split_stats(task_dir, snr, code, allowed))
    with open(task_dir / "result.json", "w") as f:
        json.dump(out, f, indent=2)
    flag = "" if out["errors"] >= a.target_errors else f"  WARNING: <{a.target_errors} frame errors"
    print(f"  -> [{out['pcm']} {out['m']}x{out['n']} k={out['k']}] {row['tag']} FER={out['fer']:.4g} "
          f"({out['errors']}/{out['trials']}), wall={out['wall_seconds']:.1f}s "
          f"effort={out.get('average_beam_search_effort', float('nan')):.2f} "
          f"latency={out.get('average_beam_search_latency', float('nan')):.2f}{flag}")
    print(f"  splits by vn_type {out.get('split_counts_by_vn_type')} forbidden={out.get('forbidden_splits')} "
          f"oracle={out.get('oracle_all_splits_by_vn_type')} recorded={out.get('oracle_recorded_options')}")
    if out.get("forbidden_splits"):
        raise SystemExit(f"FORBIDDEN SPLITS: {out['forbidden_splits']}")


if __name__ == "__main__":
    main()
