# pylint: disable=invalid-name
"""Runs ONE row of sweeps/ccsds_ec_manifest.csv: Ziv's explore-then-complete
(EC) Beam_Search_Decoder ALONE (no aSCED, no fallback) on the CCSDS (256,128)
LDPC code of the TCOM aSCED paper (Codes/CCSDS/256_128.txt, the code of
reproduce_fig4_asced_CCSDS_LDPC.py): plain PCM, no IR-VN extension, no
puncturing, random codewords (G_Encoder_config, as in the reference script),
scope "all".

Baselines on disk (same code, random codewords, SPA flooding 32 iterations per
path, 1650-2040 FE per point): /home/pj9034/aSCED/RESULTS/fig_4_random_cw/
{SPA, AED, aSCED17, aSCED31, SCED17}, Eb/N0 2.0-3.5 dB. The baselines use
cn_update_type="spa", so the manifest runs EC with SPA (like-for-like) and
with our usual MSA 0.75.

Manifest columns: tag, cn_update (spa|msa), split_top_k, ec_explore_rounds,
ec_chunks, ec_decim_iters, ec_initial_iters, ec_max_retries,
ec_hard_decimation, ec_settle_iters, ec_decim_schedule, ec_decim_first_step,
ec_decim_growth, snr. Results: RESULTS/<subdir>/<row>_<tag>_snr<snr>/result.json.
Optional columns (blank -> old behaviour): code (256_128 | 128_64),
architecture (explore_complete | beam), split_policy (min_abs_llr |
abs_llr_percentile) and split_percentile (q in [0,1]; lib
feature/split-percentile).
Needs the feature-branch lib (>= 6477231): run with .venv-ec/bin/python.
"""
import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

import galois  # noqa: E402
import channel_code_lib2 as ccl  # noqa: E402
from Codes.read_AList import read_AList  # noqa: E402

INT_COLS = ("split_top_k", "ec_explore_rounds", "ec_chunks", "ec_decim_iters", "ec_initial_iters",
            "ec_max_retries", "ec_settle_iters", "ec_decim_first_step")
FLOAT_COLS = ("ec_decim_growth",
              # lib feature/ec-combined (03f759c) only -- leave blank for older builds:
              "ec_initial_gate_threshold", "ec_decim_degree_alpha")
BOOL_COLS = ("ec_hard_decimation",)
STR_COLS = ("ec_decim_schedule",
            # lib feature/ec-combined (03f759c) only -- leave blank for older builds:
            "ec_explore_after_initial", "ec_initial_gate", "ec_explore_start", "ec_decim_degree_norm",
            # lib feature/split-percentile (55185f3) only -- leave blank for older builds:
            "split_policy")
FLOAT_COLS = FLOAT_COLS + ("split_percentile",)  # lib feature/split-percentile (55185f3) only


CODES = {"256_128": ("Codes/CCSDS/256_128.txt", "CCSDS(256,128)"),
         "128_64": ("Codes/CCSDS/CCSDS_ldpc_n128_k64.alist.txt", "CCSDS(128,64)")}


def load_code(code="256_128"):
    n, k, H = read_AList(str(REPO_ROOT / CODES[code][0]))
    H = np.asarray(H).astype(int)
    G = np.asarray(galois.GF2(H).null_space()).astype(int)
    k, n = G.shape
    return H, G, k, n


