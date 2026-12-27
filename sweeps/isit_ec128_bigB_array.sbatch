#!/bin/bash
#SBATCH --job-name=isit_ec128_bigB
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=12:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# BSD-1024 (W0 512 / W 64) and BSD-2048 (W0 1024 / W 64), 5G parameters (= bsd256 of the EC study except W0), on
# CCSDS (128,64), decoded on EXACTLY the TEST batches of RESULTS/isit_ec128 group "main" (job 620252) -> per-frame
# paired with ec / bsd256 / bsd256rt.  Manifest sweeps/isit_ec128_bigB_manifest.csv (task = array id): tasks 1-6 =
# bsd1024 (group b1024), tasks 7-12 = bsd2048 (group b2048, optional=1); 2.0-3.5 dB one shard, 4.0 dB two shards.
# Paired batch lists: sweeps/isit_ec128_bigB_batches.json (sha1 checked against the manifest).  Every shard decodes
# all its paired batches, then extension batches until the point total of its decoder reaches target_fe (300).
# Outputs RESULTS/isit_ec128_bigB (raw/*.npz must NOT be committed); see sweeps/isit_ec128_bigB_run.py.
# Peak RSS at 32 threads (login measurement, 2.0 dB): bsd1024 ~6 GB, bsd2048 ~12 GB (~0.18 / 0.35 GB per thread).
# From the beam_search worktree root (NOT submitted by the builder; needs the author's go-ahead):
#   sbatch --array=1-6 sweeps/isit_ec128_bigB_array.sbatch        # bsd1024
#   sbatch --array=7-12 sweeps/isit_ec128_bigB_array.sbatch       # bsd2048 (optional)
# Lib: channel-code-lib2 feature/isit-transfer-noms @06e3651 overlay build (PYTHONPATH), .so md5 checked by
# itc.require_overlay() (26032045a3a0721e2de570a79ba45a33).  NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs RESULTS/isit_ec128_bigB
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation/build/noms-cp313/pkg
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
.venv-isit/bin/python sweeps/isit_ec128_bigB_run.py --manifest sweeps/isit_ec128_bigB_manifest.csv \
    --row "${SLURM_ARRAY_TASK_ID}" --out RESULTS/isit_ec128_bigB --num-threads "${SLURM_CPUS_PER_TASK}"
