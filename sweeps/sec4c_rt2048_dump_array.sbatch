#!/bin/bash
#SBATCH --job-name=rt2048_dump
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=40G
#SBATCH --time=08:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Task 1 (docs/isit/sec4c_ccsds128/rt2048): beta=0/T=155 dump runs of BSD-2048 variants (search S1/S2, validation VAL,
# W study WS) -- one manifest row of sweeps/sec4c_rt2048_manifest.csv per array task (task id = array id).
# Outputs RESULTS/sec4c_rt2048/<stage>/raw (compact .npz dumps: never commit).
# Submit from the tree root that holds sweeps/sec4c_rt2048_* (mirror tree or beam_search), e.g.
#   sbatch --array=1-24%30 sweeps/sec4c_rt2048_dump_array.sbatch
# Lib: channel-code-lib2 feature/isit-transfer-noms @06e3651 overlay build (PYTHONPATH).  NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
set +u  # conda (de)activate hooks reference unset variables
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
set -u
export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation/build/noms-cp313/pkg
export PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
PY=/home/pj9034/aSCED/.claude/worktrees/beam_search/.venv-isit/bin/python
"${PY}" sweeps/sec4c_rt2048_dump_run.py --manifest sweeps/sec4c_rt2048_manifest.csv \
    --row "${SLURM_ARRAY_TASK_ID}" --num-threads "${SLURM_CPUS_PER_TASK}"
