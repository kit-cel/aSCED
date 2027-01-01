# pylint: disable=invalid-name
"""W5G manifest (sweeps/isit_w5g_manifest.csv): the fixed batch plan of stream "revision" (role 5) per SNR.

Paired design: at each SNR every variant decodes the same batch range [0, NB) (the "paired range"), sized so that the
strongest variant (B2048_W1024) is expected to reach >= 300 FE with margin. B256 (= the published headline
configuration) reuses the stored RESULTS/isit_revision/beam results on the published batch range (verified:
isit_w5g_verify.py) and is decoded here only on the remaining batches of the paired range. At 2.0 / 2.5 dB no role-5
B256 result exists (the published 2.0 / 2.5 dB points are lib-internal simulations, RESULTS/isit_extension 0007 /
0010, whose frames cannot be regenerated frame by frame), so B256 is decoded on the whole paired range there
(matched control). Shard boundaries are fixed; rows are only ever appended (task ids stable), never changed.
Cost model: core-s per frame from RESULTS/isit_w5g/verify/pilot.json (stream w5g_pilot, 2.0 / 3.0 / 4.0 dB; 2.5 /
3.5 dB geometric interpolation) x SAFETY.
  .venv-isit/bin/python sweeps/isit_w5g_make_manifest.py
"""
import csv
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PILOT = ROOT / "RESULTS/isit_w5g/verify/pilot.json"
OUT = HERE / "isit_w5g_manifest.csv"
VARIANTS = ("B256", "B256_W128", "B2048_W64", "B2048_W1024")
SAFETY = 1.5
# (group, snr, batch_size, stored B256 range on role 5 (RESULTS/isit_revision/beam) or None, shard boundaries)
PLAN = [  # append only (task ids are assigned in this order)
    ("P1", 3.0, 20000, (0, 50), [0, 50, 100, 150]),
    ("P1", 4.0, 200000, (0, 200), [0, 200, 400, 600, 750]),
    ("P2", 2.0, 5000, None, [0, 10, 20]),
    ("P2", 2.5, 20000, None, [0, 10, 20]),
    ("P2", 3.5, 50000, (0, 104), [0, 104, 200, 300, 400]),
]


def cost_model():
    if not PILOT.exists():
        return None
    with open(PILOT) as f:
        p = json.load(f)["points"]
    cs = {}
    for v in VARIANTS:
        for s in (2.0, 3.0, 4.0):
            cs[(v, s)] = p[f"{v}@{s:g}"]["core_s_per_frame"]
        for s, (lo, hi) in ((2.5, (2.0, 3.0)), (3.5, (3.0, 4.0))):
            cs[(v, s)] = math.sqrt(cs[(v, lo)] * cs[(v, hi)])
    return cs


def rows():
    cs = cost_model()
    out, task = [], 0
    for group, snr, bsz, stored, bounds in PLAN:
        for v in VARIANTS:
            for b0, b1 in zip(bounds[:-1], bounds[1:]):
                task += 1
                if v == "B256" and stored is not None and b1 <= stored[1]:
                    assert b0 >= stored[0]
                    continue  # reused: stored published result on these batches
                frames = (b1 - b0) * bsz
                est = cs[(v, snr)] * frames * SAFETY / 3600 if cs else float("nan")
                out.append(dict(task=task, stage="ISIT_W5G", group=group, snr=f"{snr:.1f}", role="revision",
                                variants=v, batch_size=bsz, batch0=b0, batch1=b1, frames=frames,
                                est_core_h=f"{est:.2f}", cpus=32, lib_commit="06e3651",
                                lib_so_md5="26032045a3a0721e2de570a79ba45a33"))
    return out


def main():
    rs = rows()
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rs[0]))
        w.writeheader()
        w.writerows(rs)
    tot = {}
    for r in rs:
        tot[r["group"]] = tot.get(r["group"], 0.0) + float(r["est_core_h"])
    print(f"{len(rs)} rows -> {OUT}; est. core-h by group (x{SAFETY} safety): "
          + ", ".join(f"{g} {c:.1f}" for g, c in tot.items()))
    for r in rs:
        print(r["task"], r["group"], r["snr"], r["variants"], r["batch0"], r["batch1"], r["frames"], r["est_core_h"])


if __name__ == "__main__":
    main()
