#!/bin/bash
#SBATCH --job-name=asced_split_pct
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=32
#SBATCH --time=4-00:00:00
#SBATCH --array=1-56
#SBATCH --output=sweeps/logs/%x_%A_%a.out
#SBATCH --error=sweeps/logs/%x_%A_%a.err

# Split-percentile sweep: split_policy = abs_llr_percentile (lib
# feature/split-percentile @ 55185f3, on top of feature/ec-combined @ 03f759c):
# every split (beam rounds AND explore_complete rounds/retries) clamps the VN at
# rank round(q*(N-1)) of the path's N unclamped eligible VNs sorted by
# |L_total| ascending; q = 0 is bit-identical to the old min_abs_llr rule.
# q grid {0, 0.01, 0.02, 0.05, 0.075, 0.1, 0.2}, centred on the low-percentile
# plateau where P(bit wrong | rank) ~ 0.5 (RESULTS/split_pct_diag, plain BP
# MSA 0.75 x 32 it failures: P(wrong) ~0.5 up to q ~ 0.05, 0.27-0.38 at 0.1,
# 0.15-0.30 at 0.2, <= 0.10 at 0.5).
# One task per row of sweeps/split_pct_manifest.csv; 7 q per combo:
#   rows  1-14  5G H_ext beam bw16 (target_converged 1, 5 it/round)  3.5 / 4.0 dB
#   rows 15-28  5G H_ext EC ec_R8_sg_gi8_normonly_a0.5_extr          3.5 / 4.0 dB
#   rows 29-35  CCSDS(256,128) beam bw16, MSA 0.75                    3.5 dB
#   rows 36-42  CCSDS(256,128) EC ec_R8_sg_msa_gi8                    3.5 dB
#   rows 43-49  CCSDS(128,64)  beam bw16, MSA 0.75                    4.0 dB
#   rows 50-56  CCSDS(128,64)  EC ec_R8_sg_msa_gi8                    4.0 dB
# Column "code" picks the runner: 5g -> oracle_ec_keepexp_task_runner.py,
# 256_128 / 128_64 -> ccsds_ec_task_runner.py.
# q=0 references: RESULTS/oracle_ec_combo rows 14/15 (6.64e-5 / 5.45e-6),
# RESULTS/ccsds_combo rows 11/27 (2.03e-5 / 1.59e-5), RESULTS/oracle bw16
# (beam 5G 2.1e-3 / 3.7e-4).
# Target 300 FE; max_transmissions 1e10 is only a safety cap (>= 200 FE policy).
# Slowest q=0 row ~2.7 h (5G EC 4.0 dB); 4 days leaves room for q>0 rows that
# lower the FER by > 10x.
# Uses .venv-pct (lib feature/split-percentile). Results: RESULTS/split_pct/.
#   sbatch sweeps/split_pct_array.sbatch

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
mkdir -p sweeps/logs

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate asced

MANIFEST=sweeps/split_pct_manifest.csv
ROW="${SLURM_ARRAY_TASK_ID}"
CODE=$(.venv-pct/bin/python -c "import csv,sys; print(list(csv.DictReader(open(sys.argv[1])))[int(sys.argv[2])-1]['code'])" \
    "${MANIFEST}" "${ROW}")
echo "row ${ROW}: code ${CODE}"

if [ "${CODE}" = "5g" ]; then
    .venv-pct/bin/python sweeps/oracle_ec_keepexp_task_runner.py \
        --manifest "${MANIFEST}" --row "${ROW}" \
        --results-subdir split_pct --target-errors 300 --max-transmissions 10000000000
else
    .venv-pct/bin/python sweeps/ccsds_ec_task_runner.py \
        --manifest "${MANIFEST}" --row "${ROW}" \
        --results-subdir split_pct --target-errors 300 --max-transmissions 10000000000
fi
