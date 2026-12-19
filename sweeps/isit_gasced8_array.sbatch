#!/bin/bash
#SBATCH --job-name=isit_gasced8
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=16G
#SBATCH --time=0-23:30:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# ISIT: 8-it-gated aSCED-48 / aSCED-384 reference with the CORRECTED counter (writing-agent request 12-18, last item).
# Same runner/lib as the 5-it gate (sweeps/isit_gasced5_run.py; channel-code-lib2 452b949 + 387bed1, worktree
# bpcount-fix): the initial BP STOPS at 8 it.; ensemble (members <= 32 it.) iff BP not converged within 8 it.;
# effort = iterations actually run, counted once. Decisions equal the old 8-it-gated runs (RESULTS/isit_baselines/
# gasced*, BP ran to 32 there) frame by frame; only the effort changes. Fresh seeds 20261219xx.
# Estimate from the old gate-8 rates + measured 5-gate cost: aSCED-48 ~5 core-h, aSCED-384 ~45 core-h (x2 margin).
#   sbatch --array=1-13 sweeps/isit_gasced8_array.sbatch sweeps/isit_gasced8_manifest.csv
# NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
ROW=$(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" "${1}")
IFS=, read -r SPEC SNR TFE SEED SHARD <<< "${ROW}"
NAME=${SPEC%%:*}
echo "task ${SLURM_ARRAY_TASK_ID}: spec=${SPEC} snr=${SNR} target=${TFE} seed=${SEED} shard=${SHARD} on $(hostname)"
/home/pj9034/aSCED/.claude/worktrees/hungry-benz-b765c0/.venv/bin/python sweeps/isit_gasced5_run.py \
    --spec "${SPEC}" --snr "${SNR}" --gate-it 8 --target-fe "${TFE}" --min-fe "${TFE}" --max-frames 1e11 \
    --max-wall 82800 --seed "${SEED}" \
    --out "RESULTS/isit_revision/gasced8/${NAME}_fp/snr${SNR}__shard${SHARD}.json"
