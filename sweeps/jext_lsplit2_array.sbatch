#!/bin/bash
#SBATCH --job-name=jext_lsplit2
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=16
#SBATCH --mem=16G
#SBATCH --time=03:00:00
#SBATCH --array=1-141
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Journal extension J3 stage 2 (sweeps/jext_lsplit2_run.py): L_split refinement + full curves, 5G (132,66) BSD-256,
# same "sanity" frames and output dir as stage 1 (RESULTS/jext_lsplit). Manifest column `group`:
#   refine3 (6)  : L {3,4,6,7,8,12} alpha 2, 3.0 dB, batches [0,50) = 1e6 frames
#   refine4 (48) : same L, 4.0 dB, batches [0,3200) = 6.4e7 frames, 8 shards of 400
#   extend4 (6)  : L5/L10/L30 alpha 2, 4.0 dB, batches [2400,3200) (stage 1 ran [0,2400))
#   alpha4  (32) : L5/L10 x alpha {1,3}, 4.0 dB, batches [0,3200)
#   curve   (49) : L5/L10/L30 alpha 2 at 2.5 dB [0,10) and 3.5 dB [0,500); L10/L30 at 4.5 dB [0,30000) = 6e8 frames,
#                  20 shards of 1500
# Est. ~150 core-h. Lib overlay feature/bsd-hard-assign @fb93f00 (same .so as stage 1).
# NOT `uv run`.  Submit from the beam_search worktree root:  sbatch sweeps/jext_lsplit2_array.sbatch
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs RESULTS/jext_lsplit
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/hard-assign/build/ha/pkg
export OMP_NUM_THREADS=1
LINE=$(awk -F, -v t="${SLURM_ARRAY_TASK_ID}" 'NR > 1 && $1 == t' sweeps/jext_lsplit2_manifest.csv)
[ -n "$LINE" ] || { echo "no manifest row for task ${SLURM_ARRAY_TASK_ID}"; exit 1; }
IFS=, read -r _T SNR VAR B0 B1 _GRP <<< "$LINE"
echo "task ${SLURM_ARRAY_TASK_ID}: snr ${SNR} variant ${VAR} batches [${B0},${B1})"
.venv-isit/bin/python sweeps/jext_lsplit2_run.py --snr "$SNR" --variant "$VAR" --b0 "$B0" --b1 "$B1" \
    --num-threads "${SLURM_CPUS_PER_TASK}"
