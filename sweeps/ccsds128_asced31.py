# pylint: disable=invalid-name
"""Constructed aSCED-31 ensemble and FER baseline for the CCSDS (128,64) LDPC code
(Codes/CCSDS/CCSDS_ldpc_n128_k64.alist.txt).

No aSCED ensemble exists for this code, so one is built with the frame-error
coverage row selection of the aSCED paper (Sec. VI-A1), Delta = 1. The
selection logic (sample_candidate / _eval_candidate / mode_select) is copied
from soft_asced_ccsds.py @ 670b55a (branch soft_asced_hamming), retargeted to
the (128,64) code:
  1. Collect M stand-alone BP (SPA-32, flooding, early stopping) frame failures
     at a design SNR under the all-zero (AZ) codeword.
  2. Sample L_large random candidate rows, weight uniform in {2,3,4,5}, each
     linearly independent of H (rank([H; r]) = rank(H) + 1).
  3. Decode every design failure on [H; r] with the CORRECT coset guess
     (affine offset 0 under AZ) and record which failures it recovers. With
     random codewords exactly one of the two coset paths of a batch carries the
     correct guess (the wrong-coset path cannot output the transmitted word), so
     this is "covered if either coset path decodes it".
  4. Greedily pick L_target = 15 rows maximising joint coverage.
AZ is used only for selection; all FER runs use random codewords (G encoder).

Ensemble layout = reproduce_fig4_asced_CCSDS_LDPC.py flag_asced_31 block:
  path 0     -> one BP path. HERE path 0 = the plain H (64x128); the (256,128)
                ensemble's path 0 is H plus an extra row, but with a single
                (offset-0) path that row's coset guess is only right for half the
                codewords, so plain H is used instead.
  path 1..15 -> H + selected row i (65x128), two BP paths each: affine_offset 0
                and affine_offset with the last entry = 1 (other coset).
  => 31 paths, SPA, 32 iterations, flooding, early stopping; ensemble defaults
     (no stopping policy, full_parallel selector), Simulation_Env scope "all".

Usage (venv python directly, never `uv run`), from the repo root:
  .venv/bin/python sweeps/ccsds128_asced31.py select [--M 1000] [--L-large 1000]
        [--design-snr 3.5] [--L-target 15] [--procs 32] [--seed 11]
  .venv/bin/python sweeps/ccsds128_asced31.py run --snr 3.0 --out RESULTS/ccsds128_asced31/snr3.0
        [--target-errors 300] [--num-threads N] [--seed S]
"""
import argparse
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

gf2 = galois.GF2

CODE_FILE = "Codes/CCSDS/CCSDS_ldpc_n128_k64.alist.txt"
ENS_DIR = REPO_ROOT / "Codes" / "TCOM_aSCED" / "CCSDS128_affine_ensemble"
_, _, H = read_AList(str(REPO_ROOT / CODE_FILE))
H = np.asarray(H, dtype=int) % 2
G = np.asarray(gf2(H).null_space()).astype(int)
k, n = G.shape
RANK_H = int(np.linalg.matrix_rank(gf2(H)))

ROW_WEIGHTS = (2, 3, 4, 5)
BP_DEFAULTS = dict(early_stopping=True, max_iterations=32, cn_update_type="spa",
                   scheduling_type="flooding")


def _bp(cfg):
    for key, val in BP_DEFAULTS.items():
        setattr(cfg, key, val)
    return cfg


def llrs_for(cw, snr_db, rng):
    r = k / n
    snr = 10 ** (snr_db / 10.0)
    L_c = 4.0 * r * snr
    sigma = 1.0 / np.sqrt(2.0 * r * snr)
    return ((1.0 - 2.0 * cw) + rng.normal(0.0, sigma, size=n)) * L_c


# --------------------------------------------------------------------------
# selection (copied from soft_asced_ccsds.py @ 670b55a, Delta = 1)
# --------------------------------------------------------------------------

def sample_candidate(rng, delta=1):
    while True:
        rows = np.zeros((delta, n), dtype=int)
        for i in range(delta):
            w = int(rng.choice(ROW_WEIGHTS))
            rows[i, rng.choice(n, size=w, replace=False)] = 1
        if np.linalg.matrix_rank(gf2(np.vstack((H, rows)))) == RANK_H + delta:
            return rows


