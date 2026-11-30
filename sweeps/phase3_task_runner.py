# pylint: disable=invalid-name
"""Runs ONE row of sweeps/phase3_manifest.csv (one (config, snr) task),
dispatched by kind:

  kind=beam       -> our Beam_Search_Decoder on the IR-VN-extended PCM
                     (Codes/build_ir_vn_extended_pcm.py), direct in-process
                     Simulation_Env call (same pattern as
                     beam_search_ir_vn_waterfall.py's run_beam_config).
  kind=sequential -> the EXISTING aSCED-48 ensemble decoder in fixed_sequential
                     mode, via subprocess to the existing, unmodified
                     reproduce_fig3_RL_zc11_asced_5G_LDPC_sequential.py
                     (never reimplemented -- that script IS the established
                     reference implementation).

Each task is its own SLURM array task = its own OS process, so the
thread_local Simulation_Env/TrialContext cross-contamination hazard (see
beam_search_ir_vn_waterfall.py's docstring) does not apply here -- no
in-process subprocess re-spawning needed.

Writes RESULTS/phase3/<row_id>_<tag>_snr<snr>/result.json: a small summary
(fer, errors, trials, wall_seconds, and kind-specific effort/latency fields)
for collect_phase3_results.py to merge later.

Usage: uv run python sweeps/phase3_task_runner.py --manifest sweeps/phase3_manifest.csv --row N
"""
import argparse
import csv
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
os.chdir(REPO_ROOT)

import channel_code_lib2 as ccl
from Codes.build_ir_vn_extended_pcm import build_ir_vn_code

RESULTS_DIR = REPO_ROOT / "RESULTS" / "phase3"


def read_json(path):
    with open(path) as f:
        return json.load(f)


def key_for(d, snr):
    key = f"{snr:g}"
    if key in d:
        return key
    return next(k for k in d if abs(float(k) - snr) < 1e-9)


def run_beam(row, out_dir):
    num_ad_blocks = int(row["num_ad_blocks"])
    beam_width = int(row["beam_width"])
    max_iterations = int(row["max_iterations"])
    target_converged = int(row["target_converged"])
    split_top_k = int(row["split_top_k"])
    snr = float(row["snr"])

    result = build_ir_vn_code(num_ad_blocks=num_ad_blocks, block_offset=0)
    H_ext, k, n_ext = result["H_ext"], result["k"], result["n_ext"]
    combined_punct = result["combined_puncturing"]

    enc_cfg = ccl.PCM_Encoder_config(H_ext, k, n_ext)

    cfg = ccl.Beam_Search_config(H_ext)
    cfg.early_stopping = True
    cfg.max_iterations = max_iterations
    cfg.cn_update_type = "msa"
    cfg.scheduling_type = "flooding"
    cfg.norm_factor = 0.75
    cfg.iters_per_round = 5
    cfg.beam_width = beam_width
    cfg.target_converged = target_converged
    if hasattr(cfg, "split_top_k"):
        cfg.split_top_k = split_top_k
    elif split_top_k != 1:
        raise RuntimeError(
            "Beam_Search_config.split_top_k is not bound yet -- the Phase 3 "
            "C++ implementation agent's work has not landed/been rebuilt in "
            "this environment. Cannot run a split_top_k != 1 row."
        )
    cfg.affine_offset = np.zeros(H_ext.shape[0], dtype=int)

    sim = ccl.Simulation_Env(k, n_ext, "all")
    sim.target_errors = 200
    sim.max_transmissions = 3_000_000
    slurm_cpus = os.environ.get("SLURM_CPUS_PER_TASK")
    sim.num_threads = int(slurm_cpus) if slurm_cpus else 8
    sim.auto_save = True
    sim.save_dir = str(out_dir)
    sim.puncturing(combined_punct)
    sim.init(enc_cfg, cfg, False)

    t0 = time.time()
    sim.get_error_rates([snr])
    wall = time.time() - t0

    fer = sim.error_rates["FER-SNR"][snr]
    stats = read_json(out_dir / "stats.json")
    key = key_for(stats["trials"], snr)
    trials, errors = stats["trials"][key], stats["frame_errors"][key]

    out = {
        "kind": "beam", "group": row["group"], "tag": row["tag"], "snr": snr,
        "num_ad_blocks": num_ad_blocks, "beam_width": beam_width,
        "max_iterations": max_iterations, "target_converged": target_converged,
        "split_top_k": split_top_k,
        "fer": fer, "errors": errors, "trials": trials, "wall_seconds": wall,
    }

    dstats_path = out_dir / "decoder_stats.json"
    if dstats_path.exists():
        dstats = read_json(dstats_path)
        for field in ("average_beam_search_effort", "average_beam_search_latency"):
            if field in dstats:
                k2 = key_for(dstats[field], snr)
                out[field] = dstats[field][k2]
    return out


