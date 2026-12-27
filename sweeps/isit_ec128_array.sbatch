#!/bin/bash
#SBATCH --job-name=isit_ec128
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=12:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# EC (CCSDS (256,128) config, transferred unchanged) vs BSD-256 / BSD-256 retuned on CCSDS (128,64), paired on the
# TEST-stream frames of the transfer curves.  Manifest sweeps/isit_ec128_manifest.csv (task = array id; group
# "main" = ec;bsd256;bsd256rt at 2.0-4.0 dB, optional rows: 4.5 dB main (optional=1) and the ablations (group
# "abl", optional=1) at 3.0/3.5 dB).  Outputs RESULTS/isit_ec128 (raw/*.npz must NOT be committed).
# Each shard stops once the point total of its stop decoders reaches target_fe (300); see sweeps/isit_ec128_run.py.
# From the beam_search worktree root (NOT submitted by the builder; needs the author's go-ahead):
#   sbatch --array=<task ids>%25 sweeps/isit_ec128_array.sbatch
# Lib: channel-code-lib2 feature/isit-transfer-noms @06e3651 overlay build (PYTHONPATH), .so md5 checked by
# itc.require_overlay() (26032045a3a0721e2de570a79ba45a33).  NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs RESULTS/isit_ec128
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation/build/noms-cp313/pkg
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
.venv-isit/bin/python sweeps/isit_ec128_run.py --manifest sweeps/isit_ec128_manifest.csv \
    --row "${SLURM_ARRAY_TASK_ID}" --out RESULTS/isit_ec128 --num-threads "${SLURM_CPUS_PER_TASK}"
