#!/bin/bash
#SBATCH --job-name=osd_ccsds
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=4G
#SBATCH --time=2-00:00:00
#SBATCH --array=1-17
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# OSD reference for CCSDS(128,64) / (256,128) (sweeps/osd/osd.cpp, genie mode, all-zero codeword, BPSK/AWGN,
# Eb/N0 with R = 1/2 = Simulation_Env convention). Data: .venv-psc/bin/python sweeps/osd/export_ccsds.py
# Build: g++ -O3 -mpopcnt -fopenmp -std=c++17 -DOSD_W=4 -o sweeps/osd/osd_w4 sweeps/osd/osd.cpp  (n = 256 needs W=4)
#   CCSDS128 OSD-4 at 3.0..5.0 dB; CCSDS256 OSD-3 at 2.5..4.0 dB (OSD-4 full grid est. ~900 core-h) + OSD-4 at
#   2.5 / 3.0 dB. High-SNR points are split into independent-seed parts whose FE targets sum to 300
#   (pooled by sweeps/ccsdsS1_collect.py). No frame cap.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
#      code      order snr  target part
TASKS=("ccsds128 4 3.0 300 1" "ccsds128 4 3.5 300 1" "ccsds128 4 4.0 300 1"
       "ccsds128 4 4.5 150 1" "ccsds128 4 4.5 150 2"
       "ccsds128 4 5.0 75 1" "ccsds128 4 5.0 75 2" "ccsds128 4 5.0 75 3" "ccsds128 4 5.0 75 4"
       "ccsds256 3 2.5 300 1" "ccsds256 3 3.0 300 1" "ccsds256 3 3.5 300 1" "ccsds256 3 4.0 300 1"
       "ccsds256 4 2.5 300 1" "ccsds256 4 3.0 100 1" "ccsds256 4 3.0 100 2" "ccsds256 4 3.0 100 3")
read -r CODE ORDER SNR TGT PART <<< "${TASKS[$((SLURM_ARRAY_TASK_ID-1))]}"
D=RESULTS/ccsds_S1/osd/${CODE}_osd${ORDER}/snr${SNR}_part${PART}; mkdir -p "$D"
sweeps/osd/osd_w4 --G sweeps/osd/data/${CODE}_G.txt --H sweeps/osd/data/${CODE}_H.txt --order "$ORDER" --snr "$SNR" \
    --target-errors "$TGT" --threads "${SLURM_CPUS_PER_TASK}" --mode genie --seed "$((5000 + SLURM_ARRAY_TASK_ID))" \
    --out "$D/result.json"
