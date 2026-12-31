# pylint: disable=invalid-name
"""Generate sweeps/sec4c_rt2048_test_manifest.csv (Task 1 final TEST stage; run only after selection.json is frozen).

Group "paired" (tasks 1-99): bsd2048rt;bsd2048b256t on the paired TEST batches (sweeps/isit_ec128_bigB_batches.json,
  = the batches EC / BSD-256 / retuned BSD-256 / BSD-1024 / BSD-2048 decoded), no stop.  bsd2048 (transfer) is reused
  from job 620686 on exactly these batches (bit identity verified, job 622884).
Group "ext" (tasks 101-199): bsd2048;bsd2048b256t;bsd2048rt on extension batches (ids < ext_b1 not in the paired
  set) at 2.5 / 3.0 / 3.5 / 4.0 dB until the COMBINED (paired + ext) FE of all three >= target (1000); submit after the
  paired group (afterany) so the stop rule sees the final paired counts.
Shard counts keep each task at ~10-20 core-h (cost model: cluster core-ms/frame of bsd2048, job 620686).
  .venv-isit/bin/python sweeps/sec4c_rt2048_generate_test_manifest.py [--w-pick]
NOT `uv run`.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
BS_SWEEPS = Path("/home/pj9034/aSCED/.claude/worktrees/beam_search/sweeps")
OUT = HERE / "sec4c_rt2048_test_manifest.csv"
CORE_MS = {2.0: 441.6, 2.5: 183.4, 3.0: 49.9, 3.5: 12.85, 4.0: 5.03}
FER = {2.0: 4.95e-2, 2.5: 1.372e-2, 3.0: 1.955e-3, 3.5: 2.172e-4, 4.0: 1.436e-5}
PAIRED_SHARDS = {2.0: 1, 2.5: 1, 3.0: 1, 3.5: 2, 4.0: 8}
EXT = {2.5: (20, 1), 3.0: (100, 2), 3.5: (700, 4), 4.0: (8000, 24)}  # ext_b1, shards
TARGET = 1000
FIELDS = ["task", "group", "code", "snr", "role", "batch_size", "shard", "nshards", "decoders", "stop_decoders",
          "target_fe", "n_paired", "paired_sha1", "ext_b1", "est_core_h", "lib_commit", "lib_so_md5"]


def list_sha(bs):
    return hashlib.sha1(",".join(map(str, bs)).encode()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--w-pick", action="store_true", help="add bsd2048rtW (W-study pick) to both groups")
    a = ap.parse_args()
    P = json.load(open(BS_SWEEPS / "isit_ec128_bigB_batches.json"))["points"]
    rows = []
    extra = ";bsd2048rtW" if a.w_pick else ""
    common = dict(code="CCSDS_128_64", role="test", batch_size=20000, lib_commit="06e3651",
                  lib_so_md5="26032045a3a0721e2de570a79ba45a33")
    task = 1
    for snr, nsh in PAIRED_SHARDS.items():
        p = P[f"{snr:g}"]
        assert list_sha(p["batches"]) == p["sha1"]
        est = p["n"] * 20000 * CORE_MS[snr] * (2 + a.w_pick) / 1e3 / 3600 / nsh
        for k in range(nsh):
            rows.append(dict(common, task=task, group="paired", snr=snr, shard=k, nshards=nsh,
                             decoders="bsd2048rt;bsd2048b256t" + extra, stop_decoders="", target_fe="",
                             n_paired=p["n"], paired_sha1=p["sha1"], ext_b1="", est_core_h=round(est, 2)))
            task += 1
    task = 101
    for snr, (b1, nsh) in EXT.items():
        p = P[f"{snr:g}"]
        need = max(0.0, TARGET / (0.8 * FER[snr]) - p["n"] * 20000)  # retuned FER assumed 0.8x transfer
        est = need * CORE_MS[snr] * (3 + a.w_pick) / 1e3 / 3600 / nsh
        for k in range(nsh):
            rows.append(dict(common, task=task, group="ext", snr=snr, shard=k, nshards=nsh,
                             decoders="bsd2048;bsd2048b256t;bsd2048rt" + extra,
                             stop_decoders="bsd2048;bsd2048b256t;bsd2048rt" + extra, target_fe=TARGET,
                             n_paired=p["n"], paired_sha1=p["sha1"], ext_b1=b1, est_core_h=round(est, 2)))
            task += 1
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    pe = sum(r["est_core_h"] for r in rows if r["group"] == "paired")
    ee = sum(r["est_core_h"] for r in rows if r["group"] == "ext")
    print(OUT, len(rows), "rows; paired tasks",
          [r["task"] for r in rows if r["group"] == "paired"][0], "-", [r["task"] for r in rows if r["group"] == "paired"][-1],
          f"est {pe:.1f} core-h; ext tasks", [r["task"] for r in rows if r["group"] == "ext"][0], "-",
          [r["task"] for r in rows if r["group"] == "ext"][-1], f"est {ee:.1f} core-h")


if __name__ == "__main__":
    main()
