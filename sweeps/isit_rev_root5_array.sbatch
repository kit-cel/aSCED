#!/bin/bash
#SBATCH --job-name=isit_root5
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=8
#SBATCH --mem=8G
#SBATCH --time=0-03:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# ISIT revision, Table III item 7: plain NMSA-0.75 flooding BP, cap 5, 5G BG2 Zc 11 (132,66), 5.0 dB: incorrect
# converged outputs and total converged frames, FIXED budget (no early stop), all-zero codeword (symmetric decoder),
# lib = beam_search .venv-qb (prune-score-qbeam build with decode_batch; counter quirk irrelevant). One manifest row
# (snr, frames, seed) per task, 8 tasks x 1.875e8 = 1.5e9 frames; pool with sweeps/isit_rev_root5_collect.py.
# 8 cpus per task (not 32): the per-batch noise generation is serial, so 32 threads would mostly idle.
#   sbatch --array=1-8 sweeps/isit_rev_root5_array.sbatch sweeps/isit_rev_root5_manifest.csv
# Estimate (login node, 8 threads: 1.26e5 frames/s): ~25 min wall per task, ~3.3 core-h per task, ~27 core-h total
# (time limit 3 h leaves room for slower nodes).
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
ROW=$(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" "${1}")
IFS=, read -r SNR FRAMES SEED <<< "${ROW}"
echo "task ${SLURM_ARRAY_TASK_ID}: snr=${SNR} frames=${FRAMES} seed=${SEED} on $(hostname)"
/home/pj9034/aSCED/.claude/worktrees/beam_search/.venv-qb/bin/python sweeps/isit_rev_root5_run.py \
    --code 5g_bg2_z11 --snr "${SNR}" --caps 5 --frames "${FRAMES}" --seed "${SEED}" \
    --threads "${SLURM_CPUS_PER_TASK}"
