#!/bin/bash
#SBATCH --job-name=isit_rounds
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=1-00:00:00
#SBATCH --array=1-2
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Rounds histogram of the headline 5G beam (S1, W 64, W0 128 -> B 256, esD5K5, T 155) at Eb/N0 = 2.8 dB (FER ~1e-3,
# log-linear interpolation of the 2.5 / 3.0 dB headline points; sweeps/isit_rounds_collect.py).
#   task 1: official FER row (sweeps/isit_task_runner.py, sweeps/isit_rounds_manifest.csv row 1, seed 2026121428,
#           >= 300 FE) -> RESULTS/isit_rounds/raw/0001_*/result.json (oracle round_reached success/error, latency_dist)
#   task 2: per-frame run (sweeps/isit_rounds_run.py, fresh frames seed 2026121429, >= 1000 FE): R histogram per class,
#           decoders per round D_t, joint (R, peak) -> RESULTS/isit_rounds/raw/perframe_snr2.8.json
# Then: .venv-isit/bin/python sweeps/isit_rounds_collect.py   (NOT `uv run`)
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
if [ "${SLURM_ARRAY_TASK_ID}" = "1" ]; then
    .venv-isit/bin/python sweeps/isit_task_runner.py \
        --manifest sweeps/isit_rounds_manifest.csv --row 1 --num-threads "${SLURM_CPUS_PER_TASK}" \
        --results-subdir isit_rounds/raw --target-errors 300 --max-transmissions 10000000000
else
    .venv-isit/bin/python sweeps/isit_rounds_run.py --snr 2.8 --target-errors 1000 --seed 2026121429 \
        --threads "${SLURM_CPUS_PER_TASK}" --out RESULTS/isit_rounds/raw/perframe_snr2.8.json
fi
