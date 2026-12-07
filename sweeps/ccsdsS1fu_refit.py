# pylint: disable=invalid-name
"""Robust refit of the S1-form / S2-form prune-score weights on the CCSDS256 dumps (follow-up of
sweeps/ccsdsS1fu_analyze.py, whose plain conditional-logit fit is unstable here: fold 0 sends the bethe_msg weight to
~0, fold 1 gives pm_ch/bethe_msg = 2.05). Same training set and (SNR, frame) folds as ccsdsS1fu_analyze.py.
  (a) outlier diagnostics of the within-stage-centred features of the consistent candidate
  (b) conditional logit on within-stage-centred features winsorized at the 0.1 / 99.9 % quantiles of the fold
  (c) direct 2-fold cross-fitted choice of r in bethe_msg + r pm_ch (minimise top-64 losses on the training fold)
  .venv-qb/bin/python sweeps/ccsdsS1fu_refit.py --out RESULTS/ccsds_S1_followup/refit.json      NOT `uv run`.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ccsdsS1fu_analyze as an  # noqa: E402
import prunescore_analyze as pa  # noqa: E402

RGRID = np.round(np.arange(0.5, 4.01, 0.25), 2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(an.D / "refit.json"))
    a = ap.parse_args()
    sets = []  # (name, g, train group mask, fold, eval masks dict)
    for snr in an.SNRS:
        for kind in ("fpw1024", "S1_fpw64_all", "S1_fpw128_all"):
            g, meta = an.load_groups(an.D / f"dump_CCSDS256_{kind}_snr{snr}.npz")
            fo = an.fold_of(snr, g.frame)
            if kind == "fpw1024":
                tr = np.ones(g.G, bool)
                ev = {f"F{F}": np.isin(np.arange(g.G), g.first_prune_groups(F)) & g.valid for F in (64, 128)}
            else:
                tr = (g.prunes & ~g.first_flag) if kind == "S1_fpw64_all" else np.zeros(g.G, bool)
                ev = {"later": g.prunes & ~g.first_flag & g.valid}
            sets.append((f"{kind}_snr{snr}", g, tr & g.valid, fo, ev))
            print(kind, snr, flush=True)
    out = {}
    # (a) diagnostics
    diag = {}
    for nm, g, tr, fo, ev in sets:
        for f in ("bethe_msg", "pm_ch"):
            x = g.col(f)
            c = x - np.minimum.reduceat(x, g.start)[g.gid]
            cc = c[g.cons & np.repeat(g.valid, g.size)]
            diag[f"{nm}:{f}"] = dict(cons_centered_q50=float(np.median(cc)), q99=float(np.quantile(cc, .99)),
                                    max=float(cc.max()), all_q999=float(np.quantile(c, .999)), all_max=float(c.max()))
    out["diag"] = diag
    # (b) winsorized centred clogit
    out["clogit_w"] = {}
    for form, feats in an.FORMS.items():
        W = {}
        for k in (0, 1, None):
            Xs, sizes, cons, off = [], [], [], 0
            for nm, g, tr, fo, ev in sets:
                sel = tr & ((fo == k) if k is not None else True)
                if not sel.any():
                    continue
                rows = np.repeat(sel, g.size)
                X = np.stack([g.col(f) - np.minimum.reduceat(g.col(f), g.start)[g.gid] for f in feats], 1)[rows]
                sz = g.size[sel]
                gid_v = np.repeat(np.arange(len(sz)), sz)
                cl = np.flatnonzero(g.cons[rows])
                cg = gid_v[cl]
                Xs.append(X)
                sizes.append(sz)
                cons.append(cl[np.concatenate([[True], cg[1:] != cg[:-1]])] + off)
                off += len(X)
            X = np.concatenate(Xs)
            lo, hi = np.quantile(X, 0.001, axis=0), np.quantile(X, 0.999, axis=0)
            X = np.clip(X, lo, hi)
            sz = np.concatenate(sizes)
            w, _ = pa.clogit_fit(X, np.repeat(np.arange(len(sz)), sz), np.concatenate([[0], np.cumsum(sz)[:-1]]),
                                 np.concatenate(cons))
            W[str(k)] = dict(zip(feats, map(float, w)), ratio=float(w[0] / w[1]))
        out["clogit_w"][form] = W
        print(form, W, flush=True)

    # (c) losses for the r grid per fold, and evaluation of the winsorized fits (cross-fitted)
    def lost(g, s, m):
        lower, ties = g.cons_rank(s)
        return float(pa.p_lost(lower[m], ties[m], an.BW).sum())

    grid = {}
    for nm, g, tr, fo, ev in sets:
        bm, pm, um = g.col("bethe_msg"), g.col("pm_ch"), g.col("unsat_min")
        for evn, m in ev.items():
            for k in (0, 1):
                mk = m & (fo == k)
                grid[f"{nm}:{evn}:fold{k}"] = {f"{r:g}": lost(g, bm + r * pm, mk) for r in RGRID}
                for form, feats in an.FORMS.items():
                    w = out["clogit_w"][form][str(1 - k)]  # trained on the other fold
                    s = sum(w[f] * g.col(f) for f in feats)
                    grid[f"{nm}:{evn}:fold{k}"][f"cw_{form}"] = lost(g, s, mk)
    out["grid"] = grid
    # cross-fitted r: choose r on fold k's TRAIN losses (fpw1024 F128 + S1_fpw64 later, both SNRs), evaluate on 1-k
    tot = lambda k, key: sum(v[key] for kk, v in grid.items() if kk.endswith(f"fold{k}") and  # noqa: E731
                             (":F128:" in kk or "S1_fpw64_all" in kk))
    rsel = {k: min(RGRID, key=lambda r: tot(k, f"{r:g}")) for k in (0, 1)}
    out["r_selected_on_fold"] = {str(k): float(v) for k, v in rsel.items()}
    summ = {}
    for nm, g, tr, fo, ev in sets:
        for evn in ev:
            key = f"{nm}:{evn}"
            s1 = sum(grid[f"{key}:fold{k}"]["2"] for k in (0, 1))
            cf = sum(grid[f"{key}:fold{k}"][f"{rsel[1 - k]:g}"] for k in (0, 1))
            best = min(RGRID, key=lambda r: sum(grid[f"{key}:fold{k}"][f"{r:g}"] for k in (0, 1)))
            summ[key] = dict(S1=s1, r_crossfit=cf, r_best_insample=float(best),
                             best_insample=sum(grid[f"{key}:fold{k}"][f"{best:g}"] for k in (0, 1)),
                             **{f"cw_{f}": sum(grid[f"{key}:fold{k}"][f"cw_{f}"] for k in (0, 1)) for f in an.FORMS})
            print(key, summ[key], flush=True)
    out["summary"] = summ
    print("r selected per fold", rsel)
    json.dump(out, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
