#!/bin/bash
#SBATCH --job-name=asced_qbdump
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=96G
#SBATCH --time=1-00:00:00
#SBATCH --array=1-4
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Offline prune-candidate dumps with the qbeam feature (sweeps/qbeam_dump.py, lib channel-code-lib2
# feature/prune-score-qbeam, .venv-qb; NOT `uv run`). Same seed / batches as sweeps/prunescore_dump.sbatch, so
# tasks 1, 2, 4 replay exactly the frames of RESULTS/prune_scores/dump_*.npz and task 3 extends the 4.0 dB one
# (first 6M frames identical) to 12M. Results: RESULTS/prune_qbeam/dump_*.npz (column subset).
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
P=".venv-qb/bin/python sweeps/qbeam_dump.py"
case "${SLURM_ARRAY_TASK_ID}" in
  1) $P --snr 3.0 --frames 600000 --out RESULTS/prune_qbeam/dump_fpw1024_snr3.npz ;;
  2) $P --snr 3.5 --frames 2000000 --out RESULTS/prune_qbeam/dump_fpw1024_snr3.5.npz ;;
  3) $P --snr 4.0 --frames 12000000 --batch 200000 --out RESULTS/prune_qbeam/dump_fpw1024_snr4.npz ;;
  4) $P --snr 3.0 --fpw 64 --all-stages --frames 300000 --out RESULTS/prune_qbeam/dump_bw64_fpw64_all_snr3.npz ;;
esac
