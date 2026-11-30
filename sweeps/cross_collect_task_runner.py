# pylint: disable=invalid-name
"""Runs ONE row of sweeps/cross_collect_manifest.csv: a Simulation_Env run of
one decoder (ec_R6_c16 = Ziv's explore-then-complete, or asced48_tc6 = the
aSCED-48 fixed_sequential mpg16 target-6 ensemble; see sweeps/cross_decoders.py)
at one SNR, until target_errors frame errors, with the library's frame dump
on: every frame error plus a uniform random sample of non-error frames
(probability success_prob, capped at success_max) is written with its
transmitted codeword, exact channel LLRs and decoder output. ec runs with
oracle_trace on, so each dumped ec frame also carries its oracle outcome class.

Outputs in <results-root>/cross_test/collect/<row>_<tag>_snr<snr>_s<shard>/:
  result.json                      FER / errors / trials / wall / throughput / dump counts
  stats.json, FER.json, ...        library auto_save
  frames/frame_dump_snr<snr>.{json,bin}   the frame dump (ccl.load_frame_dump)

Measured throughput: 32 cores (earlier runs) ec_R6_c16 ~140k frames/s at
4.0 dB, ~340k at 4.5 dB; aSCED-48 tc6 ~3.0k frames/s at 4.0 dB. 16 threads
on cluster7 (this smoke test): ec 134k (4.0) / 208k (4.5); aSCED-48 1856 (4.0)
/ 1867 (4.5) frames/s -> aSCED-48 at 4.5 dB needs ~1.1e8 frames for 300
errors = ~10 h on 32 cores unsharded, ~1.3 h per 38-error shard.

Requires the channel-code-lib2 build from feature/split-score-policy-interfaces
with frame dump + decode_batch. Run with .venv/bin/python, NOT `uv run`.
"""
import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "sweeps"))
os.chdir(REPO_ROOT)

import channel_code_lib2 as ccl  # noqa: E402
from cross_decoders import build_spec, sim_from_spec  # noqa: E402

RESULTS_ROOT = REPO_ROOT / "RESULTS"


def task_dir_for(results_root, row_idx, row):
    return (Path(results_root) / "cross_test" / "collect"
            / f"{row_idx:04d}_{row['tag']}_snr{float(row['snr']):g}_s{int(row['shard'])}")


def key_for(d, snr):
    return next(k for k in d if abs(float(k) - snr) < 1e-9)


def run(row, out_dir, num_threads=None, target_errors=None, max_transmissions=None, success_prob=None,
        success_max=None):
    out_dir = Path(out_dir)
    snr = float(row["snr"])
    spec = build_spec(row["tag"])
    if num_threads is None:
        slurm_cpus = os.environ.get("SLURM_CPUS_PER_TASK")
        num_threads = int(slurm_cpus) if slurm_cpus else 8
    target_errors = int(target_errors if target_errors is not None else row["target_errors"])
    max_transmissions = int(max_transmissions if max_transmissions is not None else row["max_transmissions"])
    success_prob = float(success_prob if success_prob is not None else row["success_prob"])
    success_max = int(success_max if success_max is not None else row["success_max"])

    sim = sim_from_spec(spec, num_threads, target_errors, max_transmissions, seed=int(row["seed"]))
    sim.auto_save = True
    sim.save_dir = str(out_dir)
    sim.error_frame_dump_path = str(out_dir / "frames")
    sim.error_frame_dump_max = 1_000_000
    sim.error_frame_dump_success_prob = success_prob
    sim.error_frame_dump_success_max = success_max
    sim.init(spec.make_encoder(), spec.make_config(), False)

    t0 = time.time()
    sim.get_error_rates([snr])
    wall = time.time() - t0

    stats = json.load(open(out_dir / "stats.json"))
    k = key_for(stats["trials"], snr)
    (dump_json,) = sorted((out_dir / "frames").glob("frame_dump_snr*.json"))  # one SNR per task
    header, _ = ccl.load_frame_dump(dump_json)
    out = dict(row)
    out.update(snr=snr, fer=sim.error_rates["FER-SNR"][snr], errors=stats["frame_errors"][k],
               trials=stats["trials"][k], wall_seconds=wall, num_threads=num_threads,
               frames_per_second=stats["trials"][k] / wall, target_errors=target_errors,
               max_transmissions=max_transmissions, success_prob=success_prob, success_max=success_max,
               dump=dict((x, header[x]) for x in ("num_frames", "num_errors", "num_successes",
                                                 "errors_dropped_by_cap", "successes_dropped_by_cap", "L_c",
                                                 "sigma_awgn", "rate")),
               decoder_meta={kk: v for kk, v in spec.meta.items() if kk != "candidate_rows"})
    dstats_path = out_dir / "decoder_stats.json"
    if dstats_path.exists():
        dstats = json.load(open(dstats_path))
        for fld in ("average_ensemble_effort", "average_ensemble_latency", "average_beam_search_effort",
                    "average_beam_search_latency"):
            if fld in dstats:
                out[fld] = dstats[fld][key_for(dstats[fld], snr)]
        if "oracle_trace" in dstats:
            out["oracle_outcome_counts"] = dstats["oracle_trace"][key_for(dstats["oracle_trace"], snr)].get(
                "outcome_counts")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=str(REPO_ROOT / "sweeps" / "cross_collect_manifest.csv"))
    ap.add_argument("--row", type=int, required=True, help="1-indexed data row")
    ap.add_argument("--results-root", default=str(RESULTS_ROOT), help="override RESULTS/ (smoke tests)")
    ap.add_argument("--num-threads", type=int, default=None)
    ap.add_argument("--target-errors", type=int, default=None, help="override the manifest (smoke tests)")
    ap.add_argument("--max-transmissions", type=int, default=None)
    ap.add_argument("--success-prob", type=float, default=None)
    ap.add_argument("--success-max", type=int, default=None)
    args = ap.parse_args()

    with open(args.manifest) as f:
        row = list(csv.DictReader(f))[args.row - 1]
    task_dir = task_dir_for(args.results_root, args.row, row)
    task_dir.mkdir(parents=True, exist_ok=True)
    print(f"Row {args.row}: {row}", flush=True)
    out = run(row, task_dir, num_threads=args.num_threads, target_errors=args.target_errors,
              max_transmissions=args.max_transmissions, success_prob=args.success_prob,
              success_max=args.success_max)
    with open(task_dir / "result.json", "w") as f:
        json.dump(out, f, indent=2)
    flag = "" if out["errors"] >= out["target_errors"] else f"  WARNING: <{out['target_errors']} frame errors"
    print(f"  -> FER={out['fer']:.4g} ({out['errors']}/{out['trials']}), wall={out['wall_seconds']:.1f}s, "
          f"{out['frames_per_second']:.0f} frames/s; dumped {out['dump']['num_errors']} errors + "
          f"{out['dump']['num_successes']} successes{flag}")


if __name__ == "__main__":
    main()
