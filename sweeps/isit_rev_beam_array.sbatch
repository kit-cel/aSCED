#!/bin/bash
#SBATCH --job-name=isit_rev_beam
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=12:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# ISIT revision, BSD-B on 5G BG2 (132,66), decode_batch, stream role 5 "revision" (paired frames across variants);
# manifest sweeps/isit_rev_beam_manifest.csv (sweeps/isit_rev_beam_generate_manifest.py); outputs
# RESULTS/isit_revision/beam (collect: sweeps/isit_rev_beam_collect.py).  Resumable per (variant, shard).
# Tasks with cpus=8 in the manifest: submit with --cpus-per-task=8.  From the beam_search worktree root:
#   sbatch --array=1-5,8,9,12-19 sweeps/isit_rev_beam_array.sbatch
#   sbatch --cpus-per-task=8 --array=6,7,10,11 sweeps/isit_rev_beam_array.sbatch
# Lib per manifest column "lib":
#   abl   = channel-code-lib2 isit-ablation @06e3651 noms-cp313 overlay (so md5 26032045...)
#   union = channel-code-lib2 union-bpfix @6fbc291 (06e3651 + 387bed1) union-cp313 overlay (so md5 28856482...)
# The runner re-checks commit, clean tree and so md5.  NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs RESULTS/isit_revision/beam
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
MANIFEST=sweeps/isit_rev_beam_manifest.csv
LIB=$(awk -F, -v t="${SLURM_ARRAY_TASK_ID}" 'NR==1{for(i=1;i<=NF;i++) if($i=="lib") c=i; next} $1==t{print $c}' "${MANIFEST}")
case "${LIB}" in
  abl)   export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation/build/noms-cp313/pkg ;;
  union) export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/union-bpfix/build/union-cp313/pkg ;;
  *) echo "task ${SLURM_ARRAY_TASK_ID}: unknown lib '${LIB}'" >&2; exit 2 ;;
esac
echo "task ${SLURM_ARRAY_TASK_ID} lib ${LIB} PYTHONPATH ${PYTHONPATH}"
export OMP_NUM_THREADS=1
.venv-isit/bin/python sweeps/isit_rev_beam_run.py --manifest "${MANIFEST}" \
    --row "${SLURM_ARRAY_TASK_ID}" --out RESULTS/isit_revision/beam --num-threads "${SLURM_CPUS_PER_TASK}"
