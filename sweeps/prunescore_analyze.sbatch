#!/bin/bash
#SBATCH --job-name=asced_psana
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=128G
#SBATCH --time=12:00:00
#SBATCH --output=sweeps/logs/%x_%j.out
#SBATCH --error=sweeps/logs/%x_%j.err
# Offline evaluation of the prune scores on all dumps, learned scores cross-fitted on the pooled dumps
# (sweeps/prunescore_analyze.py --pooled). .venv-psc, NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
.venv-psc/bin/python sweeps/prunescore_analyze.py --pooled \
    --dumps RESULTS/prune_scores/dump_fpw1024_snr3.npz RESULTS/prune_scores/dump_fpw1024_snr3.5.npz \
            RESULTS/prune_scores/dump_fpw1024_snr4.npz RESULTS/prune_scores/dump_bw64_fpw64_all_snr3.npz \
    --out RESULTS/prune_scores/offline_pooled.json ${EXTRA:-}
