#!/bin/bash
#SBATCH --job-name=asced_cross_collect
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=24:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# One task per row of sweeps/cross_collect_manifest.csv (11 rows): ec_R6_c16
# and asced48_tc6 at 4.0 / 4.5 dB, >=300 frame errors per point (aSCED-48 at
# 4.5 dB split into 8 independent-seed shards of 38 errors), all failure frames
# + ~2000 uniformly sampled success frames dumped per point.
# Expected wall (32 cores): ec rows 1-5 min; asced48 4.0 dB ~40 min; each
# asced48 4.5 dB shard ~1.2 h. The 24 h limit is a pure safety margin (the
# frame dump is only written when a shard finishes).
#   sbatch --array=1-11 sweeps/cross_collect_array.sbatch
# Results: RESULTS/cross_test/collect/. Then (login node or a 32-core job):
#   .venv/bin/python sweeps/cross_decode.py --num-threads 32
#   .venv/bin/python sweeps/collect_cross_test_results.py
# Uses .venv/bin/python directly: `uv run` would re-sync the venv to the
# pinned channel-code-lib2 and drop the feature-branch build this needs.

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv/bin/python sweeps/cross_collect_task_runner.py \
    --manifest sweeps/cross_collect_manifest.csv --row "${SLURM_ARRAY_TASK_ID}"
