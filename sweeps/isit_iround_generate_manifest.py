"""Manifests of the ISIT round-length / path-budget study (docs/isit/iround/STATUS.md).
  pilot : search stream (role iround_search), BSD-256 headline with common root/child limit I in {4,5,6,7,8,10},
          K = 5, T in {155,130,105,80,55} (one decode at 155 + exact replay of the shorter budgets), 3.0 and 4.0 dB.
          Frames: 3.0 dB 100 x 20000 = 2e6 (~880 FE at the baseline), 4.0 dB 4000 x 20000 = 8e7 (~800 FE).
  controls : same stream / frames / SNRs as the pilot (paired with its I = 5 baseline), lib "stopit" (bit-identical
          for K variants, verified): root fixed at 5 with child rounds I in {7,8,10} (K 5), and the fixed 25-it.
          allowance (A 25, lib stop_extra_iters) for the baseline I = 5 and for I = 10 with a 5-it. root;
          T in {155,130,105,80}. Decided 12-19: I_round = 5 stays; the controls test longer CHILD rounds with the
          matched 5-it. gate.
Run from the beam_search worktree root: python3 sweeps/isit_iround_generate_manifest.py pilot|controls
"""
import csv
import sys

COLS = ["task", "stage", "code", "snr", "role", "variant", "T_list", "batch_size", "shard", "batch0", "batch1",
        "verify_batches", "est_core_h"]
T_PILOT = "155;130;105;80;55"
# measured (RESULTS/isit_revision/beam, cluster, 32 threads): core-s per frame of the I = 5 baseline at T = 155
CORE_S = {3.0: 7.1e-3, 4.0: 2.24e-4}
# effort factor vs I = 5 (RESULTS/finetune_chunk, root fixed at 5, T = 1000; a common root lowers it) + replay/verify
FACTOR = {4: 1.0, 5: 1.0, 6: 1.1, 7: 1.15, 8: 1.2, 10: 1.35}


# measured on the pilot (job 617764, I = 5, T 155 incl. replay + verify): 3.0 dB 3.4 core-h / 2e6 frames,
# 4.0 dB 13.2 core-h / 8e7 frames (the 4.0 dB value above was 2.6x too low)
CORE_S_MEAS = {3.0: 6.1e-3, 4.0: 5.9e-4}
T_CTRL = "155;130;105;80"
CTRL_VARIANTS = ("I7_root5_K5", "I8_root5_K5", "I10_root5_K5", "I5_root5_A25", "I10_root5_A25")


def controls():
    rows, t = [], 1
    for snr, nb in ((3.0, 100), (4.0, 4000)):
        for v in CTRL_VARIANTS:
            est = nb * 20000 * CORE_S_MEAS[snr] * 1.1 / 3600
            rows.append(dict(task=t, stage="controls", code="BG2_132_66", snr=snr, role="iround_search", variant=v,
                             T_list=T_CTRL, batch_size=20000, shard=0, batch0=0, batch1=nb, verify_batches=1,
                             est_core_h=f"{est:.1f}", lib="stopit"))
            t += 1
    return rows


def pilot():
    rows, t = [], 1
    for snr, nb in ((3.0, 100), (4.0, 4000)):
        for I in (4, 5, 6, 7, 8, 10):
            est = nb * 20000 * CORE_S[snr] * FACTOR[I] * 1.15 / 3600
            rows.append(dict(task=t, stage="pilot", code="BG2_132_66", snr=snr, role="iround_search",
                             variant=f"I{I}_rootc_K5", T_list=T_PILOT, batch_size=20000, shard=0, batch0=0,
                             batch1=nb, verify_batches=1, est_core_h=f"{est:.1f}"))
            t += 1
    return rows


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "pilot"
    rows = {"pilot": pilot, "controls": controls}[which]()
    path = f"sweeps/isit_iround_{which}_manifest.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, COLS + (["lib"] if "lib" in rows[0] else []))
        w.writeheader()
        w.writerows(rows)
    print(path, len(rows), "tasks, est", round(sum(float(r["est_core_h"]) for r in rows), 1), "core-h")
