"""Builds sweeps/phase3_manifest.csv for the Phase 3 SLURM sweep (one row per
(config, SNR) task, matching the repo's existing manifest-array convention,
see sweeps/sequential_rl_array.sbatch / run_manifest_array.sbatch).

Three investigations, per the owner's request (2026-11-09):

  A. num_ad_blocks_sweep: num_ad_blocks in 1..10, one representative beam
     config (beam_width=32, max_iterations=1000, target_converged=1,
     split_top_k=1) -- isolates the effect of IR-VN count.
  B. mpg_comparison: beam_width=16 beam search (max_iterations in {32,1000})
     vs. the EXISTING aSCED-48 ensemble decoder run in fixed_sequential mode
     at members_per_group=16 -- both at target_converged/target_num_converged
     in {1,6}. Times execution and records effort/latency on both sides.
  C. quadsplit_ablation: beam_width in {16,32}, split_top_k in {1,2}
     (quad-split = splitting on the 2 smallest |LLR| eligible VNs at once,
     4 children per split event instead of 2), target_converged in {1,6},
     at num_ad_blocks=2 / max_iterations=1000 (generous budget only -- see
     scope note in the dashboard).

All beam rows use num_ad_blocks=2 (matching the existing Phase 2 waterfall
code) except group A, which is itself the num_ad_blocks sweep.
"""
import csv
from pathlib import Path

SNR_GRID = [2.0, 2.5, 3.0, 3.5, 4.0]
OUT = Path(__file__).parent / "phase3_manifest.csv"

rows = []


def add_beam(tag, group, num_ad_blocks, beam_width, max_iterations, target_converged, split_top_k):
    for snr in SNR_GRID:
        rows.append({
            "group": group, "kind": "beam", "tag": tag,
            "num_ad_blocks": num_ad_blocks, "beam_width": beam_width,
            "max_iterations": max_iterations, "target_converged": target_converged,
            "split_top_k": split_top_k, "members_per_group": "", "target_num_converged": "",
            "snr": snr,
        })


def add_sequential(tag, group, members_per_group, target_num_converged):
    for snr in SNR_GRID:
        rows.append({
            "group": group, "kind": "sequential", "tag": tag,
            "num_ad_blocks": "", "beam_width": "", "max_iterations": "", "target_converged": "",
            "split_top_k": "", "members_per_group": members_per_group,
            "target_num_converged": target_num_converged, "snr": snr,
        })


# --- A. num_ad_blocks sweep (1..10), beam_width=32, max_it=1000, target_converged=1 ---
for nab in range(1, 11):
    add_beam(f"numblocks_{nab}", "num_ad_blocks_sweep",
              num_ad_blocks=nab, beam_width=32, max_iterations=1000,
              target_converged=1, split_top_k=1)

# --- B. beam16 vs sequential-mpg16, target_converged/target_num_converged in {1,6} ---
for tc in (1, 6):
    add_beam(f"mpg_beam16_max32_tc{tc}", "mpg_comparison",
              num_ad_blocks=2, beam_width=16, max_iterations=32,
              target_converged=tc, split_top_k=1)
    add_beam(f"mpg_beam16_max1000_tc{tc}", "mpg_comparison",
              num_ad_blocks=2, beam_width=16, max_iterations=1000,
              target_converged=tc, split_top_k=1)
    add_sequential(f"mpg_sequential_tc{tc}", "mpg_comparison",
                    members_per_group=16, target_num_converged=tc)

# --- C. quad-split ablation: beam_width in {16,32} x split_top_k in {1,2} x target_converged in {1,6} ---
for tc in (1, 6):
    for bw in (16, 32):
        for stk in (1, 2):
            add_beam(f"quad_bw{bw}_stk{stk}_tc{tc}", "quadsplit_ablation",
                      num_ad_blocks=2, beam_width=bw, max_iterations=1000,
                      target_converged=tc, split_top_k=stk)

fieldnames = ["group", "kind", "tag", "num_ad_blocks", "beam_width", "max_iterations",
              "target_converged", "split_top_k", "members_per_group", "target_num_converged", "snr"]
with open(OUT, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fieldnames)
    w.writeheader()
    w.writerows(rows)

print(f"Wrote {len(rows)} rows to {OUT}")
print(f"SLURM array range: 1-{len(rows)}")
