#!/bin/bash
#SBATCH --job-name=asced_ccsds_ec
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=24:00:00
#SBATCH --array=1-20
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Ziv's explore-then-complete ALONE on CCSDS (256,128) (no aSCED, no fallback):
# one task per row of sweeps/ccsds_ec_manifest.csv = 4 EC settings
# (R6 settle10+geo 2x1.5 with SPA and MSA0.75, R6 geo 1x2 SPA, R6 16 equal
# steps SPA) x Eb/N0 {2.0, 2.5, 3.0, 3.5, 4.0}. Baselines on disk:
# RESULTS/fig_4_random_cw/{SPA,AED,aSCED17,aSCED31,SCED17} (SPA, 2.0-3.5 dB).
# Target 300 FE; max_transmissions 2e9 is only a safety cap.
# Uses .venv-ec (feature-branch lib). Results: RESULTS/ccsds_ec/.
#   sbatch sweeps/ccsds_ec_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv-ec/bin/python sweeps/ccsds_ec_task_runner.py \
    --manifest sweeps/ccsds_ec_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir ccsds_ec --target-errors 300 --max-transmissions 2000000000