def _recovered(H_aux, fe_llrs, L_c, num_threads):
    """Indices of the AZ frames that BP on H_aux (offset 0 = correct coset under AZ)
    decodes correctly. ccl.decode_batch (OpenMP) replaces the per-frame
    build_decoder()/decode() loop of the original, which this lib build lacks."""
    cfg = _bp(ccl.BP_config(gf2(H_aux)))
    cw, conv, _ = ccl.decode_batch(cfg, fe_llrs, num_threads=num_threads, L_c=L_c)
    return np.flatnonzero(conv & ~cw.any(axis=1)).tolist()


def _eval_candidate(rows, fe_llrs, L_c, num_threads):
    return _recovered(np.vstack((H, rows)), fe_llrs, L_c, num_threads)


def mode_select(M=1000, L_large=1000, design_snr=3.5, L_target=15, procs=32, seed=11):
    delta = 1
    rng = np.random.default_rng(seed + delta)
    t0 = time.time()
    L_c = 4.0 * (k / n) * 10 ** (design_snr / 10.0)
    zero = np.zeros(n, dtype=int)
    fe, frames = [], 0
    while sum(len(f) for f in fe) < M:
        batch = np.stack([llrs_for(zero, design_snr, rng) for _ in range(20000)])
        ok = np.zeros(len(batch), dtype=bool)
        ok[_recovered(H, batch, L_c, procs)] = True
        need = M - sum(len(f) for f in fe)
        fail_idx = np.flatnonzero(~ok)[:need]
        # frames counted up to (and including) the M-th failure
        frames += (int(fail_idx[-1]) + 1) if len(fail_idx) == need and need > 0 else len(batch)
        fe.append(batch[fail_idx])
    fe_llrs = np.concatenate(fe)
    # sanity: plain BP (path 0) recovers none of its own failures (deterministic decoder)
    plain_bp_covered = len(_recovered(H, fe_llrs, L_c, procs))
    cands = [sample_candidate(rng, delta) for _ in range(L_large)]
    recs = [_eval_candidate(c, fe_llrs, L_c, procs) for c in cands]
    sets = [set(r) for r in recs]
    chosen, covered, trace = [], set(), []
    for _ in range(L_target):
        best = max((i for i in range(L_large) if i not in chosen),
                   key=lambda i: (len(sets[i] - covered), len(sets[i])))
        chosen.append(best)
        covered |= sets[best]
        trace.append(dict(index=best, weight=int(cands[best].sum()), alone=len(sets[best]),
                          cumulative=len(covered)))
    rows = np.stack([cands[i][0] for i in chosen]).astype(np.uint8)  # (L_target, n)
    singles = sorted((len(s) for s in sets), reverse=True)

    ENS_DIR.mkdir(parents=True, exist_ok=True)
    np.save(ENS_DIR / "selected_rows.npy", rows)
    np.save(ENS_DIR / "CCSDS128_path_0.npy", H.astype(np.uint8))
    for i, r in enumerate(rows, start=1):
        Hp = np.vstack((H, r[None, :])).astype(np.uint8)
        assert int(np.linalg.matrix_rank(gf2(Hp.astype(int)))) == RANK_H + 1
        np.save(ENS_DIR / f"CCSDS128_path_{i}.npy", Hp)
    summary = dict(
        code=CODE_FILE, n=n, k=k, rank_H=RANK_H, delta=delta, M=M, L_large=L_large,
        design_snr_db=design_snr, L_target=L_target, seed=seed, row_weights_sampled=ROW_WEIGHTS,
        selection_codeword="all-zero (selection only; FER runs use random codewords)",
        coverage_rule="failure covered if the correct-coset path (offset 0 under AZ) on [H; r] "
                      "converges to the all-zero word; with random codewords exactly one of the two "
                      "coset paths has the correct guess, so this == 'either coset path decodes it'",
        path_layout="CCSDS128_path_0.npy = plain H (64x128, one path, NOT H + extra row as in the "
                    "(256,128) ensemble); CCSDS128_path_i.npy (i=1..15) = [H; selected row i] "
                    "(65x128), two paths each (affine_offset[-1] = 0 and 1) -> 31 paths",
        bp=BP_DEFAULTS, bp_frames=frames, bp_fer_design=M / frames,
        plain_bp_covered=plain_bp_covered,
        greedy=trace, covered=len(covered), coverage_fraction=len(covered) / M,
        chosen_row_weights=[int(w) for w in rows.sum(1)],
        chosen_row_supports=[[int(j) for j in np.flatnonzero(r)] for r in rows],
        single_candidate_coverage_top10=singles[:10],
        single_candidate_coverage_median=float(np.median(singles)),
        seconds=time.time() - t0)
    with open(ENS_DIR / "selection_summary.json", "w") as f:
        json.dump(summary, f, indent=1)
    print(json.dumps(summary, indent=1))


