#!/bin/bash
#SBATCH --job-name=asced_bcap_equiv
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=0-06:00:00
#SBATCH --array=1-2
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Bit identity of lib feature/beam-cap (.venv-cap) at defaults (max_concurrent_decoders 0) vs its parent
# feature/ec-prune-score (.venv-ecps): sweeps/beamcap_equiv.py (S1 W0 128 2.5 / 3.0 dB, S1 W0 64, old W0 1024, EC).
# Task 1 also runs the capped sanity configs (--cap). NOT `uv run`.
# Compare: .venv-cap/bin/python sweeps/beamcap_equiv.py --compare RESULTS/beam_cap/equiv_ecps.npz RESULTS/beam_cap/equiv_cap.npz
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
case "${SLURM_ARRAY_TASK_ID}" in
  1) .venv-cap/bin/python sweeps/beamcap_equiv.py --out RESULTS/beam_cap/equiv_cap.npz --cap ;;
  2) .venv-ecps/bin/python sweeps/beamcap_equiv.py --out RESULTS/beam_cap/equiv_ecps.npz ;;
esac
