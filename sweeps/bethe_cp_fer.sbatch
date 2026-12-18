#!/bin/bash
#SBATCH --job-name=bethe_cp_fer
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=16
#SBATCH --mem=16G
#SBATCH --time=06:00:00
#SBATCH --array=1-20
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Bethe VN-prior check (sweeps/bethe_cp_fer.py): {cur, cp} x alpha {1, 2} on identical frames, 5G (132,66),
# 3.0 dB (30 batches x 20000 = 6e5 frames, FER ~5e-4 -> ~300 FE) and 4.0 dB (1600 batches = 3.2e7 frames,
# 4 shards of 400).  Est. ~10.5 core-h.  Lib overlay feature/bethe-clamp-prior build/bcp-cp313.  NOT `uv run`.
#   tasks 1-4: 3.0 dB cur_a1 cur_a2 cp_a1 cp_a2;  tasks 5-20: 4.0 dB variant x shard
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs RESULTS/bethe_cp
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/bethe-cp/build/bcp-cp313/pkg
export OMP_NUM_THREADS=1
V=(cur_a1 cur_a2 cp_a1 cp_a2)
t=$((SLURM_ARRAY_TASK_ID - 1))
if [ "$t" -lt 4 ]; then
  SNR=3.0; VAR=${V[$t]}; B0=0; B1=30
else
  u=$((t - 4)); SNR=4.0; VAR=${V[$((u / 4))]}; B0=$(( (u % 4) * 400 )); B1=$((B0 + 400))
fi
.venv-isit/bin/python sweeps/bethe_cp_fer.py --snr "$SNR" --variant "$VAR" --b0 "$B0" --b1 "$B1" \
    --num-threads "${SLURM_CPUS_PER_TASK}"
