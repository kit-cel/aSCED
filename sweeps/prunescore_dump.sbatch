#!/bin/bash
#SBATCH --job-name=asced_psdump
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=96G
#SBATCH --time=1-00:00:00
#SBATCH --array=1-4
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Offline prune-candidate dumps for the first-prune score study (sweeps/prunescore_dump.py, lib
# channel-code-lib2 feature/prune-scores, .venv-psc; NOT `uv run`). Results: RESULTS/prune_scores/dump_*.npz
#   1: 3.0 dB unpruned to fpw 1024 (first-prune candidate sets for every fpw <= 1024), 600k frames
#   2: 3.5 dB same, 2M frames
#   3: 4.0 dB same, 6M frames
#   4: 3.0 dB bw64 fpw64, every pruning stage (later-prune analysis), 300k frames
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
P=".venv-psc/bin/python sweeps/prunescore_dump.py"
case "${SLURM_ARRAY_TASK_ID}" in
  1) $P --snr 3.0 --frames 600000 --out RESULTS/prune_scores/dump_fpw1024_snr3.npz ;;
  2) $P --snr 3.5 --frames 2000000 --out RESULTS/prune_scores/dump_fpw1024_snr3.5.npz ;;
  3) $P --snr 4.0 --frames 6000000 --batch 200000 --out RESULTS/prune_scores/dump_fpw1024_snr4.npz ;;
  4) $P --snr 3.0 --fpw 64 --all-stages --frames 300000 --out RESULTS/prune_scores/dump_bw64_fpw64_all_snr3.npz ;;
esac
