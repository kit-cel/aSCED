# pylint: disable=invalid-name
"""Runs ONE row of sweeps/finetune_manifest.csv (sweeps/generate_finetune_manifest.py): ISIT fine-tuning of the
headline S1 beam (docs/isit/ISIT_HANDOFF_beam_search.md D1 / T1 / T2). Exactly sweeps/beamcap_task_runner.py (5G
path: same decoder, Simulation_Env, oracle_trace, result.json incl. the scored-candidate counters of lib
channel-code-lib2 feature/beam-cap @2961076, .venv-cap) plus two manifest columns:
  iters_per_round   BP iterations per chunk I (noir_task_runner.make_config hard-codes 5; set after it).
                    The root BP gate is the separate option beam_initial_iters (manifest column; 5 here, so the
                    gate stays 5 iterations whatever I is).
  pcm               H (rate 1/2, 88x154) | H_r13 (rate 1/3) | H_r23 (rate 2/3): 5G NR BG2, Zc = 11, K = 66
                    (K_b = 6, the 4 filler columns 6..9 removed), first 2 Zc = 22 columns punctured, rate matching
                    by the 5G circular buffer (rv 0): the E = n_tx transmitted bits are columns 22..22+E-1, H =
                    the first E/Zc + 2 - 6 base rows (+ 4 core rows) and E/Zc + 2 base columns:
                      H_r23: E = 99  -> H 55 x 121  (rows 0..4, cols 0..120),  k = 66, R = 66/99  = 2/3
                      H_r13: E = 198 -> H 154 x 220 (rows 0..13, cols 0..219), k = 66, R = 66/198 = 1/3
                    = Codes/build_ir_vn_extended_pcm.load_base_pcm_and_candidates(n_simul=E) (the TCOM npz slice;
                    asserted equal to Codes/generate_5G_LDPC.generate_5G_LDPC(2, 66, E): no shortening, P = 0..21).
result.json additionally: iters_per_round, code_info.

  .venv-cap/bin/python sweeps/finetune_task_runner.py --manifest sweeps/finetune_manifest.csv \\
      --row 1 --results-subdir finetune_chunk --target-errors 300 --max-transmissions 10000000000
NOT `uv run`.
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beamcap_task_runner  # noqa: E402,F401  (installs the S1 / stop / cap options)
import beamrules_task_runner as br  # noqa: E402
import beamfpw_task_runner as fpw  # noqa: E402
import noir_task_runner as base  # noqa: E402

RATE_CODES = {"H_r23": 99, "H_r13": 198, "H_r12": 132}


def build_rate_code(n_tx):
    """5G NR BG2 Zc 11 K 66 rate-matched to E = n_tx transmitted bits (see module doc)."""
    import galois
    from Codes.build_ir_vn_extended_pcm import VN_TYPE_STATE, load_base_pcm_and_candidates
    from Codes.generate_5G_LDPC import generate_5G_LDPC
    H, _, nv, _ = load_base_pcm_and_candidates(n_simul=n_tx)
    H = np.asarray(H, dtype=int)
    H5, P, S, Z, _ = generate_5G_LDPC(2, 66, n_tx)
    assert Z == 11 and len(S) == 0 and np.array_equal(np.sort(P), np.arange(22)), (Z, len(S), P)
    assert np.array_equal(H, np.asarray(H5, dtype=int)), "npz slice != generate_5G_LDPC"
    m, n = H.shape
    k = n - int(np.linalg.matrix_rank(galois.GF2(H)))
    assert k == 66 and n - 22 == n_tx, (k, n)
    vn_type = np.zeros(n, dtype=np.int64)
    vn_type[:22] = VN_TYPE_STATE
    return dict(pcm=f"n_tx{n_tx}", H=H, k=k, n=n, puncturing=np.arange(22), vn_type=vn_type, base=None)


_orig_build_code = base.build_code


def build_code(pcm):
    if pcm in RATE_CODES:
        d = build_rate_code(RATE_CODES[pcm])
        d["pcm"] = pcm
        return d
    return _orig_build_code(pcm)


base.build_code = build_code
for _p in RATE_CODES:
    br.MASKS[_p] = ("all",)

ITERS = {"value": 5}
_orig_make_config = base.make_config  # noir's verbatim config (iters_per_round = 5)


def make_config(*args, **kw):
    cfg = _orig_make_config(*args, **kw)
    cfg.iters_per_round = int(ITERS["value"])
    return cfg


base.make_config = make_config  # br.install() wraps this one (it has no _beamrules_orig attribute)


def main():
    args = dict(zip(sys.argv[1::2], sys.argv[2::2]))
    if "--results-subdir" not in sys.argv:
        sys.argv += ["--results-subdir", "finetune_chunk"]
        args["--results-subdir"] = "finetune_chunk"
    with open(args["--manifest"]) as f:
        row = list(csv.DictReader(f))[int(args["--row"]) - 1]
    ITERS["value"] = int(base.cell(row, "iters_per_round") or 5)
    fpw.main()
    root = Path(args.get("--results-root", str(base.RESULTS_ROOT))) / args["--results-subdir"]
    task_dir = next(root.glob(f"{int(args['--row']):04d}_*"))
    out = json.load(open(task_dir / "result.json"))
    rec = out.get("oracle", {}).get("iters_per_round")
    assert rec == ITERS["value"], f"oracle recorded iters_per_round {rec} != {ITERS['value']}"
    code = build_code(row["pcm"])
    out["iters_per_round"] = ITERS["value"]
    out["code_info"] = dict(pcm=row["pcm"], m=int(code["H"].shape[0]), n=int(code["n"]), k=int(code["k"]),
                            n_tx=int(code["n"] - len(code["puncturing"])), punctured=[0, 21],
                            rate=code["k"] / (code["n"] - len(code["puncturing"])))
    with open(task_dir / "result.json", "w") as f:
        json.dump(out, f, indent=2)
    trace = task_dir / "oracle_trace.json"
    if trace.exists():  # large and not needed (summary is in result.json["oracle"])
        trace.unlink()


if __name__ == "__main__":
    main()
