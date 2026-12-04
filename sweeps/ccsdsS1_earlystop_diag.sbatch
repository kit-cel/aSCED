#!/bin/bash
#SBATCH --job-name=ccsdsS1_esdiag
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=1-00:00:00
#SBATCH --array=1-18
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Paired esD5K5 vs tc1 replay (sweeps/ccsdsS1_earlystop_diag.py) for configs A (S1 W0 128) and E (old W0 256)
# of sweeps/ccsdsS1_manifest.csv at every SNR. .venv-psc, NOT `uv run`. Output RESULTS/ccsds_S1/earlystop/.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
ROWS=(1 2 3 4 5 26 27 28 29 21 22 23 24 25 41 42 43 44)
.venv-psc/bin/python sweeps/ccsdsS1_earlystop_diag.py --row "${ROWS[$((SLURM_ARRAY_TASK_ID-1))]}"
