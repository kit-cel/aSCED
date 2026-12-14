#!/bin/bash
#SBATCH --job-name=isit_ext
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=12:00:00
#SBATCH --output=sweeps/logs/%x_tu_%A_%a.out
#SBATCH --error=sweeps/logs/%x_tu_%A_%a.err
# ISIT low-SNR extension of the effort-triggered union beam (T = 155) + aSCED-48 (X = 200 a priori; 100 / 400
# sensitivity), fresh seed 20261214. One task per row of sweeps/isit_tu_manifest.csv (snr, shard, fixed frame budget).
#   sbatch --array=1-3 sweeps/isit_tu_array.sbatch
# Raw: RESULTS/isit_extension/trig_union/raw/snr<snr>_s<shard>.npz (checkpointed every 10 min; resumable).
# .venv-isit/bin/python directly (NOT `uv run`). Then: .venv-isit/bin/python sweeps/isit_ext_collect.py
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
ROW=$(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" sweeps/isit_tu_manifest.csv)
IFS=, read -r SNR SHARD FRAMES <<< "$ROW"
.venv-isit/bin/python sweeps/isit_trigunion_run.py --snr "$SNR" --shard "$SHARD" --frames "$FRAMES" \
    --num-threads "${SLURM_CPUS_PER_TASK}"
