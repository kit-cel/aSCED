#!/bin/bash
#SBATCH --job-name=w5g
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=40G
#SBATCH --time=12:00:00
#SBATCH --output=sweeps/logs/isit_w5g/%x_%A_%a.out
#SBATCH --error=sweeps/logs/isit_w5g/%x_%A_%a.err
# W5G (docs/isit/width_round/w5g): 5G width study production runs, one task = one manifest row
# (sweeps/isit_w5g_manifest.csv: snr, variant(s), batch range of stream "revision" = role 5).
# Resumable per (variant, batch range): a resubmitted task skips finished outputs; same seeds / batches.
# Submit from the W5G tree root (mirror tree width_round/ or beam_search), from a clean shell, after the verify job:
#   env -i HOME=$HOME PATH=/usr/bin:/bin:/usr/local/bin bash -lc \
#     'cd <root> && sbatch --dependency=afterok:<verify job> --array=<rows>%30 sweeps/isit_w5g_array.sbatch'
# Lib: channel-code-lib2 @06e3651 NOMS overlay (PYTHONPATH), asserted by the runner.  NOT `uv run`.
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
"${PY}" "${SLURM_SUBMIT_DIR}/sweeps/isit_w5g_run.py" --manifest "${SLURM_SUBMIT_DIR}/sweeps/isit_w5g_manifest.csv" \
    --row "${SLURM_ARRAY_TASK_ID}" --num-threads "${SLURM_CPUS_PER_TASK}"
