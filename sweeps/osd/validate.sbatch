#!/bin/bash
#SBATCH --job-name=osd4_5g_validate
#SBATCH --partition=all
#SBATCH --account=cel-assis
#SBATCH --cpus-per-task=8
#SBATCH --mem=8G
#SBATCH --time=02:00:00
#SBATCH --output=sweeps/logs/%x_%j.out
#SBATCH --error=sweeps/logs/%x_%j.err
# OSD validation: Golay-24 brute-force ML, 5G pruned==unpruned & genie==plain, 5G dump checks.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
O=sweeps/osd; V=RESULTS/osd4_5g/validation; mkdir -p $V sweeps/logs
{
for o in 1 2 3 4 12; do for s in 0 1 3; do $O/osd --ml-test $O/data/G_golay24.txt $O/data/H_golay24.txt $o $s 20000; done; done
for s in 2.0 3.0; do $O/osd --ml-test $O/data/G_tx.txt $O/data/H_tx.txt 4 $s 1000; done
for s in 2.0 3.0 4.0; do $O/osd --G $O/data/G_tx.txt --H $O/data/H_tx.txt --order 4 --snr $s --target-errors 100 \
    --threads 8 --check --seed 11 2>&1 | tail -1; done
$O/osd --G $O/data/G_tx.txt --H $O/data/H_tx.txt --order 4 --snr 2.0 --target-errors 1000000 --max-frames 8000 \
    --threads 8 --mode plain --seed 13 --dump 8000 $V/dump_2.0dB.txt 2>&1 | tail -1
.venv-tce/bin/python $O/validate_5g.py $V/dump_2.0dB.txt
rm -f $V/dump_2.0dB.txt
} 2>&1 | tee $V/validation.log
