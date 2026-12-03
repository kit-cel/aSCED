#!/bin/bash
#SBATCH --job-name=asced_beamES
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=64G
#SBATCH --time=4-00:00:00
#SBATCH --array=1-4
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Part B early-stop diagnostic (sweeps/beam_earlystop_diag.py): acu_maxunsat beam with target_converged 64
# (distinct) + stop_extra_rounds 10 + freeze/round event dump; >= 400 frames whose first-convergence selection
# (= tc=1 output) is wrong. Results: RESULTS/beam_earlystop/diag_*.npz. Uses .venv-tce2 (lib feature/beam-tc-earlystop + tp stat), NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
case "${SLURM_ARRAY_TASK_ID}" in
  1) ARGS="--pcm H_ext --bw 64 --fpw 256 --snr 4.0" ;;
  2) ARGS="--pcm H_ext --bw 16 --fpw 64 --snr 3.5" ;;
  3) ARGS="--pcm H_ext --bw 16 --fpw 64 --snr 4.0" ;;
  4) ARGS="--pcm H --bw 64 --fpw 256 --snr 4.0" ;;
esac
.venv-tce2/bin/python sweeps/beam_earlystop_diag.py ${ARGS} --kmax 10 --target-wrong 400 --batch 500000
