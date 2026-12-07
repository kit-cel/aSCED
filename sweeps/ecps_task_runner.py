# pylint: disable=invalid-name
"""Runs ONE row of sweeps/ecps_manifest.csv (sweeps/generate_ecps_manifest.py): the best explore-then-complete
(EC) config (ecsplit_manifest rows 7-9) with a PRUNED exploration (lib feature/ec-prune-score,
Beam_Search_config.ec_explore_width; ranking = prune_score (S1) or score_policy).

Everything else = sweeps/ecsplit_task_runner.py (reused). This runner adds the manifest columns
  ec_explore_width (int), prune_score / prune_score_stages (str): blank -> not set (library default: 0 / "" / "first")
  prune_score_weights "name:w;name:w" (feature names of sweeps/prunescore_task_runner.FEATS) -> 26-weight vector
result.json additionally records ec_prune_options (the values recorded by the lib / set on the config).

  .venv-ecps/bin/python sweeps/ecps_task_runner.py --manifest sweeps/ecps_manifest.csv \\
      --row 1 --results-subdir ec_prune_score --target-errors 300 --max-transmissions 10000000000
Needs .venv-ecps (lib feature/ec-prune-score); NOT `uv run`.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ecsplit_task_runner as ES  # noqa: E402
import noir_task_runner as base  # noqa: E402  (chdir's to the repo root)

# = sweeps/prunescore_task_runner.FEATS / parse_weights (copied: importing that runner pulls in the beam runners)
FEATS = ("unsat", "disc", "total_llr", "pm_tot", "pm_ch", "pm_ext", "ss_minabs", "soft_syn", "ss_v2c", "bethe",
         "bethe_msg", "unsat_pre", "unsat_min", "unsat_it1", "unsat_it2", "unsat_it3", "unsat_it4", "unsat_it5",
         "n_clamps", "n_clamp_agree", "n_clamp_punct", "min_abs", "mean_abs", "n_weak", "num_flips", "hash")


def parse_weights(s):
    w = [0.0] * len(FEATS)
    for item in filter(None, (s or "").split(";")):
        k, v = item.split(":")
        w[FEATS.index(k.strip())] = float(v)
    return w

if "ec_explore_width" not in base.EC_INT_COLUMNS:
    base.EC_INT_COLUMNS = base.EC_INT_COLUMNS + ("ec_explore_width",)
for _c in ("prune_score", "prune_score_stages"):
    if _c not in base.EC_STR_COLUMNS:
        base.EC_STR_COLUMNS = base.EC_STR_COLUMNS + (_c,)


def check_lib():
    cfg = base.ccl.Beam_Search_config([[1, 1]])
    if not hasattr(cfg, "ec_explore_width"):
        raise RuntimeError("channel_code_lib2 has no ec_explore_width: use .venv-ecps (feature/ec-prune-score)")


def install(row):
    """ES.install + prune_score_weights on the config; returns (meta, code)."""
    meta, code = ES.install(row)
    weights = base.cell(row, "prune_score_weights")
    if weights:
        orig = base.make_config
        w = parse_weights(weights)

        def make_config(*args, **kw):
            cfg = orig(*args, **kw)
            cfg.prune_score_weights = w
            return cfg

        base.make_config = make_config
    return meta, code


def row_config(row):
    check_lib()
    meta, code = install(row)
    prune_timing, score_policy = base.row_policies(row)
    architecture, ec = base.row_architecture(row)
    cfg = base.make_config(code["H"], base.row_beam_width(row), code["vn_type"], prune_timing, score_policy,
                           architecture, ec)
    return code, cfg, meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--row", type=int, required=True, help="1-indexed data row")
    ap.add_argument("--results-subdir", default="ec_prune_score")
    ap.add_argument("--results-root", default=str(base.RESULTS_ROOT))
    ap.add_argument("--target-errors", type=int, default=base.TARGET_ERRORS)
    ap.add_argument("--max-transmissions", type=int, default=base.MAX_TRANSMISSIONS)
    ap.add_argument("--num-threads", type=int, default=None)
    a = ap.parse_args()
    check_lib()
    with open(a.manifest) as f:
        row = list(csv.DictReader(f))[a.row - 1]
    meta, code = install(row)
    snr = float(row["snr"])
    task_dir = Path(a.results_root) / a.results_subdir / f"{a.row:04d}_{row['tag']}_snr{snr:g}"
    task_dir.mkdir(parents=True, exist_ok=True)
    print(f"Row {a.row}: {row}", flush=True)
    out = base.run(row, task_dir, target_errors=a.target_errors, max_transmissions=a.max_transmissions,
                   num_threads=a.num_threads)
    out["split_options"] = meta
    out.update(ES.split_stats(task_dir, snr, code))
    e = out.get("explore_complete", {})
    out["ec_prune_options"] = dict(
        ec_explore_width_recorded=e.get("config", {}).get("ec_explore_width"),
        ec_explore_rounds_recorded=e.get("config", {}).get("ec_explore_rounds"),
        prune_score=base.cell(row, "prune_score"), prune_score_weights=base.cell(row, "prune_score_weights"),
        prune_score_stages=base.cell(row, "prune_score_stages"), score_policy=out.get("score_policy"))
    with open(task_dir / "result.json", "w") as f:
        json.dump(out, f, indent=2)
    flag = "" if out["errors"] >= a.target_errors else f"  WARNING: <{a.target_errors} frame errors"
    print(f"  -> [{out['pcm']} {out['m']}x{out['n']} k={out['k']}] {row['tag']} FER={out['fer']:.4g} "
          f"({out['errors']}/{out['trials']}), wall={out['wall_seconds']:.1f}s "
          f"effort={out.get('average_beam_search_effort', float('nan')):.2f} "
          f"latency={out.get('average_beam_search_latency', float('nan')):.2f}{flag}")
    print(f"  prune options: {out['ec_prune_options']}")
    if "oracle" in out:
        print(f"  oracle outcomes: {out['oracle'].get('outcome_counts')}")


if __name__ == "__main__":
    main()
