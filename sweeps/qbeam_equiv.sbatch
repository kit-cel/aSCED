#!/bin/bash
#SBATCH --job-name=asced_qbeq
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=12:00:00
#SBATCH --array=1-2
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Bit-identity of lib feature/prune-score-qbeam (.venv-qb) vs feature/prune-scores (.venv-psc):
# sweeps/qbeam_equiv.py, 4 esD5K5 configs x 6000 frames (24k) x {default, dump, S1 linear}. NOT `uv run`.
# Compare afterwards: .venv-qb/bin/python sweeps/qbeam_equiv.py --compare RESULTS/prune_qbeam/equiv_psc.npz RESULTS/prune_qbeam/equiv_qb.npz
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
case "${SLURM_ARRAY_TASK_ID}" in
  1) .venv-psc/bin/python sweeps/qbeam_equiv.py --out RESULTS/prune_qbeam/equiv_psc.npz ;;
  2) .venv-qb/bin/python sweeps/qbeam_equiv.py --out RESULTS/prune_qbeam/equiv_qb.npz ;;
esac
