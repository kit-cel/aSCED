#!/bin/bash
#SBATCH --job-name=asced_ecps
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=3-00:00:00
#SBATCH --array=1-13
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Best explore-then-complete (EC) config with a PRUNED exploration (lib feature/ec-prune-score,
# ec_explore_width). One task per row of sweeps/ecps_manifest.csv (sweeps/generate_ecps_manifest.py):
#    1     ref (R8 unpruned) 3.0 dB             (3.5-4.5 dB: RESULTS/ec_split 0007-0009, not rerun)
#    2-5   R10, width 128, S1                   SNR 3.0 / 3.5 / 4.0 / 4.5
#    6-9   R8,  width 32,  S1                   SNR 3.0 / 3.5 / 4.0 / 4.5
#   10-13  R8,  width 32,  unsat_checks (acu)   SNR 3.0 / 3.5 / 4.0 / 4.5
# Target 300 frame errors; max_transmissions 1e10 is only a safety cap (>= 200 FE policy).
# Uses .venv-ecps (lib channel-code-lib2 feature/ec-prune-score), NOT `uv run`. Results: RESULTS/ec_prune_score/.
#   sbatch sweeps/ecps_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv-ecps/bin/python sweeps/ecps_task_runner.py \
    --manifest sweeps/ecps_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir ec_prune_score --target-errors 300 --max-transmissions 10000000000
