# pylint: disable=invalid-name
"""Split-percentile diagnostic: where do the WRONG bits of a failed initial BP
sit in the |L_total| ranking?

Plain flooding MSA (norm 0.75), 32 iterations, early stopping -- the initial
BP of the beam / explore_complete decoders -- on random codewords until
--failures BP failures (decoded word != transmitted over all n VNs). The
library does not expose per-frame posterior LLRs, so this is a vectorized
numpy replica of BP_Flooding + BP_MSA (same message order, same signbit
convention, punctured LLR = +-1e-10 random sign, Eb/N0 with the transmitted
rate); --verify runs the library's plain BP (Simulation_Env + BP_config) at the
same point and prints both FERs.

On each failure all n VNs (split eligibility = all VNs) are ranked by
|L_total| ascending (ties by VN index, as the split policy) after the last
iteration; for every wrong bit the percentile r/(n-1) is recorded. Also
recorded: same at iteration 5 (the beam's first split point) for frames not
converged at iteration 5.

  .venv-pct/bin/python sweeps/split_pct_diagnostic.py --code 5g --snr 4.0 --verify
Results: RESULTS/split_pct_diag/<code>_snr<snr>.json
"""
import argparse
import json
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

NORM = 0.75
MAX_IT = 32
SNAP_IT = 5
NEAR_ZERO = 1e-10
NBINS = 100


def load(code):
    """(H, G, puncture idx, vn_type, name)."""
    if code == "5g":
        from Codes.build_ir_vn_extended_pcm import build_ir_vn_code, vn_type_array
        r = build_ir_vn_code(num_ad_blocks=2, block_offset=0)
        return (np.asarray(r["H_ext"]).astype(np.uint8), np.asarray(r["G"]).astype(np.uint8),
                np.asarray(r["combined_puncturing"], dtype=int), vn_type_array(r), "5G H_ext (176,66)")
    import galois
    from Codes.read_AList import read_AList
    sys.path.insert(0, str(REPO_ROOT / "sweeps"))
    from ccsds_ec_task_runner import CODES
    _, _, H = read_AList(str(REPO_ROOT / CODES[code][0]))
    H = np.asarray(H).astype(np.uint8)
    G = np.asarray(galois.GF2(H.astype(int)).null_space()).astype(np.uint8)
    return H, G, np.zeros(0, dtype=int), np.zeros(H.shape[1], dtype=int), CODES[code][1]


