#!/bin/bash
#SBATCH --job-name=asced_ftosd
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=4G
#SBATCH --time=4-00:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# OSD-4 reference (sweeps/osd/osd.cpp, genie mode as sweeps/osd/osd4_array.sbatch) for the rate-matched 5G BG2
# Zc 11 K 66 codes (sweeps/finetune_osd_export.py -> sweeps/osd/data/{r23,r13}_{G,H}_tx.txt). One task per row of
# sweeps/finetune_rates_manifest.csv (code, snr). rate = k / n_tx (default of the binary); all-zero codeword;
# target 300 FE, no frame cap. r13 (n_tx 198 > 192) needs the 4-word build sweeps/osd/osd_w4 (-DOSD_W=4).
#   sbatch --array=1-8 sweeps/finetune_osd_array.sbatch
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
LINE=$(awk -F, -v r="${SLURM_ARRAY_TASK_ID}" 'NR == r + 1' sweeps/finetune_rates_manifest.csv)
CODE=$(echo "${LINE}" | cut -d, -f1); SNR=$(echo "${LINE}" | cut -d, -f2)
BIN=sweeps/osd/osd; [ "${CODE}" = r13 ] && BIN=sweeps/osd/osd_w4
D=RESULTS/rates_5g/osd4/${CODE}_snr${SNR}; mkdir -p "$D" sweeps/logs
echo "task ${SLURM_ARRAY_TASK_ID}: code=${CODE} snr=${SNR} bin=${BIN}"
"${BIN}" --G sweeps/osd/data/${CODE}_G_tx.txt --H sweeps/osd/data/${CODE}_H_tx.txt --order 4 --snr "$SNR" \
    --target-errors 300 --threads "${SLURM_CPUS_PER_TASK}" --mode genie --seed "$((2000 + SLURM_ARRAY_TASK_ID))" \
    --out "$D/result.json"
