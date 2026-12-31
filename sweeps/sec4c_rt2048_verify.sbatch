#!/bin/bash
#SBATCH --job-name=rt2048_verify
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=40G
#SBATCH --time=02:00:00
#SBATCH --output=sweeps/logs/%x_%j.out
#SBATCH --error=sweeps/logs/%x_%j.err
# Task 1 (docs/isit/sec4c_ccsds128/rt2048): self-checking pre-check job (lib, bit identity vs stored bsd2048 batches,
# exact beta/T replay at B 2048 and W 128/256, pairing).  Exit 0 only if all pass -> RESULTS/sec4c_rt2048/verify.
# Submit from the tree root that holds sweeps/sec4c_rt2048_* (mirror tree or beam_search):
#   sbatch sweeps/sec4c_rt2048_verify.sbatch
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
"${PY}" sweeps/sec4c_rt2048_verify.py --num-threads "${SLURM_CPUS_PER_TASK}"
