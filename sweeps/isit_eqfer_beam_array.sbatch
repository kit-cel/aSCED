#!/bin/bash
#SBATCH --job-name=isit_eqfer_beam
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=4:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Review 1 Task 6 (abstract claim at equal FER 1e-3): headline BSD-256 (W 64, W0 128, T 155, S_2 scoring) on 5G BG2
# (132,66) at 2.73 / 2.78 / 2.83 dB, 1.6e6 frames per point (2 shards), runner sweeps/isit_rev_beam_run.py unchanged
# (stream role 5, fresh frames at these SNRs).  ~1.8 core-h per point (local smoke).  From the beam_search root:
#   sbatch --array=1-6 sweeps/isit_eqfer_beam_array.sbatch
# Lib: channel-code-lib2 isit-ablation @06e3651, noms-cp313 overlay (so md5 26032045...).  NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs RESULTS/isit_review1/eqfer/beam
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation/build/noms-cp313/pkg
export OMP_NUM_THREADS=1
.venv-isit/bin/python sweeps/isit_rev_beam_run.py --manifest sweeps/isit_eqfer_beam_manifest.csv \
    --row "${SLURM_ARRAY_TASK_ID}" --out RESULTS/isit_review1/eqfer/beam --num-threads "${SLURM_CPUS_PER_TASK}"
