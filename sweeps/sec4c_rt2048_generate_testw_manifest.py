# pylint: disable=invalid-name
"""Generate sweeps/sec4c_rt2048_testw_manifest.csv: TEST of the W-study pick (bsd2048rtW, frozen
RESULTS/sec4c_rt2048/w_selection.json) -- only if the W study found a meaningful gain.
  pairedW (tasks 401-...): the paired TEST batches (2.0-4.0 dB), shards as the fixed-W paired group
  extW    (tasks 451-...): exactly the extension batches the fixed-W ext group decoded (2.5-4.0 dB)
  moreW   (tasks 481-...): further TEST batches (b < ext_b1, not paired / ext) with a combined-FE stop at target_fe,
                           only at the SNRs given by --more (e.g. "4.0:8"); submit with afterany on pairedW / extW
  .venv-isit/bin/python sweeps/sec4c_rt2048_generate_testw_manifest.py
NOT `uv run`.
"""
import argparse
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BS_SWEEPS = Path("/home/pj9034/aSCED/.claude/worktrees/beam_search/sweeps")
OUT = HERE / "sec4c_rt2048_testw_manifest.csv"
PAIRED_SHARDS = {2.0: 1, 2.5: 1, 3.0: 1, 3.5: 2, 4.0: 8}
EXT_SHARDS = {2.5: 1, 3.0: 1, 3.5: 4, 4.0: 16}
FIELDS = ["task", "group", "code", "snr", "role", "batch_size", "shard", "nshards", "n_paired", "paired_sha1",
          "n_batches_group", "ext_b1", "target_fe", "lib_commit", "lib_so_md5"]
EXT_B1 = {2.5: 20, 3.0: 100, 3.5: 700, 4.0: 8000}  # as the fixed-W ext group


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--more", default="", help='moreW shards per SNR, e.g. "4.0:8"')
    ap.add_argument("--target-fe", type=int, default=330)
    a = ap.parse_args()
    P = json.load(open(BS_SWEEPS / "isit_ec128_bigB_batches.json"))["points"]
    common = dict(code="CCSDS_128_64", role="test", batch_size=20000, lib_commit="06e3651",
                  lib_so_md5="26032045a3a0721e2de570a79ba45a33")
    rows, task = [], 401
    for snr, nsh in PAIRED_SHARDS.items():
        p = P[f"{snr:g}"]
        for k in range(nsh):
            rows.append(dict(common, task=task, group="pairedW", snr=snr, shard=k, nshards=nsh, n_paired=p["n"],
                             paired_sha1=p["sha1"], n_batches_group=p["n"]))
            task += 1
    task = 451
    for snr, nsh in EXT_SHARDS.items():
        p = P[f"{snr:g}"]
        n = 0
        for js in (ROOT / "RESULTS/sec4c_rt2048/test/raw/ext" / f"snr{snr:g}").glob("shard*.json"):
            n += len(json.load(open(js))["batches_done"])
        for k in range(nsh):
            rows.append(dict(common, task=task, group="extW", snr=snr, shard=k, nshards=nsh, n_paired=p["n"],
                             paired_sha1=p["sha1"], n_batches_group=n))
            task += 1
    task = 481
    for tok in filter(None, a.more.split(",")):
        snr, nsh = float(tok.split(":")[0]), int(tok.split(":")[1])
        p = P[f"{snr:g}"]
        for k in range(nsh):
            rows.append(dict(common, task=task, group="moreW", snr=snr, shard=k, nshards=nsh, n_paired=p["n"],
                             paired_sha1=p["sha1"], n_batches_group=-1, ext_b1=EXT_B1[snr], target_fe=a.target_fe))
            task += 1
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(OUT, len(rows), "rows:", ", ".join(f"{r['task']} {r['group']} {r['snr']} n={r['n_batches_group']}"
                                             for r in rows if r["shard"] == 0))


if __name__ == "__main__":
    main()
