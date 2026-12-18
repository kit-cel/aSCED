#!/bin/bash
#SBATCH --job-name=isit_tr_p1b
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --time=06:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Transfer study P1b: ZC6 (78,60) extension to FER 1e-4 (5.625 ... 6.625 dB, 42 alpha x ms_scale variants, search
# stream, beta=0/T=155 dump + replay) with the UNCHANGED P1 runner; manifest sweeps/isit_transfer_p1b_manifest.csv
# (tasks 101-105; outputs RESULTS/isit_transfer/p1/raw/ZC6_78_60/snr*/ -> picked up by isit_transfer_p1_collect.py).
# 16 cpus: these tasks are frame-generation bound.  From the beam_search worktree root:
#   sbatch --dependency=afterok:611384 --array=101-105 sweeps/isit_transfer_p1b_array.sbatch
# Lib: channel-code-lib2 feature/isit-transfer-noms @06e3651 overlay build (PYTHONPATH).  NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs RESULTS/isit_transfer/p1
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation/build/noms-cp313/pkg
export OMP_NUM_THREADS=1
.venv-isit/bin/python sweeps/isit_transfer_p1_run.py --manifest sweeps/isit_transfer_p1b_manifest.csv \
    --row "${SLURM_ARRAY_TASK_ID}" --out RESULTS/isit_transfer/p1 --num-threads "${SLURM_CPUS_PER_TASK}"
