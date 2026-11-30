# pylint: disable=invalid-name
"""Runs ONE row of sweeps/oracle_manifest.csv: the "oracle trajectory survival"
diagnostic for Beam_Search_Decoder on the IR-VN-extended PCM
(num_ad_blocks=2, asced-48 base code).

Decoder config is the diversity sweep's baseline (iters_per_round=5,
max_iterations=1000, warm_start, MSA 0.75, flooding, early_stopping,
score_policy=channel_llr, clamp_llr=30, target_converged=1, keep_alive off,
max_split_rounds default) with beam_width taken from the manifest, plus
oracle_trace=True and the per-VN type labels (normal / state / IR) from
Codes.build_ir_vn_extended_pcm.vn_type_array. Runs until >=200 frame errors
(max_transmissions is only a safety cap).

With oracle_trace on, the decoder receives the transmitted codeword before
every decode() and records, per trial, whether the "correct trajectory" (the
path whose clamp lineage agrees with the transmitted codeword) survived
splitting/pruning/freezing, and classifies every frame error as
ML_ERROR / FOUND_NOT_SELECTED / PRUNED / SURVIVED_NOT_FOUND. Decoding
decisions are unaffected.

Optional manifest columns (defaults keep the original oracle_manifest.csv
working unchanged): prune_timing ("split_time" | "after_chunk", default
split_time) and score_policy ("channel_llr" | "total_llr" | "unsat_checks",
default channel_llr). --results-subdir picks RESULTS/<subdir>/ (default
"oracle"; the prune-timing sweep uses "oracle_prune_timing").

Explore-then-complete (Ziv's architecture, sweeps/oracle_ec_manifest.csv):
column architecture = "explore_complete" (default "beam") plus split_top_k
(default 1), ec_explore_rounds, ec_chunks, ec_decim_iters, ec_initial_iters,
ec_max_retries, ec_hard_decimation (1/0/true/false); blank -> library
defaults (4, 8, 5, 32, 2, true). beam_width is ignored by that architecture
(no pruning) and may be blank. Completion-stage knobs (same blank -> library
default rule):
  ec_settle_iters (int, default 0 = off): BP iterations on every leaf before
      its first decimation step (a leaf converging there registers its
      codeword and skips decimation; counted in effort/latency).
  ec_decim_schedule ("uniform" | "geometric", default uniform): decimation
      step sizes. uniform = ceil(U0/ec_chunks) VNs per step; geometric = step
      s clamps max(1, round(ec_decim_first_step * ec_decim_growth^s)) VNs
      (capped at the remainder) until every eligible VN is clamped --
      ec_chunks is then ignored.
  ec_decim_first_step (int, default 1, >= 1) and ec_decim_growth (float,
      default 2.0, >= 1.0): the geometric schedule's parameters.
  decimation_policy ("max_abs_llr" | "ir_first" | "normal_only", default
      max_abs_llr; lib >= the ir_first commit, normal_only >= f575a35):
      ir_first decimates the IR VNs (vn_type 2) with |LLR_total| >=
      ec_decim_ir_min_abs_llr first (most reliable first) and fills the rest
      of each step with the other VNs by max |LLR|. normal_only decimates
      ONLY the normal VNs (vn_type 0; the schedule covers exactly the
      unclamped normal VNs) and leaves state/IR VNs to BP.
  ec_decim_ir_min_abs_llr (float, default 6.0): ir_first's IR threshold.
  ec_decim_degree_alpha (float >= 0, default 0 = plain |LLR_total|) and
      ec_decim_degree_norm ("total" | "extrinsic", default total; lib >=
      f575a35): degree-normalized decimation ranking, d_v = column degree:
      total = |LLR_total|/d_v^alpha, extrinsic = |L_ch + (LLR_total -
      L_ch)/d_v^alpha|. The per-degree clamp counters
      (oracle.ec.decim_{clamps,wrong}_until_first_wrong_by_vn_type_degree,
      [cls][type][degree], degree capped at oracle.ec.decim_degree_cap) land
      in result.json["oracle"] like the per-type ones.
  Blank decimation columns are NOT set, so manifests without them also run on
  older library builds. Its extra per-SNR stats
(decoder_stats.json["explore_complete"]) go to result.json["explore_complete"].

Outputs (in RESULTS/<subdir>/<row>_<tag>_snr<snr>/):
  result.json          FER, errors, trials, effort/latency + the aggregated
                       oracle summary (= decoder_stats.json["oracle_trace"][snr])
  decoder_stats.json   written by the library (contains the same summary)
  oracle_trace.json    per-trial records of every frame error (library-written,
                       keyed by SNR, capped at 5000 per SNR)

Requires the channel-code-lib2 build from branch
feature/split-score-policy-interfaces with oracle_trace support. Run with
.venv/bin/python directly, NOT `uv run` (which re-syncs to the pinned
library and drops that build).
"""
import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
os.chdir(REPO_ROOT)

