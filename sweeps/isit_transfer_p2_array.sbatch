#!/bin/bash
#SBATCH --job-name=isit_tr_p2
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=12:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Transfer study P2 (joint refinement, search stream, beta/T by replay, ms_offset 0) with the UNCHANGED P1 runner;
# manifest sweeps/isit_transfer_p2_manifest.csv (sweeps/isit_transfer_generate_p2_manifest.py), tasks 201-274;
# outputs into the P1 tree RESULTS/isit_transfer/p1/raw (same frames as P1/P1b -> paired with the transfer runs),
# merged + pairing-checked by sweeps/isit_transfer_p1_collect.py.  From the beam_search worktree root:
#   sbatch --array=201-266%25 sweeps/isit_transfer_p2_array.sbatch                      (CCSDS, 32 cpus)
#   sbatch --cpus-per-task=16 --array=267-274 sweeps/isit_transfer_p2_array.sbatch     (ZC6, 16 cpus)
# Lib: channel-code-lib2 feature/isit-transfer-noms @06e3651 overlay build (PYTHONPATH).  NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs RESULTS/isit_transfer/p1
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation/build/noms-cp313/pkg
export OMP_NUM_THREADS=1
.venv-isit/bin/python sweeps/isit_transfer_p1_run.py --manifest sweeps/isit_transfer_p2_manifest.csv \
    --row "${SLURM_ARRAY_TASK_ID}" --out RESULTS/isit_transfer/p1 --num-threads "${SLURM_CPUS_PER_TASK}"
