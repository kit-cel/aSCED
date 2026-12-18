#!/bin/bash
#SBATCH --job-name=isit_tr_p1
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=12:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Transfer study P1 (docs/isit/transfer_study/): one-factor search on the SEARCH stream, beta x T by exact replay
# of one beta=0/T=155 dump per variant (sweeps/isit_transfer_generate_p1_manifest.py -> isit_transfer_p1_manifest.csv,
# 75 tasks: CCSDS one task per (code, snr, variant), ZC6 one task per snr with 42 variants).
#   sbatch --dependency=afterok:<P0 job> --array=1-75%25 sweeps/isit_transfer_p1_array.sbatch
# Outputs RESULTS/isit_transfer/p1/{raw,tasks} (compact .npz dumps: never commit).
# Then: .venv-isit/bin/python sweeps/isit_transfer_p1_collect.py
# Lib: channel-code-lib2 feature/isit-transfer-noms @06e3651, overlay build (PYTHONPATH).  NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs RESULTS/isit_transfer/p1
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation/build/noms-cp313/pkg
export OMP_NUM_THREADS=1
.venv-isit/bin/python sweeps/isit_transfer_p1_run.py --manifest sweeps/isit_transfer_p1_manifest.csv \
    --row "${SLURM_ARRAY_TASK_ID}" --out RESULTS/isit_transfer/p1 --num-threads "${SLURM_CPUS_PER_TASK}"
