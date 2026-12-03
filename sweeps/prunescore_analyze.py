# pylint: disable=invalid-name
"""Offline evaluation of first-prune scores on the prune-candidate dumps (sweeps/prunescore_dump.py).

For every fpw F and beam width bw <= F, an EVENT is a frame whose (unpruned-equivalent) trajectory reaches a
stage with n_cand > F (= the first prune of a run with first_prune_width F) while a path consistent with the
transmitted codeword is among the candidates (and the oracle codeword was not already found). A score
(lower = better) keeps the bw best; the consistent path is LOST if it is not among them (exact ties: expected
value of a random tie-break). Reported per score: loss rate per simulated frame (comparable to the
fpw-scan "P(elim) first" column), recall = 1 - losses/events, and the within-stage AUC (fraction of
non-consistent candidates ranked behind the consistent one).

Learned scores (fit on half of the frames, evaluated on the other half, and vice versa = 2-fold by frame):
  clogit   conditional-logit (softmax over each stage's candidates) linear score on all features
  clogit_s same on a small subset (unsat, pm_tot, disc, unsat trend)
  gbt      HistGradientBoosting row classifier on features + within-stage relative features
  mlp      small MLP (32-16) on the same inputs
Diversity: "<score>+dedup" fills the kept set skipping candidates whose hard decision equals an already kept
one's (the consistent path is counted lost if a duplicate of its hard decision is kept before it).

  .venv-psc/bin/python sweeps/prunescore_analyze.py --dumps RESULTS/prune_scores/dump_fpw1024_snr3.npz ... \\
      --out RESULTS/prune_scores/offline.json
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

FS = (16, 32, 64, 128, 256, 512, 1024)
BWS = (16, 64)
LIN_FEATS = ("unsat", "disc", "total_llr", "pm_tot", "pm_ch", "pm_ext", "ss_minabs", "soft_syn", "ss_v2c",
             "bethe", "bethe_msg", "unsat_pre", "unsat_min", "unsat_it1", "unsat_it2", "unsat_it3", "unsat_it4",
             "unsat_it5", "n_clamp_agree", "n_clamp_punct", "min_abs", "mean_abs", "n_weak", "num_flips")
SMALL_FEATS = ("unsat", "pm_tot", "disc", "unsat_it3", "unsat_pre")
CLOGIT_SETS = {
    "clogit": LIN_FEATS,
    "clogit_s": SMALL_FEATS,
    "clogit_2": ("pm_ch", "bethe_msg"),
    "clogit_3": ("pm_ch", "bethe_msg", "unsat_min"),
    "clogit_5": ("pm_ch", "bethe_msg", "unsat_min", "ss_v2c", "total_llr"),
}


def load(path):
    z = np.load(path)
    meta = json.loads(str(z["meta"]))
    R = z["rows"]
    C = {c: i for i, c in enumerate(meta["columns"])}
    return R, C, meta


class Groups:
    """(frame, stage) groups of a dump; rows are sorted by frame, then stage."""

    def __init__(self, R, C):
        self.R, self.C = R, C
        fr = R[:, C["gframe"]].astype(np.int64)
        st = R[:, C["stage"]].astype(np.int64)
        key = fr * 4096 + st
        brk = np.flatnonzero(np.diff(key) != 0) + 1
        self.start = np.concatenate([[0], brk])
        self.end = np.concatenate([brk, [len(R)]])
        self.size = self.end - self.start
        self.G = len(self.start)
        self.gid = np.repeat(np.arange(self.G), self.size)
        self.frame = fr[self.start]
        self.stage = st[self.start]
        self.n_cand = R[self.start, C["n_cand"]].astype(np.int64)
        assert np.array_equal(self.n_cand, self.size), "dumped n_cand != group size"
        cons = R[:, C["consistent"]] > 0.5
        self.cons = cons
        self.n_cons = np.add.reduceat(cons.astype(np.int64), self.start)
        self.oracle_found = R[self.start, C["oracle_found"]] > 0.5
        self.valid = (self.n_cons >= 1) & ~self.oracle_found
        self.prunes = R[self.start, C["prunes"]] > 0.5

    def compact(self):
        """Per-F first-prune flags on the full group table, then keep only the rows of valid groups (the only
        ones that can be events). Returns a new Groups with attributes ev[F] (bool per group)."""
        ev = {}
        for F in FS:
            m = np.zeros(self.G, bool)
            m[self.first_prune_groups(F)] = True
            ev[F] = m
        keep_g = self.valid
        rows = np.repeat(keep_g, self.size)
        h = Groups(self.R[rows], self.C)
        h.ev = {F: ev[F][keep_g] for F in FS}
        h.first_flag = (self.R[self.start, self.C["first_prune"]] > 0.5)[keep_g]
        h.prunes_full = self.prunes[keep_g]
        return h

    def col(self, name):
        return self.R[:, self.C[name]].astype(np.float64)

    def first_prune_groups(self, F):
        """index of the first group per frame with n_cand > F (group order = frame, stage)."""
        m = self.n_cand > F
        idx = np.flatnonzero(m)
        fr = self.frame[idx]
        first = np.concatenate([[True], fr[1:] != fr[:-1]]) if len(fr) else np.zeros(0, bool)
        return idx[first]

    def cons_rank(self, s):
        """per group: (#candidates with a strictly lower score than the best consistent one, #exact ties)."""
        big = np.inf
        sc = np.where(self.cons, s, big)
        best = np.minimum.reduceat(sc, self.start)
        b = best[self.gid]
        lower = np.add.reduceat((s < b).astype(np.int64), self.start)
        ties = np.add.reduceat((s == b).astype(np.int64), self.start) - 1
        return lower, np.maximum(ties, 0)

    def cons_rank_dedup(self, s):
        """rank of the consistent candidate when the kept set skips duplicate hard decisions (exact order by
        (score, row index)); a duplicate of the consistent one's hard decision ranked before it = lost (inf)."""
        h = self.R[:, self.C["hash"]].astype(np.float64)  # float32 dump: low bits only, collisions negligible
        out = np.full(self.G, np.inf)
        for g in np.flatnonzero(self.valid):
            a, e = self.start[g], self.end[g]
            order = np.lexsort((np.arange(e - a), s[a:e]))
            hh = h[a:e][order]
            cc = self.cons[a:e][order]
            pos = int(np.flatnonzero(cc)[0])
            if (hh[:pos] == hh[pos]).any():
                continue
            out[g] = len(np.unique(hh[:pos]))
        return out


def p_lost(lower, ties, bw):
    return 1.0 - np.clip((bw - lower) / (ties + 1.0), 0.0, 1.0)


# ---------------------------------------------------------------------------------------------------------
def clogit_fit(X, gid_valid, start, cons_idx, l2=1e-3):
    """Conditional logit: maximize sum_g [w.x_cons(g) - logsumexp_{i in g} w.x_i]. X rows of valid groups only,
    start = group starts (in X), cons_idx = row (in X) of each group's consistent candidate."""
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = (X - mu) / sd
    G = len(start)

    def f(w):
        u = Z @ w
        mx = np.maximum.reduceat(u, start)
        ex = np.exp(u - mx[gid_valid])
        se = np.add.reduceat(ex, start)
        lse = mx + np.log(se)
        loss = -(u[cons_idx] - lse).sum() / G + l2 * (w @ w)
        p = ex / se[gid_valid]
        grad = -(Z[cons_idx].sum(0) - (p[:, None] * Z).sum(0)) / G + 2 * l2 * w
        return loss, grad

    r = minimize(f, np.zeros(Z.shape[1]), jac=True, method="L-BFGS-B", options=dict(maxiter=500))
    w_std = r.x
    # score (lower = better) in raw units: -w.x  ->  weights -w/sd (offset irrelevant)
    return -w_std / sd, r


def stage_rel(g, X):
    """within-stage relative features: x - min_stage, x - mean_stage, rank fraction."""
    mn = np.minimum.reduceat(X, g.start, axis=0)[g.gid]
    me = (np.add.reduceat(X, g.start, axis=0) / g.size[:, None])[g.gid]
    return np.concatenate([X, X - mn, X - me], axis=1)


def learned_scores(g, rng, which=("clogit", "clogit_s", "gbt", "mlp")):
    """2-fold (by frame) out-of-fold scores for every row; returns dict name -> score array, and the full-data
    clogit weights (raw units, LIN_FEATS order)."""
    out = {}
    fold = (np.random.default_rng(1).permutation(g.frame.max() + 1) % 2)[g.frame]  # per group
    rowfold = fold[g.gid]
    valid_rows = g.valid[g.gid]
    weights = {}
    for name, feats in CLOGIT_SETS.items():
        if name not in which:
            continue
        X = np.stack([g.col(f) for f in feats], axis=1)
        s = np.zeros(len(X))
        for k in (0, 1):
            tr = valid_rows & (rowfold == k)
            gi = np.flatnonzero(g.valid & (fold == k))
            Xt = X[tr]
            sizes = g.size[gi]
            start = np.concatenate([[0], np.cumsum(sizes)[:-1]])
            gid_v = np.repeat(np.arange(len(gi)), sizes)
            cons_local = np.flatnonzero(g.cons[tr])
            # one consistent per group (best if several: first)
            cg = gid_v[cons_local]
            firsts = np.concatenate([[True], cg[1:] != cg[:-1]])
            cons_idx = cons_local[firsts]
            w, _ = clogit_fit(Xt, gid_v, start, cons_idx)
            te = rowfold != k
            s[te] = X[te] @ w
        out[name] = s
        # full-data fit for deployment (prune_score 'linear')
        tr = valid_rows
        gi = np.flatnonzero(g.valid)
        sizes = g.size[gi]
        start = np.concatenate([[0], np.cumsum(sizes)[:-1]])
        gid_v = np.repeat(np.arange(len(gi)), sizes)
        cons_local = np.flatnonzero(g.cons[tr])
        cg = gid_v[cons_local]
        cons_idx = cons_local[np.concatenate([[True], cg[1:] != cg[:-1]])]
        w, r = clogit_fit(X[tr], gid_v, start, cons_idx)
        weights[name] = dict(zip(feats, map(float, w)))
    if "gbt" in which or "mlp" in which:
        from sklearn.ensemble import HistGradientBoostingClassifier
        from sklearn.neural_network import MLPClassifier
        from sklearn.preprocessing import StandardScaler
        X = stage_rel(g, np.stack([g.col(f) for f in LIN_FEATS], axis=1))
        y = g.cons.astype(np.int64)
        for name in ("gbt", "mlp"):
            if name not in which:
                continue
            s = np.zeros(len(X))
            for k in (0, 1):
                tr = np.flatnonzero(valid_rows & (rowfold == k))
                pos = tr[y[tr] == 1]
                neg = tr[y[tr] == 0]
                neg = rng.choice(neg, size=min(len(neg), 40 * len(pos)), replace=False)
                idx = np.concatenate([pos, neg])
                if name == "gbt":
                    m = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.1, max_leaf_nodes=31,
                                                       random_state=0)
                    m.fit(X[idx], y[idx])
                    te = np.flatnonzero(rowfold != k)
                    s[te] = -m.decision_function(X[te])
                else:
                    sc = StandardScaler().fit(X[idx])
                    m = MLPClassifier(hidden_layer_sizes=(32, 16), max_iter=200, early_stopping=True,
                                      random_state=0)
                    m.fit(sc.transform(X[idx]), y[idx])
                    te = np.flatnonzero(rowfold != k)
                    pr = m.predict_proba(sc.transform(X[te]))[:, 1]
                    s[te] = -np.log(np.clip(pr, 1e-300, 1))
            out[name] = s
    return out, weights