# --------------------------------------------------------------------------
# ensemble + simulation
# --------------------------------------------------------------------------

def path_configs():
    cfgs = []
    for i in range(16):
        Hp = np.load(ENS_DIR / f"CCSDS128_path_{i}.npy")
        cfgs.append(_bp(ccl.BP_config(Hp)))
        if i > 0:
            cfg = _bp(ccl.BP_config(Hp))
            off = np.zeros(Hp.shape[0], dtype=int)
            off[-1] = 1
            cfg.affine_offset = off
            cfgs.append(cfg)
    assert len(cfgs) == 31
    return cfgs


def mode_run(snr_db, out_dir, target_errors=300, num_threads=None, seed=None,
             max_transmissions=100_000_000_000):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg = ccl.Ensemble_config(H, path_configs())
    sim = ccl.Simulation_Env(k, n, "all")
    sim.target_errors = int(target_errors)
    sim.max_transmissions = int(max_transmissions)  # safety cap only: target FE always ends the run
    nt = num_threads or int(os.environ.get("SLURM_CPUS_PER_TASK", 8))
    sim.num_threads = nt
    if seed is None:
        seed = 20261124 + int(round(snr_db * 100))
    sim.seed = int(seed)
    sim.auto_save = True
    sim.save_dir = str(out_dir)
    sim.init(ccl.G_Encoder_config(G, k, n), cfg, False)
    t0 = time.time()
    sim.get_error_rates(np.array([snr_db], dtype=float))
    wall = time.time() - t0

    stats = json.load(open(out_dir / "stats.json"))
    key = next(kk for kk in stats["trials"] if abs(float(kk) - snr_db) < 1e-9)
    ds = json.load(open(out_dir / "decoder_stats.json"))
    fe, tr = int(stats["frame_errors"][key]), int(stats["trials"][key])
    meta = dict(code="CCSDS(128,64)", scheme="aSCED-31 (constructed)", ensemble_dir=str(ENS_DIR),
                snr_db=snr_db, target_errors=target_errors, max_transmissions=max_transmissions,
                num_threads=nt, seed=seed, errors=fe, trials=tr, fer=fe / tr,
                average_ensemble_effort=ds.get("average_ensemble_effort", {}).get(key),
                average_ensemble_latency=ds.get("average_ensemble_latency", {}).get(key),
                wall_seconds=wall, frames_per_second=tr / wall if wall > 0 else None)
    with open(out_dir / "run_meta.json", "w") as f:
        json.dump(meta, f, indent=2)
    print(json.dumps(meta))
    if fe < target_errors:
        print(f"WARNING: only {fe} < {target_errors} frame errors (max_transmissions cap hit)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)
    s = sub.add_parser("select")
    s.add_argument("--M", type=int, default=1000)
    s.add_argument("--L-large", type=int, default=1000)
    s.add_argument("--design-snr", type=float, default=3.5)
    s.add_argument("--L-target", type=int, default=15)
    s.add_argument("--procs", type=int, default=32)
    s.add_argument("--seed", type=int, default=11)
    r = sub.add_parser("run")
    r.add_argument("--snr", type=float, required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--target-errors", type=int, default=300)
    r.add_argument("--num-threads", type=int, default=None)
    r.add_argument("--seed", type=int, default=None)
    r.add_argument("--max-transmissions", type=int, default=100_000_000_000)
    a = ap.parse_args()
    if a.mode == "select":
        mode_select(a.M, a.L_large, a.design_snr, a.L_target, a.procs, a.seed)
    else:
        mode_run(a.snr, a.out, a.target_errors, a.num_threads, a.seed, a.max_transmissions)


if __name__ == "__main__":
    main()
