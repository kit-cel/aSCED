#!/bin/bash
#SBATCH --job-name=asced_alpha
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=4-00:00:00
#SBATCH --array=1-30
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Degree-normalization exponent grid for the recommended 5G EC decoder
# (R8 + TODO 6 gate + settle10/geo2x1.5 + normal_only + extrinsic degree norm
#  |L_ch + E/d^alpha|). alpha in {0, 0.25, 0.75, 1, 1.5} (0.5 is in RESULTS/noir
# and RESULTS/oracle_ec_combo), plain H (rows 1-15) and H_ext (rows 16-30),
# 3.5/4.0/4.5 dB. Rows: sweeps/alpha_manifest.csv.
# Target 300 frame errors; max_transmissions 1e10 is only a safety cap (>= 200 FE policy).
# Uses .venv-comb (lib feature/ec-combined @03f759c). Results: RESULTS/alpha/.
#   sbatch sweeps/alpha_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv-comb/bin/python sweeps/noir_task_runner.py \
    --manifest sweeps/alpha_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir alpha --target-errors 300 --max-transmissions 10000000000
