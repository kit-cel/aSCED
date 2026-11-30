#!/bin/bash
#SBATCH --job-name=asced_oracle_ec_degnorm
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=24:00:00
#SBATCH --array=1-18
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Decimation only on normal VNs / VN-degree-normalized decimation ranking
# (lib feature/split-score-policy-interfaces, commit after 969fe6c). One task per
# row of sweeps/oracle_ec_degnorm_manifest.csv. Base = best EC so far (R6, k=1,
# hard decimation, 5 BP it per step, 32 initial it, <=2 retries, settle 10 +
# geometric first 2 growth 1.5):
#   reference (max_abs_llr; rerun for the new per-degree oracle counters),
#   normal_only (state + IR VNs never decimated, BP determines them),
#   degree norm |LLR_total|/d^0.5 (total), |L_ch + E/d^a| for a = 0.5, 1 (extrinsic),
#   normal_only + extrinsic a = 0.5
#   x SNR {3.5, 4.0, 4.5} = 18 rows. oracle_trace on.
# Motivation: state VNs (H_ext degree 7-8) are clamped wrong 9-15% while the leaf is
# consistent vs 1.7-3.2% for normal VNs (degree 1-7, mean 2.8).
# Target 300 frame errors; max_transmissions 2e9 is only a safety cap (every
# point must reach >= 200 FE).
# Uses .venv-deg (copy of .venv-dec with the normal_only/degree-norm build).
# Results: RESULTS/oracle_ec_degnorm/.
#   sbatch sweeps/oracle_ec_degnorm_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv-deg/bin/python sweeps/oracle_task_runner.py \
    --manifest sweeps/oracle_ec_degnorm_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir oracle_ec_degnorm --target-errors 300 --max-transmissions 2000000000