class BP:
    def __init__(self, H):
        self.H = H
        m, n = H.shape
        self.m, self.n = m, n
        # edges ordered by check (row-major), as M_sets
        cj, vi = np.nonzero(H)
        self.E = len(cj)
        self.e_var = vi
        dc = np.bincount(cj, minlength=m)
        self.dcmax = dc.max()
        self.cidx = np.full((m, self.dcmax), self.E, dtype=int)  # pad -> dummy edge E
        pos = 0
        for j in range(m):
            self.cidx[j, :dc[j]] = np.arange(pos, pos + dc[j])
            pos += dc[j]
        # position of each edge inside its check row
        self.e_slot = np.concatenate([np.arange(d) for d in dc])
        self.e_chk = cj
        # VN gather: sum c2v per VN via sparse incidence
        from scipy.sparse import csr_matrix
        self.S = csr_matrix((np.ones(self.E), (np.arange(self.E), vi)), shape=(self.E, n))
        assert dc.min() >= 2

    def cn(self, v2c):
        B = v2c.shape[0]
        pad = np.concatenate([v2c, np.full((B, 1), np.inf)], axis=1)
        X = pad[:, self.cidx]                      # (B, m, dcmax)
        A = np.abs(X)
        neg = np.signbit(X) & np.isfinite(X)
        par = np.bitwise_xor.reduce(neg, axis=2)   # (B, m)
        am = np.argmin(A, axis=2)                  # first min (strict '<' scan == first index)
        min1 = np.take_along_axis(A, am[..., None], 2)[..., 0]
        A2 = A.copy()
        np.put_along_axis(A2, am[..., None], np.inf, 2)
        min2 = A2.min(axis=2)
        mag = np.where(self.e_slot[None, :] == am[:, self.e_chk], min2[:, self.e_chk], min1[:, self.e_chk])
        sgn = par[:, self.e_chk] ^ np.signbit(v2c)
        return NORM * np.where(sgn, -mag, mag)

    def syndrome_ok(self, hard):
        return ~((hard.astype(np.uint8) @ self.H.T) % 2).any(axis=1)

    def decode(self, llr, snap_it=SNAP_IT):
        """Returns (L_total, hard, converged, iters, L_snap); L_snap = L_total after SNAP_IT
        iterations for frames not converged by then (NaN rows otherwise)."""
        B, n = llr.shape
        hard = (llr < 0)
        conv = self.syndrome_ok(hard)        # channel HD already a codeword: library returns at once
        Lt = llr.copy()
        iters = np.zeros(B, dtype=int)
        L_snap = np.full((B, n), np.nan)
        act = np.flatnonzero(~conv)
        v2c = llr[act][:, self.e_var]
        for it in range(1, MAX_IT + 1):
            if len(act) == 0:
                break
            c2v = self.cn(v2c)
            tot = llr[act] + (self.S.T @ c2v.T).T  # LLR_received + sum of incoming c2v
            v2c = tot[:, self.e_var] - c2v
            Lt[act] = tot
            h = tot < 0
            hard[act] = h
            iters[act] = it
            ok = self.syndrome_ok(h)
            if it == snap_it:
                L_snap[act[~ok]] = tot[~ok]
            conv[act[ok]] = True
            keep = ~ok
            act, v2c = act[keep], v2c[keep]
        return Lt, hard, conv, iters, L_snap


def worker(args):
    code, snr, seed, nframes = args
    H, G, punct, vt, _ = load(code)
    bp = BP(H)
    rng = np.random.default_rng(seed)
    k, n = G.shape
    ntx = n - len(punct)
    r = k / ntx
    sigma = np.sqrt(1.0 / (2.0 * r * 10 ** (snr / 10)))
    Lc = 2.0 / sigma ** 2
    u = rng.integers(0, 2, (nframes, k), dtype=np.uint8)
    cw = (u.astype(np.int64) @ G % 2).astype(np.uint8)
    llr = ((1.0 - 2.0 * cw) + rng.standard_normal((nframes, n)) * sigma) * Lc
    if len(punct):
        llr[:, punct] = np.where(rng.integers(0, 2, (nframes, len(punct))) == 1, -NEAR_ZERO, NEAR_ZERO)
    Lt, hard, conv, iters, Ls = bp.decode(llr)
    wrong = hard != cw.astype(bool)
    fail = wrong.any(axis=1)
    out = dict(frames=nframes, fails=int(fail.sum()), fails_unconverged=int((fail & ~conv).sum()),
               fails_converged=int((fail & conv).sum()), recs=[])

    def ranks(L):
        order = np.lexsort((np.arange(n), np.abs(L)))  # |L| asc, ties by index
        rk = np.empty(n, dtype=int)
        rk[order] = np.arange(n)
        return rk

    for f in np.flatnonzero(fail):
        rk = ranks(Lt[f])
        w = np.flatnonzero(wrong[f])
        out["recs"].append(dict(conv=bool(conv[f]), rank=rk[w].tolist(), vt=vt[w].tolist(),
                                min_vn_wrong=bool(wrong[f, np.argmin(rk)])))
    # iteration-5 snapshot (frames still unconverged after 5 iterations), every such frame
    snap = np.flatnonzero(~np.isnan(Ls[:, 0]))
    out["snap"] = []
    for f in snap:
        rk = ranks(Ls[f])
        w = np.flatnonzero((Ls[f] < 0) != cw[f].astype(bool))
        out["snap"].append(dict(final_fail=bool(fail[f]), rank=rk[w].tolist()))
    # per-rank wrong counts over all failures (for P(wrong | rank)), split by VN type at the rank
    out["wrong_at_rank"] = np.zeros(n, dtype=int)
    out["type_at_rank"] = np.zeros((3, n), dtype=int)
    out["wrong_type_at_rank"] = np.zeros((3, n), dtype=int)
    for f in np.flatnonzero(fail):
        rk = ranks(Lt[f])
        out["wrong_at_rank"][rk[wrong[f]]] += 1
        np.add.at(out["type_at_rank"], (vt, rk), 1)
        np.add.at(out["wrong_type_at_rank"], (vt[wrong[f]], rk[wrong[f]]), 1)
    return out


