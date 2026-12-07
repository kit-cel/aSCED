# pylint: disable=invalid-name
"""Writes sweeps/beamcap_manifest.csv (TODO T0 + T3 of docs/isit/ISIT_HANDOFF_beam_search.md): the headline S1 beam
(acu = after_chunk + unsat_checks, max_unsat, top_k 1, all VNs, W = beam_width 64, esD5K5, S1 = bethe_msg + 2 pm_ch
at every prune, plain H) with the hard cap B = max_concurrent_decoders on the # BP decoders run at once
(lib channel-code-lib2 feature/beam-cap, .venv-cap; also counts the scored candidates, T3). Configs:
  a  W0 128, B 128   pre-run pruning: the 256 children of the 128 unpruned paths are ranked BEFORE their chunk
                     (S1 on the post-split state) and only the best 128 run; then 128 -> 64 post-run as usual
  b  W0 64,  B 128   cap never binds (64 paths -> 128 children); = [PS] 0001-0004 / [CS1] B rows + counters
  c  W0 128, B 0     the old uncapped headline (peak 256; = [PS] 0005-0008 / [CS1] A rows) + counters
                     (5G rows 9-12; CCSDS rows 31-39, appended after the author dropped the hard cap)
5G NR BG2 Zc 11 (pcm H): 3.0 / 3.5 / 4.0 / 4.5 dB; CCSDS(128,64): 3.0..5.0; CCSDS(256,128): 2.5..4.0 (ccsds_S1 grid).
accept_max_discrepancy = 5 L_c, L_c = 4 R Eb/N0 = 2*10^(Eb/N0/10) (all codes R = 1/2).
Runner: sweeps/beamcap_task_runner.py; sbatch: sweeps/beamcap_array.sbatch; table: sweeps/beamcap_collect.py.
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SNRS = {"H": (3.0, 3.5, 4.0, 4.5), "CCSDS128": (3.0, 3.5, 4.0, 4.5, 5.0), "CCSDS256": (2.5, 3.0, 3.5, 4.0)}
CONFIGS = {"H": [("a", 128, 128), ("b", 64, 128), ("c", 128, 0)],
           "CCSDS128": [("a", 128, 128), ("b", 64, 128)], "CCSDS256": [("a", 128, 128), ("b", 64, 128)]}
cols = ["tag", "config", "pcm", "architecture", "beam_width", "prune_timing", "score_policy", "split_top_k",
        "split_policy", "mask", "beam_initial_iters", "first_prune_width", "max_concurrent_decoders",
        "target_converged", "target_converged_distinct", "stop_extra_rounds", "accept_max_discrepancy",
        "prune_score", "prune_weights", "prune_stages", "prune_genie", "snr"]
rows = []
for pcm, snrs in SNRS.items():
    for cfg, fpw, cap in CONFIGS[pcm]:
        for snr in snrs:
            rows.append(dict(tag=f"{pcm}_{cfg}_bw64_fpw{fpw}_B{cap}_esD5K5_S1", config=cfg, pcm=pcm,
                             architecture="beam", beam_width=64, prune_timing="after_chunk",
                             score_policy="unsat_checks", split_top_k=1, split_policy="max_unsat", mask="all",
                             beam_initial_iters=0, first_prune_width=fpw, max_concurrent_decoders=cap,
                             target_converged=64, target_converged_distinct=1, stop_extra_rounds=5,
                             accept_max_discrepancy=f"{5.0 * 2 * 10 ** (snr / 10):.6f}", prune_score="linear",
                             prune_weights="bethe_msg:1;pm_ch:2", prune_stages="all", prune_genie=0, snr=snr))
# Rows 31-39 (added 2026-12-07 after the author dropped the hard cap: "beam width" B := peak # concurrent BP
# decoders, so W0 128 = B 256 is allowed): CCSDS c = W0 128 uncapped, for its scored-candidate counts.
for pcm in ("CCSDS128", "CCSDS256"):
    for snr in SNRS[pcm]:
        rows.append(dict(rows[0], tag=f"{pcm}_c_bw64_fpw128_B0_esD5K5_S1", config="c", pcm=pcm, first_prune_width=128,
                         max_concurrent_decoders=0, accept_max_discrepancy=f"{5.0 * 2 * 10 ** (snr / 10):.6f}",
                         snr=snr))
assert len(rows) == 39
with open(ROOT / "sweeps/beamcap_manifest.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
print(len(rows), "rows")
