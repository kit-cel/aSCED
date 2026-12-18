# pylint: disable=invalid-name
"""Generate sweeps/isit_transfer_p2_manifest.csv: P2 joint refinement (author go-ahead 2026-12-16).

Search stream only, ms_offset 0, beta / T by exact replay, UNCHANGED runner isit_transfer_p1_run.py, same output tree
(RESULTS/isit_transfer/p1/raw/<code>/snr*/<variant>.{npz,json}) -> isit_transfer_p1_collect.py merges P1 + P1b + P2
variants per point and checks pairing (per-batch sha1 vs the transfer run a2_s0.75).  Frames per point = P1 / P1b
(same batches 0..n_batches-1 of the search stream) so every P2 variant is paired with the P1 transfer run.
  CCSDS (128,64) 3.0/3.5/4.0, (256,128) 2.5/3.0/3.5: alpha {1, 1.5, 2} x scale {0.65, 0.675, 0.7, 0.725} minus
      a2_s0.7 (in P1) = 11 variants, one task each  -> tasks 201-266 (32 cpus)
  ZC6 (78,60) 4.875 ... 6.625 (8 points): scale {0.725, 0.775} at alpha 2, one task per point -> tasks 267-274
      (16 cpus; frame-generation bound)
Cost estimate from the MEASURED P1 per-variant core-h (allocated cpus x wall) of the nearest P1 variants.
NOT `uv run`.
"""
import csv
import glob
import json
from collections import defaultdict
from pathlib import Path

SW = Path(__file__).resolve().parent
ROOT = SW.parent
ALPHAS = (1.0, 1.5, 2.0)
SCALES = (0.65, 0.675, 0.7, 0.725)


def vtag(a, s):
    return f"a{a:g}_s{s:g}"


def main():
    base = {}
    for man in ("isit_transfer_p1_manifest.csv", "isit_transfer_p1b_manifest.csv"):
        for r in csv.DictReader(open(SW / man)):
            base.setdefault((r["code"], float(r["snr"])), r)
    # measured P1 core-h per variant (allocated cpus x wall)
    meas = defaultdict(dict)
    for js in glob.glob(str(ROOT / "RESULTS/isit_transfer/p1/raw/*/snr*/*.json")):
        j = json.load(open(js))
        meas[(j["code"], float(j["snr"]))][j["variant"]] = j["seconds"] * j["num_threads"] / 3600
    rows, task = [], 200
    for (code, snr), r in sorted(base.items(), key=lambda kv: (kv[0][0] == "ZC6_78_60", kv[0])):
        if code == "ZC6_78_60":
            continue
        m = meas[(code, snr)]
        ref = sum(m[v] for v in ("a2_s0.6", "a2_s0.7", "a2_s0.75", "a1_s0.75", "a1.5_s0.75")) / 5
        for a in ALPHAS:
            for s in SCALES:
                if (a, s) == (2.0, 0.7):
                    continue
                task += 1
                rows.append(dict(r, task=task, stage="P2", variants=vtag(a, s), est_core_h=round(ref, 3)))
    for (code, snr), r in sorted(base.items()):
        if code != "ZC6_78_60":
            continue
        m = meas[(code, snr)]
        per_var = sum(m.values()) / len(m) * 16 / 32 if snr < 5.5 else sum(m.values()) / len(m)  # P1 ran 32 cpus
        task += 1
        rows.append(dict(r, task=task, stage="P2", variants=";".join(vtag(2.0, s) for s in (0.725, 0.775)),
                         est_core_h=round(2 * per_var + 0.05, 3)))
    fields = list(rows[0])
    for x in rows:
        for k in list(x):
            if k not in fields:
                fields.append(k)
    out = SW / "isit_transfer_p2_manifest.csv"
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
