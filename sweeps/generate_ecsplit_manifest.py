# pylint: disable=invalid-name
"""Writes sweeps/ecsplit_manifest.csv (24 rows): Ziv's explore-then-complete (EC) with a different split rule for
the EXPLORATION splits, run by sweeps/ecsplit_task_runner.py (lib feature/beam-split-rules @5bfd6e1, .venv-bsr).

EC base = the alpha-grid / noir EC rows: R8, 16 chunks, decim_iters 5, initial 32, retries 2, hard decimation,
settle 10, geometric 2 x 1.5, gated on iterations > 8, explore_start channel, split_top_k 1.
  completion dflt     = decimation_policy max_abs_llr (any VN may be clamped)
             normonly = decimation_policy normal_only, ec_decim_degree_alpha 0.5, ec_decim_degree_norm extrinsic
  split      maxunsat   = split_policy max_unsat, no mask
             stateFirst = split_policy min_abs_llr + split_priority where(vn_type == 1, 0, 1) (state VNs first), no
                          split_allowed
grid: pcm {H, H_ext} x completion {dflt, normonly} x split {maxunsat, stateFirst} x SNR {3.5, 4.0, 4.5}.
References (split min_abs_llr, no mask): H dflt RESULTS/noir 0002-0004, H normonly RESULTS/noir 0006-0008,
H_ext dflt RESULTS/oracle_ec_combo 0001-0003, H_ext normonly RESULTS/oracle_ec_combo 0014-0016.
"""
import csv
from pathlib import Path

SNRS = ("3.5", "4.0", "4.5")
EC_BASE = dict(architecture="explore_complete", beam_width="", prune_timing="", score_policy="", split_top_k=1,
               ec_explore_rounds=8, ec_chunks=16, ec_decim_iters=5, ec_initial_iters=32, ec_max_retries=2,
               ec_hard_decimation=1, ec_settle_iters=10, ec_decim_schedule="geometric", ec_decim_first_step=2,
               ec_decim_growth=1.5, ec_explore_after_initial="gated", ec_initial_gate="iterations",
               ec_initial_gate_threshold=8, ec_explore_start="channel", seed="")
COMPLETION = {"dflt": dict(decimation_policy="max_abs_llr", ec_decim_degree_alpha="", ec_decim_degree_norm=""),
              "normonly": dict(decimation_policy="normal_only", ec_decim_degree_alpha=0.5,
                               ec_decim_degree_norm="extrinsic")}
COMPLETION_TAG = {"dflt": "", "normonly": "_normonly_a0.5_extr"}
SPLIT = {"maxunsat": dict(split_policy="max_unsat", split_mask="none"),
         "stateFirst": dict(split_policy="min_abs_llr", split_mask="stateFirst")}
COLUMNS = ("tag", "pcm", "architecture", "beam_width", "prune_timing", "score_policy", "split_top_k",
           "ec_explore_rounds", "ec_chunks", "ec_decim_iters", "ec_initial_iters", "ec_max_retries",
           "ec_hard_decimation", "ec_settle_iters", "ec_decim_schedule", "ec_decim_first_step", "ec_decim_growth",
           "ec_explore_after_initial", "ec_initial_gate", "ec_initial_gate_threshold", "ec_explore_start",
           "decimation_policy", "ec_decim_degree_alpha", "ec_decim_degree_norm", "seed",
           "split_policy", "split_mask", "snr")


def main():
    rows = []
    for pcm, short in (("H", "H"), ("H_ext", "Hext")):
        for comp in COMPLETION:
            for split in SPLIT:
                tag = f"{short}_ec_R8_sg_gi8{COMPLETION_TAG[comp]}_{split}"
                for snr in SNRS:
                    rows.append(dict(EC_BASE, tag=tag, pcm=pcm, **COMPLETION[comp], **SPLIT[split], snr=snr))
    assert len(rows) == 24 and len({(r["tag"], r["snr"]) for r in rows}) == 24
    path = Path(__file__).resolve().parent / "ecsplit_manifest.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows -> {path}")


if __name__ == "__main__":
    main()
