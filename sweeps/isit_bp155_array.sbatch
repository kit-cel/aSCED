#!/bin/bash
#SBATCH --job-name=isit_bp155
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=16
#SBATCH --mem=8G
#SBATCH --time=0-06:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# ISIT baseline (i): plain BP (NMSA 0.75 flooding, syndrome early stop) with max 155 iterations (= the beam's per-path
# budget T) and max 32 on the same frames; >= 300 FE per cap, frame cap 1e10 (safety only), exact iteration
# histogram. Runner sweeps/isit_bp155_run.py, one manifest row (code, Eb/N0) per task, seed 20261210 (rule in runner).
#   sbatch --array=1-18 sweeps/isit_bp155_array.sbatch sweeps/isit_bp155_manifest.csv
# Estimate (login-1 smoke tests, 16 threads): every point < 15 min wall; total < 20 core-h.
# Python: .venv-qb (channel-code-lib2 with decode_batch), NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
ROW=$(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" "${1}")
IFS=, read -r CODE SNR <<< "${ROW}"
echo "task ${SLURM_ARRAY_TASK_ID}: code=${CODE} snr=${SNR} on $(hostname)"
.venv-qb/bin/python sweeps/isit_bp155_run.py --code "${CODE}" --snr "${SNR}" --caps 155 32 \
    --target-fe 300 --max-frames 1e10 --max-wall 19800 --threads "${SLURM_CPUS_PER_TASK}" --seed 20261210
