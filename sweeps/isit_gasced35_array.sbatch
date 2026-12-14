#!/bin/bash
#SBATCH --job-name=isit_gasced35
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=16G
#SBATCH --time=0-06:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Repeat of the gated aSCED-48 3.5 dB point (job 607673; cap 32, both schedules, both gates) with a fresh seed
# 20261214, >= 300 FE for both gates. The fp point of 607673 (6.03e-4, 372 FE) is ~3 sigma above three other runs.
# Output RESULTS/isit_baselines/gasced_rerun35/<scheme>_<sched>/snr3.5.json (old point kept).
#   sbatch --array=1-2 sweeps/isit_gasced35_array.sbatch sweeps/isit_gasced35_manifest.csv
# Estimate: ~7e5 frames x ~1.2 ms/frame/core ~ 0.3 core-h per task.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
ROW=$(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" "${1}")
IFS=, read -r SPEC SNR <<< "${ROW}"
if [ "${SPEC##*:0:}" = "0" ]; then SCHED=fp; else SCHED=mpg16_tc6; fi
echo "task ${SLURM_ARRAY_TASK_ID}: spec=${SPEC} snr=${SNR} sched=${SCHED} on $(hostname)"
/home/pj9034/aSCED/.claude/worktrees/hungry-benz-b765c0/.venv/bin/python sweeps/isit_gasced_run.py \
    --spec "${SPEC}" --snr "${SNR}" --target-fe 300 --max-frames 1e10 --max-wall 20000 --seed 20261214 \
    --out "RESULTS/isit_baselines/gasced_rerun35/asced48_${SCHED}/snr${SNR}.json"
