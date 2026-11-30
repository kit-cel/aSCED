#!/bin/bash
#SBATCH --job-name=asced_oracle_ec_combo
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=24:00:00
#SBATCH --array=1-16
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Combination sweep: TODO 6 gate (keep exploring after a converged initial BP if it
# needed > 8 iterations, lib cb91710) + degree-normalized decimation |L_ch + E/d^0.5|
# (lib f575a35) + R=8 exploration rounds. Needs the merged lib branch
# feature/ec-combined (split-score-policy @ f575a35 + ec-keep-exploring @ cb91710).
# All rows: k=1, 16/5/32, <=2 retries, hard decimation, settle 10 + geometric 2x1.5,
# oracle_trace on. One task per row of sweeps/oracle_ec_combo_manifest.csv:
#   R8 + gate                     3.5/4.0/4.5
#   R8 + degree norm              3.5/4.0/4.5
#   R8 + gate + degree norm       3.0/3.5/4.0/4.5   (main combination)
#   R6 + gate + degree norm       3.5/4.0/4.5       (cheaper combination)
#   R8 + gate + normal_only + degree norm 3.5/4.0/4.5
# References already on disk: RESULTS/oracle_ec_R8 (R8), oracle_ec_keepexp (R6 gate),
# oracle_ec_degnorm (R6 degree norm).
# Target 300 frame errors; max_transmissions 2e9 is only a safety cap (>= 200 FE policy).
# Uses .venv-comb (merged build). Results: RESULTS/oracle_ec_combo/.
#   sbatch sweeps/oracle_ec_combo_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv-comb/bin/python sweeps/oracle_ec_keepexp_task_runner.py \
    --manifest sweeps/oracle_ec_combo_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir oracle_ec_combo --target-errors 300 --max-transmissions 2000000000
