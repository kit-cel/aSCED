# pylint: disable=invalid-name
"""Writes sweeps/beamscan_manifest.csv (104 rows), run by sweeps/beamscan_task_runner.py
(lib feature/beam-split-rules @5bfd6e1, .venv-bsr).

Every row: architecture beam, split_top_k 1, mask all (no split_allowed / split_priority), beam_initial_iters 0,
otherwise the noir beam decoder config (MSA 0.75, flooding, 5 it/round, max_iterations 1000, warm start,
target_converged 1, clamp_llr 30).
  acu = after_chunk + unsat_checks;  std = split_time + channel_llr
  maxunsat = split_policy max_unsat;  minllr = split_policy min_abs_llr
  first_prune_width 0 = off (= beam_width); the tag then says fpw{beam_width}.

rows  1-80  5G aSCED-48, pcm {H, H_ext} x beam_width {16, 32, 64, 128, 256} x first_prune_width {off, 4*bw}
            x SNR {3.0, 3.5, 4.0, 4.5}, all acu + maxunsat.  The bw16 / fpw-off rows repeat
            RESULTS/beam_rules {H,Hext}_bw16_acu_maxunsat_all (reproducibility check).
rows 81-104 CCSDS(128,64) SNR {3.0, 3.5, 4.0, 4.5} and CCSDS(256,128) SNR {2.5, 3.0, 3.5, 4.0}
            x {std minllr bw16, acu maxunsat bw16, acu maxunsat bw64 + first_prune_width 256}.
"""
import csv
from pathlib import Path

SNRS_5G = ("3.0", "3.5", "4.0", "4.5")
SNRS_CCSDS = {"CCSDS128": ("3.0", "3.5", "4.0", "4.5"), "CCSDS256": ("2.5", "3.0", "3.5", "4.0")}
PRUNING = {"std": ("split_time", "channel_llr"), "acu": ("after_chunk", "unsat_checks")}
POLICY = {"minllr": "min_abs_llr", "maxunsat": "max_unsat"}
WIDTHS = (16, 32, 64, 128, 256)
COLUMNS = ("tag", "pcm", "architecture", "beam_width", "prune_timing", "score_policy", "split_top_k",
           "split_policy", "mask", "beam_initial_iters", "first_prune_width", "snr")


def row(tag, pcm, bw, pr, pol, fpw, snr):
    pt, sp = PRUNING[pr]
    return dict(tag=tag, pcm=pcm, architecture="beam", beam_width=bw, prune_timing=pt, score_policy=sp,
                split_top_k=1, split_policy=POLICY[pol], mask="all", beam_initial_iters=0, first_prune_width=fpw,
                snr=snr)


def main():
    rows = []
    for pcm, short in (("H", "H"), ("H_ext", "Hext")):
        for bw in WIDTHS:
            for fpw in (0, 4 * bw):
                tag = f"{short}_bw{bw}_acu_maxunsat_fpw{fpw or bw}"
                rows += [row(tag, pcm, bw, "acu", "maxunsat", fpw, snr) for snr in SNRS_5G]
    for pcm in ("CCSDS128", "CCSDS256"):
        for bw, pr, pol, fpw in ((16, "std", "minllr", 0), (16, "acu", "maxunsat", 0), (64, "acu", "maxunsat", 256)):
            tag = f"{pcm}_bw{bw}_{pr}_{pol}" + (f"_fpw{fpw}" if fpw else "")
            rows += [row(tag, pcm, bw, pr, pol, fpw, snr) for snr in SNRS_CCSDS[pcm]]
    assert len(rows) == 104 and len({(r["tag"], r["snr"]) for r in rows}) == 104
    path = Path(__file__).resolve().parent / "beamscan_manifest.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows -> {path}")


if __name__ == "__main__":
    main()
