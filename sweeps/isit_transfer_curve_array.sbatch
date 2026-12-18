#!/bin/bash
#SBATCH --job-name=isit_tr_curve
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=12:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# BSD-B CCSDS curves = frozen TEST stage of the transfer study (role "test", fixed beta/T, B in {64,128,256} +
# transfer B256); manifest sweeps/isit_transfer_curve_manifest.csv (sweeps/isit_transfer_generate_curve_manifest.py
# --selection docs/isit/transfer_study/selection.json); outputs RESULTS/isit_transfer/curves.
# Tasks with cpus=8 in the manifest: submit with --cpus-per-task=8.  From the beam_search worktree root:
#   sbatch --array=<32-cpu task ids>%25 sweeps/isit_transfer_curve_array.sbatch
#   sbatch --cpus-per-task=8 --array=<8-cpu task ids> sweeps/isit_transfer_curve_array.sbatch
# Lib: channel-code-lib2 feature/isit-transfer-noms @06e3651 overlay build (PYTHONPATH).  NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs RESULTS/isit_transfer/curves
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation/build/noms-cp313/pkg
export OMP_NUM_THREADS=1
.venv-isit/bin/python sweeps/isit_transfer_curve_run.py --manifest sweeps/isit_transfer_curve_manifest.csv \
    --row "${SLURM_ARRAY_TASK_ID}" --out RESULTS/isit_transfer/curves --num-threads "${SLURM_CPUS_PER_TASK}"
