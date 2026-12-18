#!/bin/bash
#SBATCH --job-name=isit_gasced5_384
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=24G
#SBATCH --time=1-00:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# ISIT revision: aSCED-384 (full parallel) with the 5-it gate (BP stops at the gate), fixed lib counters, 3.0-4.5 dB.
# Author 2026-12-18: 200 FE per point (2.0 / 2.5 dB already >= 300 FE in the pilot, asced384_fp_pilot/).
# Shards = independent seeds (manifest sweeps/isit_gasced5_384_manifest.csv), pooled per SNR at collection:
# 3.0 / 3.5 dB 1 x 200 FE, 4.0 dB 2 x 100, 4.5 dB 4 x 50. Est. ~570 core-h (pilot cost x 200 / 8-gate FER).
#   sbatch --array=1-8 sweeps/isit_gasced5_384_array.sbatch sweeps/isit_gasced5_384_manifest.csv
# NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
ROW=$(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" "${1}")
IFS=, read -r SPEC SNR TFE SEED SHARD <<< "${ROW}"
echo "task ${SLURM_ARRAY_TASK_ID}: spec=${SPEC} snr=${SNR} target=${TFE} seed=${SEED} shard=${SHARD} on $(hostname)"
/home/pj9034/aSCED/.claude/worktrees/hungry-benz-b765c0/.venv/bin/python sweeps/isit_gasced5_run.py \
    --spec "${SPEC}" --snr "${SNR}" --gate-it 5 --target-fe "${TFE}" --min-fe "${TFE}" --max-frames 1e11 \
    --max-wall 82800 --seed "${SEED}" \
    --out "RESULTS/isit_revision/gasced5/asced384_fp/snr${SNR}__shard${SHARD}.json"
