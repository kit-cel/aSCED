#!/bin/bash
#SBATCH --job-name=isit_rev_nmsa
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=16
#SBATCH --mem=8G
#SBATCH --time=0-01:00:00
#SBATCH --output=sweeps/logs/%x_%j.out
#SBATCH --error=sweeps/logs/%x_%j.err
# ISIT revision, CCSDS figure: NMSA-155 (and NMSA-32, same frames) on CCSDS (128,64) at 2.0 dB, exactly as
# sweeps/isit_bp155_array.sbatch (runner sweeps/isit_bp155_run.py, seed 20261210 + the runner's per-(code, snr, batch)
# seed rule -> a stream distinct from every other point), .venv-qb. Output RESULTS/isit_revision/ccsds/nmsa155/.
# Already run locally on login-1 (8 threads, ~1 s); this script is only for reproduction:
#   sbatch sweeps/isit_rev_ccsds_nmsa.sbatch
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
.venv-qb/bin/python sweeps/isit_bp155_run.py --code ccsds_128 --snr 2.0 --caps 155 32 \
    --target-fe 300 --max-frames 1e10 --max-wall 19800 --threads "${SLURM_CPUS_PER_TASK}" --seed 20261210 \
    --out RESULTS/isit_revision/ccsds/nmsa155/ccsds_128_snr2.00.json
