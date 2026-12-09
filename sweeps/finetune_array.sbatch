#!/bin/bash
#SBATCH --job-name=asced_ft
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=3-00:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# ISIT fine-tuning of the headline S1 beam (sweeps/generate_finetune_manifest.py):
#   sbatch --array=1-16  sweeps/finetune_array.sbatch sweeps/finetune_manifest.csv finetune_chunk   (Part 1, chunk I)
#   sbatch --array=17-24 sweeps/finetune_array.sbatch sweeps/finetune_manifest.csv rates_5g         (Part 2, rates)
#   sbatch --array=1-11  sweeps/finetune_array.sbatch sweeps/finetune_pilot_manifest.csv rates_5g/pilot 50   (rows 12-13: target 100; row 5 (4.0 dB) cancelled, superseded)
# Target 300 FE (pilot: 3rd arg); max_transmissions 1e10 is only a safety cap (>= 200 FE policy).
# Uses .venv-cap (lib channel-code-lib2 feature/beam-cap @2961076), NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
.venv-cap/bin/python sweeps/finetune_task_runner.py \
    --manifest "${1}" --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir "${2}" --target-errors "${3:-300}" --max-transmissions 10000000000
