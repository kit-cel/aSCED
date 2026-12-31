#!/bin/bash
#SBATCH --job-name=rt2048_testW
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=40G
#SBATCH --time=08:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Task 1 W study -> TEST: bsd2048rtW (frozen RESULTS/sec4c_rt2048/w_selection.json) on the paired TEST batches and on
# the fixed-W extension batches (sweeps/sec4c_rt2048_testw_manifest.csv; tasks 401-... pairedW, 451-... extW).
# Submit from the tree root that holds sweeps/sec4c_rt2048_* (clean shell), e.g.
#   sbatch --array=401-413,451-472%30 sweeps/sec4c_rt2048_testw_array.sbatch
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
"${PY}" sweeps/sec4c_rt2048_testw_run.py --manifest sweeps/sec4c_rt2048_testw_manifest.csv \
    --row "${SLURM_ARRAY_TASK_ID}" --num-threads "${SLURM_CPUS_PER_TASK}"
