# pylint: disable=invalid-name
"""Runs ONE row of sweeps/irblocks_manifest.csv: explore-then-complete (EC) on the
5G (aSCED-48) code extended by an ARBITRARY set of IR-VN candidate blocks.

Which IR blocks help EC, and how many? The base PCM H (88x154, k=66, state VNs
0..21 punctured) is extended by the chosen Zc=11 candidate-row blocks of the
shortened BG2 (Codes/build_ir_vn_extended_pcm.load_base_pcm_and_candidates: 34
blocks, rows H_full[88:, :154]); each new row gets its own degree-1, punctured IR
VN column (identity), exactly as build_ir_vn_extended_pcm does for contiguous
blocks. Transmitted bits are always columns 22..153 (132 bits, rate 66/132).

Manifest column `ir_blocks`: candidate block indices, ';'-separated, or
'first:<b>' (= blocks 0..b-1). blocks "0;1" reproduces sweeps/noir_task_runner.py
pcm=H_ext bit-for-bit (checked by --verify). Optional column `target_errors`
overrides --target-errors for that row. All other columns and the decoder config
are those of sweeps/noir_task_runner.py (reused, not copied: run() is called with
this module's code builder).

  .venv-comb/bin/python sweeps/irblocks_task_runner.py --manifest sweeps/irblocks_manifest.csv \\
      --row 1 --results-subdir irblocks --target-errors 300 --max-transmissions 10000000000
Needs .venv-comb (lib feature/ec-combined @03f759c); NOT `uv run`.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import noir_task_runner as base  # noqa: E402
from Codes.build_ir_vn_extended_pcm import (  # noqa: E402
    VN_TYPE_IR, VN_TYPE_STATE, build_ir_vn_code, load_base_pcm_and_candidates)

ZC = 11


def parse_blocks(spec):
    spec = spec.strip()
    if spec.startswith("first:"):
        return list(range(int(spec.split(":", 1)[1])))
    return [int(b) for b in spec.split(";") if b.strip() != ""]


def build_blocks_code(blocks):
    H, cand, number_vns, nblk = load_base_pcm_and_candidates()
    H = np.asarray(H, dtype=int)
    m, n0 = H.shape
    if not blocks:
        raise ValueError("empty ir_blocks: use noir_task_runner pcm=H for the plain code")
    if len(set(blocks)) != len(blocks) or min(blocks) < 0 or max(blocks) >= nblk:
        raise ValueError(f"bad ir_blocks {blocks} (0..{nblk - 1}, no repeats)")
    C = np.vstack([cand[b * ZC:(b + 1) * ZC] for b in blocks]).astype(int) % 2
    D = C.shape[0]
    H_ext = np.block([[H, np.zeros((m, D), dtype=int)], [C, np.eye(D, dtype=int)]])
    n = n0 + D
    ir = np.arange(n0, n)
    state = np.arange(2 * ZC)
    vn_type = np.zeros(n, dtype=np.int64)
    vn_type[state] = VN_TYPE_STATE
    vn_type[ir] = VN_TYPE_IR
    k = n0 - m  # H full row rank (88); the identity block keeps the extension full rank
    return dict(pcm="H_ext", H=H_ext, k=k, n=n, puncturing=np.concatenate([state, ir]), vn_type=vn_type,
                blocks=list(blocks))


def verify():
    ref = build_ir_vn_code(num_ad_blocks=2, block_offset=0)
    mine = build_blocks_code([0, 1])
    assert np.array_equal(np.asarray(ref["H_ext"], dtype=int), mine["H"])
    assert np.array_equal(np.asarray(ref["combined_puncturing"]), mine["puncturing"])
    assert np.array_equal(base.vn_type_array(ref), mine["vn_type"])
    assert ref["k"] == mine["k"] == 66
    import galois
    for blocks in ([0], [10], [19], [33], list(range(34))):
        c = build_blocks_code(blocks)
        assert int(np.linalg.matrix_rank(galois.GF2(c["H"]))) == c["n"] - 66, blocks
    return "blocks [0,1] == build_ir_vn_code(2, 0); k = 66 for [0], [10], [19], [33], all 34"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest")
    ap.add_argument("--row", type=int)
    ap.add_argument("--results-subdir", default="irblocks")
    ap.add_argument("--results-root", default=str(base.RESULTS_ROOT))
    ap.add_argument("--target-errors", type=int, default=base.TARGET_ERRORS)
    ap.add_argument("--max-transmissions", type=int, default=base.MAX_TRANSMISSIONS)
    ap.add_argument("--num-threads", type=int, default=None)
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args()
    if a.verify:
        print(verify())
        return
    with open(a.manifest) as f:
        row = list(csv.DictReader(f))[a.row - 1]
    blocks = parse_blocks(row["ir_blocks"])
    code = build_blocks_code(blocks)
    base.build_code = lambda pcm: code  # run() builds the code through this hook
    row = dict(row, pcm="H_ext")
    te = int(base.cell(row, "target_errors") or a.target_errors)
    snr = float(row["snr"])
    task_dir = Path(a.results_root) / a.results_subdir / f"{a.row:04d}_{row['tag']}_snr{snr:g}"
    task_dir.mkdir(parents=True, exist_ok=True)
    print(f"Row {a.row}: {row}  blocks={blocks}  H_ext {code['H'].shape}", flush=True)
    out = base.run(row, task_dir, target_errors=te, max_transmissions=a.max_transmissions, num_threads=a.num_threads)
    out["ir_blocks_list"] = blocks
    with open(task_dir / "result.json", "w") as f:
        json.dump(out, f, indent=2)
    flag = "" if out["errors"] >= te else f"  WARNING: <{te} frame errors"
    print(f"  -> [{out['m']}x{out['n']} k={out['k']}] FER={out['fer']:.4g} ({out['errors']}/{out['trials']}), "
          f"wall={out['wall_seconds']:.1f}s effort={out.get('average_beam_search_effort', float('nan')):.2f}{flag}")
    if "oracle" in out:
        print(f"  splits by type: {out['oracle'].get('consistent_splits_by_vn_type')}  outcomes: "
              f"{ {k: v for k, v in out['oracle'].get('outcome_counts', {}).items() if v} }")


if __name__ == "__main__":
    main()
