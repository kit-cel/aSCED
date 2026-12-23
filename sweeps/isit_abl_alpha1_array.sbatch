#!/bin/bash
#SBATCH --job-name=isit_abl_a1
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=02:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# ISIT review 1, task 3: Table I alpha = 1 row = headline BSD-256 with S = bethe_msg + 1 pm_ch (only change), paired
# with the revision headline B256 (role 5 frames, same batches). Manifest sweeps/isit_abl_alpha1_manifest.csv,
# runner sweeps/isit_abl_alpha1_run.py (wrapper of the unchanged sweeps/isit_rev_beam_run.py), outputs
# RESULTS/isit_abl_alpha1 (collect: sweeps/isit_abl_alpha1_collect.py). From the beam_search worktree root:
#   sbatch --array=1-2 sweeps/isit_abl_alpha1_array.sbatch     (main: 3.0 / 4.0 dB, ~4.5 core-h)
#   sbatch --array=3-4 sweeps/isit_abl_alpha1_array.sbatch     (optional extension, both variants, ~13 core-h)
# Lib: channel-code-lib2 isit-ablation @06e3651 noms-cp313 overlay (so md5 26032045...), re-checked by the runner.
# NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs RESULTS/isit_abl_alpha1
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation/build/noms-cp313/pkg
export OMP_NUM_THREADS=1
.venv-isit/bin/python sweeps/isit_abl_alpha1_run.py --manifest sweeps/isit_abl_alpha1_manifest.csv \
    --row "${SLURM_ARRAY_TASK_ID}" --out RESULTS/isit_abl_alpha1 --num-threads "${SLURM_CPUS_PER_TASK}"
