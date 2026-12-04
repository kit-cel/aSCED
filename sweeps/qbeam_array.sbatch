#!/bin/bash
#SBATCH --job-name=asced_qbfer
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=64G
#SBATCH --time=1-00:00:00
#SBATCH --array=1-12
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# FER of the Ye-Wecker-Delfosse beam score (prune_score "qbeam", every prune; arXiv:2512.07057) in the esD5K5
# acu_maxunsat beam decoder (sweeps/generate_qbeam_manifest.py -> sweeps/qbeam_manifest.csv):
#    1-4 bw64 fpw64, 5-8 bw64 fpw128, 9-12 bw64 fpw1024, each x SNR 3.0 / 3.5 / 4.0 / 4.5 dB.
# Plain H. Target 300 FE; max_transmissions 1e10 is only a safety cap (>= 200 FE policy).
# Uses .venv-qb (lib channel-code-lib2 feature/prune-score-qbeam), NOT `uv run`. Results: RESULTS/prune_qbeam/NNNN_*.
#   sbatch sweeps/qbeam_array.sbatch
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
.venv-qb/bin/python sweeps/prunescore_task_runner.py \
    --manifest sweeps/qbeam_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir prune_qbeam --target-errors 300 --max-transmissions 10000000000