def summarize(code, snr, parts, n, vt):
    frames = sum(p["frames"] for p in parts)
    nf = sum(p["fails"] for p in parts)
    recs = [r for p in parts for r in p["recs"]]
    war = sum(p["wrong_at_rank"] for p in parts)
    tar = sum(p["type_at_rank"] for p in parts)
    wtar = sum(p["wrong_type_at_rank"] for p in parts)
    pct = np.array([x / (n - 1) for r in recs for x in r["rank"]])
    pvt = np.array([t for r in recs for t in r["vt"]])
    edges = np.linspace(0, 1, 21)
    hist = np.histogram(pct, edges)[0]
    # P(wrong | percentile bin) over failures: wrong VNs in bin / VN slots in bin
    rank_pct = np.arange(n) / (n - 1)
    bin_of = np.minimum(np.digitize(rank_pct, edges) - 1, len(edges) - 2)
    slots = np.bincount(bin_of, minlength=20) * nf
    wr = np.bincount(bin_of, weights=war, minlength=20)
    res = dict(code=code, snr=snr, n=n, frames=frames, fails=nf, fer=nf / frames,
               fails_unconverged=sum(p["fails_unconverged"] for p in parts),
               fails_converged=sum(p["fails_converged"] for p in parts),
               avg_wrong_bits=len(pct) / max(nf, 1),
               p_min_vn_wrong=float(np.mean([r["min_vn_wrong"] for r in recs])),
               p_min_vn_wrong_unconverged=float(np.mean([r["min_vn_wrong"] for r in recs if not r["conv"]])),
               bin_edges=edges.tolist(), wrong_hist=hist.tolist(),
               wrong_cdf=(np.cumsum(hist) / max(len(pct), 1)).tolist(),
               p_wrong_per_bin=(wr / np.maximum(slots, 1)).tolist(),
               p_wrong_at_rank=(war / nf).tolist(),
               cdf_at=dict((f"{q:g}", float(np.mean(pct <= q + 1e-12))) for q in
                           (0.0, 0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5, 0.6, 0.75)))
    # wrong-bit percentile quantiles
    res["wrong_pct_quantiles"] = {f"{q:g}": float(np.quantile(pct, q)) for q in (0.1, 0.25, 0.5, 0.75, 0.9)}
    # frames: fraction whose MIN-percentile wrong bit is <= q (a split at rank<=q could hit SOME wrong bit)
    fmin = np.array([min(r["rank"]) / (n - 1) for r in recs])
    res["frame_min_wrong_pct_quantiles"] = {f"{q:g}": float(np.quantile(fmin, q)) for q in (0.1, 0.25, 0.5, 0.75, 0.9)}
    if code == "5g":
        names = ("normal", "state", "ir")
        res["by_vn_type"] = {}
        for t in range(3):
            sel = pvt == t
            res["by_vn_type"][names[t]] = dict(
                n_vns=int((vt == t).sum()), wrong_bits=int(sel.sum()),
                frac_of_wrong_bits=float(sel.mean()),
                wrong_hist=np.histogram(pct[sel], edges)[0].tolist(),
                p_wrong_given_type_per_bin=[
                    float(wtar[t][bin_of == b].sum() / max(tar[t][bin_of == b].sum(), 1)) for b in range(20)],
                share_of_rank_slots_per_bin=[
                    float(tar[t][bin_of == b].sum() / max(tar[:, bin_of == b].sum(), 1)) for b in range(20)],
                median_pct=float(np.median(pct[sel])) if sel.any() else None)
    # iteration-5 snapshot
    snaps = [s for p in parts for s in p["snap"]]
    sp = np.array([x / (n - 1) for s in snaps for x in s["rank"]])
    sw = np.bincount(np.concatenate([np.array(s["rank"], dtype=int) for s in snaps]) if snaps else np.zeros(0, int),
                     minlength=n)
    res["iter5"] = dict(frames_unconverged=len(snaps),
                        frames_final_fail=int(sum(s["final_fail"] for s in snaps)),
                        wrong_hist=np.histogram(sp, edges)[0].tolist(),
                        p_min_vn_wrong=float(np.mean([0 in s["rank"] for s in snaps])) if snaps else None,
                        p_wrong_per_bin=(np.bincount(bin_of, weights=sw, minlength=20) /
                                         np.maximum(np.bincount(bin_of, minlength=20) * len(snaps), 1)).tolist())
    return res


