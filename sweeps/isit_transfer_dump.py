# pylint: disable=invalid-name
"""Compact beta=0 / T=155 dump runs + vectorised beta/T replay for the transfer study (P0/P1).

One decode per (code, snr, variant) with the latest-stopping rule (beta = 0: accept only D = 0; T = T_MAX = 155)
and the freeze / round dumps.  Every decision before the stop round is independent of beta and T, so the stored
records determine, per frame, the output and BP effort for EVERY beta >= 0 and every T' <= 155 (multiple of
I = 5) -- validated against direct decodes in P0 (isit_transfer_p0.py) for all four codes.  Replay rule (esD5K5):
  S = min(first round with a freeze D <= beta L_c, first-freeze round + K, first round with >= 64 distinct frozen
          words, T' / I, last dump round);  output = first minimum-D freeze in rounds <= S (lib tie rule);
  no freeze by S -> no codeword (frame error);  BP effort = cumulative effort at round S.
Scored candidates are NOT replayable (Round_Event has no cumulative scored count); the per-frame scored counters
stored here are those of the dump run itself (beta = 0, T = 155 = an upper bound for every beta / T).

Storage (one .npz per variant; never committed):
  dense, all frames  : root_eff uint8  (BP effort of frames WITHOUT records; 0 for recorded frames)
  sparse, recorded   : frames with round events, or a wrong output, or a split  (gid = batch * batch_size + index)
                       rec_gid, rec_ok, rec_conv, rec_outcome, rec_effort, rec_latency, rec_scored[5], rec_peak,
                       rec_splits[n_types]
  round events       : re_gid, re_round, re_cum_effort, re_num_distinct
  freeze events      : fe_gid, fe_round, fe_disc, fe_ok, fe_distinct_id, fe_depth
  pairing            : batch_sha1 (sha1 of the codeword + LLR bytes of each batch; identical for every variant)
NOT `uv run`.
"""
import hashlib
import time

import numpy as np

import isit_transfer_common as itc

K_EXTRA, TC_DISTINCT, ITERS, T_MAX = 5, 64, 5, 155
BATCH = 20000


def batch_hash(cw, llr):
    h = hashlib.sha1()
    h.update(np.ascontiguousarray(cw, dtype=np.uint8).tobytes())
    h.update(np.ascontiguousarray(llr, dtype=np.float64).tobytes())
    return h.hexdigest()


def dump_cfg(code, snr, p):
    row = itc.make_row(code, snr, dict(p, beta=0.0, T=T_MAX), seed=0, variant="dump")
    _, cfg = itc.config_from_row(row)
    cfg.freeze_dump_max_records = 1 << 40
    return row, cfg


