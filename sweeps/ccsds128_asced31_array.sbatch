#!/bin/bash
#SBATCH --job-name=asced_ccsds128_asced31
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=4-00:00:00
#SBATCH --array=1-7
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# aSCED-31 FER baseline for CCSDS (128,64) with a CONSTRUCTED ensemble
# (Codes/TCOM_aSCED/CCSDS128_affine_ensemble, built by
#  `.venv/bin/python sweeps/ccsds128_asced31.py select`: Delta=1 frame-error-coverage
#  greedy selection, M=1000 AZ BP32 failures at 3.5 dB, L_large=1000 rows of
#  weight 2-5, L_target=15; path 0 = plain H). 31 paths, SPA 32 it, flooding,
# early stopping, no ensemble stopping, full_parallel; random codewords, scope "all"
# -- same setup as reproduce_fig4_asced_CCSDS_LDPC.py flag_asced_31.
# One task per row of sweeps/ccsds128_asced31_manifest.csv (Eb/N0 2.0 ... 5.0 dB).
# Target 300 FE; max_transmissions 1e11 is only a safety cap (>= 200 FE policy).
# Smoke throughput (32 threads): ~1.2k frames/s at 2 dB, ~3.3k frames/s at 4-5 dB
# (wrong-coset paths always run all 32 it, so effort stays ~530-750 it/frame).
# Uses .venv. Results: RESULTS/ccsds128_asced31/snr<X>/ (Simulation_Env auto_save
# files + run_meta.json).
#   sbatch sweeps/ccsds128_asced31_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

SNR=$(awk -F, -v r="$((SLURM_ARRAY_TASK_ID + 1))" 'NR == r { print $1 }' sweeps/ccsds128_asced31_manifest.csv)
if [[ -z "${SNR}" ]]; then
    echo "no manifest row ${SLURM_ARRAY_TASK_ID}" >&2
    exit 1
fi

.venv/bin/python sweeps/ccsds128_asced31.py run \
    --snr "${SNR}" --out "RESULTS/ccsds128_asced31/snr${SNR}" \
    --target-errors 300 --num-threads "${SLURM_CPUS_PER_TASK}" --max-transmissions 100000000000
