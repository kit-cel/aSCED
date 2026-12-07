# pylint: disable=invalid-name
"""Runs ONE row of sweeps/beamcap_manifest.csv (sweeps/generate_beamcap_manifest.py): the headline S1 beam with
the concurrent-decoder cap B = max_concurrent_decoders (lib channel-code-lib2 feature/beam-cap, .venv-cap).
pcm H  -> sweeps/prunescore_task_runner.py path (5G, identical config / result.json to RESULTS/prune_scores)
CCSDS* -> sweeps/ccsdsS1_task_runner.py path (identical config / result.json to RESULTS/ccsds_S1)
plus Beam_Search_config.max_concurrent_decoders from the manifest (recorded in result.json["stop_options"]).
result.json["oracle"]["prune_stats"] carries the scored-candidate counters (scored_candidates_post_sum,
scored_candidates_pre_sum, post_prune_stages_sum, pre_prune_stages_sum, pre_prune_candidates_sum; [cls]).

  .venv-cap/bin/python sweeps/beamcap_task_runner.py --manifest sweeps/beamcap_manifest.csv \\
      --row 1 --results-subdir beam_cap --target-errors 300 --max-transmissions 10000000000
NOT `uv run`.
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prunescore_task_runner as ps  # noqa: E402  (installs ps.stop_options as tc.stop_options)
import beamtc_task_runner as tc  # noqa: E402
import ccsdsS1_task_runner as cs  # noqa: E402
import beamfpw_task_runner as fpw  # noqa: E402

_ps_stop_options = ps.stop_options


def stop_options(row):
    d = _ps_stop_options(row)
    d["max_concurrent_decoders"] = int(tc.base.cell(row, "max_concurrent_decoders") or 0)
    return d


ps.stop_options = stop_options  # CCSDS path (ccsdsS1 looks it up at call time)
tc.stop_options = stop_options  # 5G path (beamtc.install looks it up at call time)

if __name__ == "__main__":
    if "--results-subdir" not in sys.argv:
        sys.argv += ["--results-subdir", "beam_cap"]
    args = dict(zip(sys.argv[1::2], sys.argv[2::2]))
    with open(args["--manifest"]) as f:
        row = list(csv.DictReader(f))[int(args["--row"]) - 1]
    if row["pcm"].startswith("CCSDS"):
        cs.main()
    else:
        fpw.main()
