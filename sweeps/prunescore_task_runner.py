# pylint: disable=invalid-name
"""Runs ONE row of sweeps/prunescore_manifest.csv (sweeps/generate_prunescore_manifest.py): the esD5K5
acu_maxunsat beam decoder (plain H) with an alternative prune score / prune genie (lib channel-code-lib2
feature/prune-scores, .venv-psc). Exactly sweeps/beamfpw_task_runner.py (same config, Simulation_Env,
oracle_trace, result.json incl. oracle prune_stats) plus these Beam_Search_config fields from the manifest:
  prune_score          "" (score_policy) or a PRUNE feature name or "linear"
  prune_weights        "name:value;name:value" (linear only; PRUNE feature names, others 0)
  prune_stages         "first" / "all"
  prune_genie          0/1 (oracle: keep the consistent path at the selected prune stages)
result.json["stop_options"] records them.

  .venv-psc/bin/python sweeps/prunescore_task_runner.py --manifest sweeps/prunescore_manifest.csv \\
      --row 1 --results-subdir prune_scores --target-errors 300 --max-transmissions 10000000000
NOT `uv run`.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beamfpw_task_runner as fpw  # noqa: E402
import beamtc_task_runner as tc  # noqa: E402

FEATS = ("unsat", "disc", "total_llr", "pm_tot", "pm_ch", "pm_ext", "ss_minabs", "soft_syn", "ss_v2c", "bethe",
         "bethe_msg", "unsat_pre", "unsat_min", "unsat_it1", "unsat_it2", "unsat_it3", "unsat_it4", "unsat_it5",
         "n_clamps", "n_clamp_agree", "n_clamp_punct", "min_abs", "mean_abs", "n_weak", "num_flips", "hash")


def parse_weights(s):
    w = [0.0] * len(FEATS)
    for item in filter(None, (s or "").split(";")):
        k, v = item.split(":")
        w[FEATS.index(k.strip())] = float(v)
    return w


_orig_stop_options = tc.stop_options


def stop_options(row):
    d = _orig_stop_options(row)
    ps = (tc.base.cell(row, "prune_score") or "").strip()
    if ps:
        d["prune_score"] = ps
        d["prune_score_stages"] = (tc.base.cell(row, "prune_stages") or "first").strip()
        if ps == "linear":
            d["prune_score_weights"] = parse_weights(tc.base.cell(row, "prune_weights"))
    if int(tc.base.cell(row, "prune_genie") or 0):
        d["prune_genie"] = True
        d["prune_score_stages"] = (tc.base.cell(row, "prune_stages") or "first").strip()
    return d


tc.stop_options = stop_options

if __name__ == "__main__":
    if "--results-subdir" not in sys.argv:
        sys.argv += ["--results-subdir", "prune_scores"]
    fpw.main()
