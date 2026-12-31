#!/bin/bash
#SBATCH --job-name=sec4c_bsdc
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=24G
#SBATCH --time=12:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# Sec. IV-C Task 2 (BSD + completion, CCSDS (128,64)): one manifest task (= array id) of sweeps/sec4c_bsdc_run.py.
# Usage (from the beam_search worktree root; sbatch approved by the author for this study, <= 30 concurrent tasks):
#   sbatch --array=1-N%30 sweeps/sec4c_bsdc_array.sbatch <manifest.csv> <out dir>
# Lib: channel-code-lib2 feature/bsd-completion @f6c73a9 overlay build (PYTHONPATH), .so md5 checked by
# sec4c_bsdc_common.check_lib("bsdc") (51dac651f10bca673600d9307db34f89).  Raw *.npz must NOT be committed.
# Peak RSS at 32 threads (login, 3.0 dB): B256 ~1.6 GB, B1024 ~5.8 GB.  NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
MANIFEST="$1"
OUT="$2"
mkdir -p sweeps/logs "${OUT}"
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/bsd-completion/build/bsdc-cp313/pkg
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
.venv-isit/bin/python sweeps/sec4c_bsdc_run.py --manifest "${MANIFEST}" --row "${SLURM_ARRAY_TASK_ID}" \
    --out "${OUT}" --num-threads "${SLURM_CPUS_PER_TASK}"
