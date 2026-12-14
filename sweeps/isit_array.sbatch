#!/bin/bash
#SBATCH --job-name=isit_abl
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=2-00:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# ISIT ablation / extension of the headline S1 beam (sweeps/generate_isit_manifests.py, runner sweeps/isit_task_runner.py):
#   sbatch --array=1-22 sweeps/isit_array.sbatch sweeps/isit_abl_manifest.csv isit_ablation/raw                       (A)
#   sbatch --array=23-24 sweeps/isit_array.sbatch sweeps/isit_abl_manifest.csv isit_ablation/raw                      (A, v11 genie; job 609032)
#   sbatch --array=25-26 sweeps/isit_array.sbatch sweeps/isit_abl_manifest.csv isit_ablation/raw                      (A, v12 Ye split; job 610093)
#   sbatch --job-name=isit_ext --array=1-15 sweeps/isit_array.sbatch sweeps/isit_ext_manifest.csv isit_extension/raw (B, C, D)
# Target 300 FE; max_transmissions 1e10 is only a safety cap (>= 200 FE policy). 32 threads in every task (the
# per-thread frame streams depend on (seed, thread): same seed + same thread count = paired noise).
# Uses .venv-isit (lib channel-code-lib2 feature/isit-ablation off feature/beam-cap @2961076), NOT `uv run`.
# Then: .venv-isit/bin/python sweeps/isit_abl_collect.py && .venv-isit/bin/python sweeps/isit_ext_collect.py
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
.venv-isit/bin/python sweeps/isit_task_runner.py \
    --manifest "${1}" --row "${SLURM_ARRAY_TASK_ID}" --num-threads "${SLURM_CPUS_PER_TASK}" \
    --results-subdir "${2}" --target-errors "${3:-300}" --max-transmissions 10000000000
