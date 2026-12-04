#!/bin/bash
#SBATCH --job-name=asced_qboff
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=8
#SBATCH --mem=96G
#SBATCH --time=6:00:00
#SBATCH --output=sweeps/logs/%x_%j.out
#SBATCH --error=sweeps/logs/%x_%j.err
# Offline evaluation of mean_abs / sum_abs / qbeam next to unsat_checks, S1, S2 (sweeps/qbeam_offline.py).
#   WHICH=old: existing RESULTS/prune_scores dumps (no qbeam column) -> RESULTS/prune_qbeam/offline_old.json
#   WHICH=new: RESULTS/prune_qbeam dumps (with qbeam)              -> RESULTS/prune_qbeam/offline_new.json
# .venv-qb, NOT `uv run`.   sbatch --export=ALL,WHICH=old sweeps/qbeam_offline.sbatch
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
D=RESULTS/prune_scores; [ "${WHICH}" = new ] && D=RESULTS/prune_qbeam
.venv-qb/bin/python sweeps/qbeam_offline.py \
    --dumps $D/dump_fpw1024_snr3.npz $D/dump_fpw1024_snr3.5.npz $D/dump_fpw1024_snr4.npz $D/dump_bw64_fpw64_all_snr3.npz \
    --out RESULTS/prune_qbeam/offline_${WHICH}.json
