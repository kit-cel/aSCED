# pylint: disable=invalid-name
"""Generate sweeps/isit_transfer_val_manifest.csv: VALIDATION stage (author go-ahead 2026-12-17).

Validation stream (role "valid", disjoint seeds from search), ms_offset 0, beta / T by exact replay, UNCHANGED runner
isit_transfer_p1_run.py, separate output tree RESULTS/isit_transfer/val (collect with
isit_transfer_p1_collect.py --out RESULTS/isit_transfer/val).  Frames = ceil(1.3 x search batches) for CCSDS so the
best candidates (FE ratio down to ~0.56 in search) keep >= 200 FE; ZC6 = search batches.
  CCSDS (128,64) 3.0/3.5/4.0 and (256,128) 2.5/3.0/3.5: 7 variants, one task each:
      transfer a2_s0.75; leaders a1_s0.65, a1_s0.675, a1.5_s0.65, a1.5_s0.675; attribution scale-only a2_s0.675,
      alpha-only a1_s0.75
  ZC6 (78,60) 4.875 ... 6.625: a2_s0.75, a2_s0.7, a2_s0.6 (diagnostic; strict rule keeps transfer), one task per point
Cost estimate = MEASURED search per-variant core-h at the point (allocated cpus x wall) x frame ratio.
NOT `uv run`.
"""
import csv
import glob
import json
import math
from collections import defaultdict
from pathlib import Path

SW = Path(__file__).resolve().parent
ROOT = SW.parent
CCSDS_VARIANTS = ("a2_s0.75", "a1_s0.65", "a1_s0.675", "a1.5_s0.65", "a1.5_s0.675", "a2_s0.675", "a1_s0.75")
ZC6_VARIANTS = ("a2_s0.75", "a2_s0.7", "a2_s0.6")
FRAME_FACTOR = {"CCSDS_128_64": 1.3, "CCSDS_256_128": 1.3, "ZC6_78_60": 1.0}


def main():
    base = {}
    for man in ("isit_transfer_p1_manifest.csv", "isit_transfer_p1b_manifest.csv"):
        for r in csv.DictReader(open(SW / man)):
            base.setdefault((r["code"], float(r["snr"])), r)
    meas = defaultdict(list)  # measured search core-h per variant (allocated cpus x wall)
    for js in glob.glob(str(ROOT / "RESULTS/isit_transfer/p1/raw/*/snr*/*.json")):
        j = json.load(open(js))
        meas[(j["code"], float(j["snr"]))].append(j["seconds"] * j["num_threads"] / 3600)
    rows, task = [], 300
    for (code, snr), r in sorted(base.items(), key=lambda kv: (kv[0][0] == "ZC6_78_60", kv[0])):
        m = meas[(code, snr)]
        per_var = sum(m) / len(m)
        nb = math.ceil(FRAME_FACTOR[code] * int(r["n_batches"]))
        common = dict(r, stage="VAL", role="valid", n_batches=nb, frames=nb * int(r["batch_size"]))
        if code == "ZC6_78_60":
            per_var *= 16 / 32 if snr < 5.5 else 1.0  # P1 low-SNR ZC6 ran at 32 cpus
            task += 1
            rows.append(dict(common, task=task, variants=";".join(ZC6_VARIANTS),
                             est_core_h=round(len(ZC6_VARIANTS) * per_var * FRAME_FACTOR[code] + 0.05, 3)))
            continue
        for v in CCSDS_VARIANTS:
            task += 1
            rows.append(dict(common, task=task, variants=v, est_core_h=round(per_var * FRAME_FACTOR[code], 3)))
    fields = list(rows[0])
    for x in rows:
        for k in list(x):
            if k not in fields:
                fields.append(k)
    out = SW / "isit_transfer_val_manifest.csv"
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, restval="")
        w.writeheader()
        w.writerows(rows)
    by = defaultdict(float)
    for x in rows:
        by[x["code"]] += x["est_core_h"]
    print(out, len(rows), "tasks", rows[0]["task"], "-", rows[-1]["task"], {k: round(v, 1) for k, v in by.items()},
          "total", round(sum(by.values()), 1))
    print("ZC6 tasks", [x["task"] for x in rows if x["code"] == "ZC6_78_60"])


if __name__ == "__main__":
    main()
