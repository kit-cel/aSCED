#!/bin/bash
#SBATCH --job-name=isit_wcc_verify
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=40G
#SBATCH --time=01:00:00
#SBATCH --output=sweeps/logs/isit_wcc/%x_%j.out
#SBATCH --error=sweeps/logs/isit_wcc/%x_%j.err
# WCC verification (docs/isit/width_round/wcc): lib overlay, bit identity of the WCC code path against stored Task 1
# TEST batches, beta-only readback diff of the two new controls, BSD-256* 2.0 dB reuse check.
# Exit 1 on any failure -> production arrays submitted with --dependency=afterok:<this job> never start.
# Submit from the tree root that holds sweeps/isit_wcc_* (clean shell):
#   env -i HOME=$HOME PATH=/usr/bin:/bin:/usr/local/bin bash -lc 'cd <root> && sbatch sweeps/isit_wcc_verify.sbatch'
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
"${PY}" sweeps/isit_wcc_verify.py --num-threads "${SLURM_CPUS_PER_TASK}"
