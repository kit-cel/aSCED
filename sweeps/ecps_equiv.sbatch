#!/bin/bash
#SBATCH --job-name=asced_ecps_equiv
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=0-04:00:00
#SBATCH --array=1-3
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Bit-identity of lib feature/ec-prune-score (.venv-ecps) at defaults vs its parent feature/prune-score-qbeam
# (.venv-qb) and vs the EC reference build feature/beam-split-rules (.venv-bsr): sweeps/ecps_equiv.py, best EC
# config x {3.0, 3.5, 4.0} dB x 8000 frames (24k) + S1 beam 8000 frames (not on bsr). NOT `uv run`.
# Compare: .venv-ecps/bin/python sweeps/ecps_equiv.py --compare RESULTS/ec_prune_score/equiv_qb.npz RESULTS/ec_prune_score/equiv_ecps.npz
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
case "${SLURM_ARRAY_TASK_ID}" in
  1) .venv-ecps/bin/python sweeps/ecps_equiv.py --out RESULTS/ec_prune_score/equiv_ecps.npz ;;
  2) .venv-qb/bin/python sweeps/ecps_equiv.py --out RESULTS/ec_prune_score/equiv_qb.npz ;;
  3) .venv-bsr/bin/python sweeps/ecps_equiv.py --out RESULTS/ec_prune_score/equiv_bsr.npz ;;
esac
