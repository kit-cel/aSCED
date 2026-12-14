#!/bin/bash
#SBATCH --job-name=isit_zc6
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=2-00:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Z_c = 6 beam-width sweep for the TCOM Fig. 5 scatter (sweeps/generate_isit_zc6_manifest.py, runner
# sweeps/isit_zc6_task_runner.py = isit_task_runner + TCOM Z_c 6 code construction):
#   sbatch --array=1-94 sweeps/isit_zc6_array.sbatch sweeps/isit_zc6_manifest.csv isit_zc6/raw          (job 609034)
#   rows 89-94 (n276 B1024, ~38 GB RSS) were OOM-killed at 32G -> rerun with 64G:
#   sbatch --mem=64G --array=89-94 sweeps/isit_zc6_array.sbatch sweeps/isit_zc6_manifest.csv isit_zc6/raw (job 609133)
# Memory ~ B x threads x n (MaxRSS: n180 B1024 15.6 GB, n276 B512 19 GB).
# Target 300 FE; max_transmissions 1e10 is only a safety cap (>= 200 FE policy). 32 threads in every task.
# Uses .venv-isit (lib channel-code-lib2 feature/isit-ablation @38c9c66), NOT `uv run`.
# Then: .venv-isit/bin/python sweeps/isit_zc6_collect.py
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
.venv-isit/bin/python sweeps/isit_zc6_task_runner.py \
    --manifest "${1}" --row "${SLURM_ARRAY_TASK_ID}" --num-threads "${SLURM_CPUS_PER_TASK}" \
    --results-subdir "${2}" --target-errors "${3:-300}" --max-transmissions 10000000000
