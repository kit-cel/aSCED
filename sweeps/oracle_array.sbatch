#!/bin/bash
#SBATCH --job-name=asced_oracle
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=12:00:00
#SBATCH --array=1-8
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# One task per row of sweeps/oracle_manifest.csv (bw16/bw64 x 4 SNRs).
#   sbatch --array=1-8 sweeps/oracle_array.sbatch
# Uses .venv/bin/python directly: `uv run` would re-sync the venv to the
# pinned channel-code-lib2 and drop the feature-branch build this needs.

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv/bin/python sweeps/oracle_task_runner.py \
    --manifest sweeps/oracle_manifest.csv --row "${SLURM_ARRAY_TASK_ID}"
