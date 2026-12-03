# pylint: disable=invalid-name
"""Runs ONE row of sweeps/beamfpw_manifest.csv (sweeps/generate_beamfpw_manifest.py): first_prune_width scan of
the acu_maxunsat beam decoder on plain H. Exactly sweeps/beamtc_task_runner.py (same config, stop rules,
Simulation_Env, oracle_trace, result.json layout); the lib (feature/beam-prune-stats, .venv-fps) additionally
puts result.json["oracle"]["prune_stats"] (see its BEAM_OPTIONS.md section 5), required here.

  .venv-fps/bin/python sweeps/beamfpw_task_runner.py --manifest sweeps/beamfpw_manifest.csv \\
      --row 1 --results-subdir beam_fpw --target-errors 300 --max-transmissions 10000000000
Needs .venv-fps; NOT `uv run`.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beamtc_task_runner as tc  # noqa: E402


def main():
    if "--results-subdir" not in sys.argv:
        sys.argv += ["--results-subdir", "beam_fpw"]
    tc.main()
    # locate this row's result.json and summarize the first-prune statistics
    args = dict(zip(sys.argv[1::2], sys.argv[2::2]))
    root = Path(args.get("--results-root", str(tc.base.RESULTS_ROOT))) / args["--results-subdir"]
    task_dir = next(root.glob(f"{int(args['--row']):04d}_*"))
    out = json.load(open(task_dir / "result.json"))
    ps = out.get("oracle", {}).get("prune_stats")
    if ps is None:
        raise SystemExit("no oracle prune_stats: wrong lib (need .venv-fps, feature/beam-prune-stats)")
    o = out["oracle"]
    tot = lambda d: d["success"] + d["error"]  # noqa: E731
    lost = tot({c: o["loss_cause_counts"][c]["prune"] for c in ("success", "error")})
    t = out["trials"]
    print(f"  P(correct pruned)={lost / t:.4g} (first prune {tot(ps['prune_loss_first_stage']) / t:.4g}), "
          f"pruned trials={tot(ps['first_prune_trials']) / t:.4g}, peak paths avg="
          f"{tot(ps['peak_active_paths_sum']) / t:.3g} max={ps['peak_active_paths_max']}, "
          f"first-prune chunk effort/trial={tot(ps['first_prune_chunk_effort_sum']) / t:.3g}")


if __name__ == "__main__":
    main()