import channel_code_lib2 as ccl
from Codes.build_ir_vn_extended_pcm import build_ir_vn_code, vn_type_array

RESULTS_ROOT = REPO_ROOT / "RESULTS"
DEFAULT_SUBDIR = "oracle"
DEFAULT_PRUNE_TIMING = "split_time"
DEFAULT_SCORE_POLICY = "channel_llr"
TARGET_ERRORS = 200
MAX_TRANSMISSIONS = 20_000_000  # generous: the 200-FE target, not this cap, must stop every point
DSTATS_FIELDS = (
    "average_beam_search_effort", "average_beam_search_latency",
    "average_num_frozen_paths", "frac_converged_with_clamp_override",
    "frac_lineage_clamps_overridden",
)
DEFAULT_ARCHITECTURE = "beam"
DEFAULT_BEAM_WIDTH = 16
# explore_complete knobs: manifest column -> (Beam_Search_config attribute, parser)
EC_INT_COLUMNS = ("split_top_k", "ec_explore_rounds", "ec_chunks", "ec_decim_iters", "ec_initial_iters",
                  "ec_max_retries", "ec_settle_iters", "ec_decim_first_step")
EC_BOOL_COLUMNS = ("ec_hard_decimation",)
EC_FLOAT_COLUMNS = ("ec_decim_growth", "ec_decim_ir_min_abs_llr", "ec_decim_degree_alpha")
EC_STR_COLUMNS = ("ec_decim_schedule", "decimation_policy", "ec_decim_degree_norm")


def read_json(path):
    with open(path) as f:
        return json.load(f)


def key_for(d, snr):
    return next(k for k in d if abs(float(k) - snr) < 1e-9)


def row_policies(row):
    """(prune_timing, score_policy) of a manifest row; blank/missing -> defaults."""
    return ((row.get("prune_timing") or DEFAULT_PRUNE_TIMING).strip(),
            (row.get("score_policy") or DEFAULT_SCORE_POLICY).strip())


def parse_bool(v):
    v = str(v).strip().lower()
    if v in ("1", "true", "yes", "on"):
        return True
    if v in ("0", "false", "no", "off"):
        return False
    raise ValueError(f"not a boolean: {v!r}")


def row_architecture(row):
    """(architecture, {ec config attr: value}) of a manifest row; blank/missing -> defaults."""
    arch = (row.get("architecture") or DEFAULT_ARCHITECTURE).strip()
    ec = {}
    for col in EC_INT_COLUMNS:
        if (row.get(col) or "").strip():
            ec[col] = int(row[col])
    for col in EC_BOOL_COLUMNS:
        if (row.get(col) or "").strip():
            ec[col] = parse_bool(row[col])
    for col in EC_FLOAT_COLUMNS:
        if (row.get(col) or "").strip():
            ec[col] = float(row[col])
    for col in EC_STR_COLUMNS:
        if (row.get(col) or "").strip():
            ec[col] = row[col].strip()
    return arch, ec


def row_beam_width(row):
    return int(row.get("beam_width") or DEFAULT_BEAM_WIDTH)


def make_config(H_ext, beam_width, vn_type, prune_timing=DEFAULT_PRUNE_TIMING,
                score_policy=DEFAULT_SCORE_POLICY, architecture=DEFAULT_ARCHITECTURE, ec=None):
    cfg = ccl.Beam_Search_config(H_ext)
    cfg.early_stopping = True
    cfg.max_iterations = 1000
    cfg.cn_update_type = "msa"
    cfg.scheduling_type = "flooding"
    cfg.norm_factor = 0.75
    cfg.iters_per_round = 5
    cfg.beam_width = int(beam_width)
    cfg.warm_start = True
    cfg.target_converged = 1
    cfg.score_policy = score_policy
    cfg.prune_timing = prune_timing
    cfg.clamp_llr = 30.0
    cfg.keep_alive_after_convergence = False
    cfg.affine_offset = np.zeros(H_ext.shape[0], dtype=int)
    cfg.oracle_trace = True
    cfg.vn_type = vn_type
    cfg.architecture = architecture
    for attr, val in (ec or {}).items():
        setattr(cfg, attr, val)
    return cfg


