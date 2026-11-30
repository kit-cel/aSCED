#!/bin/bash
#SBATCH --job-name=asced_ccsds128_ec
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=24:00:00
#SBATCH --array=1-18
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Ziv's explore-then-complete ALONE on CCSDS (128,64) (no aSCED, no fallback):
# one task per row of sweeps/ccsds128_ec_manifest.csv = 3 EC settings
# (R6 settle10+geo 2x1.5 with SPA and MSA0.75, R6 16 equal steps SPA)
# x Eb/N0 {2.0, 2.5, 3.0, 3.5, 4.0, 4.5}. No aSCED baseline exists for this code
# yet; EC's initial-BP stage gives the SPA-32 reference.
# Target 300 FE; max_transmissions 2e9 is only a safety cap.
# Uses .venv-ec. Results: RESULTS/ccsds128_ec/.
#   sbatch sweeps/ccsds128_ec_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv-ec/bin/python sweeps/ccsds_ec_task_runner.py \
    --manifest sweeps/ccsds128_ec_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir ccsds128_ec --code 128_64 --target-errors 300 --max-transmissions 2000000000
