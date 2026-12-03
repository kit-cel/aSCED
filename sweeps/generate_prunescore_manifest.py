# pylint: disable=invalid-name
"""Writes sweeps/prunescore_manifest.csv: FER confirmation of the new prune scores (RESULTS/prune_scores/).
Plain H, acu_maxunsat esD5K5 (as sweeps/generate_beamfpw_manifest.py), SNR 3.0..4.5:
  S1  "bethe_msg + 2 pm_ch" (Bethe estimate of -log P(y, clamps) from the BP messages + channel log-likelihood
      of the clamped bits; ratio fitted offline = 1.9), every prune
  S2  clogit_3: conditional-logit fit on (pm_ch, bethe_msg, unsat_min), every prune
  S3  clogit (24 features), every prune
  G1  genie at the first prune (baseline unsat_checks ranking otherwise); GA genie at every prune
Weights: RESULTS/prune_scores/offline_pooled.json (pooled 2-fold cross-fit, then full fit).
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
W = json.load(open(ROOT / "RESULTS/prune_scores/offline_pooled.json"))["clogit_weights"]
wstr = lambda d: ";".join(f"{k}:{v:.6g}" for k, v in d.items())  # noqa: E731
S1 = dict(prune_score="linear", prune_weights="bethe_msg:1;pm_ch:2", prune_stages="all", prune_genie=0)
S2 = dict(prune_score="linear", prune_weights=wstr(W["clogit_3"]), prune_stages="all", prune_genie=0)
S3 = dict(prune_score="linear", prune_weights=wstr(W["clogit"]), prune_stages="all", prune_genie=0)
S1F = dict(S1, prune_stages="first")
G1 = dict(prune_score="", prune_weights="", prune_stages="first", prune_genie=1)
GA = dict(prune_score="", prune_weights="", prune_stages="all", prune_genie=1)
CONFIGS = [  # (label, bw, fpw, opts, snrs)
    ("S1", 64, 64, S1, None), ("S1", 64, 128, S1, None), ("S1", 16, 16, S1, None), ("S1", 16, 64, S1, None),
    ("S2", 64, 64, S2, None), ("G1", 64, 64, G1, None), ("G1", 64, 128, G1, None), ("GA", 64, 64, GA, None),
    ("S3", 16, 16, S3, None), ("S1F", 64, 64, S1F, (3.0, 3.5)),
]
SNRS = (3.0, 3.5, 4.0, 4.5)
cols = ["tag", "pcm", "architecture", "beam_width", "prune_timing", "score_policy", "split_top_k", "split_policy",
        "mask", "beam_initial_iters", "first_prune_width", "target_converged", "target_converged_distinct",
        "stop_extra_rounds", "accept_max_discrepancy", "prune_score", "prune_weights", "prune_stages",
        "prune_genie", "snr"]
rows = []
for lab, bw, fpw, o, snrs in CONFIGS:
    for snr in snrs or SNRS:
        rows.append(dict(tag=f"H_bw{bw}_fpw{fpw}_esD5K5_{lab}", pcm="H", architecture="beam", beam_width=bw,
                         prune_timing="after_chunk", score_policy="unsat_checks", split_top_k=1,
                         split_policy="max_unsat", mask="all", beam_initial_iters=0, first_prune_width=fpw,
                         target_converged=64, target_converged_distinct=1, stop_extra_rounds=5,
                         accept_max_discrepancy=f"{5.0 * 2 * 10 ** (snr / 10):.6f}", snr=snr, **o))
with open(ROOT / "sweeps/prunescore_manifest.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    w.writerows(rows)
print(len(rows), "rows")
