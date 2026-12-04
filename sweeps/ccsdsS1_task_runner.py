# pylint: disable=invalid-name
"""Runs ONE row of sweeps/ccsdsS1_manifest.csv (sweeps/generate_ccsdsS1_manifest.py): the S1 prune score and the
esD5K5 early stop of the acu_maxunsat beam decoder on CCSDS(128,64) / CCSDS(256,128) (lib channel-code-lib2
feature/prune-scores @2b0c7a3 + docs 8c49aa0, .venv-psc).

Code / channel / decoder base = sweeps/beamscan_task_runner.py's CCSDS path (rows 0081-0104 of beam_scan: plain
CCSDS H from the alist, G = GF(2) null space, random codewords via G_Encoder_config, no puncturing,
Simulation_Env(k, n, "all"), MSA 0.75, flooding, 5 it/round, max_iterations 1000, warm start, clamp_llr 30,
oracle_trace on, split_policy / beam_initial_iters / first_prune_width from the manifest), plus the
Beam_Search_config fields of sweeps/prunescore_task_runner.stop_options (identical to the 5G prune-score sweep):
  target_converged, target_converged_distinct, stop_extra_rounds, accept_max_discrepancy   (esD5K5)
  prune_score, prune_score_stages, prune_score_weights                                       (S1)
result.json = beamscan layout + stop_options, frac_trials_multiple_(distinct_)frozen and oracle prune_stats.

  .venv-psc/bin/python sweeps/ccsdsS1_task_runner.py --manifest sweeps/ccsdsS1_manifest.csv \\
      --row 1 --results-subdir ccsds_S1 --target-errors 300 --max-transmissions 10000000000
NOT `uv run`.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beamscan_task_runner as bs  # noqa: E402  (chdir's to the repo root)
import beamrules_task_runner as br  # noqa: E402
import prunescore_task_runner as ps  # noqa: E402  (ps.stop_options = esD + prune-score options)

base = bs.base
EXTRA_DSTATS = ("frac_trials_multiple_frozen", "frac_trials_multiple_distinct_frozen")
_orig_row_config = bs.row_config


def row_config(row):
    """beamscan's CCSDS (code, cfg, meta, allowed) + stop / prune-score attributes."""
    if not bs.is_ccsds(row):
        raise ValueError("ccsdsS1 rows must be CCSDS128 / CCSDS256")
    code, cfg, meta, allowed = _orig_row_config(row)
    for attr, val in ps.stop_options(row).items():
        setattr(cfg, attr, val)
    return code, cfg, meta, allowed


bs.row_config = row_config  # run_ccsds() looks it up at call time


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--row", type=int, required=True, help="1-indexed data row")
    ap.add_argument("--results-subdir", default="ccsds_S1")
    ap.add_argument("--results-root", default=str(base.RESULTS_ROOT))
    ap.add_argument("--target-errors", type=int, default=base.TARGET_ERRORS)
    ap.add_argument("--max-transmissions", type=int, default=base.MAX_TRANSMISSIONS)
    ap.add_argument("--num-threads", type=int, default=None)
    a = ap.parse_args()
    with open(a.manifest) as f:
        row = list(csv.DictReader(f))[a.row - 1]
    snr = float(row["snr"])
    task_dir = Path(a.results_root) / a.results_subdir / f"{a.row:04d}_{row['tag']}_snr{snr:g}"
    task_dir.mkdir(parents=True, exist_ok=True)
    stop = ps.stop_options(row)
    print(f"Row {a.row}: {row}\n  stop/prune options: {json.dumps(stop)}", flush=True)
    out, meta, allowed, code = bs.run_ccsds(row, task_dir, a.target_errors, a.max_transmissions, a.num_threads)
    out["beam_options"] = dict(meta, prune_timing=out["prune_timing"], score_policy=out["score_policy"],
                               beam_width=out["beam_width"], split_top_k=int(base.cell(row, "split_top_k") or 1))
    out["stop_options"] = stop
    dstats = base.read_json(task_dir / "decoder_stats.json")
    for field in EXTRA_DSTATS:
        if field in dstats:
            out[field] = dstats[field][base.key_for(dstats[field], snr)]
    out.update(br.split_stats(task_dir, snr, code, allowed))
    with open(task_dir / "result.json", "w") as f:
        json.dump(out, f, indent=2)
    ps_ = out.get("oracle", {}).get("prune_stats")
    if ps_ is None:
        raise SystemExit("no oracle prune_stats: wrong lib (need .venv-psc)")
    tot = lambda d: d["success"] + d["error"]  # noqa: E731
    t = out["trials"]
    flag = "" if out["errors"] >= a.target_errors else f"  WARNING: <{a.target_errors} frame errors"
    print(f"  -> [{out['pcm']} {out['m']}x{out['n']} k={out['k']}] {row['tag']} FER={out['fer']:.4g} "
          f"({out['errors']}/{t}), wall={out['wall_seconds']:.1f}s "
          f"effort={out.get('average_beam_search_effort', float('nan')):.2f} "
          f"latency={out.get('average_beam_search_latency', float('nan')):.2f} "
          f"frozen={out.get('average_num_frozen_paths', float('nan')):.3f}{flag}")
    print(f"  oracle outcomes {out['oracle'].get('outcome_counts')}; first-prune trials="
          f"{tot(ps_['first_prune_trials']) / t:.4g}, peak paths avg={tot(ps_['peak_active_paths_sum']) / t:.3g} "
          f"max={ps_['peak_active_paths_max']}")
    if out.get("forbidden_splits"):
        raise SystemExit(f"FORBIDDEN SPLITS: {out['forbidden_splits']}")


if __name__ == "__main__":
    main()