def base_scores(g):
    c = g.col
    W = 1e6
    s = {
        "unsat_checks": c("unsat") * W + c("disc"),
        "channel_llr": c("disc"),
        "total_llr": c("total_llr"),
        "pm_tot": c("pm_tot"),
        "pm_ch": c("pm_ch"),
        "pm_ext": c("pm_ext"),
        "unsat>pm_tot": c("unsat") * W + c("pm_tot"),
        "ss_minabs": c("ss_minabs"),
        "soft_syn": c("soft_syn"),
        "ss_v2c": c("ss_v2c"),
        "bethe": c("bethe"),
        "bethe_msg": c("bethe_msg"),
        "unsat_min>disc": c("unsat_min") * W + c("disc"),
        "unsat_trend": (c("unsat") - c("unsat_pre")) * W + c("disc"),
        "unsat+slope": (c("unsat") + (c("unsat_it5") - c("unsat_it3"))) * W + c("disc"),
        "disc+pm_tot": c("disc") + c("pm_tot"),
        "bethe_msg+pm_ch": c("bethe_msg") + c("pm_ch"),
        "bethe_msg+2pm_ch": c("bethe_msg") + 2 * c("pm_ch"),
        "bethe_msg+3pm_ch": c("bethe_msg") + 3 * c("pm_ch"),
        "bethe+pm_ch": c("bethe") + c("pm_ch"),
        "ss_v2c+pm_ch": c("ss_v2c") + c("pm_ch"),
        "ss_v2c+2pm_ch": c("ss_v2c") + 2 * c("pm_ch"),
    }
    for lam in (0.5, 1, 2, 4, 8):
        s[f"pm_tot+{lam:g}unsat"] = c("pm_tot") + lam * c("unsat")
        s[f"pm_tot+{lam:g}ss_minabs"] = c("pm_tot") + lam * c("ss_minabs") / 10
    return s


