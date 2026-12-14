#!/bin/bash
#SBATCH --job-name=isit_gasced
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=16G
#SBATCH --time=0-12:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# ISIT baseline (ii): BP-gated aSCED-48 on 5G BG2 Zc 11, FER >= 300 FE (both gates) + effort + per-frame effort
# histograms. Gates evaluated paired on the same frames: "bpfail" (ensemble iff BP-32 did not converge = the [GATED]
# BP-fail row 36.8/11.4/5.14/3.64) and "gate8" (ensemble iff BP not converged within 8 it. = the [GATED] 8-it row).
# Specs: asced48:0:0:0 = full-parallel 48 paths, ML (the [GATED] ensemble); asced48:0:16:6 = fixed_sequential
# mpg 16, tc 6 (the [REF] aSCED-48 schedule). Runner sweeps/isit_gasced_run.py, seed 20261210 (rule in runner).
#   sbatch --array=1-12 sweeps/isit_gasced_array.sbatch sweeps/isit_gasced_manifest.csv
# Python: the hungry-benz-b765c0 worktree .venv (channel-code-lib2 @452b949, the build that produced [GATED]),
# modules soft_asced_hamming / soft_asced_mpg_pilot imported from that worktree @7c931f7. NOT `uv run`.
# Estimate (login-1 smoke tests): 4.5 dB ~1e8 frames x 170 us/frame/core ~ 5 core-h per spec, other SNRs < 1 core-h
# each; total ~ 12-15 core-h, every task < 1 h wall.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
ROW=$(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" "${1}")
IFS=, read -r SPEC SNR <<< "${ROW}"
echo "task ${SLURM_ARRAY_TASK_ID}: spec=${SPEC} snr=${SNR} on $(hostname)"
/home/pj9034/aSCED/.claude/worktrees/hungry-benz-b765c0/.venv/bin/python sweeps/isit_gasced_run.py \
    --spec "${SPEC}" --snr "${SNR}" --target-fe 300 --max-frames 1e10 --max-wall 41400 --seed 20261210
