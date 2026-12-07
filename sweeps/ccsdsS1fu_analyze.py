# pylint: disable=invalid-name
"""Offline prune-score analysis of the CCSDS(256,128) dumps (sweeps/ccsdsS1fu_dump.py), mirroring the 5G protocol of
sweeps/prunescore_analyze.py (event = frame reaches the first prune of W0 = F with the consistent path active and the
sent codeword not yet found; loss = consistent path not in the kept top-64; within-stage AUC; exact-tie expectation).

Adds: (i) the candidate-generation split: frames reaching the prune with the sent codeword not found and NO consistent
candidate ("absent"), vs events; for real-run (all-stages) dumps also later-prune absences split into "lost at an
earlier prune of this frame" vs other, and a per-error-frame attribution (lost at first / later prune / absent /
no prune); (ii) conditional-logit refits on CCSDS256 (S1 form: pm_ch + bethe_msg; S2 form: + unsat_min), 2-fold
cross-fitted by (SNR, frame) -- one fold assignment shared by all dumps of an SNR (the dumps reuse the same frames);
training set = valid groups of the W0 1024 dumps + LATER prunes of the real S1 W0 64 dumps (no duplicated stages);
(iii) the S1-form ratio scan bethe_msg + r pm_ch.

  .venv-qb/bin/python sweeps/ccsdsS1fu_analyze.py --out RESULTS/ccsds_S1_followup/offline.json
NOT `uv run`.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prunescore_analyze as pa  # noqa: E402

D = Path(__file__).resolve().parent.parent / "RESULTS/ccsds_S1_followup"
SNRS = ("3", "3.5")
FS = (64, 128, 256, 512, 1024)
BW = 64
S2_5G = dict(pm_ch=0.6407388736470184, bethe_msg=0.29157216786589146, unsat_min=0.09675089861717587)
FORMS = {"S1form": ("pm_ch", "bethe_msg"), "S2form": ("pm_ch", "bethe_msg", "unsat_min")}
RATIOS = (0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0)


def fixed_scores(g):
    c = g.col
    s = {"unsat_checks": c("unsat") * 1e6 + c("disc"), "bethe_msg": c("bethe_msg"), "pm_ch": c("pm_ch"),
         "qbeam": c("qbeam"), "mean_abs": -c("mean_abs"),
         "S1": c("bethe_msg") + 2 * c("pm_ch"),
         "S2_5G": sum(w * c(f) for f, w in S2_5G.items())}
    for r in RATIOS:
        s[f"bm+{r:g}pm"] = c("bethe_msg") + r * c("pm_ch")
    return s


def fold_of(snr, frames):
    rng = np.random.default_rng([11, int(float(snr) * 10)])
    perm = rng.permutation(int(frames.max()) + 1 if len(frames) else 1) % 2
    return perm[frames]


def load_groups(path):
    R, C, meta = pa.load(path)
    g = pa.Groups(R, C)
    g.first_flag = R[g.start, C["first_prune"]] > 0.5
    g.run_error = R[g.start, C["run_error"]] > 0.5
    g.outcome = R[g.start, C["oracle_outcome"]].astype(int)
    return g, meta


def rows_of(g, gmask):
    return np.repeat(gmask, g.size)


def fit_forms(train):
    """train: list of (g, gmask, fold per group). Returns cross-fitted weights per fold and full-data weights."""
    W = {}
    for name, feats in FORMS.items():
        W[name] = {}
        for k in (0, 1, None):
            Xs, sizes, cons, off = [], [], [], 0
            for g, gm, fo in train:
                sel = gm & g.valid & ((fo == k) if k is not None else True)
                rows = rows_of(g, sel)
                X = np.stack([g.col(f) for f in feats], axis=1)[rows]
                sz = g.size[sel]
                gid_v = np.repeat(np.arange(len(sz)), sz)
                cl = np.flatnonzero(g.cons[rows])
                cg = gid_v[cl]
                ci = cl[np.concatenate([[True], cg[1:] != cg[:-1]])]
                Xs.append(X)
                sizes.append(sz)
                cons.append(ci + off)
                off += len(X)
            Xt, sz = np.concatenate(Xs), np.concatenate(sizes)
            start = np.concatenate([[0], np.cumsum(sz)[:-1]])
            gid_v = np.repeat(np.arange(len(sz)), sz)
            w, _ = pa.clogit_fit(Xt, gid_v, start, np.concatenate(cons))
            W[name][k] = dict(zip(feats, map(float, w)))
    return W


def apply_cf(g, fo, W):
    out = {}
    for name, feats in FORMS.items():
        s = np.zeros(len(g.R))
        rf = np.repeat(fo, g.size)
        for k in (0, 1):
            te = rf != k  # evaluated with the weights fitted on fold k
            w = W[name][k]
            s[te] = sum(w[f] * g.col(f)[te] for f in feats)
        out[f"refit_{name}"] = s
        wf = W[name][None]
        out[f"refitfull_{name}"] = sum(wf[f] * g.col(f) for f in feats)  # in-sample (deployable weights)
    return out


def lost_stats(g, s, gidx):
    lower, ties = g.cons_rank(s)
    pl = pa.p_lost(lower[gidx], ties[gidx], BW)
    auc = 1.0 - (lower[gidx] + 0.5 * ties[gidx]) / np.maximum(g.size[gidx] - 1, 1)
    return float(pl.sum()), float(auc.mean()) if len(gidx) else float("nan"), pl


def analyze_first(g, meta, scores):
    frames = meta["frames"]
    res = {"frames": frames, "F": {}}
    for F in FS:
        idx = g.first_prune_groups(F)
        of = g.oracle_found[idx]
        absent = (~of) & (g.n_cons[idx] == 0)
        ev = idx[(~of) & (g.n_cons[idx] >= 1)]
        r = dict(reached=int(len(idx)), oracle_found=int(of.sum()), absent=int(absent.sum()), events=int(len(ev)),
                 absent_err=int((absent & g.run_error[idx]).sum()), scores={})
        for name, s in scores.items():
            lost, auc, _ = lost_stats(g, s, ev)
            r["scores"][name] = dict(lost=lost, loss_rate=lost / frames, auc=auc)
        res["F"][F] = r
    return res


def analyze_real(g, meta, scores, actual):
    """real (pruned) run: first vs later prunes; actual = score name the run used (consistency check)."""
    frames = meta["frames"]
    pr = g.prunes
    first = pr & g.first_flag
    later = pr & ~g.first_flag
    nf = ~g.oracle_found
    res = {"frames": frames, "errors": meta["errors"]}
    for lab, m in (("first", first), ("later", later)):
        res[lab] = dict(groups=int((m & nf).sum()), events=int((m & g.valid).sum()),
                        absent=int((m & nf & (g.n_cons == 0)).sum()), scores={})
        idx = np.flatnonzero(m & g.valid)
        for name, s in scores.items():
            lost, auc, _ = lost_stats(g, s, idx)
            res[lab]["scores"][name] = dict(lost=lost, loss_rate=lost / frames, auc=auc)
    # per frame attribution under the ACTUAL score of the run (exact replay of its prune decisions up to ties)
    lower, ties = g.cons_rank(scores[actual])
    kept = (lower < BW) & g.valid & pr  # deterministic part; ties are rare (float features)
    lostg = g.valid & pr & ~kept
    fr = g.frame
    uf, inv = np.unique(fr, return_inverse=True)
    any_first_lost = np.zeros(len(uf), bool)
    any_later_lost = np.zeros(len(uf), bool)
    first_absent = np.zeros(len(uf), bool)
    err = np.zeros(len(uf), bool)
    np.logical_or.at(any_first_lost, inv, lostg & first)
    np.logical_or.at(any_later_lost, inv, lostg & later)
    np.logical_or.at(first_absent, inv, first & nf & (g.n_cons == 0))
    np.logical_or.at(err, inv, g.run_error)
    res["error_frames_dumped"] = int(err.sum())
    res["attrib"] = dict(lost_first=int((err & any_first_lost).sum()),
                         lost_later=int((err & ~any_first_lost & any_later_lost).sum()),
                         absent_at_first=int((err & first_absent & ~any_first_lost & ~any_later_lost).sum()),
                         other=int((err & ~any_first_lost & ~any_later_lost & ~first_absent).sum()))
    res["frames_lost_first_any"] = int(any_first_lost.sum())
    res["frames_lost_later_any"] = int(any_later_lost.sum())
    # later-prune absences: consistent path lost at an earlier prune of the same frame vs other
    lost_before = np.zeros(g.G, bool)
    for i in range(1, g.G):
        lost_before[i] = (fr[i] == fr[i - 1]) and (lost_before[i - 1] or lostg[i - 1])
    la = later & nf & (g.n_cons == 0)
    res["later"]["absent_after_prune_loss"] = int((la & lost_before).sum())
    res["later"]["absent_other"] = int((la & ~lost_before).sum())
    res["outcome_counts"] = {k: v for k, v in meta.items() if k.startswith("oc")}
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(D / "offline.json"))
    a = ap.parse_args()
    t0 = time.time()
    G = {}
    for snr in SNRS:
        for kind in ("fpw1024", "S1_fpw64_all", "old_fpw64_all", "S1_fpw128_all"):
            p = D / f"dump_CCSDS256_{kind}_snr{snr}.npz"
            if p.exists():
                g, meta = load_groups(p)
                G[(snr, kind)] = (g, meta, fold_of(snr, g.frame))
                print(f"{p.name}: groups={g.G} valid={int(g.valid.sum())} [{time.time() - t0:.0f}s]", flush=True)
    train = []
    for (snr, kind), (g, meta, fo) in G.items():
        if kind == "fpw1024":
            train.append((g, np.ones(g.G, bool), fo))
        elif kind == "S1_fpw64_all":
            train.append((g, g.prunes & ~g.first_flag, fo))
    W = fit_forms(train)
    out = {"weights": {n: {str(k): v for k, v in d.items()} for n, d in W.items()}, "dumps": {}}
    for n, d in W.items():
        wf = d[None]
        print(n, "full", wf, "ratio pm_ch/bethe_msg = %.3f" % (wf["pm_ch"] / wf["bethe_msg"]),
              "| folds", [round(d[k]["pm_ch"] / d[k]["bethe_msg"], 3) for k in (0, 1)])
    for (snr, kind), (g, meta, fo) in G.items():
        sc = fixed_scores(g)
        sc.update(apply_cf(g, fo, W))
        if kind == "fpw1024":
            r = analyze_first(g, meta, sc)
            for F in (64, 128, 1024):
                x = r["F"][F]
                print(f"{snr} {kind} F{F}: reached {x['reached']} found {x['oracle_found']} absent {x['absent']} "
                      f"events {x['events']} | " + " ".join(
                          f"{n}:{x['scores'][n]['lost']:.0f}" for n in ("unsat_checks", "S1", "S2_5G", "bethe_msg",
                                                                        "pm_ch", "qbeam", "refit_S1form",
                                                                        "refit_S2form")))
        else:
            r = analyze_real(g, meta, sc, "S1" if kind.startswith("S1") else "unsat_checks")
            print(f"{snr} {kind}: first ev {r['first']['events']} absent {r['first']['absent']} | later ev "
                  f"{r['later']['events']} absent {r['later']['absent']} (after loss "
                  f"{r['later']['absent_after_prune_loss']}) | attrib {r['attrib']} err={r['errors']}")
            for n in ("unsat_checks", "S1", "S2_5G", "bethe_msg", "pm_ch", "qbeam", "refit_S1form", "refit_S2form"):
                print(f"    {n:14s} first {r['first']['scores'][n]['lost']:.0f} later {r['later']['scores'][n]['lost']:.0f}")
        out["dumps"][f"{kind}_snr{snr}"] = dict(meta={k: v for k, v in meta.items() if k != "columns"}, res=r)
    json.dump(out, open(a.out, "w"), indent=1)
    print(f"done [{time.time() - t0:.0f}s]")


if __name__ == "__main__":
    main()
