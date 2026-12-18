#!/bin/bash
#SBATCH --job-name=isit_tr_alpha
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=06:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Transfer study: alpha = 1.9 vs 2 on the BG2 (132,66) headline, paired on the fresh "alpha_check" stream
# (sweeps/isit_transfer_alpha_run.py, manifest sweeps/isit_transfer_alpha_manifest.csv: 4 tasks = {3.0, 4.0 dB} x
# {alpha 2, 1.9}).  From the beam_search worktree root:
#   sbatch --dependency=afterok:611384 --array=1-4 sweeps/isit_transfer_alpha_array.sbatch
# Then: .venv-isit/bin/python sweeps/isit_transfer_alpha_collect.py   (needs PYTHONPATH=<overlay pkg>)
# Lib: channel-code-lib2 feature/isit-transfer-noms @06e3651 overlay build (PYTHONPATH).  NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs RESULTS/isit_transfer/alpha_check
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation/build/noms-cp313/pkg
export OMP_NUM_THREADS=1
.venv-isit/bin/python sweeps/isit_transfer_alpha_run.py --manifest sweeps/isit_transfer_alpha_manifest.csv \
    --row "${SLURM_ARRAY_TASK_ID}" --out RESULTS/isit_transfer/alpha_check --num-threads "${SLURM_CPUS_PER_TASK}"
