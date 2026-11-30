#!/bin/bash
#SBATCH --job-name=asced_noir
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=4-00:00:00
#SBATCH --array=1-18
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# No-IR-VN control: does the IR-VN extension (H_ext 110x176, the "aSCED idea")
# buy a gain? Runs Ziv's explore-then-complete (EC) and beam search on the PLAIN
# 5G PCM H (88x154, k=66, punctured 0..21 = the aSCED-48 code; H = H_ext[:88,:154],
# verified by `sweeps/noir_task_runner.py --verify`). One task per row of
# sweeps/noir_manifest.csv (column pcm = H | H_ext), all at 3.0/3.5/4.0/4.5 dB:
#    1-4   H      EC ec_R8_sg_gi8                     (exact oracle_ec_combo settings)
#    5-8   H      EC ec_R8_sg_gi8_normonly_a0.5_extr  (exact oracle_ec_combo settings)
#    9-12  H      beam bw16 (split_time, channel_llr, target_converged 1)
#   13-16  H_ext  beam bw16 (like-for-like beam reference on .venv-comb)
#   17-18  H_ext  EC ec_R8_sg_gi8 / ..._normonly_a0.5_extr at 3.0 dB (missing from
#                 RESULTS/oracle_ec_combo; 3.5-4.5 dB H_ext references are there, SLURM 577110)
# Target 300 frame errors; max_transmissions 1e10 is only a safety cap (>= 200 FE policy).
# Uses .venv-comb (lib feature/ec-combined @03f759c). Results: RESULTS/noir/.
#   sbatch sweeps/noir_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv-comb/bin/python sweeps/noir_task_runner.py \
    --manifest sweeps/noir_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir noir --target-errors 300 --max-transmissions 10000000000
