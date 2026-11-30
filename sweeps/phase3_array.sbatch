#!/bin/bash
#SBATCH --job-name=asced_phase3
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=06:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# One task per row of sweeps/phase3_manifest.csv (see
# generate_phase3_manifest.py): num_ad_blocks sweep, beam-vs-sequential
# timing/effort/latency comparison, and the quad-split ablation.
#
# Submit with an explicit --array range matching the manifest's row count:
#   sbatch --array=1-120%20 sweeps/phase3_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"

mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

uv run python sweeps/phase3_task_runner.py \
    --manifest sweeps/phase3_manifest.csv --row "${SLURM_ARRAY_TASK_ID}"
