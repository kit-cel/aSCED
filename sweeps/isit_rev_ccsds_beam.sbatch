#!/bin/bash
#SBATCH --job-name=isit_rev_beam
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=64G
#SBATCH --time=2-00:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# ISIT revision, CCSDS figure: beam points (manifest sweeps/isit_rev_ccsds_manifest.csv, runner sweeps/isit_task_runner.py,
# .venv-isit = lib channel-code-lib2 feature/isit-ablation, the same venv / runner as isit_extension rows 14 / 15).
#   row 1   = CCSDS(128,64) B 256 (S1, W0 128 / W 64, T 155) at 2.0 dB = isit_ext_manifest row 14 @ 2.0 dB, seed 2026121720
#             (run locally on login-1, 8 threads -> RESULTS/isit_revision/ccsds/beam/0001_*; resubmit only if needed:
#              sbatch --array=1 --mem=32G sweeps/isit_rev_ccsds_beam.sbatch sweeps/isit_rev_ccsds_manifest.csv isit_revision/ccsds/beam)
#   rows 2-5 = CCSDS(256,128) B 2048 (S1, W0 1024 / W 64, T 155) at 2.5 / 3.0 / 3.5 / 4.0 dB = isit_ext_manifest row 15,
#             accept_max_discrepancy = 5 L_c, seeds 20261217{25,30,35,40}; 64G: row 15 died OOM at 32G (RSS 33.5 GB),
#             the T 1000 run (job 595422) peaked ~39.8 GB.
#   sbatch --array=2-5 sweeps/isit_rev_ccsds_beam.sbatch sweeps/isit_rev_ccsds_manifest.csv isit_revision/ccsds/b2048_t155
# Estimate (from the T 1000 runs, job 595422, 32 thr): 2.5 / 3.0 / 3.5 dB ~5 / 7 / 12 core-h, 4.0 dB ~65-95 core-h
# (~2-3 h wall); total ~90-120 core-h. Target 300 FE; max_transmissions 1e10 = safety cap only (>= 1500 FE expected
# at the cap at every point, so it cannot cut a point below 200 FE). 32 threads (per-thread streams = (seed, thread)).
# NOT `uv run`. Then: .venv-isit/bin/python sweeps/isit_rev_ccsds_collect.py
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
.venv-isit/bin/python sweeps/isit_task_runner.py \
    --manifest "${1}" --row "${SLURM_ARRAY_TASK_ID}" --num-threads "${SLURM_CPUS_PER_TASK}" \
    --results-subdir "${2}" --target-errors "${3:-300}" --max-transmissions 10000000000
