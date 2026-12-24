# pylint: disable=invalid-name
"""Journal Z2: ZC6 (78,60) frame-error taxonomy + root-gate features, transfer config a2_s0.75 (no lib change).

Per (stream, snr) task, on exactly the P1 (search) / validation frames of the a2_s0.75 dumps:
 (A) taxonomy of every FE at the transfer point (beta 5, K 5) and at the dump's own stop (beta 0, K 5):
       root_ml        wrong root (root BP converged in its 5-it. chunk, no split), D(root) < D(tx): even ML fails
       root_fix       wrong root, D(root) >= D(tx)                           -> needs a root gate (Z3)
       split_ml       split frame, wrong output with D(out) < D(tx)          -> ML-type
       split_late     split frame, tx frozen in the dump only AFTER the stop round S -> stop rule (Z1)
       split_nf       split frame, tx never frozen within the dump (first freeze + 5 rounds / 64 words / T 155),
                      output not ML-certain or no codeword               -> search failure
     D(tx) from the regenerated frames (isit_transfer_common.frames, bit-identical: batch sha1 checked).
 (B) root-gate features of every frame whose root converged, from a numpy re-implementation of the root chunk
     (NMSA 0.75 flooding, LLR_v2c init = channel, hard = LLR < 0, syndrome check after every iteration incl.
     it 0, max 5 iterations).  Exactness check against the dump: root converged <=> no split, root word correct
     <=> frame correct, conv. iteration == root_eff for unrecorded frames.  Features:
       conv_it, D/Lc, n_flips (x_hat != hard(y), transmitted VNs), rho = D / (sum of the n_flips smallest
       |L_ch|) >= 1, min |posterior| (transmitted VNs, at convergence), unsat after it 1, flips it0->it1.
     All wrong roots kept; correct roots subsampled to <= 150 000 per task (weight stored).
Writes RESULTS/jext_zc6/z2/<stream>_snr<snr>.npz (never commit) + .json (counts).  Collect:
  .venv-isit/bin/python sweeps/jext_zc6_taxonomy_collect.py
  PYTHONPATH=<overlay pkg> .venv-isit/bin/python sweeps/jext_zc6_taxonomy.py --stream valid --snr 5.375
NOT `uv run`.
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np

import isit_transfer_common as itc
import isit_transfer_dump as dm
from jext_zc6_beta_replay import ReplayerK, STREAMS, VARIANT

ROOT_IT = 5
NORM = 0.75
MAX_CORRECT = 150_000


class RootBP:
    def __init__(self, H):
        H = np.asarray(H, dtype=np.int64)
        self.m, self.n = H.shape
        cn, vn = np.nonzero(H)  # edges sorted by CN
        self.E = len(cn)
        self.vn_of_e = vn
        dc = np.bincount(cn, minlength=self.m)
        self.dcmax = int(dc.max())
        idx = np.full((self.m, self.dcmax), self.E, dtype=np.int64)  # pad -> dummy edge E
        for j in range(self.m):
            e = np.nonzero(cn == j)[0]
            idx[j, :len(e)] = e
        self.idx = idx
        self.valid = idx < self.E
        A = np.zeros((self.E, self.n))
        A[np.arange(self.E), vn] = 1.0
        self.A = A
        self.Hf = H.T.astype(np.float64)

    def unsat(self, hard):
        return ((hard.astype(np.float64) @ self.Hf) % 2).astype(bool)

    def run(self, llr):
        N = llr.shape[0]
        hard0 = (llr < 0)
        u0 = self.unsat(hard0).any(1)
        conv_it = np.where(~u0, 0, -1)
        word = hard0.copy()
        post = llr.copy()
        v2c = np.empty((N, self.E + 1))
        v2c[:, :self.E] = llr[:, self.vn_of_e]
        v2c[:, self.E] = np.inf
        unsat1 = np.zeros(N, np.int64)
        flips1 = np.zeros(N, np.int64)
        prev = hard0
        for it in range(1, ROOT_IT + 1):
            x = v2c[:, self.idx]  # (N, m, dcmax)
            mag = np.abs(x)
            neg = np.signbit(x) & self.valid
            par = np.logical_xor.reduce(neg, axis=2)
            a1 = mag.argmin(2)
            m1 = np.take_along_axis(mag, a1[..., None], 2)[..., 0]
            mag2 = mag.copy()
            np.put_along_axis(mag2, a1[..., None], np.inf, 2)
            m2 = mag2.min(2)
            slot = np.arange(self.dcmax)[None, None, :]
            outmag = np.where(slot == a1[..., None], m2[..., None], m1[..., None])
            sgn = 1.0 - 2.0 * np.logical_xor(par[..., None], neg)
            c2v_pad = NORM * sgn * outmag
            c2v = np.zeros((N, self.E))
            c2v[:, self.idx[self.valid]] = c2v_pad[:, self.valid]
            tot = llr + c2v @ self.A
            v2c[:, :self.E] = tot[:, self.vn_of_e] - c2v
            hard = tot < 0
            us = self.unsat(hard)
            if it == 1:
                unsat1 = us.sum(1)
                flips1 = (hard != hard0).sum(1)
            new = (conv_it < 0) & ~us.any(1)
            conv_it[new] = it
            word[new] = hard[new]
            post[new] = tot[new]
            prev = hard
        del prev
        return conv_it, word, post, unsat1, flips1


def d_over_lc(words, llr, L_c, punct):
    hard = (llr < 0)
    w = np.abs(llr) / L_c
    if len(punct):
        w[:, punct] = 0.0
    return ((words.astype(bool) != hard) * w).sum(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stream", required=True, choices=list(STREAMS))
    ap.add_argument("--snr", type=float, required=True)
    ap.add_argument("--max-batches", type=int, default=None, help="smoke only")
    ap.add_argument("--out", default="RESULTS/jext_zc6/z2")
    a = ap.parse_args()
    t_start = time.time()
    code = itc.build_code("ZC6_78_60")
    G = itc.generator(code)
    punct = code["punct"]
    tx = np.setdiff1d(np.arange(code["H"].shape[1] if hasattr(code["H"], "shape") else len(code["H"][0])), punct)
    bp = RootBP(code["H"])
    p = Path(STREAMS[a.stream]) / "raw/ZC6_78_60" / f"snr{a.snr:g}" / f"{VARIANT}.npz"
    d = dict(np.load(p))
    meta = json.load(open(p.with_suffix(".json")))
    assert meta["role"] == ("search" if a.stream == "search" else "valid")
    R = ReplayerK(d)
    bsz = int(d["batch_size"])
    batches = np.asarray(d["batches"]).tolist()
    assert batches == list(range(len(batches)))
    nb = len(batches) if a.max_batches is None else min(a.max_batches, len(batches))
    N = nb * bsz
    # replayed per recorded frame: ok / output D / tx-frozen round, at transfer and at the dump stop
    gid = R.gid
    rows = np.arange(len(gid))
    big = 10 ** 6
    split = d["rec_splits"].sum(1) > 0
    first_tx = np.full(len(gid), big)
    fe_i = np.searchsorted(gid, d["fe_gid"])
    np.minimum.at(first_tx, fe_i[d["fe_ok"].astype(bool)], d["fe_round"][d["fe_ok"].astype(bool)].astype(np.int64))

    def stop_info(beta, K):
        acc = np.where(R.minD <= beta * R.L_c, R.cols, big).min(1)
        S = np.minimum.reduce([R.last, R.first_freeze + K, acc, R.first_distinct, np.full_like(R.last, 31)])
        masked = np.where(R.cols <= S[:, None], R.minD, np.inf)
        j = masked.argmin(1)
        ok = np.isfinite(masked[rows, j]) & R.minok[rows, j]
        ok = np.where(R.has_re, ok, R.base_ok)
        return S, masked[rows, j], ok

    stops = {"transfer": stop_info(5.0, 5), "dump": stop_info(0.0, 5)}
    rec_in = gid < N
    dtx_rec = np.full(len(gid), np.nan)
    rng_sub = np.random.default_rng([7, int(a.snr * 1000), 0 if a.stream == "search" else 1])
    feats = {k: [] for k in ("gid", "ok", "conv_it", "D", "n_flips", "rho", "min_post", "unsat1", "flips1",
                             "D_tx", "weight")}
    n_correct_root = 0
    sub_rate = None
    chk = dict(root_conv_vs_nosplit_mismatch=0, root_word_vs_ok_mismatch=0, conv_it_vs_root_eff_mismatch=0,
               sha1_mismatch=0)
    t_bp = 0.0
    for b in range(nb):
        cw, llr, L_c = itc.frames(code, G, a.snr, meta["role"], b, bsz)
        if dm.batch_hash(cw, llr) != d["batch_sha1"][b]:
            chk["sha1_mismatch"] += 1
        g0 = b * bsz
        sel = (gid >= g0) & (gid < g0 + bsz)
        loc = gid[sel] - g0
        dtx = d_over_lc(cw, llr, L_c, punct)
        dtx_rec[sel] = dtx[loc]
        t0 = time.time()
        conv_it, word, post, unsat1, flips1 = bp.run(llr)
        t_bp += time.time() - t0
        # dense truth per frame
        is_rec = np.zeros(bsz, bool)
        is_rec[loc] = True
        nosplit = np.ones(bsz, bool)
        nosplit[loc] = ~split[sel]
        ok_d = np.ones(bsz, bool)
        ok_d[loc] = d["rec_ok"][sel].astype(bool)
        rconv = conv_it >= 0
        chk["root_conv_vs_nosplit_mismatch"] += int((rconv != nosplit).sum())
        rok = np.all(word == cw.astype(bool), axis=1)
        chk["root_word_vs_ok_mismatch"] += int((rconv & (rok != ok_d)).sum())
        re = d["root_eff"][g0:g0 + bsz].astype(np.int64)
        chk["conv_it_vs_root_eff_mismatch"] += int((~is_rec & (conv_it != re)).sum())
        root = rconv
        wrong = root & ~rok
        corr = root & rok
        n_correct_root += int(corr.sum())
        if sub_rate is None:  # fixed rate from the first batch: ~MAX_CORRECT over the whole task
            sub_rate = min(1.0, MAX_CORRECT / max(1, corr.sum() * nb))
        keep = wrong | (corr & (rng_sub.random(bsz) < sub_rate))
        D = d_over_lc(word, llr, L_c, punct)
        flip = (word != (llr < 0))
        flip[:, punct] = False
        nfl = flip.sum(1)
        absl = np.sort(np.abs(llr[:, tx]), axis=1)
        cs = np.concatenate([np.zeros((bsz, 1)), np.cumsum(absl, axis=1)], axis=1)
        denom = cs[np.arange(bsz), nfl] / L_c
        rho = np.where(nfl > 0, D / np.maximum(denom, 1e-300), 1.0)
        mp = np.abs(post[:, tx]).min(1) / L_c
        k = np.nonzero(keep)[0]
        for key, v in (("gid", g0 + k), ("ok", rok[k]), ("conv_it", conv_it[k]), ("D", D[k]), ("n_flips", nfl[k]),
                       ("rho", rho[k]), ("min_post", mp[k]), ("unsat1", unsat1[k]), ("flips1", flips1[k]),
                       ("D_tx", dtx[k]), ("weight", np.where(rok[k], 1.0 / sub_rate, 1.0))):
            feats[key].append(np.asarray(v))
    F = {k: np.concatenate(v) for k, v in feats.items()}
    # taxonomy
    tax = {}
    for name, (S, dout, ok) in stops.items():
        fe = rec_in & ~ok
        sp = split
        c = dict(fe=int(fe.sum()))
        wr = fe & ~sp
        # root D from the BP features (wrong roots are all kept)
        wr_g = gid[wr]
        pos = np.searchsorted(F["gid"], wr_g)
        assert np.array_equal(F["gid"][pos], wr_g)
        dr, dt = F["D"][pos], F["D_tx"][pos]
        c["root_ml"] = int((dr < dt).sum())
        c["root_fix"] = int((dr >= dt).sum())
        fs = fe & sp
        dout_lc = dout / R.L_c
        ml = fs & np.isfinite(dout) & (dout_lc < dtx_rec - 1e-9)
        late = fs & ~ml & (first_tx < big) & (first_tx > S)
        nf = fs & ~ml & ~late
        c.update(split_ml=int(ml.sum()), split_late=int(late.sum()), split_nf=int(nf.sum()),
                 split_nf_nocw=int((nf & ~np.isfinite(dout)).sum()))
        assert c["root_ml"] + c["root_fix"] + c["split_ml"] + c["split_late"] + c["split_nf"] == c["fe"], c
        tax[name] = c
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tag = f"{a.stream}_snr{a.snr:g}"
    np.savez_compressed(out / f"{tag}.npz", **F)
    res = dict(stream=a.stream, snr=a.snr, frames=N, batches=[0, nb - 1], L_c=R.L_c, checks=chk, taxonomy=tax,
               correct_roots=n_correct_root, wrong_roots=int((~F["ok"]).sum()), correct_subsample_rate=sub_rate,
               seconds=time.time() - t_start, t_bp=t_bp, provenance=itc.provenance())
    json.dump(res, open(out / f"{tag}.json", "w"), indent=1, default=str)
    print(json.dumps({k: res[k] for k in ("stream", "snr", "frames", "checks", "taxonomy", "wrong_roots",
                                          "correct_roots", "seconds", "t_bp")}), flush=True)


if __name__ == "__main__":
    main()
