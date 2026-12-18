#!/bin/bash
#SBATCH --job-name=isit_rev_ec256
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=3-00:00:00
#SBATCH --array=1
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# ISIT revision, CCSDS figure: top-up of the EC (S1) point at 4.0 dB on CCSDS (256,128) from 200 FE (job 609669_5,
# RESULTS/isit_ec256/raw/0005_*, seed 2026121540, 1.105e9 frames, 328.8 core-h) to >= 300 FE pooled.
# Manifest sweeps/isit_rev_ccsds_ec_manifest.csv = isit_ec256_manifest row 5 with a NEW seed 2026121750 (independent
# per-thread streams); runner sweeps/isit_ec256_run.py, .venv-isit (same venv / lib as job 609669).
# Target 100 FE (pooled 300); expected ~5.5e8 frames, ~165 core-h (~5-6 h wall at 32 thr); max_transmissions 1e10 =
# safety cap only (~1800 FE expected at the cap). Pooling: sweeps/isit_rev_ccsds_collect.py.
#   sbatch sweeps/isit_rev_ccsds_ec.sbatch
# NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
.venv-isit/bin/python sweeps/isit_ec256_run.py --manifest sweeps/isit_rev_ccsds_ec_manifest.csv \
    --row "${SLURM_ARRAY_TASK_ID}" --num-threads "${SLURM_CPUS_PER_TASK}" \
    --results-subdir isit_revision/ccsds/ec256_topup --target-errors "${1:-100}" --max-transmissions 10000000000
