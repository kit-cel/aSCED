#!/bin/bash
#SBATCH --job-name=asced_bacross_val
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=4:00:00
#SBATCH --output=sweeps/logs/%x_%j.out
#SBATCH --error=sweeps/logs/%x_%j.err
# sbatch sweeps/bacross_validate.sbatch   (see sweeps/bacross_validate.py)
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
.venv-qb/bin/python sweeps/bacross_validate.py --num-threads "${SLURM_CPUS_PER_TASK}"
