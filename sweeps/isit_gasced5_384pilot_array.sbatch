#!/bin/bash
#SBATCH --job-name=isit_gasced5_384p
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=24G
#SBATCH --time=0-00:40:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# ISIT revision: COST PILOT of 5-it-gated aSCED-384 (full parallel, ML; 384 members, each <= 32 it.), same decoder
# and fixed lib as isit_gasced5_array.sbatch. Each task runs ~180 s wall on 32 cores (~1.6-2 core-h incl. startup) or stops
# earlier at 300 FE (likely at 2.0-2.5 dB), stop = "pilot_wall" otherwise. Purpose: per-frame cost, gate rate and
# gate-triggered ensemble effort per SNR, to size the full aSCED-384 run. Output
# RESULTS/isit_revision/gasced5/asced384_fp_pilot/. Fresh seed 20261218.
#   sbatch --array=1-6 sweeps/isit_gasced5_384pilot_array.sbatch sweeps/isit_gasced5_384pilot_manifest.csv
# Login-node smoke test (3.5 dB): 12,070 ensemble it. per gated frame, 12 us/it. -> 146 ms per gated frame.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
ROW=$(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" "${1}")
IFS=, read -r SPEC SNR <<< "${ROW}"
echo "task ${SLURM_ARRAY_TASK_ID}: spec=${SPEC} snr=${SNR} on $(hostname)"
/home/pj9034/aSCED/.claude/worktrees/hungry-benz-b765c0/.venv/bin/python sweeps/isit_gasced5_run.py \
    --spec "${SPEC}" --snr "${SNR}" --gate-it 5 --target-fe 300 --pilot --max-wall 180 --round-seconds 60 \
    --first-chunk 10 --seed 20261218
