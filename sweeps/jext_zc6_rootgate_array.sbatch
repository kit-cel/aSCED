#!/bin/bash
#SBATCH --job-name=jext_zc6_rootgate
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=8
#SBATCH --mem=8G
#SBATCH --time=01:00:00
#SBATCH --array=1-26
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Journal Z3 (beam root gate, docs/isit/journal_extension.html): ZC6 (78,60) transfer config a2_s0.75 vs root-gated
# beam (disc / lin gates x FA 0.1/0.3/1/3 % x stop semantics A/B at beta 5 / K 5, + lin 1 % A/B at beta 1.5 / K 2),
# paired on IDENTICAL frames: search (= P1 dump frames) and valid (= validation dump frames) streams, 8 SNRs
# 4.875..6.625 dB (6.625 extended to 600 batches for >= 200 FE per variant).  Gates: RESULTS/jext_zc6/z3/gates.json
# (sweeps/jext_zc6_rootgate_run.py fit).  sweeps/jext_zc6_rootgate_manifest.csv: 26 tasks, est ~3.6 core-h
# (local smoke, 4 threads), <= ~15 min per task.  Collect: .venv-isit/bin/python sweeps/jext_zc6_rootgate_collect.py
# Lib: channel-code-lib2 feature/bsd-root-gate @03bffce, overlay build/rg-cp313/pkg (.so md5 checked by the runner).
# NOT `uv run`.   Submit from the beam_search worktree root:
#   sbatch sweeps/jext_zc6_rootgate_array.sbatch
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs RESULTS/jext_zc6/z3
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/root-gate/build/rg-cp313/pkg
export OMP_NUM_THREADS=1
LINE=$(awk -F, -v t="${SLURM_ARRAY_TASK_ID}" 'NR > 1 && $1 == t' sweeps/jext_zc6_rootgate_manifest.csv)
[ -n "$LINE" ] || { echo "no manifest row for task ${SLURM_ARRAY_TASK_ID}"; exit 1; }
IFS=, read -r _T STREAM SNR B0 B1 _FR _EST <<< "$LINE"
echo "task ${SLURM_ARRAY_TASK_ID}: stream ${STREAM} snr ${SNR} batches [${B0},${B1}) est ${_EST} core-h"
.venv-isit/bin/python sweeps/jext_zc6_rootgate_run.py run --stream "$STREAM" --snr "$SNR" --b0 "$B0" --b1 "$B1" \
    --num-threads "${SLURM_CPUS_PER_TASK}"
