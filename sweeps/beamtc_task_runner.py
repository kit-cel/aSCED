# pylint: disable=invalid-name
"""Runs ONE row of sweeps/beamtc_manifest.csv (sweeps/generate_beamtc_manifest.py): target_converged /
early-stop rules of the acu_maxunsat beam-search decoder on the 5G aSCED-48 code (H 88x154, H_ext 110x176)
(lib feature/beam-tc-earlystop, see its BEAM_OPTIONS.md "convergence stop rules").

Exactly sweeps/beamscan_task_runner.py's 5G path (beamrules_task_runner.install() + noir_task_runner.run():
same code construction, Simulation_Env, puncturing, oracle_trace, result.json layout), plus these
Beam_Search_config fields from the manifest:
  target_converged            int (stop once this many frozen paths / distinct codewords)
  target_converged_distinct   0/1 (count only distinct frozen codewords)
  stop_extra_rounds           int (0 = off; stop K rounds after the first freeze)
  accept_max_discrepancy      float (< 0 = off; stop when a frozen codeword has channel discrepancy <= value)
result.json additionally: stop_options, average_num_frozen_paths, frac_trials_multiple_(distinct_)frozen.

  .venv-tce/bin/python sweeps/beamtc_task_runner.py --manifest sweeps/beamtc_manifest.csv \\
      --row 1 --results-subdir beam_tc --target-errors 300 --max-transmissions 10000000000
Needs .venv-tce (lib feature/beam-tc-earlystop); NOT `uv run`.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beamrules_task_runner as br  # noqa: E402
import noir_task_runner as base  # noqa: E402  (chdir's to the repo root)

EXTRA_DSTATS = ("frac_trials_multiple_frozen", "frac_trials_multiple_distinct_frozen")


def stop_options(row):
    return dict(target_converged=int(base.cell(row, "target_converged") or 1),
                target_converged_distinct=bool(int(base.cell(row, "target_converged_distinct") or 0)),
                stop_extra_rounds=int(base.cell(row, "stop_extra_rounds") or 0),
                accept_max_discrepancy=float(base.cell(row, "accept_max_discrepancy") or -1.0))


def install(row):
    """br.install() + the stop-rule attributes on top (patches base.make_config)."""
    meta, allowed, code = br.install(row)
    stop = stop_options(row)
    inner = base.make_config

    def make_config(*args, **kw):
        cfg = inner(*args, **kw)
        for attr, val in stop.items():
            setattr(cfg, attr, val)
        return cfg

    make_config._beamrules_orig = inner._beamrules_orig  # pylint: disable=protected-access
    base.make_config = make_config
    return meta, allowed, code, stop


def row_config(row):
    meta, allowed, code, stop = install(row)
    prune_timing, score_policy = base.row_policies(row)
    architecture, ec = base.row_architecture(row)
    cfg = base.make_config(code["H"], base.row_beam_width(row), code["vn_type"], prune_timing, score_policy,
                           architecture, ec)
    return code, cfg, meta, allowed, stop


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--row", type=int, required=True, help="1-indexed data row")
    ap.add_argument("--results-subdir", default="beam_tc")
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
    print(f"Row {a.row}: {row}", flush=True)
    meta, allowed, code, stop = install(row)
    print(f"  beam options: {json.dumps(meta)}  stop: {json.dumps(stop)}", flush=True)
    out = base.run(row, task_dir, target_errors=a.target_errors, max_transmissions=a.max_transmissions,
                   num_threads=a.num_threads)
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
    flag = "" if out["errors"] >= a.target_errors else f"  WARNING: <{a.target_errors} frame errors"
    o = out.get("oracle", {})
    print(f"  -> [{out['pcm']} {out['m']}x{out['n']} k={out['k']}] {row['tag']} FER={out['fer']:.4g} "
          f"({out['errors']}/{out['trials']}), wall={out['wall_seconds']:.1f}s "
          f"effort={out.get('average_beam_search_effort', float('nan')):.2f} "
          f"latency={out.get('average_beam_search_latency', float('nan')):.2f} "
          f"frozen={out.get('average_num_frozen_paths', float('nan')):.3f}{flag}")
    print(f"  oracle outcomes {o.get('outcome_counts')} subcauses {o.get('survived_not_found_subcause_counts')}")
    if out.get("forbidden_splits"):
        raise SystemExit(f"FORBIDDEN SPLITS: {out['forbidden_splits']}")


if __name__ == "__main__":
    main()
