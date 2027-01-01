#!/bin/bash
#SBATCH --job-name=isit_f2a
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=02:00:00
#SBATCH --output=sweeps/logs/isit_f2a/%x_%A_%a.out
#SBATCH --error=sweeps/logs/isit_f2a/%x_%A_%a.err
# Width round WP F2A: Fig. 2(a) width grid at 3.0 dB (5G BG2 (132,66); S1 / unsat / qbeam / genie x B 32..2048,
# W0 = B/2, W = min(W0, 64)), decode_batch on stream role 5 (paired frames), sweeps/isit_f2a_run.py.
# Manifest sweeps/isit_f2a_manifest.csv (sweeps/isit_f2a_generate_manifest.py); outputs RESULTS/isit_f2a (raw npz:
# never commit).  Resumable per (variant, shard): resubmitting a task skips the finished variants.
# Submit from the mirror tree root (width_round/, which holds sweeps/isit_f2a_*), from a clean shell (<= 12 concurrent):
#   env -i HOME=$HOME PATH=/usr/bin:/bin:/usr/local/bin bash -lc \
#     'cd /home/pj9034/aSCED/.claude/worktrees/sim-orchestrator-6e0478/width_round && sbatch --array=1-24%12 sweeps/isit_f2a_array.sbatch'
# Lib: channel-code-lib2 isit-ablation @06e3651 noms-cp313 overlay (.so md5 26032045...; the runner re-checks commit,
# clean tree and md5).  ISIT modules read-only from the beam_search worktree (ISIT_SWEEPS).  NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs/isit_f2a RESULTS/isit_f2a
set +u  # conda (de)activate hooks reference unset variables
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
set -u
export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation/build/noms-cp313/pkg
export ISIT_SWEEPS=/home/pj9034/aSCED/.claude/worktrees/beam_search/sweeps
export PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
PY=/home/pj9034/aSCED/.claude/worktrees/beam_search/.venv-isit/bin/python
echo "task ${SLURM_ARRAY_TASK_ID} on $(hostname) PYTHONPATH ${PYTHONPATH}"
"${PY}" sweeps/isit_f2a_run.py --manifest "${SLURM_SUBMIT_DIR}/sweeps/isit_f2a_manifest.csv" \
    --row "${SLURM_ARRAY_TASK_ID}" --out "${SLURM_SUBMIT_DIR}/RESULTS/isit_f2a" --num-threads "${SLURM_CPUS_PER_TASK}"
