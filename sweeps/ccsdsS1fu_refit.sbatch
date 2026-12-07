#!/bin/bash
#SBATCH --job-name=asced_cs1fu_rf
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=8
#SBATCH --mem=240G
#SBATCH --time=12:00:00
#SBATCH --output=sweeps/logs/%x_%j.out
#SBATCH --error=sweeps/logs/%x_%j.err
# Robust refit of S1/S2-form weights on the CCSDS256 dumps (sweeps/ccsdsS1fu_refit.py, .venv-qb; NOT `uv run`).
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
.venv-qb/bin/python sweeps/ccsdsS1fu_refit.py --out RESULTS/ccsds_S1_followup/refit.json
