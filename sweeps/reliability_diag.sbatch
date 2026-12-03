#!/bin/bash
#SBATCH --job-name=asced_reldiag
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=02:30:00
#SBATCH --array=0-7
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# TODO 3 reliability diagnostics (NOT an FER sweep), lib feature/reliability-diag, .venv-rel.
#   0,1: Check A decimation event dump (best EC config) at 3.5 / 4.0 dB
#   2..7: Check B initial-BP acceptance stats: 3.5 dB 60M frames, 4.0 dB 200M, 4.5 dB 4 x 210M
# Results: RESULTS/reliability_diag/{eventsA,checkB}_*.npz
#   sbatch sweeps/reliability_diag.sbatch
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs RESULTS/reliability_diag
P=.venv-rel/bin/python
T=${SLURM_CPUS_PER_TASK}
case "${SLURM_ARRAY_TASK_ID}" in
  0) $P sweeps/reliability_diag.py collectA --snr 3.5 --seed 11 --target-event-frames 3000 --max-wall 7200 --batch 50000 --num-threads $T ;;
  1) $P sweeps/reliability_diag.py collectA --snr 4.0 --seed 12 --target-event-frames 3000 --max-wall 7200 --batch 100000 --num-threads $T ;;
  2) $P sweeps/reliability_diag.py collectB --snr 3.5 --seed 21 --max-frames 60000000 --batch 250000 --tail-d 6 --max-wall 7800 --num-threads $T ;;
  3) $P sweeps/reliability_diag.py collectB --snr 4.0 --seed 22 --max-frames 200000000 --batch 250000 --tail-d 5 --max-wall 7800 --num-threads $T ;;
  4|5|6|7) $P sweeps/reliability_diag.py collectB --snr 4.5 --seed $((20 + SLURM_ARRAY_TASK_ID)) --max-frames 210000000 --batch 250000 --tail-d 5 --tail-max 5000 --max-wall 7800 --num-threads $T ;;
esac
