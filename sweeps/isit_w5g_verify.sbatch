#!/bin/bash
#SBATCH --job-name=w5g_verify
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=40G
#SBATCH --time=03:00:00
#SBATCH --output=sweeps/logs/isit_w5g/%x_%j.out
#SBATCH --error=sweeps/logs/isit_w5g/%x_%j.err
# W5G (docs/isit/width_round/w5g): verification (library, readback, frame hash chain, bit identity vs the stored
# RESULTS/isit_revision/beam B256 results) + cost pilot on stream w5g_pilot (role 13).  Exit 1 unless verified:
# production arrays are submitted with --dependency=afterok:<this job>.
# Submit from the W5G tree root (mirror tree width_round/ or beam_search), from a clean shell:
#   env -i HOME=$HOME PATH=/usr/bin:/bin:/usr/local/bin bash -lc 'cd <root> && sbatch sweeps/isit_w5g_verify.sbatch'
# Lib: channel-code-lib2 @06e3651 NOMS overlay (PYTHONPATH), asserted in the script.  NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
set +u  # conda (de)activate hooks reference unset variables
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
set -u
export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation/build/noms-cp313/pkg
export PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
PY=/home/pj9034/aSCED/.claude/worktrees/beam_search/.venv-isit/bin/python
"${PY}" "${SLURM_SUBMIT_DIR}/sweeps/isit_w5g_verify.py" --num-threads "${SLURM_CPUS_PER_TASK}"