def run_batches(code, snr, p, role, batches, batch_size=BATCH, num_threads=32, G=None, log=None):
    """beta=0/T=155 dump decode of batches (list of ints) of stream `role`; returns the compact dict."""
    G = itc.generator(code) if G is None else G
    row, cfg = dump_cfg(code, snr, p)
    acc = {k: [] for k in ("root_eff", "rec_gid", "rec_ok", "rec_conv", "rec_outcome", "rec_effort", "rec_latency",
                           "rec_scored", "rec_peak", "rec_splits", "re_gid", "re_round", "re_cum_effort",
                           "re_num_distinct", "fe_gid", "fe_round", "fe_disc", "fe_ok", "fe_distinct_id", "fe_depth")}
    hashes, t_dec, t_gen = [], 0.0, 0.0
    for b in batches:
        t0 = time.time()
        cw, llr, L_c = itc.frames(code, G, snr, role, b, batch_size)
        hashes.append(batch_hash(cw, llr))
        t1 = time.time()
        dec, conv, outcome, info = itc.ccl.decode_batch(cfg, llr, num_threads=num_threads, L_c=L_c,
                                                        oracle_codewords=cw, return_info=True)
        t2 = time.time()
        t_gen += t1 - t0
        t_dec += t2 - t1
        fe, re = info["freeze_events"], info["round_events"]
        assert int(fe["dropped_frames"]) == 0 and int(re.get("dropped_frames", 0)) == 0
        ok = np.all(dec == cw, axis=1)
        eff = np.asarray(info["effort"], dtype=np.int64)
        splits = np.asarray(info["split_vn_types"])
        re_f = np.asarray(re["frame"], dtype=np.int64)
        rec = np.zeros(batch_size, bool)
        rec[re_f] = True
        rec |= ~ok
        rec |= splits.sum(1) > 0
        assert eff[~rec].max(initial=0) <= 255
        off = int(b) * batch_size
        acc["root_eff"].append(np.where(rec, 0, eff).astype(np.uint8))
        ix = np.flatnonzero(rec)
        acc["rec_gid"].append((ix + off).astype(np.int64))
        acc["rec_ok"].append(ok[ix])
        acc["rec_conv"].append(np.asarray(conv, bool)[ix])
        acc["rec_outcome"].append(np.asarray(outcome).astype(np.int8)[ix])
        acc["rec_effort"].append(eff[ix].astype(np.uint32))
        acc["rec_latency"].append(np.asarray(info["latency"])[ix].astype(np.uint16))
        acc["rec_scored"].append(np.asarray(info["scored_candidates"])[ix].astype(np.uint32))
        acc["rec_peak"].append(np.asarray(info["peak_active_paths"])[ix].astype(np.uint16))
        acc["rec_splits"].append(splits[ix].astype(np.uint16))
        acc["re_gid"].append(re_f + off)
        acc["re_round"].append(np.asarray(re["round"]).astype(np.uint8))
        acc["re_cum_effort"].append(np.asarray(re["cum_effort"]).astype(np.uint32))
        acc["re_num_distinct"].append(np.asarray(re["num_distinct"]).astype(np.uint16))
        to = np.asarray(fe["to_oracle"])
        assert np.isin(to, (0, 1)).all()
        acc["fe_gid"].append(np.asarray(fe["frame"], dtype=np.int64) + off)
        acc["fe_round"].append(np.asarray(fe["round"]).astype(np.uint8))
        acc["fe_disc"].append(np.asarray(fe["disc"], dtype=np.float64))
        acc["fe_ok"].append(to.astype(bool))
        acc["fe_distinct_id"].append(np.asarray(fe["distinct_id"]).astype(np.int16))
        acc["fe_depth"].append(np.asarray(fe["depth"]).astype(np.uint16))
        if log:
            log(f"  batch {b}: {batch_size} fr, FE(dump) {int((~ok).sum())}, rec {len(ix)}, "
                f"gen {t1 - t0:.1f}s dec {t2 - t1:.1f}s")
    out = {k: np.concatenate(v) for k, v in acc.items()}
    out["batches"] = np.asarray(batches, dtype=np.int64)
    out["batch_size"] = np.int64(batch_size)
    out["batch_sha1"] = np.asarray(hashes)
    out["L_c"] = np.float64(itc.lc(code, snr))
    meta = dict(row=row, readback=itc.readback(cfg), t_decode=t_dec, t_generate=t_gen)
    return out, meta


