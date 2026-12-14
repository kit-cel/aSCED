#!/bin/bash
#SBATCH --job-name=isit_gasced155
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=16G
#SBATCH --time=0-12:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# ISIT baseline (ii'): BP-gated aSCED-48 with the per-path iteration cap raised 32 -> 155 (= the beam's per-path
# budget T) for every ensemble member AND the gate BP; otherwise identical to isit_gasced (job 607673): same lib /
# modules / ensemble, gates "bpfail" (ensemble iff BP-155 did not converge) and "gate8" (iff BP not converged within
# 8 it.) paired on the same frames, ungated-FER estimate on the same frames, >= 300 FE both gates, frame cap 1e10.
# Runner sweeps/isit_gasced155_run.py (--max-iter 155), seed 20261212 (rule in runner).
#   sbatch --array=1-12 sweeps/isit_gasced155_array.sbatch sweeps/isit_gasced155_manifest.csv
# Estimate (login-1 smoke tests): ~20 core-h total (+-2x); 4.5 dB fp ~8 core-h, every task < 1 h wall on 32 cores.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
ROW=$(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" "${1}")
IFS=, read -r SPEC SNR <<< "${ROW}"
echo "task ${SLURM_ARRAY_TASK_ID}: spec=${SPEC} snr=${SNR} max_iter=155 on $(hostname)"
/home/pj9034/aSCED/.claude/worktrees/hungry-benz-b765c0/.venv/bin/python sweeps/isit_gasced155_run.py \
    --spec "${SPEC}" --snr "${SNR}" --max-iter 155 --target-fe 300 --max-frames 1e10 --max-wall 41400 --seed 20261212
