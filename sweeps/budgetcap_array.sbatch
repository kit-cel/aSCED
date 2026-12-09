#!/bin/bash
#SBATCH --job-name=asced_tcap
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=1-00:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# ISIT checks of the headline S1 beam (sweeps/generate_budgetcap_manifest.py, runner sweeps/budgetcap_task_runner.py):
#   sbatch --array=1-4  sweeps/budgetcap_array.sbatch sweeps/peak64_manifest.csv peak64        (Task A: W 32, W0 32)
#   sbatch --array=1-26 sweeps/budgetcap_array.sbatch sweeps/budgetcap_manifest.csv budget_cap (Task B: T 55/105/155)
# Target 300 FE; max_transmissions 1e10 is only a safety cap (>= 200 FE policy).
# Uses .venv-cap (lib channel-code-lib2 feature/beam-cap @2961076), NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
.venv-cap/bin/python sweeps/budgetcap_task_runner.py \
    --manifest "${1}" --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir "${2}" --target-errors "${3:-300}" --max-transmissions 10000000000
