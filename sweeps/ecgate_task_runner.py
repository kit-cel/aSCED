# pylint: disable=invalid-name
"""Runs ONE row of sweeps/ecgate_manifest.csv (sweeps/generate_ecgate_manifest.py): the best explore-then-complete
(EC) config (ecsplit_manifest rows 7-9) with a different acceptance gate for a converged initial BP
(TODO-3 Check B, RESULTS/reliability_diag/README.md).

Lib feature/ec-initial-gate-or (= feature/reliability-diag @75dd2c4 + Beam_Search_config.ec_initial_gate2 /
ec_initial_gate2_threshold: explore iff stat(gate) > thr OR stat(gate2) > thr2; "" = no second gate, bit-identical).
Everything else = sweeps/ecsplit_task_runner.py (reused): this runner only adds the two manifest columns
ec_initial_gate2 (str) / ec_initial_gate2_threshold (float) to noir_task_runner's EC column parsing (blank -> not
set -> library default "" = off). result.json additionally records gate_options and the explored fraction.

  .venv-ecg/bin/python sweeps/ecgate_task_runner.py --manifest sweeps/ecgate_manifest.csv \\
      --row 1 --results-subdir ec_gate --target-errors 300 --max-transmissions 10000000000
Needs .venv-ecg (lib feature/ec-initial-gate-or); NOT `uv run`.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ecsplit_task_runner as ES  # noqa: E402
import noir_task_runner as base  # noqa: E402  (chdir's to the repo root)

if "ec_initial_gate2" not in base.EC_STR_COLUMNS:
    base.EC_STR_COLUMNS = base.EC_STR_COLUMNS + ("ec_initial_gate2",)
if "ec_initial_gate2_threshold" not in base.EC_FLOAT_COLUMNS:
    base.EC_FLOAT_COLUMNS = base.EC_FLOAT_COLUMNS + ("ec_initial_gate2_threshold",)
GATE_KEYS = ("ec_explore_after_initial", "ec_initial_gate", "ec_initial_gate_threshold", "ec_initial_gate2",
             "ec_initial_gate2_threshold")


def check_lib():
    cfg = base.ccl.Beam_Search_config([[1, 1]])
    if not hasattr(cfg, "ec_initial_gate2"):
        raise RuntimeError("channel_code_lib2 has no ec_initial_gate2: use .venv-ecg (feature/ec-initial-gate-or)")


def row_config(row):
    """(code, cfg, meta) exactly as base.run() builds them (for in-process smoke / equivalence)."""
    check_lib()
    return ES.row_config(row)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--row", type=int, required=True, help="1-indexed data row")
    ap.add_argument("--results-subdir", default="ec_gate")
    ap.add_argument("--results-root", default=str(base.RESULTS_ROOT))
    ap.add_argument("--target-errors", type=int, default=base.TARGET_ERRORS)
    ap.add_argument("--max-transmissions", type=int, default=base.MAX_TRANSMISSIONS)
    ap.add_argument("--num-threads", type=int, default=None)
    a = ap.parse_args()
    check_lib()
    with open(a.manifest) as f:
        row = list(csv.DictReader(f))[a.row - 1]
    meta, code = ES.install(row)
    snr = float(row["snr"])
    task_dir = Path(a.results_root) / a.results_subdir / f"{a.row:04d}_{row['tag']}_snr{snr:g}"
    task_dir.mkdir(parents=True, exist_ok=True)
    print(f"Row {a.row}: {row}", flush=True)
    out = base.run(row, task_dir, target_errors=a.target_errors, max_transmissions=a.max_transmissions,
                   num_threads=a.num_threads)
    out["split_options"] = meta
    out.update(ES.split_stats(task_dir, snr, code))
    e = out.get("explore_complete", {})
    out["gate_options"] = {k: e.get("config", {}).get(k) for k in GATE_KEYS}
    with open(task_dir / "result.json", "w") as f:
        json.dump(out, f, indent=2)
    flag = "" if out["errors"] >= a.target_errors else f"  WARNING: <{a.target_errors} frame errors"
    print(f"  -> [{out['pcm']} {out['m']}x{out['n']} k={out['k']}] {row['tag']} FER={out['fer']:.4g} "
          f"({out['errors']}/{out['trials']}), wall={out['wall_seconds']:.1f}s "
          f"effort={out.get('average_beam_search_effort', float('nan')):.2f}{flag}")
    print(f"  gate (recorded by lib): {out['gate_options']}  explored after initial: "
          f"{e.get('frac_trials_explored_after_initial')}")
    if "oracle" in out:
        print(f"  oracle outcomes: {out['oracle'].get('outcome_counts')}")
    if e:
        print("  resolved: " + ", ".join(f"{n}={f:.4g}" for n, f in zip(e["stage_names"], e["frac_trials_resolved"])))


if __name__ == "__main__":
    main()