def run(row, out_dir, target_errors=TARGET_ERRORS, max_transmissions=MAX_TRANSMISSIONS, num_threads=None):
    out_dir = Path(out_dir)
    snr = float(row["snr"])
    result = build_ir_vn_code(num_ad_blocks=2, block_offset=0)
    H_ext, k, n_ext = result["H_ext"], result["k"], result["n_ext"]
    vn_type = vn_type_array(result)

    enc_cfg = ccl.PCM_Encoder_config(H_ext, k, n_ext)
    prune_timing, score_policy = row_policies(row)
    architecture, ec = row_architecture(row)
    beam_width = row_beam_width(row)
    cfg = make_config(H_ext, beam_width, vn_type, prune_timing, score_policy, architecture, ec)

    # "all": frame error = any of the n_ext positions differs (punctured and
    # IR columns included) -- the same comparison the oracle trace uses.
    sim = ccl.Simulation_Env(k, n_ext, "all")
    sim.target_errors = target_errors
    sim.max_transmissions = max_transmissions
    if num_threads is None:
        slurm_cpus = os.environ.get("SLURM_CPUS_PER_TASK")
        num_threads = int(slurm_cpus) if slurm_cpus else 8
    sim.num_threads = num_threads
    sim.auto_save = True
    sim.save_dir = str(out_dir)
    sim.puncturing(result["combined_puncturing"])
    sim.init(enc_cfg, cfg, False)

    t0 = time.time()
    sim.get_error_rates([snr])
    wall = time.time() - t0

    stats = read_json(out_dir / "stats.json")
    key = key_for(stats["trials"], snr)
    out = dict(row)
    out.update(snr=snr, beam_width=beam_width, prune_timing=prune_timing,
               score_policy=score_policy, architecture=architecture, fer=sim.error_rates["FER-SNR"][snr],
               errors=stats["frame_errors"][key], trials=stats["trials"][key], wall_seconds=wall,
               target_errors=target_errors, max_transmissions=max_transmissions, num_threads=num_threads)
    dstats = read_json(out_dir / "decoder_stats.json")
    for field in DSTATS_FIELDS:
        if field in dstats:
            out[field] = dstats[field][key_for(dstats[field], snr)]
    out["oracle"] = dstats["oracle_trace"][key_for(dstats["oracle_trace"], snr)]
    if "explore_complete" in dstats:
        out["explore_complete"] = dstats["explore_complete"][key_for(dstats["explore_complete"], snr)]
        out.update(ec)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--row", type=int, required=True, help="1-indexed data row")
    ap.add_argument("--results-subdir", default=DEFAULT_SUBDIR,
                    help="results go to RESULTS/<subdir>/ (default: oracle)")
    ap.add_argument("--results-root", default=str(RESULTS_ROOT),
                    help="override RESULTS/ (e.g. a scratch dir for smoke tests)")
    ap.add_argument("--target-errors", type=int, default=TARGET_ERRORS)
    ap.add_argument("--max-transmissions", type=int, default=MAX_TRANSMISSIONS,
                    help="safety cap only (default 20M): the target-errors count must stop every point")
    ap.add_argument("--num-threads", type=int, default=None)
    args = ap.parse_args()

    with open(args.manifest) as f:
        row = list(csv.DictReader(f))[args.row - 1]
    snr = float(row["snr"])
    task_dir = Path(args.results_root) / args.results_subdir / f"{args.row:04d}_{row['tag']}_snr{snr:g}"
    task_dir.mkdir(parents=True, exist_ok=True)
    print(f"Row {args.row}: {row}")

    out = run(row, task_dir, target_errors=args.target_errors, max_transmissions=args.max_transmissions,
              num_threads=args.num_threads)
    with open(task_dir / "result.json", "w") as f:
        json.dump(out, f, indent=2)
    flag = "" if out["errors"] >= args.target_errors else f"  WARNING: <{args.target_errors} frame errors"
    print(f"  -> FER={out['fer']:.4g} ({out['errors']}/{out['trials']}), wall={out['wall_seconds']:.1f}s{flag}")
    print(f"  effort={out.get('average_beam_search_effort', float('nan')):.1f} "
          f"latency={out.get('average_beam_search_latency', float('nan')):.1f}")
    print(f"  oracle outcomes: {out['oracle']['outcome_counts']}")
    if "explore_complete" in out:
        e = out["explore_complete"]
        print("  resolved: " + ", ".join(f"{n}={f:.4g}" for n, f in zip(e["stage_names"], e["frac_trials_resolved"])))
        print(f"  avg candidates={e['avg_candidates_per_trial']:.3g}, avg decim steps/leaf="
              f"{e['avg_decim_steps_per_leaf']:.3g}, decim override rate={e['decim_clamp_override_rate']:.3g}")


if __name__ == "__main__":
    main()
