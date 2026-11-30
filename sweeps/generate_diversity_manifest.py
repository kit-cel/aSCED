"""Writes sweeps/diversity_manifest.csv: one row per (config, snr) task for the
2026-11-19 beam-search diversity experiments (see diversity_task_runner.py).

Groups:
  score_clamp -- flag off, target_converged=6: score_policy x clamp_llr grid
                 (fixed total_llr lineage skipping; hard-clamp test; reports
                 the clamp-override rate).
  keepalive   -- keep_alive_after_convergence=True, max_split_rounds sweep,
                 default clamp, plus two hard-clamp points.
"""
import csv
from pathlib import Path

SNRS = [2.0, 2.5, 3.0, 3.5, 4.0]
HARD = 1e6

rows = []
for score in ("channel_llr", "total_llr"):
    for clamp in (30.0, HARD):
        tag = f"sc_{score}_clamp{clamp:g}_tc6"
        for snr in SNRS:
            rows.append(dict(group="score_clamp", tag=tag, snr=snr, score_policy=score, clamp_llr=clamp,
                             target_converged=6, keep_alive=0, max_split_rounds=0))

for rounds, clamp in [(3, 30.0), (5, 30.0), (10, 30.0), (20, 30.0), (40, 30.0), (5, HARD), (20, HARD)]:
    tag = f"ka_rounds{rounds}_clamp{clamp:g}"
    for snr in SNRS:
        rows.append(dict(group="keepalive", tag=tag, snr=snr, score_policy="channel_llr", clamp_llr=clamp,
                         target_converged=1, keep_alive=1, max_split_rounds=rounds))

out = Path(__file__).resolve().parent / "diversity_manifest.csv"
with open(out, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(f"Wrote {len(rows)} rows to {out}")
