#!/bin/bash
#SBATCH --job-name=asced_irblk
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=4-00:00:00
#SBATCH --array=1-88
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Which / how many IR-VN candidate blocks help explore-then-complete on the 5G code?
# H (88x154) + chosen Zc=11 blocks of the 34 shortened-BG2 extension blocks, each row with
# its own degree-1 punctured IR VN (sweeps/irblocks_task_runner.py; blocks 0;1 == H_ext).
# Two decoders: ecR8gi8 (R8 + gate, any VN may be clamped) and normonly (R8 + gate + normal
# VNs only + extrinsic degree norm a=0.5: IR VNs only act as exploration splits).
#   rows  1-20  first 1/4/8/16/34 blocks x 2 decoders x 3.5/4.0 dB, 300 FE
#   rows 21-88  each single block 0..33 x 2 decoders at 3.5 dB, 600 FE (which block helps)
# 0 blocks (plain H) and blocks 0-1: RESULTS/noir, RESULTS/oracle_ec_combo.
# max_transmissions 1e10 is only a safety cap (>= 200 FE policy).
# Uses .venv-comb (lib feature/ec-combined @03f759c). Results: RESULTS/irblocks/.
#   sbatch sweeps/irblocks_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv-comb/bin/python sweeps/irblocks_task_runner.py \
    --manifest sweeps/irblocks_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir irblocks --target-errors 300 --max-transmissions 10000000000
