#!/bin/bash
#SBATCH --job-name=asced_oracle_ec_ke
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=24:00:00
#SBATCH --array=1-12
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# EC TODO 6 (lib feature/ec-keep-exploring @ cb91710): keep exploring after a
# CONVERGED initial BP. One task per row of sweeps/oracle_ec_keepexp_manifest.csv.
# Base = best EC (R6, k=1, hard decimation, 5 BP it/step, 32 initial it,
# <=2 retries, settle 10, geometric 2 x 1.5) with
#   ec_explore_after_initial = never (reference) | always |
#   gated on initial-BP iterations > 6 | > 8   (explore start: channel)
#   x SNR {3.5, 4.0, 4.5} = 12 rows. oracle_trace on (initial-gate histograms in
#   result.json["oracle"]["ec"]["initial_gate"]).
# Target 300 frame errors; max_transmissions 2e9 is only a safety cap (every
# point must reach >= 200 FE).
# Runtime estimate on 32 cores (sim cost of "never" + 12.6 us*thread per extra
# BP iteration, effort and FER ratios from the replay / local timing):
#   never 3.5/4.0/4.5: ~1 / 1 / 5 min
#   gi8   3.5/4.0/4.5: ~3 min / 8 min / 0.5 h   (smoke-tested row 10: 2.1 ms*thread/trial)
#   gi6   3.5/4.0/4.5: ~9 min / 0.6 h / 2.5 h
#   always 3.5/4.0:    ~1.2 h / ~11 h
#   always 4.5 (row 6): ~160 h (5e8 trials x 35 ms*thread) -> NOT in the default
#     24 h array; submit separately with a long --time, or skip it (the replay
#     already shows "always" ~= gi6 in FER at 4.5 dB):
#   sbatch --array=1-5,7-12 sweeps/oracle_ec_keepexp_array.sbatch
#   sbatch --array=6 --time=8-00:00:00 sweeps/oracle_ec_keepexp_array.sbatch   # optional
# Uses .venv-ke (copy of .venv-ec with the feature/ec-keep-exploring build).
# Results: RESULTS/oracle_ec_keepexp/.

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv-ke/bin/python sweeps/oracle_ec_keepexp_task_runner.py \
    --manifest sweeps/oracle_ec_keepexp_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir oracle_ec_keepexp --target-errors 300 --max-transmissions 2000000000