def evaluate(g, scores, frames_total, dedup=()):
    res = {}
    fp = {F: (np.flatnonzero(g.ev[F]) if hasattr(g, "ev") else g.first_prune_groups(F)) for F in FS}
    for name, s in scores.items():
        lower, ties = g.cons_rank(s)
        auc_g = 1.0 - (lower + 0.5 * ties) / np.maximum(g.size - 1, 1)
        rd = g.cons_rank_dedup(s) if name in dedup else None
        r = {}
        for F in FS:
            idx = fp[F]
            ev = idx[g.valid[idx]]
            reached = len(idx) if not hasattr(g, "ev") else -1
            for bw in BWS:
                if bw > F:
                    continue
                pl = p_lost(lower[ev], ties[ev], bw)
                e = dict(events=int(len(ev)), reached=int(reached), lost=float(pl.sum()),
                         loss_rate=float(pl.sum() / frames_total), recall=float(1 - pl.sum() / max(len(ev), 1)),
                         auc=float(auc_g[ev].mean()) if len(ev) else float("nan"))
                if rd is not None:
                    e["lost_dedup"] = float((rd[ev] >= bw).sum())
                r[f"F{F}_bw{bw}"] = e
        res[name] = r
    return res


def evaluate_actual(g, scores, frames_total, bw):
    """--all-stages dump of a real (pruned) run: every pruning group, split into the first prune and later prunes
    (later candidates come from the baseline trajectory, so this is a per-stage, conditional comparison)."""
    first = g.first_flag
    res = {}
    for name, s in scores.items():
        lower, ties = g.cons_rank(s)
        r = {}
        for lab, m in (("first", g.prunes_full & first & g.valid), ("later", g.prunes_full & ~first & g.valid)):
            pl = p_lost(lower[m], ties[m], bw)
            r[lab] = dict(events=int(m.sum()), lost=float(pl.sum()), loss_rate=float(pl.sum() / frames_total),
                          recall=float(1 - pl.sum() / max(m.sum(), 1)))
        res[name] = r
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dumps", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-learned", action="store_true")
    ap.add_argument("--learned", default="clogit,clogit_s,clogit_2,clogit_3,clogit_5,gbt,mlp")
    ap.add_argument("--pooled", action="store_true", help="cross-fit learned scores on all dumps pooled")
    a = ap.parse_args()
    if a.pooled:
        return pooled_main(a.dumps, a.out, tuple(a.learned.split(",")))
    allres = {}
    for path in a.dumps:
        t0 = time.time()
        R, C, meta = load(path)
        g = Groups(R, C)
        print(f"{path}: rows={len(R)} groups={g.G} frames={meta['frames']} valid={int(g.valid.sum())}", flush=True)
        scores = base_scores(g)
        weights = {}
        if not a.no_learned:
            ls, weights = learned_scores(g, np.random.default_rng(0), tuple(a.learned.split(",")))
            scores.update(ls)
            print(f"  learned in {time.time() - t0:.0f}s", flush=True)
        dedup = ("unsat_checks", "pm_tot", "unsat>pm_tot", "clogit")
        if meta.get("all_stages"):
            res = evaluate_actual(g, scores, meta["frames"], meta["bw"])
            allres[Path(path).stem] = dict(meta={k: v for k, v in meta.items() if k != "columns"}, scores=res,
                                           clogit_weights=weights)
            for name, r in res.items():
                print(f"  {name:22s} first {r['first']['lost']:.1f}/{r['first']['events']}  later "
                      f"{r['later']['lost']:.1f}/{r['later']['events']}", flush=True)
            continue
        res = evaluate(g, scores, meta["frames"], dedup=dedup)
        allres[Path(path).stem] = dict(meta={k: v for k, v in meta.items() if k != "columns"}, scores=res,
                                       clogit_weights=weights)
        # short print: loss rate F64/bw64, F128/bw64, F64/bw16, F1024/bw64
        for name, r in res.items():
            print(f"  {name:22s} " + " ".join(
                f"{k}:{r[k]['lost']:.1f}/{r[k]['events']}" for k in ("F64_bw64", "F128_bw64", "F64_bw16", "F256_bw64",
                                                                     "F1024_bw64") if k in r), flush=True)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    json.dump(allres, open(a.out, "w"), indent=1)



