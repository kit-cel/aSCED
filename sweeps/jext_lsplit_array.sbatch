#!/bin/bash
#SBATCH --job-name=jext_lsplit
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=16
#SBATCH --mem=16G
#SBATCH --time=03:00:00
#SBATCH --array=1-63
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Journal extension J3: L_split x alpha sweep (sweeps/jext_lsplit_run.py), 5G (132,66) BSD-256, identical frames
# (bethe_cp / bsd_hard_assign "sanity" stream).  L in {2,5,10,15,20,30,60}; L30_a2 == config A (bit-identical check).
#   tasks 1-21 : 3.0 dB, batches [0,50) = 1e6 frames, alpha in {1,2,4}
#   tasks 22-63: 4.0 dB, batches [0,2400) = 4.8e7 frames in 6 shards of 400, alpha 2
# Est. ~50 core-h (3 dB ~1 core-h / task, 4 dB ~0.7 core-h / shard).  Lib overlay feature/bsd-hard-assign @fb93f00.
# NOT `uv run`.  Submit from the beam_search worktree root:  sbatch sweeps/jext_lsplit_array.sbatch
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs RESULTS/jext_lsplit
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/hard-assign/build/ha/pkg
export OMP_NUM_THREADS=1
LINE=$(awk -F, -v t="${SLURM_ARRAY_TASK_ID}" 'NR > 1 && $1 == t' sweeps/jext_lsplit_manifest.csv)
[ -n "$LINE" ] || { echo "no manifest row for task ${SLURM_ARRAY_TASK_ID}"; exit 1; }
IFS=, read -r _T SNR VAR B0 B1 <<< "$LINE"
echo "task ${SLURM_ARRAY_TASK_ID}: snr ${SNR} variant ${VAR} batches [${B0},${B1})"
.venv-isit/bin/python sweeps/jext_lsplit_run.py --snr "$SNR" --variant "$VAR" --b0 "$B0" --b1 "$B1" \
    --num-threads "${SLURM_CPUS_PER_TASK}"
