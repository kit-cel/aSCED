#!/bin/bash
#SBATCH --job-name=isit_eqfer_asced
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=16G
#SBATCH --time=0-08:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Review 1 Task 6 (abstract claim at equal FER 1e-3): 5-it.-gated aSCED-48 exactly as in Fig. 2 (gate BP NMSA 0.75
# stops at 5 it.; full-parallel ensemble, members <= 32 it., ML among converged; fixed lib counter e756c3e) at
# 3.27 / 3.32 / 3.37 dB, >= 1000 FE per point, fresh seed 20261224.  ~1.1 core-h per point (local smoke).
#   sbatch --array=1-3 sweeps/isit_eqfer_asced_array.sbatch sweeps/isit_eqfer_asced_manifest.csv
# Python: hungry-benz-b765c0 .venv; the runner puts the bpfix-cp312 overlay on sys.path.  NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs RESULTS/isit_review1/eqfer/asced48
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
ROW=$(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" "${1}")
IFS=, read -r SPEC SNR <<< "${ROW}"
echo "task ${SLURM_ARRAY_TASK_ID}: spec=${SPEC} snr=${SNR} on $(hostname)"
/home/pj9034/aSCED/.claude/worktrees/hungry-benz-b765c0/.venv/bin/python sweeps/isit_gasced5_run.py \
    --spec "${SPEC}" --snr "${SNR}" --gate-it 5 --target-fe 1000 --min-fe 1000 --max-frames 1e10 --max-wall 27000 \
    --seed 20261224 --out "RESULTS/isit_review1/eqfer/asced48/snr${SNR}.json"
