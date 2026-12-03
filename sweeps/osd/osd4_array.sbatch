#!/bin/bash
#SBATCH --job-name=osd4_5g
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=4G
#SBATCH --time=2-00:00:00
#SBATCH --array=1-8
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# OSD-4 near-ML reference for the 5G NR BG2 Zc=11 aSCED-48 code (H 88x154, VNs 0..21 punctured,
# k=66, n_tx=132, R=1/2), BPSK/AWGN, Eb/N0 with r = 66/132 (channel_code_lib2 Simulation_Env convention),
# all-zero codeword. One task per Eb/N0 point; target 300 frame errors, no frame cap.
# Build: g++ -O3 -mpopcnt -fopenmp -std=c++17 -o sweeps/osd/osd sweeps/osd/osd.cpp
# Data:  .venv-tce/bin/python sweeps/osd/export_code.py
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
SNRS=(1.0 1.5 2.0 2.5 3.0 3.5 4.0 4.5)
SNR=${SNRS[$((SLURM_ARRAY_TASK_ID-1))]}
D=RESULTS/osd4_5g/snr${SNR}; mkdir -p "$D" sweeps/logs
sweeps/osd/osd --G sweeps/osd/data/G_tx.txt --H sweeps/osd/data/H_tx.txt --order 4 --snr "$SNR" \
    --target-errors 300 --threads "${SLURM_CPUS_PER_TASK}" --mode genie --seed "$((1000 + SLURM_ARRAY_TASK_ID))" \
    --out "$D/result.json"
