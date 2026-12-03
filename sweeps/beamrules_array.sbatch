#!/bin/bash
#SBATCH --job-name=asced_beamrules
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=4-00:00:00
#SBATCH --array=1-88
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Beam-search split rules on the aSCED-48 code, plain H (88x154) and H_ext (110x176, IR VNs).
# One task per row of sweeps/beamrules_manifest.csv (sweeps/generate_beamrules_manifest.py):
# 22 configs x SNR {3.0, 3.5, 4.0, 4.5} dB, all bw16 / split_top_k 1 / noir beam_bw16 decoder config.
#   std = split_time + channel_llr, acu = after_chunk + unsat_checks
#    1-32  H      {std, acu} x {min_abs_llr, max_unsat} x {all, normal (split_allowed vt==0)}
#   33-40  H      acu min_abs_llr all + beam_initial_iters 20 | first_prune_width 64
#   41-72  H_ext  {std, acu} x {min_abs_llr, max_unsat} x {all, noState (split_allowed vt!=1)}
#   73-80  H_ext  acu irFirst (split_allowed vt!=1, split_priority IR 0 / normal 1) + beam_initial_iters 20,
#                 min_abs_llr | max_unsat
#   81-88  H_ext  acu min_abs_llr all + beam_initial_iters 20 | first_prune_width 64
# Target 300 frame errors; max_transmissions 1e10 is only a safety cap (>= 200 FE policy).
# Uses .venv-bsr (lib feature/beam-split-rules @5bfd6e1), NOT `uv run`. Results: RESULTS/beam_rules/.
#   sbatch sweeps/beamrules_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

.venv-bsr/bin/python sweeps/beamrules_task_runner.py \
    --manifest sweeps/beamrules_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir beam_rules --target-errors 300 --max-transmissions 10000000000
