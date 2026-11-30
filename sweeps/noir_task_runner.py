# pylint: disable=invalid-name
"""Runs ONE row of sweeps/noir_manifest.csv: Ziv's explore-then-complete (EC)
decoder and the beam-search decoder on the 5G (aSCED-48) code WITH or WITHOUT
the IR-VN extension -- does the IR-VN extension (the "aSCED idea") buy a gain?

Manifest column `pcm` selects the code (blank -> H_ext):
  H_ext  IR-VN-extended PCM of Codes/build_ir_vn_extended_pcm.build_ir_vn_code(
         num_ad_blocks=2, block_offset=0): 110 x 176, k=66, punctured columns
         0..21 (2*Zc state VNs) + 154..175 (IR VNs), vn_type 0/1/2.
         Reproduces sweeps/oracle_ec_keepexp_task_runner.py (= oracle_task_runner.run)
         exactly: same decoder config, Simulation_Env(k, n_ext, "all"), puncturing.
  H      the plain base PCM H = H_ext[:88, :154] (same object as
         build_ir_vn_code()["H"], i.e. reproduce_fig3's H_full[:88, :154] -- the
         aSCED-48 code): 88 x 154, k=66, punctured columns 0..21, vn_type 0
         (normal) / 1 (state VNs 0..21), no IR VNs. Simulation_Env(66, 154, "all").
         decimation_policy=normal_only then decimates only the 132 normal VNs;
         eligible_vns stays empty (all VNs).
Both codes transmit the same 132 bits (columns 22..153), rate 66/132, so
Eb/N0 -> sigma is identical. `python sweeps/noir_task_runner.py --verify`
checks the H <-> H_ext relation (see verify_codes()).

Decoder config (identical to sweeps/oracle_task_runner.make_config, copied here
so concurrent edits of that file cannot change this sweep): MSA 0.75, flooding,
early stopping, max_iterations 1000, iters_per_round 5, warm start,
target_converged 1, clamp_llr 30, keep_alive off, affine_offset 0, oracle_trace
on (decisions unaffected), beam_width (default 16), prune_timing (default
split_time), score_policy (default channel_llr), architecture (default beam).
The explore_complete knob columns (blank -> library default, NOT set) are the
union of oracle_task_runner's and oracle_ec_keepexp_task_runner's:
  split_top_k ec_explore_rounds ec_chunks ec_decim_iters ec_initial_iters
  ec_max_retries ec_settle_iters ec_decim_first_step (int), ec_hard_decimation
  (bool), ec_decim_growth ec_decim_ir_min_abs_llr ec_decim_degree_alpha
  ec_initial_gate_threshold (float), ec_decim_schedule decimation_policy
  ec_decim_degree_norm ec_explore_after_initial ec_initial_gate
  ec_explore_start (str).
Optional column `seed` (blank -> Simulation_Env default, as in
oracle_ec_combo_manifest.csv).

Outputs in RESULTS/<subdir>/<row:04d>_<tag>_snr<snr>/ (same layout as the
keepexp runner, so sweeps/collect_prelim.py's eff_lat() works):
  result.json (FER, errors, trials, average_beam_search_effort/latency, oracle
  summary, explore_complete stats, pcm/m/n/k), stats.json, decoder_stats.json,
  oracle_trace.json.

  .venv-comb/bin/python sweeps/noir_task_runner.py --manifest sweeps/noir_manifest.csv \\
      --row 1 --results-subdir noir --target-errors 300 --max-transmissions 10000000000
Needs .venv-comb (lib feature/ec-combined @03f759c); NOT `uv run`.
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
os.chdir(REPO_ROOT)

import channel_code_lib2 as ccl  # noqa: E402
from Codes.build_ir_vn_extended_pcm import (  # noqa: E402
    VN_TYPE_STATE, build_ir_vn_code, vn_type_array)

RESULTS_ROOT = REPO_ROOT / "RESULTS"
DEFAULT_SUBDIR = "noir"
DEFAULT_PCM = "H_ext"
DEFAULT_ARCHITECTURE = "beam"
DEFAULT_BEAM_WIDTH = 16
DEFAULT_PRUNE_TIMING = "split_time"
DEFAULT_SCORE_POLICY = "channel_llr"
TARGET_ERRORS = 300
MAX_TRANSMISSIONS = 10_000_000_000  # safety cap only: target_errors must stop every point
DSTATS_FIELDS = (
    "average_beam_search_effort", "average_beam_search_latency",
    "average_num_frozen_paths", "frac_converged_with_clamp_override",
    "frac_lineage_clamps_overridden",
)
EC_INT_COLUMNS = ("split_top_k", "ec_explore_rounds", "ec_chunks", "ec_decim_iters", "ec_initial_iters",
                  "ec_max_retries", "ec_settle_iters", "ec_decim_first_step")
EC_BOOL_COLUMNS = ("ec_hard_decimation",)
EC_FLOAT_COLUMNS = ("ec_decim_growth", "ec_decim_ir_min_abs_llr", "ec_decim_degree_alpha",
                    "ec_initial_gate_threshold")
EC_STR_COLUMNS = ("ec_decim_schedule", "decimation_policy", "ec_decim_degree_norm",
                  "ec_explore_after_initial", "ec_initial_gate", "ec_explore_start")


def read_json(path):
    with open(path) as f:
        return json.load(f)


def key_for(d, snr):
    return next(k for k in d if abs(float(k) - snr) < 1e-9)


def parse_bool(v):
    v = str(v).strip().lower()
    if v in ("1", "true", "yes", "on"):
        return True
    if v in ("0", "false", "no", "off"):
        return False
    raise ValueError(f"not a boolean: {v!r}")


def cell(row, col):
    return (row.get(col) or "").strip()


def row_policies(row):
    return cell(row, "prune_timing") or DEFAULT_PRUNE_TIMING, cell(row, "score_policy") or DEFAULT_SCORE_POLICY


def row_architecture(row):
    """(architecture, {config attr: value}); blank columns are not set (library default)."""
    arch = cell(row, "architecture") or DEFAULT_ARCHITECTURE
    ec = {}
    for cols, parse in ((EC_INT_COLUMNS, int), (EC_BOOL_COLUMNS, parse_bool),
                        (EC_FLOAT_COLUMNS, float), (EC_STR_COLUMNS, str)):
        for col in cols:
            if cell(row, col):
                ec[col] = parse(cell(row, col))
    return arch, ec


def row_beam_width(row):
    return int(cell(row, "beam_width") or DEFAULT_BEAM_WIDTH)


def build_code(pcm):
    """dict(H, k, n, puncturing, vn_type, ...) of the code the decoder runs on."""
    res = build_ir_vn_code(num_ad_blocks=2, block_offset=0)
    if pcm == "H_ext":
        return dict(pcm=pcm, H=res["H_ext"], k=res["k"], n=res["n_ext"],
                    puncturing=np.asarray(res["combined_puncturing"]), vn_type=vn_type_array(res), base=res)
    if pcm == "H":
        H = np.asarray(res["H"], dtype=int)
        n = H.shape[1]
        import galois
        k = n - int(np.linalg.matrix_rank(galois.GF2(H)))  # 154 - 88 = 66 (full row rank)
        vn_type = np.zeros(n, dtype=np.int64)
        vn_type[res["state_vn_indices"]] = VN_TYPE_STATE
        return dict(pcm=pcm, H=H, k=k, n=n, puncturing=np.asarray(res["state_vn_indices"], dtype=int),
                    vn_type=vn_type, base=res)
    raise ValueError(f"pcm must be H or H_ext, got {pcm!r}")


def make_config(H, beam_width, vn_type, prune_timing=DEFAULT_PRUNE_TIMING, score_policy=DEFAULT_SCORE_POLICY,
                architecture=DEFAULT_ARCHITECTURE, ec=None):
    """Verbatim copy of sweeps/oracle_task_runner.make_config."""
    cfg = ccl.Beam_Search_config(H)
    cfg.early_stopping = True
    cfg.max_iterations = 1000
    cfg.cn_update_type = "msa"
    cfg.scheduling_type = "flooding"
    cfg.norm_factor = 0.75
    cfg.iters_per_round = 5
    cfg.beam_width = int(beam_width)
    cfg.warm_start = True
    cfg.target_converged = 1
    cfg.score_policy = score_policy
    cfg.prune_timing = prune_timing
    cfg.clamp_llr = 30.0
    cfg.keep_alive_after_convergence = False
    cfg.affine_offset = np.zeros(H.shape[0], dtype=int)
    cfg.oracle_trace = True
    cfg.vn_type = vn_type
    cfg.architecture = architecture
    for attr, val in (ec or {}).items():
        setattr(cfg, attr, val)
    return cfg


def verify_codes(num_codewords=2000, seed=0):
    """H <-> H_ext relation; raises AssertionError on failure, returns a summary dict."""
    import galois
    gf2 = galois.GF2
    ce, cp = build_code("H_ext"), build_code("H")
    He, H = ce["H"], cp["H"]
    m, n = H.shape
    out = dict(H_shape=H.shape, H_ext_shape=He.shape)
    assert (m, n) == (88, 154) and He.shape == (110, 176), out
    assert np.array_equal(He[:m, :n], H), "H_ext[:88, :154] != H"
    assert not He[:m, n:].any(), "IR columns touch the base rows"
    assert np.array_equal(He[m:, n:], np.eye(He.shape[0] - m, dtype=int)), "IR block is not the identity"
    rH, rHe = np.linalg.matrix_rank(gf2(H)), np.linalg.matrix_rank(gf2(He))
    out.update(rank_H=int(rH), rank_H_ext=int(rHe), k_H=n - int(rH), k_H_ext=He.shape[1] - int(rHe))
    assert out["k_H"] == out["k_H_ext"] == cp["k"] == ce["k"] == 66, out
    # H_ext codewords restricted to the first 154 bits are codewords of H; the restriction is injective
    # (IR bits = C @ base bits) and both codes have dimension 66, so it is a bijection onto C(H).
    G = np.asarray(ce["base"]["G"], dtype=np.int64)
    assert not ((G @ He.T) % 2).any(), "G is not a generator of H_ext"
    rng = np.random.default_rng(seed)
    msgs = rng.integers(0, 2, size=(num_codewords, G.shape[0]))
    cws = (msgs @ G) % 2
    assert not ((cws[:, :n] @ H.T) % 2).any(), "projected H_ext codeword violates H"
    assert np.linalg.matrix_rank(gf2(G[:, :n].astype(int))) == 66, "projection not injective"
    # and conversely: every H codeword extends (with the parities C @ c) to an H_ext codeword
    G_H = np.array(gf2(H).null_space()).astype(np.int64)
    c = (rng.integers(0, 2, size=(num_codewords, G_H.shape[0])) @ G_H) % 2
    C = He[m:, :n]
    ext = np.hstack([c, (c @ C.T) % 2])
    assert not ((ext @ He.T) % 2).any(), "extended H codeword violates H_ext"
    # puncturing / transmitted set / vn_type
    assert np.array_equal(cp["puncturing"], np.arange(22))
    assert np.array_equal(np.sort(ce["puncturing"]), np.r_[np.arange(22), np.arange(154, 176)])
    tx_p, tx_e = np.setdiff1d(np.arange(n), cp["puncturing"]), np.setdiff1d(np.arange(He.shape[1]), ce["puncturing"])
    assert np.array_equal(tx_p, tx_e) and np.array_equal(tx_p, np.arange(22, 154))
    assert np.array_equal(cp["vn_type"], ce["vn_type"][:n]) and set(np.unique(cp["vn_type"])) == {0, 1}
    out.update(checked_codewords=num_codewords, n_transmitted=len(tx_p), rate=66 / len(tx_p))
    return out


def run(row, out_dir, target_errors=TARGET_ERRORS, max_transmissions=MAX_TRANSMISSIONS, num_threads=None):
    out_dir = Path(out_dir)
    snr = float(row["snr"])
    pcm = cell(row, "pcm") or DEFAULT_PCM
    code = build_code(pcm)
    H, k, n = code["H"], code["k"], code["n"]

    enc_cfg = ccl.PCM_Encoder_config(H, k, n)
    prune_timing, score_policy = row_policies(row)
    architecture, ec = row_architecture(row)
    beam_width = row_beam_width(row)
    cfg = make_config(H, beam_width, code["vn_type"], prune_timing, score_policy, architecture, ec)

    # "all": frame error = any of the n positions differs (punctured columns included)
    sim = ccl.Simulation_Env(k, n, "all")
    sim.target_errors = target_errors
    sim.max_transmissions = max_transmissions
    if cell(row, "seed"):
        sim.seed = int(cell(row, "seed"))
    if num_threads is None:
        slurm_cpus = os.environ.get("SLURM_CPUS_PER_TASK")
        num_threads = int(slurm_cpus) if slurm_cpus else 8
    sim.num_threads = num_threads
    sim.auto_save = True
    sim.save_dir = str(out_dir)
    sim.puncturing(code["puncturing"])
    sim.init(enc_cfg, cfg, False)

    t0 = time.time()
    sim.get_error_rates([snr])
    wall = time.time() - t0

    stats = read_json(out_dir / "stats.json")
    key = key_for(stats["trials"], snr)
    out = dict(row)
    out.update(snr=snr, pcm=pcm, m=int(H.shape[0]), n=int(n), k=int(k), beam_width=beam_width,
               prune_timing=prune_timing, score_policy=score_policy, architecture=architecture,
               fer=sim.error_rates["FER-SNR"][snr], errors=stats["frame_errors"][key], trials=stats["trials"][key],
               wall_seconds=wall, target_errors=target_errors, max_transmissions=max_transmissions,
               num_threads=num_threads)
    dstats = read_json(out_dir / "decoder_stats.json")
    for field in DSTATS_FIELDS:
        if field in dstats:
            out[field] = dstats[field][key_for(dstats[field], snr)]
    if "oracle_trace" in dstats:
        out["oracle"] = dstats["oracle_trace"][key_for(dstats["oracle_trace"], snr)]
    if "explore_complete" in dstats:
        out["explore_complete"] = dstats["explore_complete"][key_for(dstats["explore_complete"], snr)]
        out.update(ec)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest")
    ap.add_argument("--row", type=int, help="1-indexed data row")
    ap.add_argument("--results-subdir", default=DEFAULT_SUBDIR)
    ap.add_argument("--results-root", default=str(RESULTS_ROOT))
    ap.add_argument("--target-errors", type=int, default=TARGET_ERRORS)
    ap.add_argument("--max-transmissions", type=int, default=MAX_TRANSMISSIONS,
                    help="safety cap only (default 1e10): the target-errors count must stop every point")
    ap.add_argument("--num-threads", type=int, default=None)
    ap.add_argument("--verify", action="store_true", help="only run verify_codes() and exit")
    args = ap.parse_args()

    if args.verify:
        print(json.dumps(verify_codes(), default=str, indent=1))
        print("H <-> H_ext checks passed")
        return
    if not args.manifest or args.row is None:
        ap.error("--manifest and --row are required (or --verify)")

    with open(args.manifest) as f:
        row = list(csv.DictReader(f))[args.row - 1]
    snr = float(row["snr"])
    task_dir = Path(args.results_root) / args.results_subdir / f"{args.row:04d}_{row['tag']}_snr{snr:g}"
    task_dir.mkdir(parents=True, exist_ok=True)
    print(f"Row {args.row}: {row}", flush=True)

    out = run(row, task_dir, target_errors=args.target_errors, max_transmissions=args.max_transmissions,
              num_threads=args.num_threads)
    with open(task_dir / "result.json", "w") as f:
        json.dump(out, f, indent=2)
    flag = "" if out["errors"] >= args.target_errors else f"  WARNING: <{args.target_errors} frame errors"
    print(f"  -> [{out['pcm']} {out['m']}x{out['n']} k={out['k']}] FER={out['fer']:.4g} "
          f"({out['errors']}/{out['trials']}), wall={out['wall_seconds']:.1f}s "
          f"({out['trials'] / max(out['wall_seconds'], 1e-9):.0f} frames/s){flag}")
    print(f"  effort={out.get('average_beam_search_effort', float('nan')):.2f} "
          f"latency={out.get('average_beam_search_latency', float('nan')):.2f}")
    if "oracle" in out:
        print(f"  oracle outcomes: {out['oracle'].get('outcome_counts')}")
    e = out.get("explore_complete", {})
    if e:
        print("  resolved: " + ", ".join(f"{n}={f:.4g}" for n, f in zip(e["stage_names"], e["frac_trials_resolved"])))


if __name__ == "__main__":
    main()
