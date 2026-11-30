#!/bin/bash
#SBATCH --job-name=asced_ccsds_combo
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=4-00:00:00
#SBATCH --array=1-32
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Ziv's explore-then-complete ALONE on both CCSDS codes with the 5G winners:
# R=8 exploration rounds + TODO 6 gate (keep exploring after a converged initial BP
# if it needed > 8 iterations, start from channel LLRs), with / without degree-
# normalized decimation |L_ch + E/d^0.5| (VN degrees 3 and 5). Two bases, the best
# R6 settings per SNR range on CCSDS: 16 equal steps + SPA, and settle 10 +
# geometric 2x1.5 + MSA 0.75. k=1, 5 it per step, 32 initial it, <=2 retries.
# One task per row of sweeps/ccsds_combo_manifest.csv (column "code" picks the code):
#   rows  1-16  CCSDS(256,128) x {2.5, 3.0, 3.5, 4.0} dB
#   rows 17-32  CCSDS(128,64)  x {3.0, 3.5, 4.0, 4.5} dB
# References on disk: RESULTS/ccsds_ec, RESULTS/ccsds128_ec (R6, no gate),
# fig_4_random_cw (aSCED), plot_data/ccsds128_baselines.json (BP32, AED-16, ML).
# Target 300 FE; max_transmissions 1e10 is only a safety cap (>= 200 FE policy).
# Time limit 4 days: CCSDS(256,128) 16-equal-steps SPA rows at 3.5-4.0 dB run at a few hundred
# to a few thousand frames/s (gate fires often with SPA), so 300 FE may take > 24 h.
# Uses .venv-comb (lib feature/ec-combined @ 03f759c). Results: RESULTS/ccsds_combo/.
#   sbatch sweeps/ccsds_combo_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv-comb/bin/python sweeps/ccsds_ec_task_runner.py \
    --manifest sweeps/ccsds_combo_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir ccsds_combo --target-errors 300 --max-transmissions 10000000000