def make_config(H, row):
    cfg = ccl.Beam_Search_config(H)
    cfg.early_stopping = True
    cfg.max_iterations = 1000
    cfg.cn_update_type = row["cn_update"]
    if row["cn_update"] == "msa":
        cfg.norm_factor = 0.75
    cfg.scheduling_type = "flooding"
    cfg.iters_per_round = 5
    cfg.beam_width = 16
    cfg.warm_start = True
    cfg.target_converged = 1
    cfg.clamp_llr = 30.0
    cfg.keep_alive_after_convergence = False
    cfg.affine_offset = np.zeros(H.shape[0], dtype=int)
    cfg.oracle_trace = True
    cfg.vn_type = np.zeros(H.shape[1], dtype=int)  # all "normal": no state/IR VNs in this code
    # Optional column "architecture": blank -> explore_complete (the original
    # behaviour); "beam" runs the plain beam search with the settings above
    # (beam_width 16, target_converged 1, 5 it/round, score channel_llr,
    # split_time pruning, all VNs eligible) -- the 5G oracle_task_runner
    # make_config defaults. The ec_* columns are ignored by "beam".
    cfg.architecture = (row.get("architecture") or "").strip() or "explore_complete"
    ec = {}
    for c in INT_COLS + FLOAT_COLS + BOOL_COLS + STR_COLS:
        v = (row.get(c) or "").strip()
        if not v:
            continue
        ec[c] = int(v) if c in INT_COLS else float(v) if c in FLOAT_COLS else \
            (v.lower() in ("1", "true")) if c in BOOL_COLS else v
    for a, v in ec.items():
        setattr(cfg, a, v)
    return cfg, ec


def key_for(d, snr):
    for kk in d:
        if abs(float(kk) - snr) < 1e-9:
            return kk
    raise KeyError(snr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--row", type=int, required=True, help="1-based data row")
    ap.add_argument("--results-subdir", default="ccsds_ec")
    ap.add_argument("--target-errors", type=int, default=300)
    ap.add_argument("--max-transmissions", type=int, default=2_000_000_000)
    ap.add_argument("--num-threads", type=int, default=None)
    ap.add_argument("--code", choices=sorted(CODES), default="256_128",
                    help="256_128 (default, the TCOM aSCED paper code) or 128_64")
    args = ap.parse_args()
    rows = list(csv.DictReader(open(args.manifest)))
    row = rows[args.row - 1]
    code = (row.get("code") or "").strip() or args.code  # a manifest "code" column overrides --code
    if code not in CODES:
        raise SystemExit(f"unknown code {code!r}; expected one of {sorted(CODES)}")
    snr = float(row["snr"])
    name = f"{args.row:04d}_{code}_{row['tag']}_snr{snr:g}" if row.get("code") else f"{args.row:04d}_{row['tag']}_snr{snr:g}"
    out_dir = REPO_ROOT / "RESULTS" / args.results_subdir / name
    out_dir.mkdir(parents=True, exist_ok=True)

    H, G, k, n = load_code(code)
    cfg, ec = make_config(H, row)
    sim = ccl.Simulation_Env(k, n, "all")
    sim.target_errors = args.target_errors
    sim.max_transmissions = args.max_transmissions
    nt = args.num_threads or int(os.environ.get("SLURM_CPUS_PER_TASK", 8))
    sim.num_threads = nt
    sim.auto_save = True
    sim.save_dir = str(out_dir)
    sim.init(ccl.G_Encoder_config(G, k, n), cfg, False)
    t0 = time.time()
    sim.get_error_rates([snr])
    wall = time.time() - t0

    stats = json.load(open(out_dir / "stats.json"))
    kk = key_for(stats["trials"], snr)
    out = dict(row)
    out.update(code=CODES[code][1], n=n, k=k, snr=snr, architecture=cfg.architecture, fer=sim.error_rates["FER-SNR"][snr],
               errors=stats["frame_errors"][kk], trials=stats["trials"][kk], wall_seconds=wall, num_threads=nt,
               target_errors=args.target_errors, max_transmissions=args.max_transmissions, ec=ec)
    ds = json.load(open(out_dir / "decoder_stats.json"))
    for f in ("average_beam_search_effort", "average_beam_search_latency"):
        if f in ds:
            out[f] = ds[f][key_for(ds[f], snr)]
    if "oracle_trace" in ds:
        out["oracle"] = ds["oracle_trace"][key_for(ds["oracle_trace"], snr)]
    if "explore_complete" in ds:
        out["explore_complete"] = ds["explore_complete"][key_for(ds["explore_complete"], snr)]
    json.dump(out, open(out_dir / "result.json", "w"), indent=2)
    print(f"{row['tag']} {snr} dB: FER={out['fer']:.3e} ({out['errors']}/{out['trials']}) wall={wall:.0f}s "
          f"effort={out.get('average_beam_search_effort')}")


if __name__ == "__main__":
    main()
