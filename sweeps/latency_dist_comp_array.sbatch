#!/bin/bash
#SBATCH --job-name=asced_latdist
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=16G
#SBATCH --time=0-06:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# ISIT T6: comparator latency distributions (runner sweeps/latency_dist_comp_run.py, one manifest row per task).
#   sbatch --array=1-17 sweeps/latency_dist_comp_array.sbatch sweeps/latency_dist_comp_manifest.csv
#   (ec_5g rows 14-17 only: sbatch --array=14-17 ...; they need no lib patch)
# NOT SUBMITTED (needs the user's approval). Estimated total ~27 core-h (est_core_h column, calibrated on login-1 with
# 8 threads at the lowest SNR, scaled by the gated effort; treat as +-2x), every task < 1 h wall on 32 cores.
# PREREQUISITE for the asced* rows (1-13): a lib build with sweeps/latency_dist_ensemble_latency.patch applied on top
# of channel-code-lib2 feature/beam-cap @2961076 (per-frame Ensemble latency in decode_batch), installed into
# .venv-lat (e.g. copy of .venv-cap + pip install of the patched lib). The runner aborts if the ensemble latency is 0.
# ec_5g rows run with any lib that has the EC (.venv-qb / .venv-cap). NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
ROW=$(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" "${1}")
IFS=, read -r DEC SNR FRAMES _ <<< "${ROW}"
PY=.venv-lat/bin/python
[[ "${DEC}" == ec_5g ]] && PY=.venv-cap/bin/python
${PY} sweeps/latency_dist_comp_run.py --decoder "${DEC}" --snr "${SNR}" --frames "${FRAMES}"
