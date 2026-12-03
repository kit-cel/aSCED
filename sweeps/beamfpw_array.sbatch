#!/bin/bash
#SBATCH --job-name=asced_beamfpw
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=64G
#SBATCH --time=4-00:00:00
#SBATCH --array=1-46
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# first_prune_width scan of the acu_maxunsat beam decoder on plain H (after_chunk + unsat_checks + split_policy
# max_unsat, 5 it/round, max_iterations 1000). One task per row of sweeps/beamfpw_manifest.csv
# (sweeps/generate_beamfpw_manifest.py):
#    1-20 bw64 fpw {64,128,256,512,1024} x SNR {3.0..4.5}, esD5K5
#   21-40 bw16 fpw {16,32,64,128,256}    x SNR {3.0..4.5}, esD5K5
#   41-46 bw64 tc1 fpw {128,512,1024} x SNR {3.5,4.0}
# Target 300 frame errors; max_transmissions 1e10 is only a safety cap (>= 200 FE policy).
# Uses .venv-fps (lib feature/beam-prune-stats @d691277: oracle prune_stats), NOT `uv run`. Results: RESULTS/beam_fpw/.
#   sbatch sweeps/beamfpw_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv-fps/bin/python sweeps/beamfpw_task_runner.py \
    --manifest sweeps/beamfpw_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir beam_fpw --target-errors 300 --max-transmissions 10000000000
