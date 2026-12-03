# pylint: disable=invalid-name
"""Runs ONE row of sweeps/ecsplit_manifest.csv (sweeps/generate_ecsplit_manifest.py): Ziv's explore-then-complete
(EC) on the 5G aSCED-48 code (H 88x154 or H_ext 110x176) with a different rule for the EXPLORATION splits
(lib feature/beam-split-rules @5bfd6e1: split_policy / split_allowed / split_priority apply to explore_complete's
exploration splits too, see its BEAM_OPTIONS.md section 4).

Decoder and code = sweeps/noir_task_runner.py (reused: run() is called with this module's make_config hook), i.e.
the noir / alpha-grid EC rows' config (all ec_* / decimation_policy columns handled by noir_task_runner). This
runner additionally sets on the Beam_Search_config:
  split_policy  min_abs_llr | max_unsat | max_unsat_ratio  (blank -> min_abs_llr)
  split_mask    none       -> split_allowed / split_priority left empty (off)
                stateFirst -> split_priority = where(vn_type == 1, 0, 1): split a state (punctured) VN while the
                              path has an unclamped one, chosen by split_policy; no split_allowed
With split_policy min_abs_llr + split_mask none it is bit-identical to noir_task_runner on .venv-comb.
result.json additionally records split_options and the per-VN-type exploration split counts:
split_counts_by_vn_type (decoder_stats vn_split_counts), oracle_all_splits_by_vn_type and
oracle_consistent_splits_by_vn_type (oracle summary), ec_config_split (explore_complete config entries).

  .venv-bsr/bin/python sweeps/ecsplit_task_runner.py --manifest sweeps/ecsplit_manifest.csv \\
      --row 1 --results-subdir ec_split --target-errors 300 --max-transmissions 10000000000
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

SPLIT_POLICIES = ("min_abs_llr", "max_unsat", "max_unsat_ratio")
SPLIT_MASKS = ("none", "stateFirst")
VN_TYPE_NAMES = ("normal", "state", "ir")


def split_options(row, code):
    """({Beam_Search_config attr: value}, json-able meta) for one manifest row."""
    vt = np.asarray(code["vn_type"], dtype=np.int64)
    policy = base.cell(row, "split_policy") or "min_abs_llr"
    mask = base.cell(row, "split_mask") or "none"
    if policy not in SPLIT_POLICIES:
        raise ValueError(f"unknown split_policy {policy!r}")
    if mask not in SPLIT_MASKS:
        raise ValueError(f"unknown split_mask {mask!r}")
    attrs = dict(split_policy=policy)
    priority = np.where(vt == 1, 0, 1).astype(np.int64) if mask == "stateFirst" else None
    if priority is not None:
        attrs["split_priority"] = priority
    meta = dict(split_policy=policy, split_mask=mask, split_allowed_set=False,
                split_priority_set=priority is not None,
                split_priority_by_vn_type=({VN_TYPE_NAMES[t]: sorted({int(p) for p in priority[vt == t]})
                                            for t in range(3) if (vt == t).any()} if priority is not None else None))
    return attrs, meta


def install(row):
    """Patch base.make_config so base.run() builds this row's decoder; returns (meta, code)."""
    code = base.build_code(base.cell(row, "pcm") or base.DEFAULT_PCM)
    attrs, meta = split_options(row, code)
    orig = getattr(base.make_config, "_ecsplit_orig", base.make_config)

    def make_config(*args, **kw):
        cfg = orig(*args, **kw)
        for attr, val in attrs.items():
            setattr(cfg, attr, val)
        return cfg

    make_config._ecsplit_orig = orig  # pylint: disable=protected-access
    base.make_config = make_config
    return meta, code


def row_config(row):
    """(code, cfg, meta) exactly as base.run() builds them (for in-process smoke / equivalence)."""
    meta, code = install(row)
    prune_timing, score_policy = base.row_policies(row)
    architecture, ec = base.row_architecture(row)
    cfg = base.make_config(code["H"], base.row_beam_width(row), code["vn_type"], prune_timing, score_policy,
                           architecture, ec)
    return code, cfg, meta


def split_stats(task_dir, snr, code):
    ds = base.read_json(Path(task_dir) / "decoder_stats.json")
    vt = np.asarray(code["vn_type"], dtype=np.int64)
    out = {}
    if "vn_split_counts" in ds:
        c = np.asarray(ds["vn_split_counts"][base.key_for(ds["vn_split_counts"], snr)], dtype=np.int64)
        out["split_counts_by_vn_type"] = [int(c[vt == t].sum()) for t in range(3)]
    if "oracle_trace" in ds:
        o = ds["oracle_trace"][base.key_for(ds["oracle_trace"], snr)]
        out["oracle_all_splits_by_vn_type"] = o.get("all_splits_by_vn_type")
        out["oracle_consistent_splits_by_vn_type"] = o.get("consistent_splits_by_vn_type")
        out["oracle_recorded_options"] = {k: o.get(k) for k in (
            "split_policy", "split_top_k", "iters_per_round", "split_allowed_count", "split_prioritized",
            "architecture") if k in o}
    if "explore_complete" in ds:
        cfg = ds["explore_complete"][base.key_for(ds["explore_complete"], snr)].get("config", {})
        out["ec_config_split"] = {k: v for k, v in cfg.items() if "split" in k}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--row", type=int, required=True, help="1-indexed data row")
    ap.add_argument("--results-subdir", default="ec_split")
    ap.add_argument("--results-root", default=str(base.RESULTS_ROOT))
    ap.add_argument("--target-errors", type=int, default=base.TARGET_ERRORS)
    ap.add_argument("--max-transmissions", type=int, default=base.MAX_TRANSMISSIONS)
    ap.add_argument("--num-threads", type=int, default=None)
    a = ap.parse_args()
    with open(a.manifest) as f:
        row = list(csv.DictReader(f))[a.row - 1]
    meta, code = install(row)
    snr = float(row["snr"])
    task_dir = Path(a.results_root) / a.results_subdir / f"{a.row:04d}_{row['tag']}_snr{snr:g}"
    task_dir.mkdir(parents=True, exist_ok=True)
    print(f"Row {a.row}: {row}", flush=True)
    print(f"  split options: {json.dumps(meta)}", flush=True)
    out = base.run(row, task_dir, target_errors=a.target_errors, max_transmissions=a.max_transmissions,
                   num_threads=a.num_threads)
    out["split_options"] = meta
    out.update(split_stats(task_dir, snr, code))
    with open(task_dir / "result.json", "w") as f:
        json.dump(out, f, indent=2)
    flag = "" if out["errors"] >= a.target_errors else f"  WARNING: <{a.target_errors} frame errors"
    print(f"  -> [{out['pcm']} {out['m']}x{out['n']} k={out['k']}] {row['tag']} FER={out['fer']:.4g} "
          f"({out['errors']}/{out['trials']}), wall={out['wall_seconds']:.1f}s "
          f"effort={out.get('average_beam_search_effort', float('nan')):.2f}{flag}")
    print(f"  exploration splits by vn_type {out.get('split_counts_by_vn_type')} "
          f"oracle all={out.get('oracle_all_splits_by_vn_type')} "
          f"consistent={out.get('oracle_consistent_splits_by_vn_type')} recorded={out.get('oracle_recorded_options')} "
          f"ec_config={out.get('ec_config_split')}")
    e = out.get("explore_complete", {})
    if e:
        print("  resolved: " + ", ".join(f"{n}={f:.4g}" for n, f in zip(e["stage_names"], e["frac_trials_resolved"])))


if __name__ == "__main__":
    main()
