# pylint: disable=invalid-name
"""Writes sweeps/ccsdsS1_manifest.csv: does the S1 prune score (5G result, RESULTS/prune_scores) carry over to
CCSDS(128,64) / CCSDS(256,128)? Run by sweeps/ccsdsS1_task_runner.py (lib feature/prune-scores, .venv-psc).

Decoder = the best CCSDS beam row of RESULTS/beam_scan (acu = after_chunk + unsat_checks, split_policy max_unsat,
split_top_k 1, mask all, beam_initial_iters 0, bw64), with the esD5K5 early stop of the 5G study
(target_converged 64 distinct, stop_extra_rounds 5, accept_max_discrepancy 5 L_c, L_c = 4 R Eb/N0 =
2*10^(Eb/N0/10) at R = 1/2, both CCSDS codes are rate 1/2, no puncturing). S1 weights FIXED from 5G (no refit):
  A  S1 (bethe_msg + 2 pm_ch, every prune), bw64 W0 128
  B  S1, bw64 W0 64
  C  old score (prune_score "" = unsat_checks), bw64 W0 1024   ("huge first prune" reference)
  D  old score, bw64 W0 128                                    (same W0 as A: isolates the score)
  E  old score, bw64 W0 256   (= beam_scan CCSDS bw64_acu_maxunsat_fpw256 tc1 rows + esD5K5: early-stop check)
SNR (Eb/N0): CCSDS128 3.0..5.0 (beam_scan grid + 5.0 to reach FER ~1e-6), CCSDS256 2.5..4.0 (beam_scan grid).
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SNRS = {"CCSDS128": (3.0, 3.5, 4.0, 4.5, 5.0), "CCSDS256": (2.5, 3.0, 3.5, 4.0)}
S1 = dict(prune_score="linear", prune_weights="bethe_msg:1;pm_ch:2", prune_stages="all", prune_genie=0)
OLD = dict(prune_score="", prune_weights="", prune_stages="", prune_genie=0)
CONFIGS = [("A", "S1", 128, S1), ("B", "S1", 64, S1), ("C", "old", 1024, OLD), ("D", "old", 128, OLD),
           ("E", "old", 256, OLD)]
cols = ["tag", "config", "pcm", "architecture", "beam_width", "prune_timing", "score_policy", "split_top_k",
        "split_policy", "mask", "beam_initial_iters", "first_prune_width", "target_converged",
        "target_converged_distinct", "stop_extra_rounds", "accept_max_discrepancy", "prune_score", "prune_weights",
        "prune_stages", "prune_genie", "snr"]
rows = []
for pcm, snrs in SNRS.items():
    for cfg, lab, fpw, o in CONFIGS:
        for snr in snrs:
            rows.append(dict(tag=f"{pcm}_{cfg}_bw64_fpw{fpw}_esD5K5_{lab}", config=cfg, pcm=pcm, architecture="beam",
                             beam_width=64, prune_timing="after_chunk", score_policy="unsat_checks", split_top_k=1,
                             split_policy="max_unsat", mask="all", beam_initial_iters=0, first_prune_width=fpw,
                             target_converged=64, target_converged_distinct=1, stop_extra_rounds=5,
                             accept_max_discrepancy=f"{5.0 * 2 * 10 ** (snr / 10):.6f}", snr=snr, **o))
assert len(rows) == 45
with open(ROOT / "sweeps/ccsdsS1_manifest.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
print(len(rows), "rows")