def verify_library(code, snr, target):
    import channel_code_lib2 as ccl
    H, G, punct, _, _ = load(code)
    k, n = G.shape
    cfg = ccl.BP_config(H.astype(int))
    cfg.early_stopping = True
    cfg.max_iterations = MAX_IT
    cfg.cn_update_type = "msa"
    cfg.scheduling_type = "flooding"
    cfg.norm_factor = NORM
    cfg.affine_offset = np.zeros(H.shape[0], dtype=int)
    sim = ccl.Simulation_Env(k, n, "all")
    sim.target_errors = target
    sim.max_transmissions = 10 ** 10
    sim.num_threads = 32
    sim.auto_save = False
    if len(punct):
        sim.puncturing(punct.tolist())
        sim.init(ccl.PCM_Encoder_config(H.astype(int), k, n), cfg, False)
    else:
        sim.init(ccl.G_Encoder_config(G.astype(int), k, n), cfg, False)
    sim.get_error_rates([snr])
    return sim.error_rates["FER-SNR"][snr]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", choices=("5g", "256_128", "128_64"), required=True)
    ap.add_argument("--snr", type=float, required=True)
    ap.add_argument("--failures", type=int, default=2000)
    ap.add_argument("--batch", type=int, default=20000)
    ap.add_argument("--procs", type=int, default=32)
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args()
    H, G, punct, vt, name = load(args.code)
    n = H.shape[1]
    t0 = time.time()
    parts, seed = [], 1000
    with Pool(args.procs) as pool:
        while sum(p["fails"] for p in parts) < args.failures:
            jobs = [(args.code, args.snr, seed + i, args.batch) for i in range(args.procs)]
            seed += args.procs
            parts += pool.map(worker, jobs)
            nf = sum(p["fails"] for p in parts)
            print(f"  {sum(p['frames'] for p in parts)} frames, {nf} failures ({time.time() - t0:.0f}s)", flush=True)
    res = summarize(args.code, args.snr, parts, n, vt)
    res["name"] = name
    res["wall_seconds"] = time.time() - t0
    if args.verify:
        res["library_fer"] = verify_library(args.code, args.snr, 1000)
    out = REPO_ROOT / "RESULTS" / "split_pct_diag" / f"{args.code}_snr{args.snr:g}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k not in ("p_wrong_at_rank",)}, indent=None)[:6000])
    print(f"numpy FER {res['fer']:.4e} ({res['fails']}/{res['frames']})  library FER {res.get('library_fer')}")


if __name__ == "__main__":
    main()
