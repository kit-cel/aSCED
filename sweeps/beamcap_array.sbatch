#!/bin/bash
#SBATCH --job-name=asced_bcap
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=64G
#SBATCH --time=0-15:00:00   # job 597568: lowered from 4 days to fit before the 2026-12-08 08:00 maintenance
#SBATCH --array=1-39
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# TODO T0 + T3 (docs/isit/ISIT_HANDOFF_beam_search.md): headline S1 beam with the concurrent-decoder cap
# B = max_concurrent_decoders (sweeps/generate_beamcap_manifest.py -> sweeps/beamcap_manifest.csv):
#    1-12 5G plain H 3.0..4.5 dB: a = W0 128 B 128 (pre-run pruning), b = W0 64 B 128, c = W0 128 uncapped
#   13-22 CCSDS(128,64) 3.0..5.0 dB a / b;  23-30 CCSDS(256,128) 2.5..4.0 dB a / b
#   31-39 CCSDS128 / CCSDS256 c = W0 128 uncapped (+ counters); jobs: 597568 (1-30), 597598 (--array=31-39)
# Target 300 FE; max_transmissions 1e10 is only a safety cap (>= 200 FE policy).
# Uses .venv-cap (lib channel-code-lib2 feature/beam-cap), NOT `uv run`. Results: RESULTS/beam_cap/NNNN_*.
#   sbatch sweeps/beamcap_array.sbatch
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
.venv-cap/bin/python sweeps/beamcap_task_runner.py \
    --manifest sweeps/beamcap_manifest.csv --row "${SLURM_ARRAY_TASK_ID}" \
    --results-subdir beam_cap --target-errors 300 --max-transmissions 10000000000
