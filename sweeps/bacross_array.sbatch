#!/bin/bash
#SBATCH --job-name=asced_bacross
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=48:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Beam (S1 W0 128 esD5K5) <-> aSCED-48 shared-noise cross-test, one task per row of
# sweeps/bacross_manifest.csv (snr, shard, per-shard error target of every combination).
#   sbatch --array=1-8 sweeps/bacross_array.sbatch
# Raw: RESULTS/beam_asced_cross/raw/snr<snr>_s<shard>.npz (checkpointed every 10 min; a resubmitted task
# resumes). Then: .venv-qb/bin/python sweeps/bacross_collect.py
# .venv-qb/bin/python directly: `uv run` would re-sync the venv and drop the feature-branch build.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
ROW=$(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" sweeps/bacross_manifest.csv)
IFS=, read -r SNR SHARD TGT <<< "$ROW"
.venv-qb/bin/python sweeps/bacross_run.py --snr "$SNR" --shard "$SHARD" --target-errors "$TGT" \
    --num-threads "${SLURM_CPUS_PER_TASK}"
