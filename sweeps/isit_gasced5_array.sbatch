#!/bin/bash
#SBATCH --job-name=isit_gasced5
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=16G
#SBATCH --time=0-12:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# ISIT revision: 5-it-gated aSCED-48 (full parallel, ML) on 5G BG2 Zc 11. Gate BP NMSA 0.75 flooding STOPS at 5 it.;
# ensemble (48 members, each <= 32 it.) iff BP not converged after 5 it. Effort = iterations actually run (fixed lib
# counter: channel-code-lib2 452b949 + cherry-pick of 387bed1, worktree .claude/worktrees/bpcount-fix, overlay
# build/bpfix-cp312/pkg, put on sys.path by the runner). >= 300 FE per point (frame cap = safety net, never below
# 200 FE). Runner sweeps/isit_gasced5_run.py, fresh seed 20261217.
#   sbatch --array=1-6 sweeps/isit_gasced5_array.sbatch sweeps/isit_gasced5_manifest.csv
# Estimate (login-node smoke tests: 0.12 ms/frame + 13.5-14 ms per gated frame; FER ~ the 8-it-gated run, or up to
# ~2x lower at 4.0-4.5 dB where fewer BP-converged-wrong frames pass a 5-it gate): 2.0-3.5 dB < 1 core-h each,
# 4.0 dB ~3-4, 4.5 dB ~18-35 core-h (1.2e8-2.3e8 frames, 0.5 ms/frame); total ~25-45 core-h, every task < 2 h wall.
# Python: hungry-benz-b765c0 .venv (numpy/galois + modules @7c931f7). NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
ROW=$(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" "${1}")
IFS=, read -r SPEC SNR <<< "${ROW}"
echo "task ${SLURM_ARRAY_TASK_ID}: spec=${SPEC} snr=${SNR} on $(hostname)"
/home/pj9034/aSCED/.claude/worktrees/hungry-benz-b765c0/.venv/bin/python sweeps/isit_gasced5_run.py \
    --spec "${SPEC}" --snr "${SNR}" --gate-it 5 --target-fe 300 --min-fe 200 --max-frames 1e10 --max-wall 41400 \
    --seed 20261217
