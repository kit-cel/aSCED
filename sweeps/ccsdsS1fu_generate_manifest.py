# pylint: disable=invalid-name
"""Writes sweeps/ccsdsS1fu_manifest.csv (follow-up of RESULTS/ccsds_S1, run by sweeps/ccsdsS1_task_runner.py with
.venv-qb = lib feature/prune-score-qbeam @b673d77, bit-identical to .venv-psc for these options).
Same decoder as sweeps/generate_ccsdsS1_manifest.py (acu max_unsat bw64 esD5K5, plain CCSDS H):
   1-4  F  CCSDS256 S1 (bethe_msg + 2 pm_ch, every prune) W0 256      2.5 / 3.0 / 3.5 / 4.0 dB
   5-8  G  CCSDS256 S1 W0 1024
   9-12 H  CCSDS256 genie at every prune (consistent path kept first; rest ranked by S1), W0 128  (score upper bound)
  13-   R  refit score (optional, --refit "feat:w;feat:w"): CCSDS256 W0 128 x 4 SNRs, CCSDS128 W0 128 at 3.5 / 4.5 dB
           (5G rows of the refit score run with sweeps/prunescore_task_runner.py, see README)
"""
import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
cols = ["tag", "config", "pcm", "architecture", "beam_width", "prune_timing", "score_policy", "split_top_k",
        "split_policy", "mask", "beam_initial_iters", "first_prune_width", "target_converged",
        "target_converged_distinct", "stop_extra_rounds", "accept_max_discrepancy", "prune_score", "prune_weights",
        "prune_stages", "prune_genie", "snr"]
S1 = dict(prune_score="linear", prune_weights="bethe_msg:1;pm_ch:2", prune_stages="all", prune_genie=0)
GA = dict(S1, prune_genie=1)
SNR256 = (2.5, 3.0, 3.5, 4.0)


def row(pcm, cfg, lab, fpw, o, snr):
    return dict(tag=f"{pcm}_{cfg}_bw64_fpw{fpw}_esD5K5_{lab}", config=cfg, pcm=pcm, architecture="beam", beam_width=64,
                prune_timing="after_chunk", score_policy="unsat_checks", split_top_k=1, split_policy="max_unsat",
                mask="all", beam_initial_iters=0, first_prune_width=fpw, target_converged=64,
                target_converged_distinct=1, stop_extra_rounds=5,
                accept_max_discrepancy=f"{5.0 * 2 * 10 ** (snr / 10):.6f}", snr=snr, **o)


ap = argparse.ArgumentParser()
ap.add_argument("--refit", default="", help="prune_weights of the refit score, e.g. 'bethe_msg:1;pm_ch:1.2'")
a = ap.parse_args()
rows = [row("CCSDS256", "F", "S1", 256, S1, s) for s in SNR256]
rows += [row("CCSDS256", "G", "S1", 1024, S1, s) for s in SNR256]
rows += [row("CCSDS256", "H", "GA", 128, GA, s) for s in SNR256]
if a.refit:
    R = dict(S1, prune_weights=a.refit)
    rows += [row("CCSDS256", "R", "refit", 128, R, s) for s in SNR256]
    rows += [row("CCSDS128", "R", "refit", 128, R, s) for s in (3.5, 4.5)]
with open(ROOT / "sweeps/ccsdsS1fu_manifest.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
print(len(rows), "rows")
