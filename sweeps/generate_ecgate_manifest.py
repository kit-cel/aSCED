# pylint: disable=invalid-name
"""Writes sweeps/ecgate_manifest.csv (6 rows): the best explore-then-complete (EC) config with a different
initial-BP acceptance gate (TODO-3 Check B, RESULTS/reliability_diag/README.md), run by
sweeps/ecgate_task_runner.py (lib feature/ec-initial-gate-or, .venv-ecg).

Base = sweeps/ecsplit_manifest.csv rows 7-9 (H_ec_R8_sg_gi8_normonly_a0.5_extr_maxunsat): plain H 88x154, R8,
16 chunks, decim_iters 5, initial 32, retries 2, hard, settle 10, geometric 2 x 1.5, explore_start channel,
split_top_k 1, normal_only alpha 0.5 extrinsic, split_policy max_unsat. Only the gate after a converged initial BP
changes (ec_explore_after_initial = gated; explore iff stat > threshold, strict):
  nd5.5      ec_initial_gate norm_discrepancy, threshold 5.5          (no second gate)
  gi8_or_nd6 ec_initial_gate iterations, threshold 8 OR ec_initial_gate2 norm_discrepancy, threshold 6.0
grid: gate {nd5.5, gi8_or_nd6} x SNR {3.5, 4.0, 4.5}.
Reference (gate iterations > 8): RESULTS/ec_split 0007-0009. ML reference: RESULTS/osd4_5g.
"""
import csv
from pathlib import Path

SNRS = ("3.5", "4.0", "4.5")
BASE = dict(pcm="H", architecture="explore_complete", beam_width="", prune_timing="", score_policy="", split_top_k=1,
            ec_explore_rounds=8, ec_chunks=16, ec_decim_iters=5, ec_initial_iters=32, ec_max_retries=2,
            ec_hard_decimation=1, ec_settle_iters=10, ec_decim_schedule="geometric", ec_decim_first_step=2,
            ec_decim_growth=1.5, ec_explore_after_initial="gated", ec_explore_start="channel",
            decimation_policy="normal_only", ec_decim_degree_alpha=0.5, ec_decim_degree_norm="extrinsic", seed="",
            split_policy="max_unsat", split_mask="none")
GATES = {"nd5.5": dict(ec_initial_gate="norm_discrepancy", ec_initial_gate_threshold=5.5,
                       ec_initial_gate2="", ec_initial_gate2_threshold=""),
         "gi8_or_nd6": dict(ec_initial_gate="iterations", ec_initial_gate_threshold=8,
                            ec_initial_gate2="norm_discrepancy", ec_initial_gate2_threshold=6.0)}
COLUMNS = ("tag", "pcm", "architecture", "beam_width", "prune_timing", "score_policy", "split_top_k",
           "ec_explore_rounds", "ec_chunks", "ec_decim_iters", "ec_initial_iters", "ec_max_retries",
           "ec_hard_decimation", "ec_settle_iters", "ec_decim_schedule", "ec_decim_first_step", "ec_decim_growth",
           "ec_explore_after_initial", "ec_initial_gate", "ec_initial_gate_threshold", "ec_initial_gate2",
           "ec_initial_gate2_threshold", "ec_explore_start", "decimation_policy", "ec_decim_degree_alpha",
           "ec_decim_degree_norm", "seed", "split_policy", "split_mask", "snr")


def main():
    rows = []
    for gate, g in GATES.items():
        tag = f"H_ec_R8_sg_{gate}_normonly_a0.5_extr_maxunsat"
        for snr in SNRS:
            rows.append(dict(BASE, tag=tag, **g, snr=snr))
    assert len(rows) == 6 and len({(r["tag"], r["snr"]) for r in rows}) == 6
    path = Path(__file__).resolve().parent / "ecgate_manifest.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows -> {path}")


if __name__ == "__main__":
    main()
