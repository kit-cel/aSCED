#!/bin/bash
#SBATCH --job-name=asced_beamtc
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=64G
#SBATCH --time=4-00:00:00
#SBATCH --array=1-48
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# target_converged sweep of the acu_maxunsat beam decoder (after_chunk + unsat_checks + split_policy max_unsat,
# 5 it/round, max_iterations 1000, noir beam config). One task per row of sweeps/beamtc_manifest.csv
# (sweeps/generate_beamtc_manifest.py):
#    1-48  {H, H_ext} x {bw16 fpw64, bw64 fpw256} x target_converged {2,4,8} (distinct codewords) x SNR {3.0..4.5}
#  49-64 Part B early-stop confirmation rows (generate --earlystop; sbatch --array=49-64): tc64 distinct
#         + stop_extra_rounds 5 + accept_max_discrepancy (D/L_c <= 5 or 6) -- see generate_beamtc_manifest.py
# Output = ML (min channel discrepancy) among the frozen codewords. tc=1 refs: RESULTS/beam_scan.
# Target 300 frame errors; max_transmissions 1e10 is only a safety cap (>= 200 FE policy).
# Uses .venv-tce (lib feature/beam-tc-earlystop), NOT `uv run`. Results: RESULTS/beam_tc/.
#   sbatch sweeps/beamtc_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv-tce/bin/python sweeps/beamtc_task_runner.py \
    --manifest sweeps/beamtc_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir beam_tc --target-errors 300 --max-transmissions 10000000000
