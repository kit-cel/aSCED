# pylint: disable=invalid-name
"""Generate sweeps/sec4c_rt2048_manifest.csv (Task 1 dump stages; rows are only ever APPENDED, task ids stable).

Stages (task id ranges):
  S1   1-99    search stream rt2048_search (9), 3.0 / 3.5 dB: alpha {0.5,1,1.5,2,2.5} at scale 0.675, scale
               {0.6,0.625,0.65,0.7,0.725,0.75} at alpha 1, transfer a2_s0.75 (12 variants, one task per variant/snr)
  S2   101-199 search stream: joint refinement around the S1 leaders (--s2 tags)
  VAL  201-299 validation stream rt2048_valid (10), 3.0 / 3.5 / 4.0 dB (--val tags)
  WS   301-399 validation stream, W study: selected (alpha, scale) at W 32 / 128 / 256 (--ws tags)
Frames: batches of 20000; sized so the transferred BSD-2048 expects >= 300 FE (FER of bsd2048 on the TEST stream,
RESULTS/isit_ec128_bigB/summary.json: 1.955e-3 / 2.172e-4 / 1.436e-5 at 3.0 / 3.5 / 4.0 dB) x frame factor.
Cost estimate = cluster core-ms/frame of the bsd2048 TEST decode (job 620686) x a measured dump factor (beta = 0
effort / beta = 5 effort, local pilot) x frames.
  .venv-isit/bin/python sweeps/sec4c_rt2048_generate_manifest.py --stage S1
NOT `uv run`.
"""
import argparse
import csv
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "sec4c_rt2048_manifest.csv"
FER_B2048 = {3.0: 1.955e-3, 3.5: 2.172e-4, 4.0: 1.436e-5}
CORE_MS = {3.0: 49.9, 3.5: 12.85, 4.0: 5.03}          # cluster, bsd2048 beta 5 / T 155 (job 620686)
DUMP_FACTOR = {3.0: 1.3, 3.5: 1.4, 4.0: 1.6}         # beta 0 / beta 5 (effort ratio of the local pilot, rounded up)
W_FACTOR = {32: 0.8, 64: 1.0, 128: 1.5, 256: 2.5, 512: 4.0, 1024: 6.0}  # rough
BSZ = 20000
S1 = (["a0.5_s0.675", "a1_s0.675", "a1.5_s0.675", "a2_s0.675", "a2.5_s0.675"]
      + ["a1_s0.6", "a1_s0.625", "a1_s0.65", "a1_s0.7", "a1_s0.725", "a1_s0.75"] + ["a2_s0.75"])
FIELDS = ["task", "stage", "code", "snr", "role", "variant", "b0", "b1", "batch_size", "frames", "exp_fe_transfer",
          "est_core_h", "shard", "nshards", "lib_commit", "lib_so_md5"]
STAGE = {"S1": (1, "rt2048_search", (3.0, 3.5), 1.0, 1), "S2": (101, "rt2048_search", (3.0, 3.5), 1.0, 1),
         "S2_40": (151, "rt2048_search", (4.0,), 1.0, 4),
         "VAL": (201, "rt2048_valid", (3.0, 3.5, 4.0), 1.3, 4), "WS": (301, "rt2048_valid", (3.0, 3.5), 1.3, 1),
         "WS_40": (351, "rt2048_valid", (4.0,), 1.3, 4)}


def rows_for(stage, tags, start):
    _t0, role, snrs, factor, nsh40 = STAGE[stage]
    rows, task = [], start
    for snr in snrs:
        nb = math.ceil(factor * 300 / FER_B2048[snr] / BSZ)
        nsh = nsh40 if snr == 4.0 else 1
        for tag in tags:
            W = int(tag.split("_W")[1]) if "_W" in tag else 64
            for k in range(nsh):
                b0, b1 = k * nb // nsh, (k + 1) * nb // nsh
                fr = (b1 - b0) * BSZ
                est = fr * CORE_MS[snr] * DUMP_FACTOR[snr] * W_FACTOR[W] / 1e3 / 3600
                rows.append(dict(task=task, stage=stage.split("_")[0], code="CCSDS_128_64", snr=snr, role=role,
                                 variant=tag, b0=b0, b1=b1, batch_size=BSZ, frames=fr,
                                 exp_fe_transfer=round(FER_B2048[snr] * fr, 1), est_core_h=round(est, 2), shard=k,
                                 nshards=nsh, lib_commit="06e3651", lib_so_md5="26032045a3a0721e2de570a79ba45a33"))
                task += 1
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True, choices=sorted(STAGE))
    ap.add_argument("--tags", default=None, help="semicolon list (S1 default: the S1 grid)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    old = list(csv.DictReader(open(OUT))) if OUT.exists() else []
    tags = a.tags.split(";") if a.tags else (S1 if a.stage == "S1" else None)
    assert tags, "--tags required"
    used = [int(r["task"]) for r in old if int(r["task"]) >= STAGE[a.stage][0]
            and int(r["task"]) < STAGE[a.stage][0] + 50]
    start = max(used) + 1 if used else STAGE[a.stage][0]
    new = rows_for(a.stage, tags, start)
    have = {(r["stage"], float(r["snr"]), r["variant"], int(r["b0"])) for r in old}
    new = [r for r in new if (r["stage"], r["snr"], r["variant"], r["b0"]) not in have]
    est = sum(r["est_core_h"] for r in new)
    print(f"{a.stage}: {len(new)} new rows, tasks {new[0]['task'] if new else '-'}-{new[-1]['task'] if new else '-'}, "
          f"est {est:.1f} core-h")
    for r in new:
        print("  ", r["task"], r["snr"], r["variant"], r["b0"], r["b1"], r["est_core_h"])
    if not a.dry_run and new:
        with open(OUT, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(old + new)


if __name__ == "__main__":
    main()
