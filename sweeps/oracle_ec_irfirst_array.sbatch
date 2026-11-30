#!/bin/bash
#SBATCH --job-name=asced_oracle_ec_irf
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=24:00:00
#SBATCH --array=1-15
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# IR-first decimation (lib feature/split-score-policy-interfaces, decimation_policy
# "ir_first"): one task per row of sweeps/oracle_ec_irfirst_manifest.csv.
# Base = best EC so far (R6, k=1, hard decimation, 5 BP it per step, 32 initial
# it, <=2 retries, settle 10 + geometric first 2 growth 1.5):
#   reference (max_abs_llr), ir_first with ec_decim_ir_min_abs_llr {4, 6, 8},
#   and ir_first thr 6 on the uniform c16 schedule (settle 0)
#   x SNR {3.5, 4.0, 4.5} = 15 rows. oracle_trace on.
# Target 300 frame errors; max_transmissions 2e9 is only a safety cap (every
# point must reach >= 200 FE).
# Uses .venv-dec (copy of .venv-ec with the ir_first build): .venv-ec still
# holds the 6477231 build used by another running sweep.
# Results: RESULTS/oracle_ec_irfirst/.
#   sbatch sweeps/oracle_ec_irfirst_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv-dec/bin/python sweeps/oracle_task_runner.py \
    --manifest sweeps/oracle_ec_irfirst_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir oracle_ec_irfirst --target-errors 300 --max-transmissions 2000000000
