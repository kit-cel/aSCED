#!/bin/bash
#SBATCH --job-name=asced_fallback
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=24:00:00
#SBATCH --array=1-25
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Cascade decoder sweep (channel-code-lib2 Fallback_config): aSCED-48
# (fixed_sequential, mpg 16, target 6) first; only if its output is not a
# codeword, explore-then-complete (R6 c16 + settle 10 + geometric (2, 1.5),
# oracle_trace off) on the IR-VN-extended PCM. One task per row of
# sweeps/fallback_manifest.csv:
#   rows  1-3   fallback 3.0 / 3.5 / 4.0 dB, 300 FE each
#   rows  4-19  fallback 4.5 dB, 16 shards x 19 FE (= 304 FE), independent seeds
#               (expected FER ~6.8e-7 -> ~2.8e7 frames per shard, ~3-6 h at the
#               1260-2870 frames/s that aSCED-48 reached per 32-cpu task in job 576561)
#   rows 20-22  plain aSCED-48 3.0 / 3.5 / 4.0 dB, 300 FE (same-environment CPU reference)
# Every point must reach >= 200 FE; max_transmissions 2e9 is only a safety cap.
# Per-shard error targets come from the manifest (no --target-errors here).
# Uses .venv-ec (copy of .venv with the Fallback_config build).
# Results: RESULTS/fallback/; merge with
#   .venv-ec/bin/python sweeps/fallback_collect.py  -> sweeps/plot_data/fallback_results.json
#   sbatch sweeps/fallback_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv-ec/bin/python sweeps/fallback_task_runner.py \
    --manifest sweeps/fallback_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir fallback --max-transmissions 2000000000
