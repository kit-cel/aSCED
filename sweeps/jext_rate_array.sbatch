#!/bin/bash
#SBATCH --job-name=jext_rate
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=16
#SBATCH --mem=16G
#SBATCH --time=3:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Journal Z4 (docs/isit/journal_extension.html): beta=0/T=155 dumps of the ISIT headline beam on 5G BG2 K 66 at
# R 1/3, 1/2, 2/3 (search + valid streams, >= 450 transfer FE per point and stream), for exact beta/K replay
# and a rate-aware stop threshold beta(R).  sweeps/jext_rate_manifest.csv; estimate ~23 core-h (local smoke).
#   sbatch --array=1-<N> sweeps/jext_rate_array.sbatch
# Lib: channel-code-lib2 feature/isit-transfer-noms @06e3651, overlay build (PYTHONPATH).  NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs RESULTS/jext_rate
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation/build/noms-cp313/pkg
export OMP_NUM_THREADS=1
.venv-isit/bin/python sweeps/jext_rate_dump_run.py --manifest sweeps/jext_rate_manifest.csv \
    --row "${SLURM_ARRAY_TASK_ID}" --out RESULTS/jext_rate --num-threads "${SLURM_CPUS_PER_TASK}"
