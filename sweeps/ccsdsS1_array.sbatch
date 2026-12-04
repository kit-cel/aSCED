#!/bin/bash
#SBATCH --job-name=asced_ccsdsS1
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=64G
#SBATCH --time=3-00:00:00
#SBATCH --array=1-45
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# S1 prune score + esD5K5 early stop on CCSDS (sweeps/generate_ccsdsS1_manifest.py -> sweeps/ccsdsS1_manifest.csv):
#    1-25 CCSDS128 (A S1 W0 128, B S1 W0 64, C old W0 1024, D old W0 128, E old W0 256) x Eb/N0 3.0..5.0
#   26-45 CCSDS256 (same configs) x Eb/N0 2.5..4.0;  all bw64 acu max_unsat esD5K5.
# Target 300 FE; max_transmissions 1e10 is only a safety cap (>= 200 FE policy).
# Uses .venv-psc (lib channel-code-lib2 feature/prune-scores), NOT `uv run`. Results: RESULTS/ccsds_S1/NNNN_*.
#   sbatch sweeps/ccsdsS1_array.sbatch
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
.venv-psc/bin/python sweeps/ccsdsS1_task_runner.py \
    --manifest sweeps/ccsdsS1_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir ccsds_S1 --target-errors 300 --max-transmissions 10000000000
