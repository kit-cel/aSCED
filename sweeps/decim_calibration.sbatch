#!/bin/bash
#SBATCH --job-name=asced_decim_cal
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=03:30:00
#SBATCH --output=sweeps/logs/%x_%j.out
#SBATCH --error=sweeps/logs/%x_%j.err

# Decimation-score calibration data (NOT an FER sweep): oracle-only decimation
# event dump of the current best EC config ({H,Hext}_ec_R8_sg_gi8_normonly_a0.5_extr)
# at 3.5 / 4.0 dB on H_ext and H, via sweeps/decim_calibration.py collect.
# Each point stops at 2500 frames with decimation events on the consistent leaf
# or after 50 min. Uses .venv-cal (lib feature/decim-calibration).
# Results: RESULTS/decim_calibration/events/<pcm>_snr<snr>.npz
#   sbatch sweeps/decim_calibration.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs RESULTS/decim_calibration/events
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

for PT in "H_ext 3.5" "H_ext 4.0" "H 3.5" "H 4.0"; do
    set -- $PT
    .venv-cal/bin/python sweeps/decim_calibration.py collect --pcm "$1" --snr "$2" \
        --target-event-frames 2500 --max-wall 3000 --batch 50000 --num-threads "${SLURM_CPUS_PER_TASK}"
done
