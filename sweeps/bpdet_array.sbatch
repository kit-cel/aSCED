#!/bin/bash
#SBATCH --job-name=asced_bpdet
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=16G
#SBATCH --time=14:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Plain-BP detected vs undetected frame errors (sweeps/bpdet_run.py), one manifest row (code, Eb/N0) per task,
# iteration caps 32 and 1000 on the same frames. Target 200 detected FE per cap (max_frames = safety cap only).
#   sbatch --array=1-<rows> sweeps/bpdet_array.sbatch sweeps/bpdet_manifest.csv
# Uses the beam_search worktree's .venv-qb (channel-code-lib2 with decode_batch), NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
PY=/home/pj9034/aSCED/.claude/worktrees/beam_search/.venv-qb/bin/python
MANIFEST="${1:-sweeps/bpdet_manifest.csv}"
LINE=$(awk -F, -v r="${SLURM_ARRAY_TASK_ID}" 'NR == r + 1' "${MANIFEST}")
CODE=$(echo "${LINE}" | cut -d, -f1)
SNR=$(echo "${LINE}" | cut -d, -f2)
MAXF=$(echo "${LINE}" | cut -d, -f3)
echo "task ${SLURM_ARRAY_TASK_ID}: code=${CODE} snr=${SNR} max_frames=${MAXF}"
"${PY}" sweeps/bpdet_run.py --code "${CODE}" --snr "${SNR}" --caps 32 1000 \
    --target-detected 200 --max-frames "${MAXF}" --max-wall 21600 --threads "${SLURM_CPUS_PER_TASK}"
