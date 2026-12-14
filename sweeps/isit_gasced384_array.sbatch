#!/bin/bash
#SBATCH --job-name=isit_gasced384
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=24G
#SBATCH --time=1-00:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# ISIT reference: BP-gated aSCED-384 (full parallel, ML; = hungry-benz soft_asced_gated asced384_b0: hard aSCED,
# 4 candidate-row blocks x segments [5,6] -> 384 paths, every path and the gate BP NMSA 0.75 flooding max 32 it),
# gates gate8 (ensemble iff BP not converged within 8 it.; the paper's reference gate) and bpfail (iff BP-32 not
# converged) paired on the same frames; stop when gate8 has >= 300 FE (frame cap 1e10). Ungated check sampled
# 1/20000 on BP-correct frames (as hungry-benz bpfirst asced384 rows). Runner sweeps/isit_gasced_run.py, seed 20261213.
#   sbatch --array=1-6 sweeps/isit_gasced384_array.sbatch sweeps/isit_gasced384_manifest.csv
# Estimate (login-1 smoke tests, ~150 us + ~22-27 us per gate8 BP iteration per frame): 2.0-3.0 dB ~5 core-h,
# 3.5 dB ~11, 4.0 dB ~35-70, 4.5 dB ~30-60 core-h (FER-dependent); total ~80-150 core-h, < 4 h wall per task.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
ROW=$(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" "${1}")
IFS=, read -r SPEC SNR <<< "${ROW}"
echo "task ${SLURM_ARRAY_TASK_ID}: spec=${SPEC} snr=${SNR} on $(hostname)"
/home/pj9034/aSCED/.claude/worktrees/hungry-benz-b765c0/.venv/bin/python sweeps/isit_gasced_run.py \
    --spec "${SPEC}" --snr "${SNR}" --target-fe 300 --stop-on gate8 --max-frames 1e10 --max-wall 84600 \
    --check-every 20000 --seed 20261213 --out "RESULTS/isit_baselines/gasced384/asced384_fp/snr${SNR}.json"