class Replayer:
    """Vectorised beta/T replay over a compact dump (dict from run_batches or np.load)."""

    def __init__(self, d):
        self.N = len(d["root_eff"])
        self.L_c = float(d["L_c"])
        gid = np.asarray(d["rec_gid"], dtype=np.int64)
        self.gid = gid
        self.base_ok = np.asarray(d["rec_ok"], bool)
        self.base_eff = np.asarray(d["rec_effort"], dtype=np.int64)
        self.root_eff_sum = int(np.asarray(d["root_eff"], dtype=np.int64).sum())
        assert np.all(np.diff(gid) > 0)  # batches are run in increasing order
        pos_of = lambda g: np.searchsorted(gid, np.asarray(g, dtype=np.int64))  # noqa: E731
        R = T_MAX // ITERS + 1  # rounds 1..31 -> columns 1..31
        n = len(gid)
        re_i = pos_of(d["re_gid"])
        re_r = np.asarray(d["re_round"], dtype=np.int64)
        self.has_re = np.zeros(n, bool)
        self.has_re[re_i] = True
        self.last = np.zeros(n, np.int64)
        np.maximum.at(self.last, re_i, re_r)
        cum = np.zeros((n, R), np.int64)
        cum[re_i, re_r] = np.asarray(d["re_cum_effort"], dtype=np.int64)
        nd = np.zeros((n, R), np.int64)
        nd[re_i, re_r] = np.asarray(d["re_num_distinct"], dtype=np.int64)
        present = np.zeros((n, R), bool)
        present[re_i, re_r] = True
        # rounds are contiguous 1..last for every frame with records (checked)
        assert np.array_equal(present.sum(1), self.last)
        self.cum, self.nd = cum, nd
        # per-(frame, round): first minimum-D freeze in freeze order
        fe_i = pos_of(d["fe_gid"])
        fe_r = np.asarray(d["fe_round"], dtype=np.int64)
        disc = np.asarray(d["fe_disc"], dtype=np.float64)
        fok = np.asarray(d["fe_ok"], bool)
        order = np.lexsort((np.arange(len(fe_i)), disc, fe_r, fe_i))
        fe_i, fe_r, disc, fok = fe_i[order], fe_r[order], disc[order], fok[order]
        first = np.ones(len(fe_i), bool)
        first[1:] = (fe_i[1:] != fe_i[:-1]) | (fe_r[1:] != fe_r[:-1])
        self.minD = np.full((n, R), np.inf)
        self.minok = np.zeros((n, R), bool)
        self.minD[fe_i[first], fe_r[first]] = disc[first]
        self.minok[fe_i[first], fe_r[first]] = fok[first]
        has_fz = np.isfinite(self.minD)
        cols = np.arange(R)[None, :]
        big = 10 ** 6
        self.first_freeze = np.where(has_fz, cols, big).min(1)
        self.first_distinct = np.where(nd >= TC_DISTINCT, cols, big).min(1)
        self.cols = cols

    def frame_level(self, beta, T):
        """(ok, effort) for the recorded frames at (beta, T)."""
        assert T % ITERS == 0 and ITERS <= T <= T_MAX
        thr = beta * self.L_c
        big = 10 ** 6
        acc = np.where(self.minD <= thr, self.cols, big).min(1)
        S = np.minimum.reduce([self.last, self.first_freeze + K_EXTRA, acc, self.first_distinct,
                               np.full_like(self.last, T // ITERS)])
        masked = np.where(self.cols <= S[:, None], self.minD, np.inf)
        j = masked.argmin(1)
        rows = np.arange(len(S))
        ok = np.isfinite(masked[rows, j]) & self.minok[rows, j]
        eff = self.cum[rows, S]
        ok = np.where(self.has_re, ok, self.base_ok)
        eff = np.where(self.has_re, eff, self.base_eff)
        return ok, eff

    def aggregate(self, beta, T):
        ok, eff = self.frame_level(beta, T)
        return dict(fe=int((~ok).sum()), effort_sum=int(eff.sum()) + self.root_eff_sum, frames=self.N)


def dense(d, ok_r, eff_r):
    """Dense per-frame (ok, effort) in run order from the replayed recorded-frame values."""
    N = len(d["root_eff"])
    ok = np.ones(N, bool)
    eff = np.asarray(d["root_eff"], dtype=np.int64).copy()
    idx = np.asarray(d["rec_gid"], dtype=np.int64)
    # gid -> position in the dense array (batches are stored in the order run)
    bpos = {int(b): i for i, b in enumerate(np.asarray(d["batches"]).tolist())}
    bs = int(d["batch_size"])
    p = np.array([bpos[g // bs] * bs + g % bs for g in idx.tolist()], dtype=np.int64)
    ok[p] = ok_r
    eff[p] = eff_r
    return ok, eff
