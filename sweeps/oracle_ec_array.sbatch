#!/bin/bash
#SBATCH --job-name=asced_oracle_ec
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=12:00:00
#SBATCH --array=1-16
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# One task per row of sweeps/oracle_ec_manifest.csv: explore-then-complete
# (Ziv's architecture: initial BP 32 it, R unpruned min-|LLR| split rounds
# with k=1 and iters_per_round=5, hard BP-guided decimation of every leaf in
# ec_chunks steps of 5 BP iterations, ML among all codewords found, <=2
# retries) x R {4, 6} x ec_chunks {4, 16} x SNR {2.5, 3.0, 3.5, 4.0} = 16 rows.
# oracle_trace on; target 200 frame errors (max_transmissions 20M is only a
# safety cap).
# Results: RESULTS/oracle_ec/ (baselines RESULTS/oracle{,_prune_timing}/ untouched).
#   sbatch sweeps/oracle_ec_array.sbatch
# Uses .venv/bin/python directly: `uv run` would re-sync the venv to the
# pinned channel-code-lib2 and drop the feature-branch build this needs.

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv/bin/python sweeps/oracle_task_runner.py \
    --manifest sweeps/oracle_ec_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir oracle_ec
