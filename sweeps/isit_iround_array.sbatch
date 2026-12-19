#!/bin/bash
#SBATCH --job-name=isit_iround
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=12:00:00
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err
# ISIT round-length / path-budget study (docs/isit/iround/STATUS.md): BSD-256 on 5G BG2 (132,66), decode_batch,
# paired frames (roles iround_search / _valid / _test), exact replay of shorter budgets + explicit check of the first
# batch at every T. Lib: channel-code-lib2 isit-ablation @06e3651 noms-cp313 overlay (so md5 26032045...), re-checked
# by the runner. From the beam_search worktree root:
#   sbatch --array=1-12 sweeps/isit_iround_array.sbatch sweeps/isit_iround_pilot_manifest.csv
#   sbatch --array=1-10 sweeps/isit_iround_array.sbatch sweeps/isit_iround_controls_manifest.csv stopit
# Optional 2nd argument = lib overlay: abl (default) | stopit (feature/isit-stop-extra-iters @c8acab8); it must
# match the manifest's lib column (the runner checks the loaded .so md5).
# NOT `uv run`.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs RESULTS/isit_iround
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced
MANIFEST="${1}"
case "${2:-abl}" in
  abl) export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation/build/noms-cp313/pkg ;;
  stopit) export PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/stop-extra-iters/build/stopit-cp313/pkg ;;
  *) echo "unknown lib ${2}"; exit 2 ;;
esac
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
echo "task ${SLURM_ARRAY_TASK_ID} manifest ${MANIFEST} on $(hostname)"
.venv-isit/bin/python sweeps/isit_iround_run.py --manifest "${MANIFEST}" --row "${SLURM_ARRAY_TASK_ID}" \
    --out RESULTS/isit_iround
