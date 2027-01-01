#!/bin/bash
#SBATCH --job-name=isit_wcc
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=40G
#SBATCH --time=04:00:00
#SBATCH --output=sweeps/logs/isit_wcc/%x_%A_%a.out
#SBATCH --error=sweeps/logs/isit_wcc/%x_%A_%a.err
# WCC production (docs/isit/width_round/wcc): one array task = one row of sweeps/isit_wcc_manifest.csv
# (tasks 1-9 Goal A beta / W controls at 3.0 / 3.5 dB; tasks 101-109 Goal B BSD-2048 W 64 configurations at 4.25 dB).
# Resumable per (shard, batch): a failed / timed-out task is resubmitted with the same array index.
# Submit from the tree root that holds sweeps/isit_wcc_* (clean shell), after the verification job:
#   sbatch --dependency=afterok:<verify> --array=1-9 --job-name=isit_wcc_A sweeps/isit_wcc_array.sbatch
#   sbatch --dependency=afterok:<verify> --array=101-109 --job-name=isit_wcc_B sweeps/isit_wcc_array.sbatch
# Lib: channel-code-lib2 feature/isit-transfer-noms @06e3651 overlay build (PYTHONPATH).  NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs/isit_wcc
set +u  # conda (de)activate hooks reference unset variables
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
set -u
export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation/build/noms-cp313/pkg
export PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
PY=/home/pj9034/aSCED/.claude/worktrees/beam_search/.venv-isit/bin/python
"${PY}" sweeps/isit_wcc_run.py --manifest sweeps/isit_wcc_manifest.csv \
    --row "${SLURM_ARRAY_TASK_ID}" --num-threads "${SLURM_CPUS_PER_TASK}"
