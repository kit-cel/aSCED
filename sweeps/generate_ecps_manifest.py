# pylint: disable=invalid-name
"""Writes sweeps/ecps_manifest.csv: the best explore-then-complete (EC) config with a PRUNED exploration
(lib feature/ec-prune-score, Beam_Search_config.ec_explore_width; run by sweeps/ecps_task_runner.py, .venv-ecps).

Base = sweeps/ecsplit_manifest.csv rows 7-9 (H_ec_R8_sg_gi8_normonly_a0.5_extr_maxunsat = RESULTS/ec_split
0007-0009): plain H 88x154, R8, decim_iters 5, initial 32, retries 2, hard, settle 10, geometric 2 x 1.5,
gated iterations > 8, explore_start channel, split_top_k 1, normal_only alpha 0.5 extrinsic, split_policy max_unsat.
Without ec_explore_width EC never prunes (2^R leaves, all completed). Rows:
  ref         R8, unpruned (= reference config), only at 3.0 dB (3.5-4.5 dB re-used from ec_split 0007-0009)
  R10_W128_S1 R10, exploration pruned to 128 paths by S1 before each split (rounds 9, 10) -> 256 leaves
              (same leaf count as the reference, two levels deeper)
  R8_W32_S1   R8, pruned to 32 paths by S1 (rounds 7, 8) -> 64 leaves (1/4 of the completion work)
  R8_W32_acu  same, pruned by score_policy unsat_checks (the beam's pre-S1 prune score; control for S1)
S1 = prune_score linear, prune_score_weights {bethe_msg 1, pm_ch 2}, prune_score_stages all.
SNR 3.0 / 3.5 / 4.0 / 4.5 dB. ML reference: RESULTS/osd4_5g.
"""
import csv
from pathlib import Path

SNRS = ("3.0", "3.5", "4.0", "4.5")
BASE = dict(pcm="H", architecture="explore_complete", beam_width="", prune_timing="", score_policy="", split_top_k=1,
            ec_explore_rounds=8, ec_chunks=16, ec_decim_iters=5, ec_initial_iters=32, ec_max_retries=2,
            ec_hard_decimation=1, ec_settle_iters=10, ec_decim_schedule="geometric", ec_decim_first_step=2,
            ec_decim_growth=1.5, ec_explore_after_initial="gated", ec_initial_gate="iterations",
            ec_initial_gate_threshold=8, ec_explore_start="channel", decimation_policy="normal_only",
            ec_decim_degree_alpha=0.5, ec_decim_degree_norm="extrinsic", seed="", split_policy="max_unsat",
            split_mask="none", ec_explore_width="", prune_score="", prune_score_weights="", prune_score_stages="")
S1 = dict(prune_score="linear", prune_score_weights="bethe_msg:1;pm_ch:2", prune_score_stages="all")
VARIANTS = {
    "ref": (dict(), ("3.0",)),
    "R10_W128_S1": (dict(ec_explore_rounds=10, ec_explore_width=128, **S1), SNRS),
    "R8_W32_S1": (dict(ec_explore_width=32, **S1), SNRS),
    "R8_W32_acu": (dict(ec_explore_width=32, score_policy="unsat_checks"), SNRS),
}
COLUMNS = ("tag",) + tuple(BASE) + ("snr",)


def main():
    rows = []
    for name, (v, snrs) in VARIANTS.items():
        tag = f"H_ec_{name}_sg_gi8_normonly_a0.5_extr_maxunsat"
        for snr in snrs:
            rows.append(dict(BASE, **v, tag=tag, snr=snr))
    assert len({(r["tag"], r["snr"]) for r in rows}) == len(rows) == 13
    path = Path(__file__).resolve().parent / "ecps_manifest.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows -> {path}")


if __name__ == "__main__":
    main()
