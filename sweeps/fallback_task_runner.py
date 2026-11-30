# pylint: disable=invalid-name
"""Runs ONE row of sweeps/fallback_manifest.csv: a Simulation_Env run of the
cascade ("fallback") decoder of channel-code-lib2 (Fallback_config, lib
commit on feature/split-score-policy-interfaces after 6477231), or of plain
aSCED-48 as a same-environment CPU/FER reference.

  row_type = fallback: primary = aSCED-48 (fixed_sequential, mpg=16,
      mConverged target 6; sweeps/cross_decoders.build_asced_spec(), H 88x154,
      k=66, punctured 0..21). Only if its output is NOT a codeword of H, the
      secondary = Ziv's explore-then-complete Beam_Search_Decoder on the
      IR-VN-extended PCM H_ext = [[H,0],[C,I22]] (110x176;
      build_ec_spec(oracle_trace=False, ec_override=EC_OVERRIDE): R6, c16
      params + settle 10 + geometric decimation (2, 1.5)) decodes the same
      received LLRs, columns 154..175 fed as punctured (+-NEAR_ZERO, random
      sign = deterministic hash of (punctured_sign_seed, frame LLRs)). A valid
      secondary codeword's first 154 bits are the output; otherwise the
      aSCED-48 output is kept.
  row_type = asced48: plain aSCED-48 (same spec, same Simulation_Env setup).

The simulation uses aSCED-48's k=66, n=154, puncturing 0..21, PCM encoder
(random codewords), bit_comparison_scope "all", seed = manifest seed (one
independent seed per shard). Large points are split over shards (same
snr, shard = 0..num_shards-1, target_errors per shard) and merged by
sweeps/fallback_collect.py.

Outputs in RESULTS/<results-subdir>/<row>_<row_type>_snr<snr>_s<shard>/:
  result.json         fer, errors, trials, wall_seconds, num_threads,
                      cpu_ms_per_frame (= wall*threads/trials), fallback stats,
                      config echo
  stats.json, decoder_stats.json, meta.txt, fallback_primary/, fallback_secondary/  (library auto_save)

Run with .venv-ec/bin/python (holds the Fallback_config build), NOT `uv run`.
  .venv-ec/bin/python sweeps/fallback_task_runner.py --row 1 [--target-errors 20 --num-threads 16]
"""
import argparse
import csv
import json
import os
import socket
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "sweeps"))
os.chdir(REPO_ROOT)

import channel_code_lib2 as ccl  # noqa: E402
from cross_decoders import build_asced_spec, build_ec_spec, sim_from_spec  # noqa: E402

RESULTS_ROOT = REPO_ROOT / "RESULTS"
DEFAULT_SUBDIR = "fallback"
# Best explore-then-complete variant (lib 6477231), merged over cross_decoders.EC_PARAMS.
EC_OVERRIDE = {"ec_settle_iters": 10, "ec_decim_schedule": "geometric", "ec_decim_first_step": 2,
               "ec_decim_growth": 1.5}
ROW_TYPES = ("fallback", "asced48")


def build_fallback(asced=None, ec=None, punctured_sign_seed=0, ec_override=None):
    """(Fallback_config factory, asced spec, ec spec). Each factory call builds fresh stage configs.
    ec_override (dict) is merged over EC_OVERRIDE, e.g. {"ec_explore_rounds": 8, "ec_max_retries": 0}."""
    asced = asced or build_asced_spec()
    ec = ec or build_ec_spec(oracle_trace=False, ec_override={**EC_OVERRIDE, **(ec_override or {})})
    assert asced.H.shape == (88, 154) and ec.H.shape == (110, 176)
    assert (ec.H[:88, :154] == asced.H).all() and not ec.H[:88, 154:].any()

    def mk():
        cfg = ccl.Fallback_config(asced.H, asced.make_config(), ec.H, ec.make_config())
        cfg.punctured_sign_seed = int(punctured_sign_seed)
        return cfg

    return mk, asced, ec


def task_dir_for(results_root, subdir, row_idx, row):
    return (Path(results_root) / subdir
            / f"{row_idx:04d}_{row['row_type']}_snr{float(row['snr']):g}_s{int(row['shard'])}")


def key_for(d, snr):
    return next(k for k in d if abs(float(k) - snr) < 1e-9)


