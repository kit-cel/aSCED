# pylint: disable=invalid-name
"""Writes sweeps/qbeam_manifest.csv: FER of the Ye-Wecker-Delfosse beam score (arXiv:2512.07057, Sec. II /
Alg. 3: sum over unclamped VNs of |iteration-summed posterior LLR| / iters over the path's last chunk) as the
prune score at every prune (lib feature/prune-score-qbeam, prune_score "qbeam"; RESULTS/prune_qbeam/).
Everything else exactly as the S1 rows of sweeps/generate_prunescore_manifest.py: plain H, acu_maxunsat esD5K5,
bw64, split max_unsat (unchanged), output selection unchanged. W0 = first_prune_width 64 / 128 / 1024,
Eb/N0 3.0..4.5 dB.
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QB = dict(prune_score="qbeam", prune_weights="", prune_stages="all", prune_genie=0)
CONFIGS = [("QB", 64, 64, QB), ("QB", 64, 128, QB), ("QB", 64, 1024, QB)]  # (label, bw, fpw, opts)
SNRS = (3.0, 3.5, 4.0, 4.5)
cols = ["tag", "pcm", "architecture", "beam_width", "prune_timing", "score_policy", "split_top_k", "split_policy",
        "mask", "beam_initial_iters", "first_prune_width", "target_converged", "target_converged_distinct",
        "stop_extra_rounds", "accept_max_discrepancy", "prune_score", "prune_weights", "prune_stages",
        "prune_genie", "snr"]
rows = []
for lab, bw, fpw, o in CONFIGS:
    for snr in SNRS:
        rows.append(dict(tag=f"H_bw{bw}_fpw{fpw}_esD5K5_{lab}", pcm="H", architecture="beam", beam_width=bw,
                         prune_timing="after_chunk", score_policy="unsat_checks", split_top_k=1,
                         split_policy="max_unsat", mask="all", beam_initial_iters=0, first_prune_width=fpw,
                         target_converged=64, target_converged_distinct=1, stop_extra_rounds=5,
                         accept_max_discrepancy=f"{5.0 * 2 * 10 ** (snr / 10):.6f}", snr=snr, **o))
with open(ROOT / "sweeps/qbeam_manifest.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    w.writerows(rows)
print(len(rows), "rows")
