#!/bin/bash
#SBATCH --job-name=isit_osd256
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=4G
#SBATCH --time=2-00:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# OSD reference for the ISIT CCSDS (256,128) plot (2.0-4.0 dB). Same binary / code files / mode as the [CS1] runs
# (sweeps/osd/osd_ccsds_array.sbatch: sweeps/osd/osd_w4 = osd.cpp built with -DOSD_W=4, genie mode, all-zero
# codeword, BPSK/AWGN, Eb/N0 with R = 1/2). Existing (RESULTS/ccsds_S1/osd/, reused by sweeps/isit_osd256_collect.py):
#   OSD-3 2.5 / 3.0 / 3.5 / 4.0 dB, OSD-4 2.5 dB (315 FE) and 3.0 dB (3 parts, 307 FE).
# New here (target 300 FE, no frame cap, seeds 6001+):
#   1: OSD-4 2.0 dB (~1-2 core-h)   2: OSD-4 3.5 dB (est. 85-150 core-h)   3: OSD-3 2.0 dB (< 0.1 core-h)
# Held (est. > 200 core-h): OSD-4 4.0 dB (est. ~300-450 core-h for 200-300 FE). OSD-5 not affordable anywhere
#   (smoke: > 27 core-s/frame at 2.0 dB, 0.74 core-s/frame at 3.0 dB on the login node).
#   sbatch --array=1-3 sweeps/isit_osd256_array.sbatch
# Then: .venv-isit/bin/python sweeps/isit_osd256_collect.py
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
#      order snr target part
TASKS=("4 2.0 300 1" "4 3.5 300 1" "3 2.0 300 1")
read -r ORDER SNR TGT PART <<< "${TASKS[$((SLURM_ARRAY_TASK_ID-1))]}"
D=RESULTS/isit_osd256/raw/ccsds256_osd${ORDER}/snr${SNR}_part${PART}; mkdir -p "$D"
sweeps/osd/osd_w4 --G sweeps/osd/data/ccsds256_G.txt --H sweeps/osd/data/ccsds256_H.txt --order "$ORDER" --snr "$SNR" \
    --target-errors "$TGT" --threads "${SLURM_CPUS_PER_TASK}" --mode genie --seed "$((6000 + SLURM_ARRAY_TASK_ID))" \
    --out "$D/result.json"
