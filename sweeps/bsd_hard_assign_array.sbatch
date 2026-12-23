#!/bin/bash
#SBATCH --job-name=bsd_hard_assign
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=16
#SBATCH --mem=16G
#SBATCH --time=03:00:00
#SBATCH --array=1-25
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Hard vs soft split assignments (sweeps/bsd_hard_assign_run.py): A (current) / B (indicator Bethe prior) /
# C (hard +-inf assignments + GF(2) kill) on IDENTICAL frames (bethe_cp "sanity" stream), 5G (132,66) BSD-256.
#   tasks 1-4  : 3.0 dB, batches [0,50) = 1e6 frames (A FER ~3.9e-4 -> ~390 FE), variants A B C C9
#   tasks 5-19 : 4.0 dB, batches [0,2000) = 4e7 frames in 5 shards of 400 (A FER ~9.2e-6 -> ~370 FE), A B C
#   tasks 20-25: Cnk (C without kill_infeasible), 3.0 dB [0,50) + 4.0 dB 5 shards (added 12-23, separates kill vs hard BP)
# Est. ~31 core-h (bethe_cp timings: 3 dB ~1.15 core-h / variant, 4 dB ~1.7 core-h / shard), ~5-10 min per task.
# Lib overlay feature/bsd-hard-assign build/ha/pkg.  NOT `uv run`.   Submit from the beam_search worktree root:
#   sbatch sweeps/bsd_hard_assign_array.sbatch
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs RESULTS/bsd_hard_assign
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/hard-assign/build/ha/pkg
export OMP_NUM_THREADS=1
LINE=$(awk -F, -v t="${SLURM_ARRAY_TASK_ID}" 'NR > 1 && $1 == t' sweeps/bsd_hard_assign_manifest.csv)
[ -n "$LINE" ] || { echo "no manifest row for task ${SLURM_ARRAY_TASK_ID}"; exit 1; }
IFS=, read -r _T SNR VAR B0 B1 <<< "$LINE"
echo "task ${SLURM_ARRAY_TASK_ID}: snr ${SNR} variant ${VAR} batches [${B0},${B1})"
.venv-isit/bin/python sweeps/bsd_hard_assign_run.py --snr "$SNR" --variant "$VAR" --b0 "$B0" --b1 "$B1" \
    --num-threads "${SLURM_CPUS_PER_TASK}"
