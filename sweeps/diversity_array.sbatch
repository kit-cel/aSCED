#!/bin/bash
#SBATCH --job-name=asced_diversity
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=12:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# One task per row of sweeps/diversity_manifest.csv (generate_diversity_manifest.py).
#   sbatch --array=1-55%20 sweeps/diversity_array.sbatch
# Uses .venv/bin/python directly: `uv run` would re-sync the venv to the
# pinned channel-code-lib2 and drop the feature-branch build this needs.

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv/bin/python sweeps/diversity_task_runner.py \
    --manifest sweeps/diversity_manifest.csv --row "${SLURM_ARRAY_TASK_ID}"
