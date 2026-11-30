# pylint: disable=invalid-name
"""Runs ONE row of sweeps/oracle_ec_keepexp_manifest.csv: EC TODO 6 -- keep
exploring after a CONVERGED initial BP (lib feature/ec-keep-exploring).

Thin wrapper around sweeps/oracle_task_runner.run() (same code, decoder base
config, oracle_trace, Simulation_Env settings and result.json layout); it only
adds the manifest columns of the new library knobs (blank -> library default):
  ec_explore_after_initial  never | always | gated (default never = old EC)
  ec_initial_gate           discrepancy | norm_discrepancy | iterations
  ec_initial_gate_threshold float (gated: explore iff statistic > threshold)
  ec_explore_start          converged | channel
  split_policy              min_abs_llr | abs_llr_percentile (lib feature/split-percentile)
  split_percentile          float q in [0,1] for abs_llr_percentile (split on the VN at
                            rank round(q*(N-1)) of the |L_total|-ascending ranking)
These columns are applied for every architecture (the split policy is used by the
beam AND the explore_complete rounds), so beam rows (architecture=beam,
beam_width) run through this runner too; blank -> not set (old builds work).
Prints the new explore_complete / oracle counters. The initial-BP gate
histograms (oracle, split by initial codeword == transmitted) are in
result.json["oracle"]["ec"]["initial_gate"].

  .venv-ke/bin/python sweeps/oracle_ec_keepexp_task_runner.py \\
      --manifest sweeps/oracle_ec_keepexp_manifest.csv --row 1 --target-errors 300
Needs .venv-ke (NOT `uv run`).
"""
import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import oracle_task_runner as otr  # noqa: E402  (chdirs to the repo root)

otr.EC_FLOAT_COLUMNS = tuple(otr.EC_FLOAT_COLUMNS) + ("ec_initial_gate_threshold",
                                                     # lib feature/split-percentile (55185f3) only:
                                                     "split_percentile")
otr.EC_STR_COLUMNS = tuple(otr.EC_STR_COLUMNS) + ("ec_explore_after_initial", "ec_initial_gate", "ec_explore_start",
                                                 # lib feature/split-percentile (55185f3) only:
                                                 "split_policy")
DEFAULT_SUBDIR = "oracle_ec_keepexp"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--row", type=int, required=True, help="1-indexed data row")
    ap.add_argument("--results-subdir", default=DEFAULT_SUBDIR)
    ap.add_argument("--results-root", default=str(otr.RESULTS_ROOT))
    ap.add_argument("--target-errors", type=int, default=300)
    ap.add_argument("--max-transmissions", type=int, default=2_000_000_000,
                    help="safety cap only: the target-errors count must stop every point")
    ap.add_argument("--num-threads", type=int, default=None)
    args = ap.parse_args()

    with open(args.manifest) as f:
        row = list(csv.DictReader(f))[args.row - 1]
    snr = float(row["snr"])
    task_dir = Path(args.results_root) / args.results_subdir / f"{args.row:04d}_{row['tag']}_snr{snr:g}"
    task_dir.mkdir(parents=True, exist_ok=True)
    print(f"Row {args.row}: {row}", flush=True)

    out = otr.run(row, task_dir, target_errors=args.target_errors, max_transmissions=args.max_transmissions,
                  num_threads=args.num_threads)
    with open(task_dir / "result.json", "w") as f:
        json.dump(out, f, indent=2)
    flag = "" if out["errors"] >= args.target_errors else f"  WARNING: <{args.target_errors} frame errors"
    print(f"  -> FER={out['fer']:.4g} ({out['errors']}/{out['trials']}), wall={out['wall_seconds']:.1f}s{flag}")
    print(f"  effort={out.get('average_beam_search_effort', float('nan')):.2f} "
          f"latency={out.get('average_beam_search_latency', float('nan')):.2f}")
    print(f"  oracle outcomes: {out['oracle']['outcome_counts']}")
    e = out.get("explore_complete", {})
    if e:
        print("  resolved: " + ", ".join(f"{n}={f:.4g}" for n, f in zip(e["stage_names"], e["frac_trials_resolved"])))
        print(f"  initial converged {e.get('frac_trials_initial_converged', float('nan')):.5f}, explored after "
              f"initial {e.get('frac_trials_explored_after_initial', float('nan')):.5f} "
              f"({e.get('explored_after_initial_trials')} trials, overruled "
              f"{e.get('explored_after_initial_overruled')}, extra effort/explored trial "
              f"{e.get('avg_explore_after_initial_extra_effort', float('nan')):.1f})")
    g = out["oracle"].get("ec", {}).get("initial_gate")
    if g:
        print(f"  oracle initial gate: converged {g['initial_converged']}, explored {g['explored']}, "
              f"output correct {g['output_correct']}")


if __name__ == "__main__":
    main()
