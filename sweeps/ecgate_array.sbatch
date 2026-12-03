#!/bin/bash
#SBATCH --job-name=asced_ecgate
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=4-00:00:00
#SBATCH --array=1-6
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Best explore-then-complete (EC) config with a different acceptance gate for a converged initial BP
# (TODO-3 Check B, RESULTS/reliability_diag/README.md). One task per row of sweeps/ecgate_manifest.csv
# (sweeps/generate_ecgate_manifest.py). Base = ecsplit rows 7-9 (H, R8, settle 10, geometric 2 x 1.5,
# normal_only alpha 0.5 extrinsic, split_policy max_unsat); only the gate changes:
#   1-3 ec_initial_gate norm_discrepancy > 5.5                            SNR 3.5 / 4.0 / 4.5
#   4-6 iterations > 8 OR norm_discrepancy > 6.0 (ec_initial_gate2)        SNR 3.5 / 4.0 / 4.5
# Reference (iterations > 8): RESULTS/ec_split 0007-0009; ML reference RESULTS/osd4_5g.
# Target 300 frame errors; max_transmissions 1e10 is only a safety cap (>= 200 FE policy).
# Uses .venv-ecg (lib channel-code-lib2 feature/ec-initial-gate-or), NOT `uv run`. Results: RESULTS/ec_gate/.
#   sbatch sweeps/ecgate_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv-ecg/bin/python sweeps/ecgate_task_runner.py \
    --manifest sweeps/ecgate_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir ec_gate --target-errors 300 --max-transmissions 10000000000
