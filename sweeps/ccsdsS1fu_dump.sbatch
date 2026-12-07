#!/bin/bash
#SBATCH --job-name=asced_cs1fu_dump
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=96G
#SBATCH --time=1-00:00:00
#SBATCH --array=1-8
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Offline prune-candidate dumps on CCSDS(256,128) (sweeps/ccsdsS1fu_dump.py, lib feature/prune-score-qbeam @b673d77,
# .venv-qb; NOT `uv run`). Results: RESULTS/ccsds_S1_followup/dump_*.npz (NOT committed).
#   1/2: 3.0 / 3.5 dB unpruned to W0 1024 (old score; first-prune candidate sets for every W0 <= 1024)
#   3/4: 3.0 / 3.5 dB real S1 W0 64 run (row B), every prune
#   5/6: 3.0 / 3.5 dB real unsat_checks W0 64 run, every prune (5G-style later-prune dump)
#   7/8: 3.0 / 3.5 dB real S1 W0 128 run (row A), every prune
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
P=".venv-qb/bin/python sweeps/ccsdsS1fu_dump.py --pcm CCSDS256"
O=RESULTS/ccsds_S1_followup
case "${SLURM_ARRAY_TASK_ID}" in
  1) $P --snr 3.0 --frames 300000 --out $O/dump_CCSDS256_fpw1024_snr3.npz ;;
  2) $P --snr 3.5 --frames 3000000 --batch 100000 --out $O/dump_CCSDS256_fpw1024_snr3.5.npz ;;
  3) $P --snr 3.0 --fpw 64 --score S1 --all-stages --frames 300000 --out $O/dump_CCSDS256_S1_fpw64_all_snr3.npz ;;
  4) $P --snr 3.5 --fpw 64 --score S1 --all-stages --frames 3000000 --batch 100000 --out $O/dump_CCSDS256_S1_fpw64_all_snr3.5.npz ;;
  5) $P --snr 3.0 --fpw 64 --score old --all-stages --frames 300000 --out $O/dump_CCSDS256_old_fpw64_all_snr3.npz ;;
  6) $P --snr 3.5 --fpw 64 --score old --all-stages --frames 3000000 --batch 100000 --out $O/dump_CCSDS256_old_fpw64_all_snr3.5.npz ;;
  7) $P --snr 3.0 --fpw 128 --score S1 --all-stages --frames 300000 --out $O/dump_CCSDS256_S1_fpw128_all_snr3.npz ;;
  8) $P --snr 3.5 --fpw 128 --score S1 --all-stages --frames 3000000 --batch 100000 --out $O/dump_CCSDS256_S1_fpw128_all_snr3.5.npz ;;
esac
