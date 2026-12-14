#!/bin/bash
#SBATCH --job-name=isit_ec256
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=4-00:00:00
#SBATCH --array=1-5
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# ISIT option A on CCSDS (256,128): EC with max_unsat split + S1-pruned exploration (R10, W_e 128) + completion as
# ccsds_combo ec_R8_sg_msa_gi8 (NMSA 0.75). Runner sweeps/isit_ec256_run.py, manifest sweeps/isit_ec256_manifest.csv
# (rows 1-5 = 2.0 / 2.5 / 3.0 / 3.5 / 4.0 dB, fresh seeds 20261215xx), .venv-isit (lib feature/isit-ablation @38c9c66).
# Target 300 FE for rows 1-4; row 4.0 dB targets 200 FE (the hard minimum): 300 FE was estimated at 330-560 core-h
# (> 300 core-h hold threshold), 200 FE at ~220-370 core-h. max_transmissions 1e10 = frame cap.
#   sbatch sweeps/isit_ec256_array.sbatch ; then .venv-isit/bin/python sweeps/isit_ec256_collect.py
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
TGT=300
[ "${SLURM_ARRAY_TASK_ID}" = "5" ] && TGT=200
.venv-isit/bin/python sweeps/isit_ec256_run.py --manifest sweeps/isit_ec256_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --num-threads "${SLURM_CPUS_PER_TASK}" --results-subdir isit_ec256/raw --target-errors "${TGT}" \
    --max-transmissions 10000000000
