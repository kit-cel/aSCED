# pylint: disable=invalid-name
"""Generate sweeps/isit_transfer_curve_manifest.csv: BSD-B CCSDS curves = frozen TEST stage (author 2026-12-17:
validated settings, B in {64, 128, 256}, full range).

Input: --selection JSON {code: {"tag": "a1_s0.65", "beta": 5, "T": 125, "val_ratio": {snr: FE_sel/FE_transfer}}}
(written from the validation collect).  Grids: (128,64) 2.5-4.5 dB, (256,128) 2.0-3.5 dB, 0.5 dB steps.
Variants per point: B256 / B128 / B64 with the selected settings; transfer B256 (a2_s0.75, beta 5, T 155) at all
points but (128,64) 4.5 dB (its curve exists: RESULTS/budget_cap/0017).  Frames: TEST stream, every variant runs a
prefix [0, n) of the same batches; n = 1.15 x 300 / FER_est, FER_est(B256 sel) = FER_transfer(curve dat) x
val_ratio (nearest validated SNR), B128 x 1.3, B64 x 2.0 (conservative guesses -> top up if FE < 300).
Cost model: core-h per frame = c0 + c1 x transfer mean effort, fitted per code on the measured P1/P2 dumps.
Shards of <= SHARD_CORE_H core-h.  NOT `uv run`.
"""
import argparse
import csv
import glob
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np

SW = Path(__file__).resolve().parent
ROOT = SW.parent
GRID = {"CCSDS_128_64": (2.5, 3.0, 3.5, 4.0, 4.5), "CCSDS_256_128": (2.0, 2.5, 3.0, 3.5)}
DAT = {"CCSDS_128_64": "figccsds128_beam256.dat", "CCSDS_256_128": "figccsds256_beam256.dat"}
B_FACTOR = {256: 1.0, 128: 1.3, 64: 2.0}
TRANSFER_TAG = "B256_a2_s0.75_b5_T155"
SKIP_TRANSFER = {("CCSDS_128_64", 4.5)}
BATCH = 20000
SHARD_CORE_H = 64.0
LIB = dict(lib_commit="06e3651", lib_so_md5="26032045a3a0721e2de570a79ba45a33")


def dat(code):
    rows = [ln.split() for ln in open(ROOT / "docs/isit/figures/data" / DAT[code]) if ln[:1].isdigit()]
    return {float(r[0]): (float(r[1]), float(r[3])) for r in rows}  # snr -> (fer, effort excl. scoring)


def cost_model(code):
    x, y = [], []
    for js in glob.glob(str(ROOT / f"RESULTS/isit_transfer/p1/raw/{code}/snr*/*.json")):
        j = json.load(open(js))
        t = j["at_beta5_T155"]
        x.append(t["effort_sum"] / t["frames"])
        y.append(j["seconds"] * j["num_threads"] / 3600 / j["frames"])
    c1, c0 = np.polyfit(np.asarray(x), np.asarray(y), 1)
    return max(c0, 2e-7), c1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selection", required=True)
    ap.add_argument("--out", default=str(SW / "isit_transfer_curve_manifest.csv"))
    a = ap.parse_args()
    sel = json.load(open(a.selection))
    rows, task, by = [], 400, defaultdict(float)
    for code, grid in GRID.items():
        s = sel[code]
        vr = {float(k): v for k, v in s["val_ratio"].items()}
        tr = dat(code)
        c0, c1 = cost_model(code)
        for snr in grid:
            fer_t, eff_t = tr[snr]
            ratio = vr[min(vr, key=lambda v: abs(v - snr))]
            cpf = c0 + c1 * eff_t
            variants = [(f"B{B}_{s['tag']}_b{s['beta']:g}_T{s['T']}", fer_t * ratio * f) for B, f in B_FACTOR.items()]
            if (code, snr) not in SKIP_TRANSFER:
                variants.append((TRANSFER_TAG, fer_t))
            for tag, fer in variants:
                nb = max(1, math.ceil(1.15 * 300 / fer / BATCH))
                per_shard = max(1, int(SHARD_CORE_H / (cpf * BATCH)))
                for k, b0 in enumerate(range(0, nb, per_shard)):
                    b1 = min(nb, b0 + per_shard)
                    task += 1
                    est = (b1 - b0) * BATCH * cpf
                    by[code] += est
                    rows.append(dict(task=task, stage="TEST_CURVE", code=code, snr=snr, role="test", batch_size=BATCH,
                                     shard=k, variants=f"{tag}:{b0}:{b1}", fer_est=f"{fer:.3e}",
                                     expected_fe=round(fer * (b1 - b0) * BATCH, 1), est_core_h=round(est, 2),
                                     cpus=32 if est > 0.5 else 8, **LIB))
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(a.out, len(rows), "tasks", rows[0]["task"], "-", rows[-1]["task"],
          {k: round(v, 1) for k, v in by.items()}, "total", round(sum(by.values()), 1))


if __name__ == "__main__":
    main()
