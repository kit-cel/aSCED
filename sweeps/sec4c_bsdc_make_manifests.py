# pylint: disable=invalid-name
"""Writes the task manifests of Task 2 (sweeps/sec4c_bsdc_<stage>_manifest.csv) for sweeps/sec4c_bsdc_run.py.
  screen1  wave 1 of the screening: the first 51 configs of sweeps/sec4c_bsdc_configs.csv, role
           bsdc_screen (11), 3.0 dB batches 0-5 (120000 frames) and 3.5 dB batches 0-39 (800000 frames)
  screen2/3 the configs given by --configs, same frames;  valid: the configs given by --configs on role bsdc_valid
           (12), same batch ranges (independent frames)
  test*:   the configs given by --configs on the TEST frames (paired plan, >= 300 FE), see TEST_SNRS / EXT_B1 / NSHARDS
Further stages are appended below as they are designed (see docs/isit/sec4c_ccsds128/bsdc/STATUS.md).
  .venv-isit/bin/python sweeps/sec4c_bsdc_make_manifests.py --stage screen1
"""
import argparse
import csv
from pathlib import Path

SWEEPS = Path(__file__).resolve().parent
COLS = ("task", "stage", "role", "config", "snr", "batch_size", "plan", "ext_b1", "target_fe", "nshards", "shard")
SCREEN_BATCHES = {3.0: (0, 6), 3.5: (0, 40)}


def configs():
    with open(SWEEPS / "sec4c_bsdc_configs.csv") as f:
        return [r["name"] for r in csv.DictReader(f)]


def write(stage, rows):
    out = SWEEPS / f"sec4c_bsdc_{stage}_manifest.csv"
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLS)
        for i, r in enumerate(rows, 1):
            w.writerow([i, stage] + list(r))
    print(out, len(rows), "tasks")


def screen(stage, names, role="bsdc_screen"):
    rows = []
    for snr, (b0, b1) in SCREEN_BATCHES.items():
        for c in names:
            rows.append((role, c, f"{snr}", 20000, f"range:{b0}:{b1}", "", "", 1, 0))
    write(stage, rows)


# TEST: role test, batch size 20000, plan "paired" (the reference batches of sweeps/isit_ec128_bigB_batches.json),
# then extension batches (ids < EXT_B1 outside the paired set) until the point has >= 300 frame errors;
# NSHARDS interleaved shards per point.
TEST_SNRS = (2.0, 2.5, 3.0, 3.5, 4.0)
EXT_B1 = {2.0: 10, 2.5: 10, 3.0: 40, 3.5: 300, 4.0: 3000}
NSHARDS = {2.0: 1, 2.5: 1, 3.0: 1, 3.5: 2, 4.0: 8}


def test(stage, names):
    rows = []
    for c in names:
        for snr in TEST_SNRS:
            for k in range(NSHARDS[snr]):
                rows.append(("test", c, f"{snr}", 20000, "paired", EXT_B1[snr], 300, NSHARDS[snr], k))
    write(stage, rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True)
    ap.add_argument("--configs", default=None, help="comma list (default: all configs of the stage)")
    a = ap.parse_args()
    if a.stage == "screen1":
        screen(a.stage, configs()[:51])
    elif a.stage.startswith("screen"):
        screen(a.stage, a.configs.split(","))
    elif a.stage.startswith("test"):
        test(a.stage, a.configs.split(","))
    elif a.stage.startswith("valid"):
        screen(a.stage, a.configs.split(","), role="bsdc_valid")
    else:
        raise SystemExit(f"unknown stage {a.stage}")


if __name__ == "__main__":
    main()
