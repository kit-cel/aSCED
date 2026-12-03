#!/bin/bash
#SBATCH --job-name=asced_calib_fer
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=4-00:00:00
#SBATCH --array=1-12
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# FER validation of calibrated decimation-ranking weights (RESULTS/decim_calibration/) for the
# recommended 5G EC decoder (R8 + TODO 6 gate + settle10/geo2x1.5, explore_start channel).
# Score |a_v L_ch + b_v E|, alpha = 0, decimation_policy max_abs_llr + ec_decim_allowed =
# normal VNs (vn_type 0). Variants: const0.2 (a=1, b=0.2) and calib (weights_{H,H_ext}.npz).
# pcm H (rows 1-6) and H_ext (rows 7-12), 3.5/4.0/4.5 dB. Rows: sweeps/calib_fer_manifest.csv.
# Reference (alpha 0.5 normal_only extrinsic): RESULTS/noir 0006-0008 (H), RESULTS/oracle_ec_combo
# 0014-0016 (H_ext).
# Target 300 frame errors; max_transmissions 1e10 is only a safety cap (>= 200 FE policy).
# Uses .venv-cal (lib feature/decim-calibration @67ae334). Results: RESULTS/calib_fer/.
#   sbatch sweeps/calib_fer_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv-cal/bin/python sweeps/calib_fer_task_runner.py \
    --manifest sweeps/calib_fer_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir calib_fer --target-errors 300 --max-transmissions 10000000000
