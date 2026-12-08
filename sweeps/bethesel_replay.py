# pylint: disable=invalid-name
"""Python replay of the headline ISIT beam for RESULTS/bethe_select/ (can Bethe replace "ML in the list"?).

Re-implements channel-code-lib2 Beam_Search_Decoder (feature/beam-cap @2961076, beam architecture) for the headline
config (S1 = bethe_msg + 2 pm_ch at every prune, W 64, W0 128, after_chunk, max_unsat, 5 it/round, T 1000, NMSA
0.75 flooding, clamp +-30, warm start, esD5K5) in numpy, vectorised over the paths of one frame, so that every
FROZEN path's BP state is available: at each freeze it evaluates the lib's prune_features() quantities
(bethe_msg = f[10], pm_ch = f[4], S1) on the frozen path's post-chunk state, next to the channel discrepancy D.
(The lib never scores frozen paths with S1: they leave the beam before the prune.)

The replay runs with the D-accept rule DISABLED (only the K = 5 extra-rounds rule, target_converged 64 distinct and
the budget), records every freeze (round, D, bethe_msg, pm_ch, codeword id, correct?) and the cumulative effort /
latency / #splits per round. An early-stop rule never alters the trajectory before it fires, so any accept rule
(the headline D <= 5 L_c, or an S1-based one) and any final selection rule is emulated exactly offline
(sweeps/bethesel_collect.py).

Validation (--validate N): the first N frames are also decoded by the lib (decode_batch, headline config incl. the
D accept); bethesel_collect.py compares the replay's emulated headline output / effort / latency / #splits.

Code mirrors (Beam_Search_Decoder.cpp @2961076): decode() loop 1408-1700, freeze_converged() 830-960,
prune_stage() 1136-1240 + prune_to_width 776, split_path_k() 573-770, prune_features() 974-1135; BP_Flooding
init_decode / run_chunk; BP_MSA::check_node_update; Max_Unsat_Split_Policy::select_split_vns.
Usage: .venv-cap/bin/python sweeps/bethesel_replay.py --snr 3.0 --frames 400000 --out RESULTS/bethe_select/raw/x.npz
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

SWEEPS = Path(__file__).resolve().parent
sys.path.insert(0, str(SWEEPS))

NORM = 0.75
CLAMP = 30.0
CHUNK = 5
T_MAX = 1000
W = 64
W0 = 128
K_EXTRA = 5
TC = 64


def softplus(x):
    return np.where(x > 0, x + np.log1p(np.exp(-np.abs(x))), np.log1p(np.exp(np.minimum(x, 0.0))))


def l2ch(a):  # log(2 cosh(a/2))
    x = np.abs(a)
    return 0.5 * x + np.log1p(np.exp(-x))


def clip_t(t):
    c = 1.0 - 1e-15
    return np.clip(t, -c, c)


class Graph:
    def __init__(self, H):
        H = np.asarray(H, dtype=np.uint8)
        self.H = H
        self.m, self.n = H.shape
        ej, ei = np.nonzero(H)  # check-major, i increasing = M_sets order (LLR_c2v[j][ic])
        order = np.lexsort((ei, ej))
        self.ej, self.ei = ej[order], ei[order]
        self.E = len(self.ej)
        dc = H.sum(1).astype(int)
        self.dcmax = dc.max()
        self.chk = np.full((self.m, self.dcmax), self.E, dtype=np.int64)
        pos = 0
        for j in range(self.m):
            self.chk[j, :dc[j]] = np.arange(pos, pos + dc[j])
            pos += dc[j]
        self.chk_valid = self.chk < self.E
        self.chk_list = [self.chk[j][self.chk_valid[j]] for j in range(self.m)]
        dv = H.sum(0).astype(int)
        self.dvmax = dv.max()
        self.var = np.full((self.n, self.dvmax), self.E, dtype=np.int64)  # N_sets order (j increasing)
        for i in range(self.n):
            e = np.nonzero(self.ei == i)[0]
            e = e[np.argsort(self.ej[e])]
            self.var[i, :len(e)] = e
        self.var_valid = self.var < self.E
        self.var0 = np.where(self.var_valid, self.var, 0)
        self.Hf = H.astype(np.float32)
        self.Ht = H.T.astype(np.float32).copy()

    def unsat_checks(self, hard):
        return (hard.astype(np.float32) @ self.Ht).astype(np.int64) & 1

    def syndrome_ok(self, hard):
        return ~np.any(self.unsat_checks(hard), axis=1)


def cn_update(g, v2c):
    """BP_MSA::check_node_update for every check (no degree-1 checks in this code)."""
    P = v2c.shape[0]
    pad = np.concatenate([v2c, np.full((P, 1), np.inf)], axis=1)
    x = pad[:, g.chk]
    ax = np.abs(x)
    sb = np.signbit(x) & g.chk_valid[None]
    xor = np.bitwise_xor.reduce(sb, axis=2)
    am = np.argmin(ax, axis=2)
    min1 = np.take_along_axis(ax, am[..., None], axis=2)[..., 0]
    ax2 = ax.copy()
    np.put_along_axis(ax2, am[..., None], np.inf, axis=2)
    min2 = ax2.min(axis=2)
    pos = np.arange(g.dcmax)[None, None, :]
    mag = np.where(pos == am[..., None], min2[..., None], min1[..., None])
    sign = 1.0 - 2.0 * (xor[..., None] ^ sb).astype(np.float64)
    out = (NORM * sign) * mag
    c2v = np.empty_like(v2c)
    c2v[:, g.chk[g.chk_valid]] = out[:, g.chk_valid]
    return c2v


def vn_update(g, c2v, Lrec):
    """BP_Flooding::variable_node_update + compute_total_LLR (sum_all accumulated in N_sets order)."""
    s = np.zeros((c2v.shape[0], g.n))
    for k in range(g.dvmax):
        s = np.where(g.var_valid[:, k][None], s + c2v[:, g.var0[:, k]], s)
    Lt = Lrec + s
    v2c = (Lrec[:, g.ei] + s[:, g.ei]) - c2v
    return v2c, Lt


def features(g, v2c, c2v, Lrec, Lch, clamped, pm_ch):
    """prune_features(): bethe_msg (f[10]) and S1 = (0 + 2 pm_ch) + bethe_msg, per path."""
    P = v2c.shape[0]
    t = clip_t(np.tanh(0.5 * v2c))
    zvc = np.log(np.maximum(0.5 * (1.0 + t * np.tanh(0.5 * c2v)), 1e-300))
    logZvc = np.zeros(P)
    logZc = np.zeros(P)
    for es in g.chk_list:
        pre = np.ones(P)
        for e in es:
            logZvc = logZvc + zvc[:, e]
            pre = pre * t[:, e]
        logZc = logZc + np.log(np.maximum(0.5 * (1.0 + pre), 1e-300))
    Lprior = Lch[None, :] + np.where(clamped >= 0, Lrec, 0.0)
    A = Lprior.copy()
    sl = np.zeros((P, g.n))
    for k in range(g.dvmax):
        v = g.var_valid[:, k][None]
        mcv = c2v[:, g.var0[:, k]]
        A = np.where(v, A + mcv, A)
        sl = np.where(v, sl + l2ch(mcv), sl)
    zv = (l2ch(A) - l2ch(Lprior)) - sl
    logZv = np.zeros(P)
    for i in range(g.n):
        logZv = logZv + zv[:, i]
    bethe = -((logZc + logZv) - logZvc)
    return bethe, (0.0 + 2.0 * pm_ch) + bethe


def decode_frame(g, Lch):
    """One frame, D-accept disabled (record mode)."""
    n = g.n
    Lrec = Lch[None, :].copy()
    hard = (Lrec < 0).astype(np.uint8)
    conv = g.syndrome_ok(hard)
    Lt = Lrec.copy()
    v2c = Lrec[:, g.ei].copy()
    c2v = np.zeros((1, g.E))
    clamped = np.full((1, n), -1, np.int8)
    pm_ch = np.zeros(1)
    depth = np.zeros(1, np.int64)
    used = effort = r = first_freeze = nsplit = 0
    first_prune_done = False
    frozen, distinct, rounds = [], [], []
    stop = "budget"
    while used < T_MAX:
        r += 1
        chunk = min(CHUNK, T_MAX - used)
        for _ in range(chunk):
            act = np.nonzero(~conv)[0]
            if act.size == 0:
                break
            c2v_a = cn_update(g, v2c[act])
            v2c_a, Lt_a = vn_update(g, c2v_a, Lrec[act])
            c2v[act], v2c[act], Lt[act] = c2v_a, v2c_a, Lt_a
            hard[act] = (Lt_a < 0).astype(np.uint8)
            effort += act.size
            conv[act] = g.syndrome_ok(hard[act])
        used += chunk
        fz = np.nonzero(conv)[0]
        if fz.size:
            Dm = np.where(hard[fz] != (Lch[None, :] < 0), np.abs(Lch)[None, :], 0.0)
            Dv = np.zeros(fz.size)
            for i in range(n):
                Dv = Dv + Dm[:, i]
            bethe, s1 = features(g, v2c[fz], c2v[fz], Lrec[fz], Lch, clamped[fz], pm_ch[fz])
            for q, p in enumerate(fz):
                key = hard[p].tobytes()
                if key in distinct:
                    did = distinct.index(key)
                else:
                    did = len(distinct)
                    distinct.append(key)
                ovr = int(np.sum((clamped[p] >= 0) & (clamped[p] != hard[p].astype(np.int8))))
                frozen.append(dict(round=r, D=float(Dv[q]), bethe=float(bethe[q]), pm_ch=float(pm_ch[q]),
                                   s1=float(s1[q]), did=did, depth=int(depth[p]), overridden=ovr, cw=hard[p].copy()))
            if first_freeze == 0:
                first_freeze = r
            keep = np.nonzero(~conv)[0]
            v2c, c2v, Lt, Lrec, hard = v2c[keep], c2v[keep], Lt[keep], Lrec[keep], hard[keep]
            conv, clamped, pm_ch, depth = conv[keep], clamped[keep], pm_ch[keep], depth[keep]
        rounds.append((r, effort, used, nsplit))
        if len(distinct) >= TC or (K_EXTRA > 0 and first_freeze > 0 and r >= first_freeze + K_EXTRA):
            stop = "K"
            break
        if v2c.shape[0] == 0:
            stop = "empty"
            break
        if used >= T_MAX:
            break
        P = v2c.shape[0]
        if P > (W0 if not first_prune_done else W):  # after_chunk prune: keep the W lowest S1
            first_prune_done = True
            _, s1 = features(g, v2c, c2v, Lrec, Lch, clamped, pm_ch)
            keep = np.sort(np.argpartition(s1, W)[:W])
            v2c, c2v, Lt, Lrec, hard = v2c[keep], c2v[keep], Lt[keep], Lrec[keep], hard[keep]
            conv, clamped, pm_ch, depth = conv[keep], clamped[keep], pm_ch[keep], depth[keep]
        P = v2c.shape[0]
        u = (g.unsat_checks(hard).astype(np.float32) @ g.Hf).astype(np.float64)
        u = np.where(clamped >= 0, -1.0, u)
        a = np.where(u == u.max(axis=1, keepdims=True), np.abs(Lt), np.inf)
        vstar = np.argmax(a == a.min(axis=1, keepdims=True), axis=1)
        rows = np.arange(P)
        Lc_v = Lch[vstar]
        pm0 = pm_ch + (0.0 + softplus(-Lc_v))
        pm1 = pm_ch + (0.0 + softplus(Lc_v))
        Lrec_c = Lrec.copy()
        Lrec[rows, vstar] = CLAMP
        Lrec_c[rows, vstar] = -CLAMP
        cl_c = clamped.copy()
        clamped[rows, vstar] = 0
        cl_c[rows, vstar] = 1
        depth = depth + 1
        v2c = np.concatenate([v2c, v2c]); c2v = np.concatenate([c2v, c2v]); Lt = np.concatenate([Lt, Lt])
        Lrec = np.concatenate([Lrec, Lrec_c]); hard = np.concatenate([hard, hard])
        conv = np.zeros(2 * P, bool); clamped = np.concatenate([clamped, cl_c])
        pm_ch = np.concatenate([pm0, pm1]); depth = np.concatenate([depth, depth])
        nsplit += P
    return dict(rounds=rounds, frozen=frozen, n_distinct=len(distinct), stop=stop, nsplit=nsplit,
                effort=effort, latency=used, first_freeze=first_freeze)


_G = None


def root_gate(g, llr, cw):
    """Round 1 of decode_frame() for a whole batch (one path per frame): converged?, iterations, correct?"""
    Lrec = llr
    hard = (Lrec < 0).astype(np.uint8)
    conv = g.syndrome_ok(hard)
    v2c = Lrec[:, g.ei].copy()
    eff = np.zeros(len(llr), np.int64)
    for _ in range(CHUNK):
        act = np.nonzero(~conv)[0]
        if act.size == 0:
            break
        c2v_a = cn_update(g, v2c[act])
        v2c_a, Lt_a = vn_update(g, c2v_a, Lrec[act])
        v2c[act] = v2c_a
        hard[act] = (Lt_a < 0).astype(np.uint8)
        eff[act] += 1
        conv[act] = g.syndrome_ok(hard[act])
    ok = np.all(hard == cw, axis=1)
    return conv, eff, ok


def _work(llr):
    return decode_frame(_G, llr)


def main():
    global _G
    ap = argparse.ArgumentParser()
    ap.add_argument("--snr", type=float, required=True)
    ap.add_argument("--frames", type=int, required=True)
    ap.add_argument("--batch", type=int, default=20000)
    ap.add_argument("--seed", type=int, default=20261208)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--procs", type=int, default=32)
    ap.add_argument("--validate", type=int, default=0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    import bacross_common as bc
    from multiprocessing import Pool
    code, _, _ = bc.beam_config(a.snr)
    H = np.asarray(code["H"])
    punct = np.asarray(code["puncturing"])
    Gf = bc.generator(code)
    _G = Graph(H)
    tau = 5.0 * 4.0 * (66 / 132) * 10 ** (a.snr / 10)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    F = {k: [] for k in ("gidx", "effort", "latency", "nsplit", "first_freeze", "n_frozen", "n_distinct",
                         "stop", "Csum")}
    Z = {k: [] for k in ("gidx", "round", "D", "bethe", "pm_ch", "s1", "did", "depth", "overridden", "correct")}
    R = {k: [] for k in ("gidx", "round", "cum_effort", "cum_latency", "cum_nsplit")}
    V = {k: [] for k in ("gidx", "ok", "conv", "eff", "lat", "nsplit", "Dout")}
    U = dict(frames=0, unsplit=0, unsplit_eff=0, unsplit_wrong=0)
    t0 = time.time()
    nb = (a.frames + a.batch - 1) // a.batch
    with Pool(a.procs) as pool:
        for b in range(nb):
            rng = np.random.default_rng([a.seed, int(round(a.snr * 1000)), a.shard, b])
            cw, llr, L_c = bc.channel_frames(Gf, punct, a.snr, a.batch, rng)
            # root chunk (plain NMSA BP-5) vectorised over the batch: frames converged in round 1 never split and
            # have exactly one frozen codeword (aggregated only); every other frame is replayed path by path.
            conv0, eff0, ok0 = root_gate(_G, llr, cw)
            U["frames"] += a.batch; U["unsplit"] += int(conv0.sum()); U["unsplit_eff"] += int(eff0[conv0].sum())
            U["unsplit_wrong"] += int((conv0 & ~ok0).sum())
            sidx = np.nonzero(~conv0)[0]
            res = pool.map(_work, [llr[i] for i in sidx], chunksize=8)
            for i, rr in zip(sidx, res):
                gi = b * a.batch + i
                F["gidx"].append(gi); F["effort"].append(rr["effort"]); F["latency"].append(rr["latency"])
                F["nsplit"].append(rr["nsplit"]); F["first_freeze"].append(rr["first_freeze"])
                F["n_frozen"].append(len(rr["frozen"])); F["n_distinct"].append(rr["n_distinct"])
                F["stop"].append(rr["stop"]); F["Csum"].append(float(np.sum(softplus(-np.abs(llr[i])))))
                if len(rr["rounds"]) > 1:
                    for (r, ce, cl, cs) in rr["rounds"]:
                        R["gidx"].append(gi); R["round"].append(r); R["cum_effort"].append(ce)
                        R["cum_latency"].append(cl); R["cum_nsplit"].append(cs)
                for z in rr["frozen"]:
                    Z["gidx"].append(gi)
                    for k in ("round", "D", "bethe", "pm_ch", "s1", "did", "depth", "overridden"):
                        Z[k].append(z[k])
                    Z["correct"].append(bool(np.array_equal(z["cw"], cw[i])))
            if len(V["gidx"]) < a.validate:
                nv = min(a.batch, a.validate - len(V["gidx"]))
                _, vcfg, _ = bc.beam_config(a.snr)
                vcfg.oracle_trace = False
                dec, conv, _, info = bc.ccl.decode_batch(vcfg, llr[:nv], num_threads=a.procs, L_c=L_c,
                                                         return_info=True)
                svt = np.asarray(info["split_vn_types"]).sum(axis=1)
                for i in range(nv):
                    V["gidx"].append(b * a.batch + i); V["ok"].append(bool(np.array_equal(dec[i], cw[i])))
                    V["conv"].append(bool(conv[i])); V["eff"].append(int(info["effort"][i]))
                    V["lat"].append(int(info["latency"][i])); V["nsplit"].append(int(svt[i]))
                    V["Dout"].append(float(np.abs(llr[i])[dec[i] != (llr[i] < 0)].sum()))
            print(f"[{time.time() - t0:.0f}s] batch {b + 1}/{nb} frozen {len(Z['gidx'])}", flush=True)
    arrs = {"f_" + k: np.asarray(v) for k, v in F.items()}
    arrs.update({"z_" + k: np.asarray(v) for k, v in Z.items()})
    arrs.update({"r_" + k: np.asarray(v) for k, v in R.items()})
    arrs.update({"v_" + k: np.asarray(v) for k, v in V.items()})
    info = dict(snr=a.snr, frames=nb * a.batch, unsplit=U, seed=a.seed, shard=a.shard, tau=tau, batch=a.batch,
                lib="channel-code-lib2 feature/beam-cap @2961076 (.venv-cap)", host=os.uname().nodename,
                slurm_job=os.environ.get("SLURM_JOB_ID"), wall_seconds=time.time() - t0)
    np.savez_compressed(out, info=json.dumps(info), **arrs)


if __name__ == "__main__":
    main()
