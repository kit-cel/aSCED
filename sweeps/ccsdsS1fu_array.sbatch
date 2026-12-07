#!/bin/bash
#SBATCH --job-name=asced_cs1fu
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=64G
#SBATCH --time=3-00:00:00
#SBATCH --array=1-12
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# FER follow-up of RESULTS/ccsds_S1 (sweeps/ccsdsS1fu_generate_manifest.py -> sweeps/ccsdsS1fu_manifest.csv).
# Target 300 FE; max_transmissions 1e10 is only a safety cap (>= 200 FE policy).
# .venv-qb (lib feature/prune-score-qbeam @b673d77), NOT `uv run`. Results: RESULTS/ccsds_S1_followup/NNNN_*.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
.venv-qb/bin/python sweeps/ccsdsS1_task_runner.py \
    --manifest sweeps/ccsdsS1fu_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir ccsds_S1_followup --target-errors 300 --max-transmissions 10000000000
