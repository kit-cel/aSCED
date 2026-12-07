#!/bin/bash
#SBATCH --job-name=asced_trigunion
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=04:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Effort-triggered union (beam S1 W0 128 esD5K5 + aSCED-48 on split frames with beam effort > 100), fresh seed
# 20261207. One task per row of sweeps/trigunion_manifest.csv (snr, shard, fixed frame budget).
#   sbatch --array=1-N sweeps/trigunion_array.sbatch
# Raw: RESULTS/trig_union/raw/snr<snr>_s<shard>.npz (checkpointed every 10 min; a resubmitted task resumes).
# Then: .venv-qb/bin/python sweeps/trigunion_collect.py
# .venv-qb/bin/python directly: `uv run` would re-sync the venv and drop the feature-branch build.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
ROW=$(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" sweeps/trigunion_manifest.csv)
IFS=, read -r SNR SHARD FRAMES <<< "$ROW"
.venv-qb/bin/python sweeps/trigunion_run.py --snr "$SNR" --shard "$SHARD" --frames "$FRAMES" \
    --num-threads "${SLURM_CPUS_PER_TASK}"
