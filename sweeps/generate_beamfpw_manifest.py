# pylint: disable=invalid-name
"""Writes sweeps/beamfpw_manifest.csv, run by sweeps/beamfpw_task_runner.py (lib feature/beam-prune-stats @d691277,
.venv-fps: feature/beam-tc-earlystop @2d1379e + oracle `prune_stats`, decoding bit-identical to 2d1379e).

first_prune_width (fpw) scan of the acu_maxunsat beam decoder on plain H (88x154, 5G aSCED-48 code):
architecture beam, prune_timing after_chunk, score_policy unsat_checks, split_policy max_unsat, split_top_k 1,
mask all, beam_initial_iters 0, 5 it/round, max_iterations 1000 (noir beam config, oracle_trace on).

rows  1-20  bw64, fpw {64, 128, 256, 512, 1024} x SNR {3.0, 3.5, 4.0, 4.5}, esD5K5
rows 21-40  bw16, fpw {16, 32, 64, 128, 256}   x SNR {3.0, 3.5, 4.0, 4.5}, esD5K5
rows 41-46  bw64 tc1 (target_converged 1, no early-stop rule), fpw {128, 512, 1024} x SNR {3.5, 4.0}
            (tc1 fpw 64 / 256 = RESULTS/beam_scan rows 17-24).
esD5K5 = exactly beamtc_manifest's Part B rule: target_converged 64 distinct + stop_extra_rounds 5 +
accept_max_discrepancy 5 * L_c (L_c = 2 * 10^(snr/10), LLR units). bw64 fpw256 esD5K5 is re-run (also in
RESULTS/beam_tc 0057-0060, old lib without prune_stats) so every point carries the first-prune statistics.
"""
import csv
from pathlib import Path

SNRS = ("3.0", "3.5", "4.0", "4.5")
COLUMNS = ("tag", "pcm", "architecture", "beam_width", "prune_timing", "score_policy", "split_top_k",
           "split_policy", "mask", "beam_initial_iters", "first_prune_width", "target_converged",
           "target_converged_distinct", "stop_extra_rounds", "accept_max_discrepancy", "snr")


def row(bw, fpw, es, snr):
    tag = f"H_bw{bw}_acu_maxunsat_fpw{fpw}_" + ("esD5K5" if es else "tc1")
    return dict(tag=tag, pcm="H", architecture="beam", beam_width=bw, prune_timing="after_chunk",
                score_policy="unsat_checks", split_top_k=1, split_policy="max_unsat", mask="all",
                beam_initial_iters=0, first_prune_width=fpw, target_converged=64 if es else 1,
                target_converged_distinct=int(es), stop_extra_rounds=5 if es else 0,
                accept_max_discrepancy=f"{5.0 * 2 * 10 ** (float(snr) / 10):.6f}" if es else -1, snr=snr)


def main():
    rows = [row(64, fpw, True, s) for fpw in (64, 128, 256, 512, 1024) for s in SNRS]
    rows += [row(16, fpw, True, s) for fpw in (16, 32, 64, 128, 256) for s in SNRS]
    rows += [row(64, fpw, False, s) for fpw in (128, 512, 1024) for s in ("3.5", "4.0")]
    assert len(rows) == 46 and len({(r["tag"], r["snr"]) for r in rows}) == len(rows)
    path = Path(__file__).resolve().parent / "beamfpw_manifest.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows -> {path}")


if __name__ == "__main__":
    main()
