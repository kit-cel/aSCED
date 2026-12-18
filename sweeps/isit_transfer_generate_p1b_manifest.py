# pylint: disable=invalid-name
"""Generate sweeps/isit_transfer_p1b_manifest.csv: P1 extension of ZC6 (78,60) down to FER 1e-4 (author request
2026-12-15).  Same 42 alpha x ms_scale variants (ms_offset 0), SEARCH stream, beta=0/T=155 dump + exact beta/T
replay, same runner (isit_transfer_p1_run.py) and output layout (RESULTS/isit_transfer/p1/raw/ZC6_78_60/snr*/),
so isit_transfer_p1_collect.py picks the points up.  Task ids start at 101 (no clash with P1's tasks/task0NN.json).

Grid 5.625 ... 6.625 dB, step 0.25: no published n78 data above 5.375 dB; a local transfer-config scout
(2026-12-15, repro stream batches 100+, 0.6-2.0 M frames) gave FER 4.17e-4 / 2.49e-4 / 1.40e-4 / 7.50e-5 at
5.625 / 5.875 / 6.125 / 6.375 dB -> transfer crosses 1e-4 near 6.25 dB (bracketed by 6.125 / 6.375); 6.625 dB
(FER ~4e-5, extrapolated) is a margin point for weaker variants.  Frames: transfer expects >= 600 FE at
5.625-6.375 dB (as P1 at n78) and >= 300 FE at the margin point 6.625 dB.
NOT `uv run`.
"""
import csv
import math
from pathlib import Path

import isit_transfer_generate_p1_manifest as g1

SW = Path(__file__).resolve().parent
SCOUT = {5.625: 4.17e-4, 5.875: 2.49e-4, 6.125: 1.40e-4, 6.375: 7.50e-5, 6.625: 4.0e-5}
TARGET = {5.625: 600, 5.875: 600, 6.125: 600, 6.375: 600, 6.625: 300}
WALL_S_PER_FRAME_VARIANT = 5.2e-6  # 16 cpus, measured locally: frame generation + decode + replay/compress


def main():
    with open(SW / "isit_transfer_p1_manifest.csv") as f:
        tmpl = next(r for r in csv.DictReader(f) if r["code"] == "ZC6_78_60")
    rows = []
    for i, (snr, fer) in enumerate(SCOUT.items()):
        nb = math.ceil(TARGET[snr] / fer / g1.BATCH)
        frames = nb * g1.BATCH
        wall_h = frames * 42 * WALL_S_PER_FRAME_VARIANT / 3600
        rows.append(dict(tmpl, task=101 + i, stage="P1b", snr=snr, n_batches=nb, frames=frames,
                         target_fe_transfer=TARGET[snr], fer_ref=fer,
                         fer_ref_source="local scout 2026-12-15 (repro stream, transfer config)"
                         + (" extrapolated" if snr == 6.625 else ""),
                         expected_fe_transfer=round(frames * fer, 1), est_core_h=round(wall_h * 16, 2)))
    out = SW / "isit_transfer_p1b_manifest.csv"
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(out, [(r["task"], r["snr"], r["frames"], r["est_core_h"]) for r in rows],
          "total core-h", round(sum(r["est_core_h"] for r in rows), 1))


if __name__ == "__main__":
    main()
