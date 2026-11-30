# pylint: disable=invalid-name
"""Writes sweeps/cross_collect_manifest.csv for the ec <-> aSCED-48 cross-test
collection (sweeps/cross_collect_task_runner.py).

One row per (decoder, SNR, shard). Shards of one (decoder, SNR) point are
independent runs with distinct Simulation_Env seeds; their frame errors,
trials and frame dumps are merged by sweeps/cross_decode.py /
sweeps/collect_cross_test_results.py. Per point: >= TOTAL_ERRORS frame errors
in total (target_errors per shard = ceil(TOTAL_ERRORS / shards)) and a uniform
random sample of ~SUCCESS_SAMPLES non-error frames (success_prob from the
reference FER; per-shard cap = 3x its expected sample, so the cap never
truncates in practice).

Expected wall time on 32 cores (measured throughput, see the docstring of
cross_collect_task_runner.py): ec ~1-4 min per point; aSCED-48 ~40 min at
4.0 dB and ~9 h at 4.5 dB unsharded -> 4.5 dB is split into 8 shards (~1.2 h each).
"""
import csv
import math
from pathlib import Path

TOTAL_ERRORS = 300
SUCCESS_SAMPLES = 2000
MAX_TRANSMISSIONS = 2_000_000_000  # safety cap only; target_errors must stop every shard
REF_FER = {  # reference FERs used only to size the success-sampling probability
    ("ec_R6_c16", 4.0): 3.23e-5, ("ec_R6_c16", 4.5): 3.70e-6,          # RESULTS/oracle_ec
    ("asced48_tc6", 4.0): 4.43e-5, ("asced48_tc6", 4.5): 2.79e-6,      # TCOM paper aSCED-48
}
SHARDS = {("ec_R6_c16", 4.0): 1, ("ec_R6_c16", 4.5): 1, ("asced48_tc6", 4.0): 1, ("asced48_tc6", 4.5): 8}


def main():
    rows = []
    for (tag, snr), fer in REF_FER.items():
        shards = SHARDS[(tag, snr)]
        target = math.ceil(TOTAL_ERRORS / shards)
        exp_trials = TOTAL_ERRORS / fer
        p = min(1.0, SUCCESS_SAMPLES / exp_trials)
        cap = int(3 * SUCCESS_SAMPLES / shards) + 100
        for s in range(shards):
            seed = 1_000_003 * (len(rows) + 1) + 7919 * s + int(snr * 10)
            rows.append(dict(tag=tag, snr=snr, shard=s, num_shards=shards, seed=seed, target_errors=target,
                             max_transmissions=MAX_TRANSMISSIONS, success_prob=f"{p:.6g}", success_max=cap,
                             ref_fer=fer))
    out = Path(__file__).resolve().parent / "cross_collect_manifest.csv"
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
