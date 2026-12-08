#!/bin/bash
#SBATCH --job-name=asced_splitbethe
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=96G
#SBATCH --time=0-03:00:00
#SBATCH --array=1-10
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# RESULTS/split_stats (tasks 1-3: lib per-frame split / effort / latency histograms, headline S1 W0 128 beam)
# RESULTS/bethe_select (tasks 4-10: Python replay of the headline beam with Bethe / S1 on every frozen path).
# .venv-cap (channel-code-lib2 feature/beam-cap @2961076), NOT `uv run`.   sbatch sweeps/splitbethe_array.sbatch
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
PY=.venv-cap/bin/python
T=${SLURM_ARRAY_TASK_ID}
case $T in
  1) $PY sweeps/splitstats_run.py --code H --out RESULTS/split_stats/raw/H.json ;;
  2) $PY sweeps/splitstats_run.py --code CCSDS128 --out RESULTS/split_stats/raw/CCSDS128.json ;;
  3) $PY sweeps/splitstats_run.py --code CCSDS256 --out RESULTS/split_stats/raw/CCSDS256.json ;;
  *)
    export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
    case $T in
      4) SNR=3.0; FR=500000; SH=0; VAL=20000 ;;
      5) SNR=3.5; FR=1500000; SH=0; VAL=20000 ;;
      6) SNR=3.5; FR=1500000; SH=1; VAL=0 ;;
      7) SNR=4.0; FR=5000000; SH=0; VAL=20000 ;;
      8) SNR=4.0; FR=5000000; SH=1; VAL=0 ;;
      9) SNR=4.0; FR=5000000; SH=2; VAL=0 ;;
      10) SNR=4.0; FR=5000000; SH=3; VAL=0 ;;
    esac
    $PY sweeps/bethesel_replay.py --snr $SNR --frames $FR --shard $SH --validate $VAL --procs 32 \
        --out RESULTS/bethe_select/raw/snr${SNR}_s${SH}.npz ;;
esac
