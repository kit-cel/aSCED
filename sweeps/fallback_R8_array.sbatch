#!/bin/bash
#SBATCH --job-name=asced_fallback_R8
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=24:00:00
#SBATCH --array=1-22
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Cascade decoder sweep, TODO B follow-up: same as sweeps/fallback_array.sbatch
# (aSCED-48 first, explore-then-complete only if its output is not a codeword)
# but the secondary stage uses R=8 exploration rounds and NO doubling retries
# (ec_explore_rounds 8, ec_max_retries 0; settle 10 + geometric (2, 1.5) kept).
# The replay of all 648 aSCED-48 no-codeword frames (sweeps/fallback_cap_replay.py)
# gave 68/62 fallback failures at 4.0/4.5 dB vs 87/79 for R6 + 2 retries, with a
# lower worst-case EC time (270 vs 430 ms per triggered frame).
# Rows = the fallback rows of sweeps/fallback_manifest.csv with the SAME seeds and
# shards (paired noise vs job 576846): 3.0, 3.5, 4.0 (4 x 75 FE), 4.5 (16 x 19 FE).
# No aSCED-48 reference rows (job 576846 has them).
# Every point must reach >= 200 FE; max_transmissions 2e9 is only a safety cap.
# Uses .venv-ec. Results: RESULTS/fallback_R8/; merge with
#   .venv-ec/bin/python sweeps/fallback_collect.py --results-subdir fallback_R8 --out sweeps/plot_data/fallback_R8_results.json
#   sbatch sweeps/fallback_R8_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv-ec/bin/python sweeps/fallback_task_runner.py \
    --manifest sweeps/fallback_R8_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir fallback_R8 --max-transmissions 2000000000 \
    --ec-override '{"ec_explore_rounds": 8, "ec_max_retries": 0}'
