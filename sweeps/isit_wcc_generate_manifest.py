# pylint: disable=invalid-name
"""Generate sweeps/isit_wcc_manifest.csv (WCC production rows) and print the core-h estimate.

Goal A (tasks 1-99): the two missing controls bsd2048rt_b6.5 (W 64, beta 6.5) and bsd2048rtW_b5 (W 1024, beta 5) on
  the Task 1 TEST batches holding both existing cells (source "common": 3.0 dB 32 batches = paired 0-9 + ext 10-31;
  3.5 dB 302 batches = paired + ext), no stop.  At 3.5 dB additionally the 50 Task 1 moreW batches (source "onlyW",
  bsd2048rtW only) with bsd2048rt + both controls, so that all four cells share 7.04M frames there (the W 1024 / beta 5
  cell is expected to have ~290 FE on the 302 common batches alone, below the 300 FE target).
Goal B (tasks 101-199): bsd2048; bsd2048b256t; bsd2048rt at 4.25 dB on TEST batches 0 .. b1-1 (source "range",
  first use of the 4.25 dB TEST stream), interleaved over shards; stop once the combined FE of all three >= 300.
Cost model (core-ms per frame and decoder, decode time x 32 threads): measured in Task 1 where the configuration
exists (shard json seconds); new cells scaled by their validation effort ratio (RESULTS/sec4c_rt2048/valid_rank.json,
wstudy_3_3.5_4.json): W 64 beta 6.5 ~ beta 6 effort (0.59 / 0.50 x transfer), W 1024 beta 5 1.67 / 1.48 x transfer.
4.25 dB: 1.8 ms fixed per frame + 40 us per BP iteration (fit to Task 1 3.0 / 4.0 dB), effort ~ 11 BP it./frame.
FER at 4.25 dB assumed 2.3e-6 (rt, b256t) / 3.0e-6 (transfer) from the 3.0-4.0 dB slope (assumption, not data).
  .venv-isit/bin/python sweeps/isit_wcc_generate_manifest.py
NOT `uv run`.
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import isit_wcc_common as W  # noqa: E402

OUT = W.HERE / "isit_wcc_manifest.csv"
FIELDS = ["task", "goal", "group", "code", "snr", "role", "batch_size", "shard", "nshards", "decoders",
          "stop_decoders", "target_fe", "batch_source", "n_batches", "batches_sha1", "b1", "est_core_h",
          "lib_commit", "lib_so_md5"]
CORE_MS = {(3.0, "bsd2048rt"): 30.0, (3.0, "bsd2048rt_b6.5"): 20.0, (3.0, "bsd2048rtW_b5"): 85.0,
           (3.5, "bsd2048rt"): 8.3, (3.5, "bsd2048rt_b6.5"): 5.5, (3.5, "bsd2048rtW_b5"): 32.0,
           (4.25, "bsd2048"): 2.4, (4.25, "bsd2048b256t"): 2.25, (4.25, "bsd2048rt"): 2.25}
FER425_MIN = 2.3e-6
TARGET_B = 300
B1_425 = 12000           # cap 240M frames (expected stop near 300 / 2.3e-6 = 130M frames)
A_ROWS = [(3.0, "common", 2, "bsd2048rt_b6.5;bsd2048rtW_b5"),
          (3.5, "common", 6, "bsd2048rt_b6.5;bsd2048rtW_b5"),
          (3.5, "onlyW", 1, "bsd2048rt;bsd2048rt_b6.5;bsd2048rtW_b5")]
B_SHARDS = 9


def main():
    common = dict(code=W.CODE, role="test", batch_size=W.BSZ, lib_commit=W.LIB_COMMIT, lib_so_md5=W.LIB_SO_MD5)
    rows, task = [], 1
    for snr, src, nsh, decs in A_ROWS:
        bs = W.goal_a_sets(snr)[src]
        assert bs, (snr, src)
        est = len(bs) * W.BSZ * sum(CORE_MS[(snr, d)] for d in decs.split(";")) / 1e3 / 3600 / nsh
        for k in range(nsh):
            rows.append(dict(common, task=task, goal="A", group=f"A_{src}", snr=snr, shard=k, nshards=nsh,
                             decoders=decs, stop_decoders="", target_fe="", batch_source=src, n_batches=len(bs),
                             batches_sha1=W.list_sha(bs), b1="", est_core_h=round(est, 2)))
            task += 1
    assert not W.goal_a_sets(3.0)["onlyW"]
    task = 101
    decs = "bsd2048;bsd2048b256t;bsd2048rt"
    bs = list(range(B1_425))
    need = TARGET_B / FER425_MIN
    est = need * sum(CORE_MS[(4.25, d)] for d in decs.split(";")) / 1e3 / 3600 / B_SHARDS
    for k in range(B_SHARDS):
        rows.append(dict(common, task=task, goal="B", group="B_new", snr=4.25, shard=k, nshards=B_SHARDS,
                         decoders=decs, stop_decoders=decs, target_fe=TARGET_B, batch_source="range",
                         n_batches=len(bs), batches_sha1=W.list_sha(bs), b1=B1_425, est_core_h=round(est, 2)))
        task += 1
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    for g in ("A", "B"):
        rr = [r for r in rows if r["goal"] == g]
        print(f"goal {g}: tasks {rr[0]['task']}-{rr[-1]['task']} ({len(rr)}), est {sum(r['est_core_h'] for r in rr):.1f} core-h")
    for r in rows:
        if r["shard"] == 0:
            print(f"  {r['task']} {r['group']} {r['snr']} dB x{r['nshards']} {r['decoders']} n={r['n_batches']} "
                  f"est/shard {r['est_core_h']} core-h")
    print(OUT)


if __name__ == "__main__":
    main()
