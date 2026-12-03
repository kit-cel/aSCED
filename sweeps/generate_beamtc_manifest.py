# pylint: disable=invalid-name
"""Writes sweeps/beamtc_manifest.csv, run by sweeps/beamtc_task_runner.py
(lib feature/beam-tc-earlystop, .venv-tce; with every new option at its default the decoder is bit-identical
to feature/beam-split-rules @5bfd6e1, checked on 3 x 4000 frames incl. a target_converged=3 config).

Every row: acu_maxunsat beam = architecture beam, prune_timing after_chunk, score_policy unsat_checks,
split_policy max_unsat, split_top_k 1, mask all, beam_initial_iters 0, otherwise the noir beam decoder config
(MSA 0.75, flooding, 5 it/round, max_iterations 1000, warm start, clamp_llr 30, oracle_trace on).
Selection among the frozen (converged) paths = min fresh unsat_checks score = min channel discrepancy
D = sum_{c_i != sign L_ch,i} |L_ch,i| (unsat = 0 for every converged path) = max correlation = ML among them.

rows  1-48  pcm {H, H_ext} x {bw16 fpw64, bw64 fpw256} x target_converged {2, 4, 8} x SNR {3.0, 3.5, 4.0, 4.5},
            target_converged_distinct = 1 (only DISTINCT frozen codewords count toward target_converged).
            tc = 1 references: RESULTS/beam_scan rows {H,Hext}_bw16_acu_maxunsat_fpw64 / _bw64_..._fpw256.
rows 49-64  (--earlystop) Part B confirmation: tc 64 distinct + stop_extra_rounds 5 + accept_max_discrepancy
            t * L_c (t = 5 or 6 in |y| units, L_c = 2*10^(snr/10)) on Hext bw16/bw64, H bw64; see EARLYSTOP.
"""
import argparse
import csv
from pathlib import Path

SNRS = ("3.0", "3.5", "4.0", "4.5")
CONFIGS = ((16, 64), (64, 256))
TCS = (2, 4, 8)
COLUMNS = ("tag", "pcm", "architecture", "beam_width", "prune_timing", "score_policy", "split_top_k",
           "split_policy", "mask", "beam_initial_iters", "first_prune_width", "target_converged",
           "target_converged_distinct", "stop_extra_rounds", "accept_max_discrepancy", "snr")
# Part B confirmation rows: (tag suffix, target_converged, distinct, stop_extra_rounds, accept_max_discrepancy)
EARLYSTOP = (
    # rule A: keep running up to 5 rounds after the first freeze, but stop as soon as a frozen codeword has
    # D / L_c = sum_{flipped} |y_i| <= 5 (target_converged 64 distinct = never the binding rule)
    ("H_ext", "Hext", 16, 64, "esD5K5", 64, True, 5, 5.0, SNRS),
    ("H_ext", "Hext", 64, 256, "esD5K5", 64, True, 5, 5.0, SNRS),
    ("H", "H", 64, 256, "esD5K5", 64, True, 5, 5.0, SNRS),
    # rule B: cheaper threshold D / L_c <= 6, same cap
    ("H_ext", "Hext", 64, 256, "esD6K5", 64, True, 5, 6.0, SNRS),
)


def row(tag, pcm, bw, fpw, tc, distinct, extra, acc, snr):
    return dict(tag=tag, pcm=pcm, architecture="beam", beam_width=bw, prune_timing="after_chunk",
                score_policy="unsat_checks", split_top_k=1, split_policy="max_unsat", mask="all",
                beam_initial_iters=0, first_prune_width=fpw, target_converged=tc,
                target_converged_distinct=int(distinct), stop_extra_rounds=extra, accept_max_discrepancy=acc,
                snr=snr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--earlystop", action="store_true", help="append the Part B confirmation rows")
    a = ap.parse_args()
    rows = []
    for pcm, short in (("H", "H"), ("H_ext", "Hext")):
        for bw, fpw in CONFIGS:
            for tc in TCS:
                tag = f"{short}_bw{bw}_acu_maxunsat_fpw{fpw}_tc{tc}d"
                rows += [row(tag, pcm, bw, fpw, tc, True, 0, -1, snr) for snr in SNRS]
    assert len(rows) == 48
    if a.earlystop:
        for pcm, short, bw, fpw, suffix, tc, dist, extra, acc_y, snrs in EARLYSTOP:
            tag = f"{short}_bw{bw}_acu_maxunsat_fpw{fpw}_{suffix}"
            # accept threshold given in |y| units (D / L_c); the lib wants LLR units: x L_c = 2/sigma^2
            # = 4 R Eb/N0 = 2 * 10^(snr/10) (R = 66/132)
            rows += [row(tag, pcm, bw, fpw, tc, dist, extra,
                         (f"{acc_y * 2 * 10 ** (float(snr) / 10):.6f}" if acc_y >= 0 else -1), snr) for snr in snrs]
    assert len({(r["tag"], r["snr"]) for r in rows}) == len(rows)
    path = Path(__file__).resolve().parent / "beamtc_manifest.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows -> {path}")


if __name__ == "__main__":
    main()
