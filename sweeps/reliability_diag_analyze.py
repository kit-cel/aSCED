# pylint: disable=invalid-name
"""Analysis of sweeps/reliability_diag.py outputs -> RESULTS/reliability_diag/{analysis.json, *.png}.
  .venv-rel/bin/python sweeps/reliability_diag_analyze.py A
  .venv-rel/bin/python sweeps/reliability_diag_analyze.py B
"""
import glob
import json
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT = REPO_ROOT / "RESULTS" / "reliability_diag"


def auc(pos, neg):
    """P(pos > neg) + 0.5 P(pos == neg) (pos = scores of the 'wrong' class)."""
    pos, neg = np.asarray(pos, float), np.asarray(neg, float)
    allv = np.concatenate([pos, neg])
    order = np.argsort(allv, kind="mergesort")
    ranks = np.empty(len(allv))
    sv = allv[order]
    # average ranks for ties
    i = 0
    r = np.arange(1, len(allv) + 1, dtype=float)
    _, first, counts = np.unique(sv, return_index=True, return_counts=True)
    avg = first + (counts + 1) / 2.0
    ranks[order] = np.repeat(avg, counts)
    return (ranks[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


# ------------------------------------------------------------------------------------------------
#                                           CHECK A
# ------------------------------------------------------------------------------------------------
# "unreliability" features: larger = more likely wrong. Ranking for clamping = ascending unreliability.
def a_features(d):
    L = d["l_ch"] + d["ext"]
    f = {
        "score (current)": -d["score"],
        "|L_total|": -np.abs(L),
        "|L_ch|": -np.abs(d["l_ch"]),
        "sign flips (10 it)": d["flips_w"].astype(float),
        "sign flips (5 it)": d["flips_5"].astype(float),
        "min |L_total| (10 it)": -d["min_abs_w"],
        "unsat checks": d["unsat"].astype(float),
        "unsat fraction": d["unsat"] / np.maximum(d["degree"], 1),
        "# c2v against": d["c2v_against"].astype(float),
        "min signed c2v": -d["min_c2v_signed"],
        "min |c2v|": -d["min_c2v_abs"],
        "VN degree": d["degree"].astype(float),
    }
    return f


def lex(primary, secondary):
    """Lexicographic: primary first, ties broken by secondary (both 'larger = worse')."""
    r = np.argsort(np.argsort(secondary, kind="stable"), kind="stable")
    return primary.astype(float) + 0.999 * r / max(len(r), 1)


def load_a():
    """Pool eventsA_snr<snr>_s<seed>.npz files by SNR (frame ids offset per file)."""
    files = sorted(glob.glob(str(OUT / "eventsA_snr*.npz")))
    by = {}
    for fi, fn in enumerate(files):
        z = np.load(fn)
        info = json.loads(str(z["info"]))
        d = {k: z[k] for k in z.files if k != "info" and not k.startswith("meta_")}
        d["frame"] = d["frame"].astype(np.int64) + fi * 10 ** 12
        meta = {k[5:]: z[k] for k in z.files if k.startswith("meta_")}
        by.setdefault(info["snr"], []).append((info, d, meta))
    out = []
    for snr, parts in sorted(by.items()):
        info = dict(snr=snr, files=[p[0] for p in parts],
                    frames=sum(p[0]["frames"] for p in parts), frame_errors=sum(p[0]["frame_errors"] for p in parts),
                    event_frames=sum(p[0]["event_frames"] for p in parts),
                    outcome_counts=np.sum([p[0]["outcome_counts"] for p in parts], 0).tolist())
        d = {k: np.concatenate([p[1][k] for p in parts]) for k in parts[0][1]}
        meta = {k: np.concatenate([p[2][k] for p in parts]) for k in parts[0][2]}
        out.append((info, d, meta))
    return out


def step_groups(d):
    key = (d["frame"].astype(np.int64) * 64 + d["stage"].astype(np.int64)) * 256 + d["step"].astype(np.int64)
    order = np.lexsort((d["vn"], key))
    k = key[order]
    starts = np.r_[0, np.flatnonzero(np.diff(k)) + 1]
    return order, starts, np.r_[starts[1:], len(k)]


def a_step_metrics(d, feats, order, starts, ends):
    """Per feature: P(top-1 wrong), P(top-k contains wrong) over steps (allowed candidates only)."""
    wrong = (d["hard"] != d["truth"])
    allowed = d["allowed"] == 1
    res = {}
    nst = len(starts)
    for name, f in feats.items():
        t1 = tk = 0
        n_ok = 0
        for s, e in zip(starts, ends):
            idx = order[s:e]
            idx = idx[allowed[idx]]
            if len(idx) == 0:
                continue
            k = int(d["step_size"][idx[0]])
            r = idx[np.argsort(f[idx], kind="stable")]
            t1 += wrong[r[0]]
            tk += wrong[r[:k]].any()
            n_ok += 1
        res[name] = dict(steps=n_ok, top1_wrong=t1 / n_ok, topk_has_wrong=tk / n_ok, top1_wrong_n=int(t1),
                         topk_has_wrong_n=int(tk))
    return res


def logistic_crossfit(X, y, groups, folds=2, seed=0):
    from scipy.optimize import minimize
    rng = np.random.default_rng(seed)
    ug = np.unique(groups)
    fold_of = dict(zip(ug, rng.integers(0, folds, len(ug))))
    fg = np.vectorize(fold_of.get)(groups)
    pred = np.zeros(len(y))
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Xs = np.c_[(X - mu) / sd, np.ones(len(X))]
    coefs = []
    for k in range(folds):
        tr = fg != k

        def nll(w):
            z = Xs[tr] @ w
            ll = y[tr] * -np.logaddexp(0, -z) + (1 - y[tr]) * -np.logaddexp(0, z)
            p = 1 / (1 + np.exp(-z))
            return -ll.sum() + 1e-3 * (w[:-1] ** 2).sum(), -(Xs[tr] * (y[tr] - p)[:, None]).sum(0) + np.r_[2e-3 * w[:-1], 0]
        w = minimize(nll, np.zeros(Xs.shape[1]), jac=True, method="L-BFGS-B").x
        coefs.append(w.tolist())
        pred[~tr] = Xs[~tr] @ w
    return pred, coefs


def analyze_a():
    res = {}
    for info, d, meta in load_a():
        snr = info["snr"]
        wrong = (d["hard"] != d["truth"])
        allowed = d["allowed"] == 1
        feats = a_features(d)
        # combined lexicographic rules
        feats["unsat, then score"] = lex(d["unsat"], feats["score (current)"])
        feats["flips(10), then score"] = lex(d["flips_w"], feats["score (current)"])
        feats["#c2v against, then score"] = lex(d["c2v_against"], feats["score (current)"])
        feats["score, demote unsat>0"] = lex((d["unsat"] > 0).astype(float), feats["score (current)"])
        feats["score, demote flips>0"] = lex((d["flips_w"] > 0).astype(float), feats["score (current)"])
        # logistic combination, cross-fitted by frame (fit on allowed records)
        sg = 1 - 2.0 * d["hard"]  # +1 if hard decision 0: signed values > 0 = agree with the hard decision
        deg = d["degree"].astype(float)
        Lc = np.clip(d["l_ch"] * sg, -60, 60)
        Ec = np.clip(d["ext"] * sg, -200, 200)
        Xm = np.c_[Lc, Ec, Lc / deg, Ec / deg, Lc * deg, Ec * deg, deg, d["step"], np.log1p(np.minimum(np.abs(d["score"]), 1e3))]
        Xn = np.c_[d["flips_w"], d["flips_5"], np.log1p(np.minimum(d["min_abs_w"], 1e3)), d["unsat"], d["c2v_against"],
                   np.clip(d["min_c2v_signed"], -50, 50), np.log1p(np.minimum(d["min_c2v_abs"], 1e3))]
        for nm, XX in (("logistic magnitude only (L_ch, E, degree, step; x-fit)", Xm),
                       ("logistic magnitude + new features (x-fit)", np.c_[Xm, Xn])):
            pp, _ = logistic_crossfit(XX[allowed], wrong[allowed].astype(float), d["frame"][allowed])
            pr = np.full(len(wrong), -np.inf)
            pr[allowed] = pp
            feats[nm] = pr
        X = np.c_[np.log1p(np.abs(d["score"])), np.log1p(np.abs(d["l_ch"] + d["ext"])), d["l_ch"] * (1 - 2.0 * d["hard"]),
                  d["flips_w"], d["flips_5"], np.log1p(np.minimum(d["min_abs_w"], 1e3)), d["unsat"], d["c2v_against"],
                  np.clip(d["min_c2v_signed"], -50, 50), np.log1p(np.minimum(d["min_c2v_abs"], 1e3)), d["degree"],
                  d["step"]]
        Xa = X[allowed]
        pred = np.full(len(wrong), -np.inf)
        pa, coefs = logistic_crossfit(Xa, wrong[allowed].astype(float), d["frame"][allowed])
        pred[allowed] = pa
        feats["logistic (all features, x-fit)"] = pred
        X2 = X[:, [0, 6]]  # score + unsat only
        p2, _ = logistic_crossfit(X2[allowed], wrong[allowed].astype(float), d["frame"][allowed])
        pr2 = np.full(len(wrong), -np.inf)
        pr2[allowed] = p2
        feats["logistic (score + unsat, x-fit)"] = pr2

        order, starts, ends = step_groups(d)
        sm = a_step_metrics(d, feats, order, starts, ends)
        # sanity: actual picks == top-k by score?
        mism = 0
        for s, e in zip(starts, ends):
            idx = order[s:e]
            idx = idx[allowed[idx]]
            k = int(d["step_size"][idx[0]])
            r = idx[np.argsort(feats["score (current)"][idx], kind="stable")][:k]
            mism += set(r.tolist()) != set(idx[d["chosen"][idx] == 1].tolist())
        # record-level AUCs: all allowed records, and "contested" records (within the top 2k by current score)
        contested = np.zeros(len(wrong), bool)
        for s, e in zip(starts, ends):
            idx = order[s:e]
            idx = idx[allowed[idx]]
            k = int(d["step_size"][idx[0]])
            r = idx[np.argsort(feats["score (current)"][idx], kind="stable")][: 2 * k]
            contested[r] = True
        aucs = {}
        for name, f in feats.items():
            m = allowed
            aucs[name] = dict(all=auc(f[m & wrong], f[m & ~wrong]),
                              contested=auc(f[contested & wrong], f[contested & ~wrong]))
        # chosen-and-wrong clamps: feature distributions vs chosen-and-correct
        ch = d["chosen"] == 1
        chosen_stats = {}
        for name in ("sign flips (10 it)", "unsat checks", "# c2v against", "VN degree"):
            f = feats[name]
            chosen_stats[name] = dict(
                wrong_mean=float(f[ch & wrong].mean()), correct_mean=float(f[ch & ~wrong].mean()),
                wrong_frac_pos=float((f[ch & wrong] > 0).mean()), correct_frac_pos=float((f[ch & ~wrong] > 0).mean()))
        # adaptive step: drop flagged VNs from the policy's own picks (no refill)
        trunc = {}
        ch_w = ch & wrong
        for nm, flag in (("flips(10)>0", d["flips_w"] > 0), ("unsat>0", d["unsat"] > 0),
                         ("flips>0 or unsat>0", (d["flips_w"] > 0) | (d["unsat"] > 0)),
                         ("c2v_against>0", d["c2v_against"] > 0)):
            bad_before = bad_after = kept = tot = 0
            for s_, e_ in zip(starts, ends):
                idx = order[s_:e_]
                idx = idx[ch[idx]]
                bad_before += wrong[idx].any()
                keep = idx[~flag[idx]]
                bad_after += wrong[keep].any()
                kept += len(keep)
                tot += len(idx)
            trunc[nm] = dict(steps_with_wrong_pick=int(bad_before), after_drop=int(bad_after), picks_kept=kept / tot,
                             p_wrong_flagged=float(wrong[ch & flag].mean()) if (ch & flag).any() else None,
                             p_wrong_unflagged=float(wrong[ch & ~flag].mean()),
                             wrong_picks_flagged=float(flag[ch_w].mean()))
        # by step
        by_step = {}
        steps = d["step"][order[starts]]
        for name in ("score (current)", "logistic magnitude only (L_ch, E, degree, step; x-fit)",
                     "logistic magnitude + new features (x-fit)"):
            f = feats[name]
            row = []
            for st in range(int(steps.max()) + 1):
                sel = np.flatnonzero(steps == st)
                tk = 0
                for g in sel:
                    idx = order[starts[g]:ends[g]]
                    idx = idx[allowed[idx]]
                    k = int(d["step_size"][idx[0]])
                    tk += wrong[idx[np.argsort(f[idx], kind="stable")][:k]].any()
                row.append([int(len(sel)), int(tk)])
            by_step[name] = row
        res[f"{snr:g}"] = dict(info={k: v for k, v in info.items()}, records=int(len(wrong)),
                               chosen_wrong=int((ch & wrong).sum()), chosen=int(ch.sum()),
                               steps=len(starts), pick_mismatch_steps=int(mism), step_metrics=sm, aucs=aucs,
                               chosen_stats=chosen_stats, by_step=by_step, truncation=trunc, logistic_coefs=coefs,
                               logistic_features=["log|score|", "log|L_tot|", "signed L_ch", "flips10", "flips5",
                                                  "log min|L| win", "unsat", "c2v_against", "min signed c2v",
                                                  "log min|c2v|", "degree", "step"])
        print(f"== Check A {snr} dB: records {len(wrong)}, steps {len(starts)}, chosen {ch.sum()} "
              f"chosen-wrong {(ch & wrong).sum()}, pick mismatch {mism}")
        for name, v in sm.items():
            print(f"  {name:36s} top1 wrong {v['top1_wrong']:.4f} ({v['top1_wrong_n']})  top-k has wrong "
                  f"{v['topk_has_wrong']:.4f} ({v['topk_has_wrong_n']})  AUC all {aucs[name]['all']:.3f} "
                  f"contested {aucs[name]['contested']:.3f}")
        print("  chosen stats", json.dumps(chosen_stats))
        print("  by step", json.dumps(by_step))
        print("  truncation", json.dumps(trunc))
    return res


# ------------------------------------------------------------------------------------------------
#                                           CHECK B
# ------------------------------------------------------------------------------------------------
def load_b(snr):
    files = sorted(glob.glob(str(OUT / f"checkB_snr{snr:g}_s*.npz")))
    rep_ok = {"wrong": [], "tail": []}
    for fn in files:
        stem = Path(fn).stem.replace("checkB_", "replay_")
        for w in rep_ok:
            rf = OUT / f"{stem}_{w}.npz"
            rep_ok[w].append(np.load(rf)["ok"] if rf.exists() else None)
    H = {}
    W = {}
    T = {}
    S = {}
    infos = []
    for fn in files:
        z = np.load(fn)
        info = json.loads(str(z["info"]))
        infos.append(info)
        for k in ("hist_d", "hist_n", "hist_m"):
            H[k] = H.get(k, 0) + z[k]
        for pre, dst in (("wrong_", W), ("tail_", T), ("samp_", S)):
            for k in z.files:
                if k.startswith(pre):
                    dst.setdefault(k[len(pre):], []).append(z[k])
        DE, ME = z["D_EDGES"], z["M_EDGES"]
    cat = lambda d: {k: np.concatenate(v) for k, v in d.items()}  # noqa: E731
    W, T = cat(W), cat(T)
    for w, dst in (("wrong", W), ("tail", T)):
        if rep_ok[w] and all(r is not None for r in rep_ok[w]):
            dst["replay_ok"] = np.concatenate(rep_ok[w])
    return infos, H, W, T, cat(S), DE, ME


def analyze_b(ec_extra=None):
    res = {}
    for snr in (3.5, 4.0, 4.5):
        infos, H, W, T, S, DE, ME = load_b(snr)
        if not infos:
            continue
        L_c = infos[0]["L_c"]
        frames = sum(i["frames"] for i in infos)
        conv = sum(i["converged"] for i in infos)
        nwrong = len(W["iters"])
        # ML-type: decoded codeword at least as likely as transmitted (discrepancy <=)
        llr = W["llr"].astype(np.float64)
        hd = (llr < 0).astype(np.uint8)
        disc = lambda c: (np.abs(llr) * (c != hd)).sum(1)  # noqa: E731
        ml_type = disc(W["dec"]) <= disc(W["cw"])
        fix = ~ml_type
        hc = {k: H[k][0] for k in H}   # correct
        it_c = hc["hist_d"].sum(1)      # iterations histogram of correct converged frames
        n_c = it_c.sum()
        # AUCs (wrong vs correct); correct distribution from the histograms
        def auc_hist(pos_vals, hist_counts, centers, larger_is_wrong=True):
            # P(pos > neg) + .5 P(=) with neg distribution as histogram on 'centers'
            sgn = 1 if larger_is_wrong else -1
            c = centers * sgn
            order = np.argsort(c)
            cs, hs = c[order], hist_counts[order].astype(float)
            cum = np.r_[0, np.cumsum(hs)]
            tot = cum[-1]
            p = pos_vals * sgn
            lo = np.searchsorted(cs, p, "left")
            hi = np.searchsorted(cs, p, "right")
            return float(np.mean((cum[lo] + 0.5 * (cum[hi] - cum[lo])) / tot))
        dcent = np.r_[DE[:-2] + 0.025, DE[-2] + 0.025]
        mcent = np.r_[ME[:-2] + 0.025, ME[-2] + 0.025]
        bin_d = lambda v: dcent[np.clip(np.digitize(v, DE) - 1, 0, len(dcent) - 1)]  # noqa: E731
        bin_m = lambda v: mcent[np.clip(np.digitize(v, ME) - 1, 0, len(mcent) - 1)]  # noqa: E731
        aucs = {}
        for lab, sel in (("all wrong", np.ones(nwrong, bool)), ("fixable wrong", fix),
                         ("quick fixable wrong (it<=8)", fix & (W["iters"] <= 8))):
            if sel.sum() == 0:
                continue
            aucs[lab] = dict(
                iterations=auc_hist(W["iters"][sel].astype(float), it_c, np.arange(33.0)),
                D_over_Lc=auc_hist(bin_d(W["D"][sel]), hc["hist_d"].sum(0), dcent),
                D_norm=auc_hist(bin_d(W["Dn"][sel]), hc["hist_n"].sum(0), dcent),
                min_abs_llr_tx=auc_hist(bin_m(W["min_tx"][sel]), hc["hist_m"].sum(0), mcent, larger_is_wrong=False),
            )
            # within quick frames only (iters<=8): how well does D separate?
            q = slice(0, 9)
            aucs[lab]["D_over_Lc | it<=8"] = auc_hist(bin_d(W["D"][sel & (W["iters"] <= 8)]),
                                                     hc["hist_d"][q].sum(0), dcent) if (sel & (W["iters"] <= 8)).any() else None
            aucs[lab]["D_norm | it<=8"] = auc_hist(bin_d(W["Dn"][sel & (W["iters"] <= 8)]),
                                                  hc["hist_n"][q].sum(0), dcent) if (sel & (W["iters"] <= 8)).any() else None
            aucs[lab]["min_abs_tx | it<=8"] = auc_hist(bin_m(W["min_tx"][sel & (W["iters"] <= 8)]),
                                                      hc["hist_m"][q].sum(0), mcent, False) if (sel & (W["iters"] <= 8)).any() else None
        # rule table
        rows = []
        def cost_rule(it_thr, stat, thr):
            """fraction of correct converged frames explored by: iters > it_thr OR stat > thr (D) / < thr (min)"""
            if stat is None:
                return it_c[it_thr + 1:].sum() / n_c
            h = hc[{"D": "hist_d", "Dn": "hist_n", "min": "hist_m"}[stat]]
            E = ME if stat == "min" else DE
            j = np.searchsorted(E, thr - 1e-9)  # bins with left edge >= thr
            lowit = h[: it_thr + 1]
            extra = lowit[:, :j].sum() if stat == "min" else lowit[:, j:].sum()
            return (it_c[it_thr + 1:].sum() + extra) / n_c
        def catch_rule(sel, it_thr, stat, thr):
            c = W["iters"] > it_thr
            if stat == "D":
                c |= W["D"] >= thr
            elif stat == "Dn":
                c |= W["Dn"] >= thr
            elif stat == "min":
                c |= W["min_tx"] < thr
            return int((c & sel).sum())
        rules = [("iters > 8 (current)", 8, None, None)]
        for it_thr in (5, 6, 7):
            rules.append((f"iters > {it_thr}", it_thr, None, None))
        for t in (3.0, 3.5, 4.0, 4.5, 5.0, 5.5, 6.0, 7.0):
            rules.append((f"D/Lc >= {t}", 32, "D", t))
        for t in (3.0, 3.5, 4.0, 4.25, 4.5, 4.75, 5.0, 5.25, 5.5, 6.0, 7.0):
            rules.append((f"iters > 8 OR D/Lc >= {t}", 8, "D", t))
        for t in (4.0, 4.5, 5.0, 5.25, 5.5, 5.75, 6.0, 6.5, 7.0):
            rules.append((f"iters > 8 OR Dnorm >= {t}", 8, "Dn", t))
        for t in (0.5, 1.0, 1.5, 2.0):
            rules.append((f"iters > 8 OR min|L_tx|/Lc < {t}", 8, "min", t))
        for name, it_thr, stat, thr in rules:
            cost = cost_rule(it_thr, stat, thr)
            rows.append(dict(rule=name, catch_all=catch_rule(np.ones(nwrong, bool), it_thr, stat, thr),
                             catch_fixable=catch_rule(fix, it_thr, stat, thr),
                             explore_frac_correct=float(cost),
                             explore_frac_frames=float(cost * n_c / frames)))
        pareto = []
        for stat, hk, vals in (("D", "hist_d", W["D"]), ("Dn", "hist_n", W["Dn"])):
            for a_ in range(0, 9):
                for t in np.arange(2.5, 9.01, 0.25):
                    j = np.searchsorted(DE, t - 1e-9)
                    extra = hc[hk][a_ + 1: 9, j:].sum()
                    cost = (it_c[9:].sum() + extra) / frames
                    c = (W["iters"] > 8) | ((W["iters"] > a_) & (vals >= t))
                    pareto.append(dict(stat=stat, a=a_, t=float(t), explore_frac_frames=float(cost),
                                       catch_fixable=int((c & fix).sum()), catch_all=int(c.sum())))
        res_p = sorted(pareto, key=lambda r: r["explore_frac_frames"])
        front, best = [], -1
        for r in res_p:
            if r["catch_fixable"] > best:
                front.append(r)
                best = r["catch_fixable"]
        replay = {}
        if "replay_ok" in W:
            ok = W["replay_ok"]
            q = W["iters"] <= 8
            replay.update(wrong_frames=int(len(ok)), fixed_all=int(ok.sum()), fixable=int(fix.sum()),
                          fixed_fixable=int((ok & fix).sum()), quick_fixable=int((fix & q).sum()),
                          fixed_quick_fixable=int((ok & fix & q).sum()), fixed_ml_type=int((ok & ml_type).sum()))
        if "replay_ok" in T:
            replay.update(tail_frames=int(len(T["replay_ok"])), tail_turned_wrong=int((~T["replay_ok"]).sum()),
                          tail_D_min=float(T["D"].min()))
        res[f"{snr:g}"] = dict(replay=replay, pareto_front=front, frames=int(frames), converged=int(conv), wrong=int(nwrong), wrong_ml_type=int(ml_type.sum()),
                               wrong_fixable=int(fix.sum()), quick_fixable=int((fix & (W["iters"] <= 8)).sum()),
                               quick_ml=int((ml_type & (W["iters"] <= 8)).sum()),
                               iters_hist_wrong_fixable=np.bincount(W["iters"][fix], minlength=33).tolist(),
                               iters_hist_correct=it_c.tolist(), aucs=aucs, rules=rows, L_c=L_c,
                               tail_stored=int(len(T.get("iters", []))))
        print(f"== Check B {snr} dB: frames {frames:.3g} conv {conv} wrong {nwrong} (ML-type {ml_type.sum()}, "
              f"fixable {fix.sum()}, quick fixable {(fix & (W['iters'] <= 8)).sum()})")
        print("  AUCs", json.dumps(aucs))
        print("  replay", json.dumps(replay))
        print("  pareto", [(r["stat"], r["a"], r["t"], f'{r["explore_frac_frames"]:.3e}', r["catch_fixable"]) for r in front])
        for r in rows:
            print(f"  {r['rule']:34s} catch all {r['catch_all']:4d}/{nwrong}  fixable {r['catch_fixable']:4d}/{fix.sum()}"
                  f"  explore frac {r['explore_frac_frames']:.3e}")
    return res


if __name__ == "__main__":
    which = sys.argv[1]
    path = OUT / "analysis.json"
    allres = json.loads(path.read_text()) if path.exists() else {}
    allres["A" if which == "A" else "B"] = analyze_a() if which == "A" else analyze_b()
    path.write_text(json.dumps(allres, indent=1, default=float))
