# pylint: disable=invalid-name
"""Runs ONE row of sweeps/diversity_manifest.csv: Beam_Search_Decoder on the
IR-VN-extended PCM (num_ad_blocks=2, asced-48 base code), beam_width=16,
iters_per_round=5, max_iterations=1000, warm_start, MSA 0.75, until >=200
frame errors.

Requires the channel-code-lib2 build from branch
feature/split-score-policy-interfaces (score_policy, clamp_llr,
keep_alive_after_convergence, max_split_rounds, clamp-override stats).
Run with .venv/bin/python directly, NOT `uv run` (which re-syncs to the
pinned library and drops that build).

Writes RESULTS/diversity/<row>_<tag>_snr<snr>/result.json.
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
from Codes.build_ir_vn_extended_pcm import build_ir_vn_code

RESULTS_DIR = REPO_ROOT / "RESULTS" / "diversity"
DSTATS_FIELDS = (
    "average_beam_search_effort", "average_beam_search_latency",
    "average_num_frozen_paths", "frac_trials_multiple_frozen", "frac_trials_multiple_distinct_frozen",
    "frac_converged_with_clamp_override", "frac_lineage_clamps_overridden", "avg_lineage_clamps_per_converged",
)


def read_json(path):
    with open(path) as f:
        return json.load(f)


def key_for(d, snr):
    return next(k for k in d if abs(float(k) - snr) < 1e-9)


def run(row, out_dir):
    snr = float(row["snr"])
    result = build_ir_vn_code(num_ad_blocks=2, block_offset=0)
    H_ext, k, n_ext = result["H_ext"], result["k"], result["n_ext"]

    enc_cfg = ccl.PCM_Encoder_config(H_ext, k, n_ext)
    cfg = ccl.Beam_Search_config(H_ext)
    cfg.early_stopping = True
    cfg.max_iterations = 1000
    cfg.cn_update_type = "msa"
    cfg.scheduling_type = "flooding"
    cfg.norm_factor = 0.75
    cfg.iters_per_round = 5
    cfg.beam_width = 16
    cfg.warm_start = True
    cfg.target_converged = int(row["target_converged"])
    cfg.score_policy = row["score_policy"]
    cfg.clamp_llr = float(row["clamp_llr"])
    cfg.keep_alive_after_convergence = bool(int(row["keep_alive"]))
    cfg.max_split_rounds = int(row["max_split_rounds"])
    cfg.affine_offset = np.zeros(H_ext.shape[0], dtype=int)

    sim = ccl.Simulation_Env(k, n_ext, "all")
    sim.target_errors = 200
    sim.max_transmissions = 20_000_000  # generous: the 200-FE target, not this cap, should stop every point
    slurm_cpus = os.environ.get("SLURM_CPUS_PER_TASK")
    sim.num_threads = int(slurm_cpus) if slurm_cpus else 8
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
    out.update(snr=snr, fer=sim.error_rates["FER-SNR"][snr], errors=stats["frame_errors"][key],
               trials=stats["trials"][key], wall_seconds=wall)
    dstats = read_json(out_dir / "decoder_stats.json")
    for field in DSTATS_FIELDS:
        if field in dstats:
            out[field] = dstats[field][key_for(dstats[field], snr)]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--row", type=int, required=True, help="1-indexed data row")
    args = ap.parse_args()

    with open(args.manifest) as f:
        row = list(csv.DictReader(f))[args.row - 1]
    snr = float(row["snr"])
    task_dir = RESULTS_DIR / f"{args.row:04d}_{row['tag']}_snr{snr:g}"
    task_dir.mkdir(parents=True, exist_ok=True)
    print(f"Row {args.row}: {row}")

    out = run(row, task_dir)
    with open(task_dir / "result.json", "w") as f:
        json.dump(out, f, indent=2)
    flag = "" if out["errors"] >= 200 else "  WARNING: <200 frame errors"
    print(f"  -> FER={out['fer']:.4g} ({out['errors']}/{out['trials']}), wall={out['wall_seconds']:.1f}s{flag}")


if __name__ == "__main__":
    main()