# ---------------------------------------------------------------------------------------------------------
# pooled (all dumps) cross-fitting: python sweeps/prunescore_analyze.py --pooled --dumps ... --out ...
def pooled_main(paths, out_path, learned):
    t0 = time.time()
    gs, metas, names = [], [], []
    for path in paths:
        R, C, meta = load(path)
        g = Groups(R, C).compact()
        del R
        gs.append(g)
        metas.append(meta)
        names.append(Path(path).stem)
        print(f"{path}: valid groups={g.G} rows={len(g.R)} [{time.time() - t0:.0f}s]", flush=True)
    # fold per (dump, frame)
    folds = [(np.random.default_rng([1, i]).permutation(int(g.frame.max()) + 1) % 2)[g.frame] if g.G else
             np.zeros(0, int) for i, g in enumerate(gs)]
    scores = [base_scores(g) for g in gs]
    weights = {}

    def group_arrays(sel_g, g):
        sizes = g.size[sel_g]
        start = np.concatenate([[0], np.cumsum(sizes)[:-1]])
        gid_v = np.repeat(np.arange(len(sel_g)), sizes)
        rows = np.repeat(np.isin(np.arange(g.G), sel_g), g.size)
        cons_local = np.flatnonzero(g.cons[rows])
        cg = gid_v[cons_local]
        cons_idx = cons_local[np.concatenate([[True], cg[1:] != cg[:-1]])]
        return rows, sizes, cons_idx

    for name in [n for n in CLOGIT_SETS if n in learned]:
        feats = CLOGIT_SETS[name]
        Xs = [np.stack([g.col(f) for f in feats], axis=1) for g in gs]
        out = [np.zeros(len(g.R)) for g in gs]
        for k in (0, 1, None):
            Xt, sizes_all, cons_all, off = [], [], [], 0
            for g, X, fo in zip(gs, Xs, folds):
                sel = np.flatnonzero(fo == k) if k is not None else np.arange(g.G)
                rows, sizes, cons_idx = group_arrays(sel, g)
                Xt.append(X[rows])
                sizes_all.append(sizes)
                cons_all.append(cons_idx + off)
                off += rows.sum()
            Xt = np.concatenate(Xt)
            sizes = np.concatenate(sizes_all)
            start = np.concatenate([[0], np.cumsum(sizes)[:-1]])
            gid_v = np.repeat(np.arange(len(sizes)), sizes)
            w, r = clogit_fit(Xt, gid_v, start, np.concatenate(cons_all))
            if k is None:
                weights[name] = dict(zip(feats, map(float, w)))
            else:
                for i, (g, X, fo) in enumerate(zip(gs, Xs, folds)):
                    te = np.repeat(fo != k, g.size)
                    out[i][te] = X[te] @ w
        for i in range(len(gs)):
            scores[i][name] = out[i]
        print(f"  {name} fitted [{time.time() - t0:.0f}s]", flush=True)

    for name in [n for n in ("gbt", "mlp") if n in learned]:
        from sklearn.ensemble import HistGradientBoostingClassifier
        from sklearn.neural_network import MLPClassifier
        from sklearn.preprocessing import StandardScaler
        Xs = [stage_rel(g, np.stack([g.col(f) for f in LIN_FEATS], axis=1)) for g in gs]
        out = [np.zeros(len(g.R)) for g in gs]
        rng = np.random.default_rng(0)
        for k in (0, 1):
            Xt, yt = [], []
            for g, X, fo in zip(gs, Xs, folds):
                tr = np.flatnonzero(np.repeat(fo == k, g.size))
                y = g.cons[tr]
                pos, neg = tr[y], tr[~y]
                neg = rng.choice(neg, size=min(len(neg), 30 * len(pos)), replace=False)
                idx = np.concatenate([pos, neg])
                Xt.append(X[idx])
                yt.append(g.cons[idx].astype(int))
            Xt, yt = np.concatenate(Xt), np.concatenate(yt)
            if name == "gbt":
                m = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.1, max_leaf_nodes=31, random_state=0)
                m.fit(Xt, yt)
                pred = lambda Z: -m.decision_function(Z)  # noqa: E731
            else:
                sc = StandardScaler().fit(Xt)
                m = MLPClassifier(hidden_layer_sizes=(32, 16), max_iter=300, early_stopping=True, random_state=0)
                m.fit(sc.transform(Xt), yt)
                pred = lambda Z: -m.predict_log_proba(sc.transform(Z))[:, 1]  # noqa: E731
            for i, (g, X, fo) in enumerate(zip(gs, Xs, folds)):
                te = np.repeat(fo != k, g.size)
                out[i][te] = pred(X[te])
        for i in range(len(gs)):
            scores[i][name] = out[i]
        print(f"  {name} fitted [{time.time() - t0:.0f}s]", flush=True)

    allres = dict(clogit_weights=weights, dumps={})
    dedup = ("unsat_checks", "bethe_msg+2pm_ch", "clogit_3", "clogit")
    for g, sc, meta, nm in zip(gs, scores, metas, names):
        if meta.get("all_stages"):
            res = evaluate_actual(g, sc, meta["frames"], meta["bw"])
        else:
            res = evaluate(g, sc, meta["frames"], dedup=[d for d in dedup if d in sc])
        allres["dumps"][nm] = dict(meta={k: v for k, v in meta.items() if k != "columns"}, scores=res)
        print(nm)
        for name, r in res.items():
            if "first" in r:
                print(f"  {name:22s} first {r['first']['lost']:.1f}/{r['first']['events']}  later "
                      f"{r['later']['lost']:.1f}/{r['later']['events']}")
            else:
                print(f"  {name:22s} " + " ".join(f"{k}:{r[k]['lost']:.1f}/{r[k]['events']}" for k in (
                    "F16_bw16", "F64_bw16", "F64_bw64", "F128_bw64", "F256_bw64", "F1024_bw64") if k in r))
    json.dump(allres, open(out_path, "w"), indent=1)
    print(f"done [{time.time() - t0:.0f}s]")



if __name__ == "__main__":
    main()
