#!/bin/bash
#SBATCH --job-name=asced_oracle_pt
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=12:00:00
#SBATCH --array=1-24
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# One task per row of sweeps/oracle_prune_timing_manifest.csv:
# prune_timing=after_chunk x score_policy {channel_llr, total_llr, unsat_checks}
# x beam_width {16, 64} x SNR {2.5, 3.0, 3.5, 4.0} = 24 rows.
# Results: RESULTS/oracle_prune_timing/ (baseline RESULTS/oracle/ untouched).
#   sbatch sweeps/oracle_prune_timing_array.sbatch
# Uses .venv/bin/python directly: `uv run` would re-sync the venv to the
# pinned channel-code-lib2 and drop the feature-branch build this needs.

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv/bin/python sweeps/oracle_task_runner.py \
    --manifest sweeps/oracle_prune_timing_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir oracle_prune_timing
