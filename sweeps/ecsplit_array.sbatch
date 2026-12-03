#!/bin/bash
#SBATCH --job-name=asced_ecsplit
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=4-00:00:00
#SBATCH --array=1-24
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Explore-then-complete (EC) with a different EXPLORATION split rule on the aSCED-48 code, H (88x154) / H_ext
# (110x176). One task per row of sweeps/ecsplit_manifest.csv (sweeps/generate_ecsplit_manifest.py).
# EC base = noir / alpha-grid rows: R8, 16 chunks, decim_iters 5, initial 32, retries 2, hard, settle 10,
# geometric 2 x 1.5, gated iterations > 8, explore_start channel, split_top_k 1.
#   completion dflt = max_abs_llr; normonly = normal_only + degree alpha 0.5 extrinsic
#   split maxunsat = split_policy max_unsat (no mask); stateFirst = min_abs_llr + split_priority(vt==1 -> 0, else 1)
#    1-12 H      {dflt, normonly} x {maxunsat, stateFirst} x SNR {3.5, 4.0, 4.5}
#   13-24 H_ext  the same
# References (split min_abs_llr): H dflt RESULTS/noir 0002-0004, H normonly noir 0006-0008,
#   H_ext dflt RESULTS/oracle_ec_combo 0001-0003, H_ext normonly oracle_ec_combo 0014-0016.
# Target 300 frame errors; max_transmissions 1e10 is only a safety cap (>= 200 FE policy).
# Uses .venv-bsr (lib feature/beam-split-rules @5bfd6e1), NOT `uv run`. Results: RESULTS/ec_split/.
#   sbatch sweeps/ecsplit_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv-bsr/bin/python sweeps/ecsplit_task_runner.py \
    --manifest sweeps/ecsplit_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir ec_split --target-errors 300 --max-transmissions 10000000000