def run_sequential(row, out_dir):
    members_per_group = int(row["members_per_group"])
    target_num_converged = int(row["target_num_converged"])
    snr = float(row["snr"])
    n_simul = 132  # matches the beam-search side's num_ad_blocks=2 base code (asced-48)

    t0 = time.time()
    subprocess.run(
        [sys.executable, str(REPO_ROOT / "reproduce_fig3_RL_zc11_asced_5G_LDPC_sequential.py"),
         "asced48", str(n_simul), f"{snr}", f"{snr}", "fixed_sequential",
         str(members_per_group), str(target_num_converged)],
        cwd=str(REPO_ROOT), check=True,
    )
    wall = time.time() - t0

    results_dir = REPO_ROOT / f"RESULTS/fig_x_zc11_r4_seq_fixed_sequential_mpg{members_per_group}_n{n_simul}"
    save_dir_name = f"asced48_fixed_sequential_mpg{members_per_group}_target{target_num_converged}"
    candidates = sorted((results_dir / save_dir_name).glob(f"snr_*"))
    matches = [c for c in candidates if abs(float(c.name.split("_", 1)[1]) - snr) < 1e-9]
    if not matches:
        raise RuntimeError(f"Could not find output dir under {results_dir / save_dir_name} for snr={snr}")
    sim_save_dir = matches[0]

    fer_data = read_json(sim_save_dir / "FER.json")
    key = key_for(fer_data, snr)
    fer = fer_data[key]
    stats = read_json(sim_save_dir / "stats.json")
    key2 = key_for(stats["trials"], snr)
    trials, errors = stats["trials"][key2], stats["frame_errors"][key2]

    out = {
        "kind": "sequential", "group": row["group"], "tag": row["tag"], "snr": snr,
        "members_per_group": members_per_group, "target_num_converged": target_num_converged,
        "fer": fer, "errors": errors, "trials": trials, "wall_seconds": wall,
    }
    dstats = read_json(sim_save_dir / "decoder_stats.json")
    for field in ("average_ensemble_effort", "average_ensemble_latency"):
        if field in dstats:
            k2 = key_for(dstats[field], snr)
            out[field] = dstats[field][k2]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--row", type=int, required=True, help="1-indexed data row (1 = first row after header)")
    args = ap.parse_args()

    with open(args.manifest) as f:
        rows = list(csv.DictReader(f))
    row = rows[args.row - 1]

    snr = float(row["snr"])
    task_dir = RESULTS_DIR / f"{args.row:04d}_{row['tag']}_snr{snr:g}"
    task_dir.mkdir(parents=True, exist_ok=True)

    print(f"Row {args.row}: kind={row['kind']} tag={row['tag']} snr={snr}")

    if row["kind"] == "beam":
        out = run_beam(row, task_dir)
    elif row["kind"] == "sequential":
        out = run_sequential(row, task_dir)
    else:
        raise ValueError(f"Unknown kind {row['kind']!r}")

    with open(task_dir / "result.json", "w") as f:
        json.dump(out, f, indent=2)
    print(f"  -> {task_dir / 'result.json'}: FER={out['fer']:.4g} ({out['errors']}/{out['trials']}), wall={out['wall_seconds']:.1f}s")


if __name__ == "__main__":
    main()
