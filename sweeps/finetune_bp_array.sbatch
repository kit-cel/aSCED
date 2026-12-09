#!/bin/bash
#SBATCH --job-name=asced_ftbp
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=16G
#SBATCH --time=4-00:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Plain NMSA BP caps 32 and 1000 (sweeps/finetune_bp_run.py = sweeps/bpdet_run.py + the rate-matched codes) on the
# points of sweeps/finetune_rates_manifest.csv (code, snr). >= 300 detected FE per cap; frame / wall caps are
# safety caps only (1e11 frames, 10 days). Uses .venv-cap, NOT `uv run`.
#   sbatch --array=1-8 sweeps/finetune_bp_array.sbatch
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
LINE=$(awk -F, -v r="${SLURM_ARRAY_TASK_ID}" 'NR == r + 1' sweeps/finetune_rates_manifest.csv)
CODE=$(echo "${LINE}" | cut -d, -f1); SNR=$(echo "${LINE}" | cut -d, -f2)
echo "task ${SLURM_ARRAY_TASK_ID}: code=${CODE} snr=${SNR}"
.venv-cap/bin/python sweeps/finetune_bp_run.py --code "5g_bg2_z11_${CODE}" --snr "${SNR}" --caps 32 1000 \
    --target-detected 300 --max-frames 1e11 --max-wall 864000 --threads "${SLURM_CPUS_PER_TASK}"