def run(row, out_dir, num_threads, target_errors, max_transmissions, ec_override=None):
    out_dir = Path(out_dir)
    snr = float(row["snr"])
    seed = int(row["seed"])
    row_type = row["row_type"]
    if row_type not in ROW_TYPES:
        raise ValueError(f"unknown row_type {row_type!r}")
    asced = build_asced_spec()
    if row_type == "fallback":
        mk, _, ec = build_fallback(asced=asced, punctured_sign_seed=seed, ec_override=ec_override)
        dec_cfg = mk()
    else:
        ec, dec_cfg = None, asced.make_config()

    sim = sim_from_spec(asced, num_threads, target_errors, max_transmissions, seed=seed)
    sim.auto_save = True
    sim.save_dir = str(out_dir)
    sim.init(asced.make_encoder(), dec_cfg, False)

    t0 = time.time()
    sim.get_error_rates([snr])
    wall = time.time() - t0

    stats = json.load(open(out_dir / "stats.json"))
    k = key_for(stats["trials"], snr)
    errors, trials = int(stats["frame_errors"][k]), int(stats["trials"][k])
    out = dict(row)
    out.update(snr=snr, fer=errors / trials, errors=errors, trials=trials, wall_seconds=wall,
               num_threads=num_threads, frames_per_second=trials / wall,
               cpu_ms_per_frame=1e3 * wall * num_threads / trials, target_errors=target_errors,
               max_transmissions=max_transmissions, hostname=socket.gethostname(),
               slurm_job=os.environ.get("SLURM_JOB_ID"), slurm_array_task=os.environ.get("SLURM_ARRAY_TASK_ID"),
               config=dict(k=asced.k, n=asced.n, puncturing=[int(x) for x in asced.puncturing],
                           bit_comparison_scope="all", encoder="PCM_Encoder_config(H, 66, 154)",
                           primary=dict(tag=asced.tag, **asced.meta)))
    if row_type == "fallback":
        out["config"].update(
            decoder="Fallback_config", punctured_llr_magnitude=dec_cfg.punctured_llr_magnitude,
            punctured_random_sign=dec_cfg.punctured_random_sign, punctured_sign_seed=dec_cfg.punctured_sign_seed,
            secondary=dict(tag=ec.tag, H_shape=list(ec.H.shape), oracle_trace=False,
                           ec_override={**EC_OVERRIDE, **(ec_override or {})},
                           **{kk: v for kk, v in ec.meta.items() if kk != "candidate_rows"}))
    else:
        out["config"]["decoder"] = "Ensemble_config (aSCED-48)"

    dstats_path = out_dir / "decoder_stats.json"
    if dstats_path.exists():
        ds = json.load(open(dstats_path))
        if "fallback" in ds:
            fb = ds["fallback"][key_for(ds["fallback"], snr)]
            out["fallback"] = fb
            if fb["frames"] != trials:
                print(f"  WARNING: fallback frames {fb['frames']} != trials {trials}", flush=True)
            prim = ds.get("fallback_primary_stats", {})
            sec = ds.get("fallback_secondary_stats", {})
            for fld in ("average_ensemble_effort", "average_ensemble_latency"):
                if fld in prim:
                    out["primary_" + fld] = prim[fld][key_for(prim[fld], snr)]
            for fld in ("average_beam_search_effort", "average_beam_search_latency"):
                if fld in sec:
                    out["secondary_" + fld + "_per_triggered_frame"] = sec[fld][key_for(sec[fld], snr)]
            if "explore_complete" in sec:
                out["secondary_explore_complete"] = sec["explore_complete"][key_for(sec["explore_complete"], snr)]
        for fld in ("average_ensemble_effort", "average_ensemble_latency"):
            if fld in ds:
                out[fld] = ds[fld][key_for(ds[fld], snr)]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=str(REPO_ROOT / "sweeps" / "fallback_manifest.csv"))
    ap.add_argument("--row", type=int, required=True, help="1-indexed data row")
    ap.add_argument("--results-root", default=str(RESULTS_ROOT))
    ap.add_argument("--results-subdir", default=DEFAULT_SUBDIR)
    ap.add_argument("--target-errors", type=int, default=None,
                    help="override the manifest's per-row (per-shard) target_errors (smoke tests); the manifest "
                         "holds 300 for unsharded rows and ceil(300/num_shards) per shard")
    ap.add_argument("--max-transmissions", type=int, default=2_000_000_000,
                    help="safety cap only; the error target must stop every point")
    ap.add_argument("--num-threads", type=int, default=None, help="default: $SLURM_CPUS_PER_TASK or 8")
    ap.add_argument("--ec-override", default=None,
                    help='JSON dict merged over EC_OVERRIDE for the secondary stage, '
                         'e.g. \'{"ec_explore_rounds": 8, "ec_max_retries": 0}\'')
    args = ap.parse_args()
    ec_override = json.loads(args.ec_override) if args.ec_override else None

    with open(args.manifest) as f:
        row = list(csv.DictReader(f))[args.row - 1]
    num_threads = args.num_threads or int(os.environ.get("SLURM_CPUS_PER_TASK", 8))
    target_errors = int(args.target_errors if args.target_errors is not None else row["target_errors"])
    task_dir = task_dir_for(args.results_root, args.results_subdir, args.row, row)
    task_dir.mkdir(parents=True, exist_ok=True)
    print(f"Row {args.row}: {row} -> {task_dir} ({num_threads} threads, target {target_errors} FE)", flush=True)
    out = run(row, task_dir, num_threads, target_errors, args.max_transmissions, ec_override=ec_override)
    with open(task_dir / "result.json", "w") as f:
        json.dump(out, f, indent=2)
    flag = "" if out["errors"] >= target_errors else f"  WARNING: <{target_errors} frame errors (cap hit?)"
    fb = out.get("fallback")
    fbs = (f"; fallback triggered {fb['fallback_triggered']} ({fb['fallback_triggered_fraction']:.3g}), "
           f"valid {fb['fallback_valid']}, primary/secondary CPU {fb['primary_cpu_seconds']:.0f}/"
           f"{fb['secondary_cpu_seconds']:.1f} s") if fb else ""
    print(f"  -> FER={out['fer']:.4g} ({out['errors']}/{out['trials']}), wall={out['wall_seconds']:.1f}s, "
          f"{out['frames_per_second']:.0f} frames/s, {out['cpu_ms_per_frame']:.3f} CPU-ms/frame{fbs}{flag}",
          flush=True)


if __name__ == "__main__":
    main()
