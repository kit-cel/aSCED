#!/bin/bash
#SBATCH --job-name=asced_beamscan
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=4-00:00:00
#SBATCH --array=1-104
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Beam-width / first-prune-width scan of the beam-search decoder, split_top_k 1, mask all, noir beam config
# (MSA 0.75, 5 it/round, max_iterations 1000). One task per row of sweeps/beamscan_manifest.csv
# (sweeps/generate_beamscan_manifest.py). acu = after_chunk + unsat_checks, std = split_time + channel_llr,
# maxunsat = split_policy max_unsat, minllr = min_abs_llr; fpw = first_prune_width (fpw{bw} = off).
#    1-80  5G H / H_ext x bw {16,32,64,128,256} x fpw {off, 4 bw} x SNR {3.0,3.5,4.0,4.5}, acu maxunsat
#          (bw16 fpw-off rows = RESULTS/beam_rules {H,Hext}_bw16_acu_maxunsat_all, reproducibility check)
#   81-92  CCSDS(128,64)  SNR {3.0,3.5,4.0,4.5} x {std minllr bw16, acu maxunsat bw16, acu maxunsat bw64 fpw256}
#   93-104 CCSDS(256,128) SNR {2.5,3.0,3.5,4.0} x the same 3 configs
# Target 300 frame errors; max_transmissions 1e10 is only a safety cap (>= 200 FE policy).
# Uses .venv-bsr (lib feature/beam-split-rules @5bfd6e1), NOT `uv run`. Results: RESULTS/beam_scan/.
#   sbatch sweeps/beamscan_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv-bsr/bin/python sweeps/beamscan_task_runner.py \
    --manifest sweeps/beamscan_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir beam_scan --target-errors 300 --max-transmissions 10000000000
