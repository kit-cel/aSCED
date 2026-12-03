#!/bin/bash
#SBATCH --job-name=asced_psfer
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=64G
#SBATCH --time=4-00:00:00
#SBATCH --array=1-38
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# FER confirmation of the new prune scores (sweeps/generate_prunescore_manifest.py -> sweeps/prunescore_manifest.csv):
#    1-16 S1 (bethe_msg + 2 pm_ch, every prune): bw64 fpw64 / bw64 fpw128 / bw16 fpw16 / bw16 fpw64 x SNR 3.0..4.5
#   17-20 S2 (clogit_3) bw64 fpw64; 21-28 G1 (genie first prune) bw64 fpw64 / fpw128; 29-32 GA (genie every prune)
#   bw64 fpw64; 33-36 S3 (clogit, 24 features) bw16 fpw16; 37-38 S1 first prune only, bw64 fpw64, 3.0/3.5 dB
# Plain H, acu_maxunsat esD5K5. Target 300 FE; max_transmissions 1e10 is only a safety cap (>= 200 FE policy).
# Uses .venv-psc (lib channel-code-lib2 feature/prune-scores), NOT `uv run`. Results: RESULTS/prune_scores/NNNN_*.
#   sbatch sweeps/prunescore_array.sbatch
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
.venv-psc/bin/python sweeps/prunescore_task_runner.py \
    --manifest sweeps/prunescore_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir prune_scores --target-errors 300 --max-transmissions 10000000000
