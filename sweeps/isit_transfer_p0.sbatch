#!/bin/bash
#SBATCH --job-name=isit_tr_p0
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=06:00:00
#SBATCH --output=sweeps/logs/%x_%j.out
#SBATCH --error=sweeps/logs/%x_%j.err
# Transfer study P0 (docs/isit/transfer_study/): self-checking smoke job; exits nonzero unless every check passes
# (lib provenance, decision reproduction on all 4 codes, exact beta/T replay on all 4 codes, frame pairing).
# Verdict: RESULTS/isit_transfer/p0/verdict.json.  P1 is submitted with --dependency=afterok:<this job>.
#   sbatch sweeps/isit_transfer_p0.sbatch            (from the beam_search worktree root)
# Lib: channel-code-lib2 feature/isit-transfer-noms @06e3651, overlay build build/noms-cp313/pkg (PYTHONPATH);
# the published build (.venv-isit, 38c9c66) is used for the reference side of check (a).  NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs RESULTS/isit_transfer/p0
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation/build/noms-cp313/pkg
export OMP_NUM_THREADS=1
.venv-isit/bin/python sweeps/isit_transfer_p0.py --out RESULTS/isit_transfer/p0 --num-threads "${SLURM_CPUS_PER_TASK}"
