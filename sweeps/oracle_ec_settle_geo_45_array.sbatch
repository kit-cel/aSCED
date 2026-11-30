#!/bin/bash
#SBATCH --job-name=asced_oracle_ec_sg45
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=24:00:00
#SBATCH --array=1-5
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# EC near-future TODO 1 + 2 (lib commit 6477231): one task per row of
# sweeps/oracle_ec_settle_geo_45_manifest.csv. Base = best EC so far (R6, k=1,
# hard decimation, 5 BP it per step, 32 initial it, <=2 retries):
#   uniform c16 (re-run as reference), settle {5,10,20} + c16,
#   geometric (first,growth) {(1,2),(2,1.5),(1,1.3)}, settle10 + geo(2,1.5)
#   (4.5 dB follow-up: reference + the 4 best variants, 5 rows). oracle_trace on.
# Target 300 frame errors; max_transmissions 2e9 is only a safety cap (every
# point must reach >= 200 FE).
# Uses .venv-ec (copy of .venv with the 6477231 build): .venv still holds the
# 8a06a03 build used by the running cross-test.
# Results: RESULTS/oracle_ec_settle_geo/.
#   sbatch sweeps/oracle_ec_settle_geo_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv-ec/bin/python sweeps/oracle_task_runner.py \
    --manifest sweeps/oracle_ec_settle_geo_45_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir oracle_ec_settle_geo --target-errors 300 --max-transmissions 2000000000
