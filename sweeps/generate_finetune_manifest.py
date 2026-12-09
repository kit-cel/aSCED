# pylint: disable=invalid-name
"""Writes the ISIT fine-tuning manifests (docs/isit/ISIT_HANDOFF_beam_search.md T1 / T2):
  sweeps/finetune_manifest.csv        production (runner sweeps/finetune_task_runner.py, sbatch
                                      sweeps/finetune_array.sbatch, table sweeps/finetune_collect.py)
    rows  1-16  Part 1, RESULTS/finetune_chunk: headline beam on the rate-1/2 code (pcm H) with iterations per
                chunk I = iters_per_round in {2, 3, 8, 10} x 3.0 / 3.5 / 4.0 / 4.5 dB. The root BP gate stays 5
                iterations (beam_initial_iters = 5, a separate option). I = 5 = RESULTS/beam_cap rows 0009-0012
                (beam_initial_iters 0 = I = 5, identical decoder), not rerun.
    rows 25-28  Part 2 variant: H_r13 with root gate beam_initial_iters = 20 (else headline), same 4 points.
    rows 17-24  Part 2, RESULTS/rates_5g: headline beam (I = 5) on H_r23 (rate 2/3, rows 17-20) and H_r13
                (rate 1/3, rows 21-24), 4 Eb/N0 points each (chosen from the pilot, RATE_SNRS).
  sweeps/finetune_rates_manifest.csv  (code, snr) of the Part 2 points, same order (rows 1-4 r23, 5-8 r13), for
                                      sweeps/finetune_bp_array.sbatch and sweeps/finetune_osd_array.sbatch
  sweeps/finetune_pilot_manifest.csv  short pilot of the rate codes (wide Eb/N0 grid, few FE) to place the points;
                                      rows 12-13: rate 1/3, 3.2 dB, root gate 20 / 32 it (exploratory).
Headline beam: S1 (bethe_msg + 2 pm_ch, every prune), plain H, W 64, W0 128 (B 256), esD5K5 (accept
D <= 5 L_c, else K = 5 extra rounds), max_unsat, after_chunk, T 1000. L_c = 4 R Eb/N0 (R = k / n_tx).
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RATE = {"H": 66 / 132, "H_r13": 66 / 198, "H_r23": 66 / 99}
CHUNK_SNRS = (3.0, 3.5, 4.0, 4.5)
CHUNKS = (2, 3, 8, 10)
RATE_SNRS = {"H_r23": (4.0, 4.6, 5.2, 5.8), "H_r13": (2.0, 2.6, 3.2, 3.8)}  # from the pilot (RESULTS/rates_5g/pilot): beam FER ~1e-3 .. 1e-6
PILOT_SNRS = {"H_r13": (2.0, 2.5, 3.0, 3.5, 4.0), "H_r23": (3.5, 4.0, 4.5, 5.0, 5.5, 6.0)}
cols = ["tag", "part", "pcm", "iters_per_round", "architecture", "beam_width", "prune_timing", "score_policy",
        "split_top_k", "split_policy", "mask", "beam_initial_iters", "first_prune_width", "max_concurrent_decoders",
        "target_converged", "target_converged_distinct", "stop_extra_rounds", "accept_max_discrepancy",
        "prune_score", "prune_weights", "prune_stages", "prune_genie", "snr"]


def row(part, pcm, chunk, snr, gate=5):
    L_c = 4 * RATE[pcm] * 10 ** (snr / 10)
    return dict(tag=f"{pcm}_I{chunk}{f'_g{gate}' if gate != 5 else ''}_bw64_fpw128_esD5K5_S1", part=part, pcm=pcm, iters_per_round=chunk,
                architecture="beam", beam_width=64, prune_timing="after_chunk", score_policy="unsat_checks",
                split_top_k=1, split_policy="max_unsat", mask="all", beam_initial_iters=gate, first_prune_width=128,
                max_concurrent_decoders=0, target_converged=64, target_converged_distinct=1, stop_extra_rounds=5,
                accept_max_discrepancy=f"{5.0 * L_c:.6f}", prune_score="linear", prune_weights="bethe_msg:1;pm_ch:2",
                prune_stages="all", prune_genie=0, snr=snr)


def write(name, rows):
    with open(ROOT / "sweeps" / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(name, len(rows), "rows")


rows = [row("chunk", "H", c, s) for c in CHUNKS for s in CHUNK_SNRS]
for pcm, snrs in RATE_SNRS.items():
    rows += [row("rates", pcm, 5, s) for s in (snrs or ())]
# rows 25-28 (variant, not the headline): rate 1/3 with a 20-iteration root BP gate (beam_initial_iters 20) -- the
# 5-iteration gate leaves most rate-1/3 frames unconverged (pilot rows 12-13: effort 584 -> ~10 at equal-ish FER)
rows += [row("rates", "H_r13", 5, s, gate=20) for s in RATE_SNRS["H_r13"]]
write("finetune_manifest.csv", rows)
with open(ROOT / "sweeps/finetune_rates_manifest.csv", "w") as f:
    f.write("code,snr\n" + "".join(f"{p[2:]},{s}\n" for p, ss in RATE_SNRS.items() for s in (ss or ())))
# pilot rows 12-13 (exploratory, not a paper config): rate 1/3 with a longer root BP gate (beam_initial_iters 20 / 32)
write("finetune_pilot_manifest.csv", [row("pilot", p, 5, s) for p, ss in PILOT_SNRS.items() for s in ss]
      + [row("pilot", "H_r13", 5, 3.2, gate=g) for g in (20, 32)])
