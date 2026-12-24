# pylint: disable=invalid-name
"""Collect journal Z2 (sweeps/jext_zc6_taxonomy.py): FE taxonomy per SNR + root-gate feature quality.

Root gate (Z3 candidate): re-open a converged root when a score s(features) exceeds a threshold.  Positives =
fixable wrong roots (D(root) >= D(tx)), negatives = correct roots (weighted subsample); ML-certain wrong roots are
reported separately (a gate on them costs effort but cannot help).  Gates are fitted on the SEARCH stream (pooled
over SNRs) and evaluated on the VALID stream at false-alarm budgets (fraction of correct roots re-opened).
FER-gain upper bound = caught fixable / FE(transfer); added effort ~ FA x mean effort of a split frame / mean effort.
Writes RESULTS/jext_zc6/z2_summary.json + prints markdown.
  .venv-isit/bin/python sweeps/jext_zc6_taxonomy_collect.py
NOT `uv run`.
"""
import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

from jext_zc6_beta_replay import ReplayerK

Z = Path("RESULTS/jext_zc6/z2")
SNRS = (4.875, 5.125, 5.375, 5.625, 5.875, 6.125, 6.375, 6.625)
FEATS = ("D", "conv_it", "n_flips", "rho", "min_post", "unsat1", "flips1")
FA = (0.001, 0.003, 0.01)
DUMP = {"search": "RESULTS/isit_transfer/p1", "valid": "RESULTS/isit_transfer/val"}


def load(stream, snr):
    js = json.load(open(Z / f"{stream}_snr{snr:g}.json"))
    F = dict(np.load(Z / f"{stream}_snr{snr:g}.npz"))
    F["snr"] = np.full(len(F["gid"]), snr)
    F["fix"] = ~F["ok"] & (F["D"] >= F["D_tx"])
    F["mlc"] = ~F["ok"] & (F["D"] < F["D_tx"])
    return js, F


def split_effort(stream, snr):
    """Mean BP effort of a split frame AT THE TRANSFER POINT (beta 5, K 5; replayed), not of the beta=0 dump."""
    d = dict(np.load(Path(DUMP[stream]) / "raw/ZC6_78_60" / f"snr{snr:g}" / "a2_s0.75.npz"))
    sp = d["rec_splits"].sum(1) > 0
    _, eff = ReplayerK(d).frame_level_k(5.0, 5)
    return float(eff[sp].mean())


def X(F, names):
    cols = []
    for n in names:
        v = F[n].astype(np.float64)
        cols.append(np.log1p(v) if n in ("rho",) else v)
    return np.column_stack(cols)


def main():
    J, Fs = {}, {}
    for st in ("search", "valid"):
        for s in SNRS:
            J[st, s], Fs[st, s] = load(st, s)
    # --- taxonomy
    tax_rows = []
    for st in ("search", "valid"):
        for s in SNRS:
            js = J[st, s]
            assert all(v == 0 for v in js["checks"].values()), js["checks"]
            for stop in ("transfer", "dump"):
                t = js["taxonomy"][stop]
                tax_rows.append(dict(stream=st, snr=s, stop=stop, frames=js["frames"], **t))
    # --- gates
    cat = lambda st, k: np.concatenate([Fs[st, s][k] for s in SNRS])  # noqa: E731
    tr = {k: cat("search", k) for k in list(FEATS) + ["fix", "ok", "weight", "snr"]}
    m_tr = tr["fix"] | tr["ok"]
    gates = {"D": ("D",), "conv_it": ("conv_it",), "D+conv_it": ("D", "conv_it"),
             "rho": ("rho",), "min_post": ("min_post",), "all_logit": FEATS}
    models, coefs = {}, {}
    for g, names in gates.items():
        Xt, yt, wt = X(tr, names)[m_tr], tr["fix"][m_tr], tr["weight"][m_tr]
        if len(names) == 1:
            sign = 1.0 if roc_auc_score(yt, Xt[:, 0], sample_weight=wt) >= 0.5 else -1.0
            models[g] = (lambda Xv, sg=sign: sg * Xv[:, 0])
        else:
            mu, sd = Xt.mean(0), Xt.std(0) + 1e-12
            clf = LogisticRegression(C=1.0, max_iter=2000).fit((Xt - mu) / sd, yt, sample_weight=wt)
            models[g] = (lambda Xv, c=clf, mu=mu, sd=sd: c.decision_function((Xv - mu) / sd))
            coefs[g] = dict(zip(names, (c / s_ for c, s_ in zip(clf.coef_[0].tolist(), sd.tolist()))))
    gate_rows = []
    for s in SNRS:
        F, js = Fs["valid", s], J["valid", s]
        fe = js["taxonomy"]["transfer"]["fe"]
        N, ncr = js["frames"], js["correct_roots"]
        mean_eff = json.load(open(Path(DUMP["valid"]) / "raw/ZC6_78_60" / f"snr{s:g}" / "a2_s0.75.json")
                             )["at_beta5_T155"]["effort_sum"] / N
        seff = split_effort("valid", s)
        for g, names in gates.items():
            sc = models[g](X(F, names))
            cr = F["ok"]
            w = F["weight"]
            auc = roc_auc_score(F["fix"][F["fix"] | cr], sc[F["fix"] | cr], sample_weight=w[F["fix"] | cr])
            for fa in FA:
                # threshold = weighted (1 - fa) quantile of the correct-root scores
                o = np.argsort(sc[cr])
                cw = np.cumsum(w[cr][o]) / w[cr].sum()
                thr = sc[cr][o][min(np.searchsorted(cw, 1 - fa), len(o) - 1)]
                caught_fix = int((F["fix"] & (sc > thr)).sum())
                caught_ml = int((F["mlc"] & (sc > thr)).sum())
                fa_frames = float(w[cr & (sc > thr)].sum())
                gate_rows.append(dict(snr=s, gate=g, auc=float(auc), fa_budget=fa, fa_frames=fa_frames,
                                      fix_total=int(F["fix"].sum()), caught_fix=caught_fix, caught_ml=caught_ml,
                                      fer_gain_ub=caught_fix / fe,
                                      added_effort_rel=(fa_frames + caught_ml + caught_fix) * seff / N / mean_eff))
    out = dict(taxonomy=tax_rows, gates=gate_rows, features=FEATS, fa_budgets=FA, logit_coefs_raw_units=coefs,
               note="gates fitted on search (pooled SNRs), evaluated on valid; effort cost rough (transfer split-frame mean); "
                    "conv_it is discrete, so its thresholds tie (no gate below the top value)")
    json.dump(out, open("RESULTS/jext_zc6/z2_summary.json", "w"), indent=1)
    # --- print
    print("| stream | Eb/N0 | stop | FE | root ML | root fixable | split ML | split late (stop rule) | split not found |")
    print("|---|---|---|---|---|---|---|---|---|")
    for r in tax_rows:
        f = r["fe"]
        p = lambda k: f"{r[k]} ({100 * r[k] / f:.0f} %)"  # noqa: E731
        print(f"| {r['stream']} | {r['snr']} | {r['stop']} | {f} | {p('root_ml')} | {p('root_fix')} | {p('split_ml')} "
              f"| {p('split_late')} | {p('split_nf')} |")
    print()
    for g in gates:
        print(f"gate {g}: AUC " + " ".join(f"{r['auc']:.3f}" for r in gate_rows if r["gate"] == g and r["fa_budget"] == FA[0]))
        for fa in FA:
            rr = [r for r in gate_rows if r["gate"] == g and r["fa_budget"] == fa]
            print(f"   FA {fa:g}: gain<= " + " ".join(f"{r['fer_gain_ub']:.3f}" for r in rr) +
                  "  | +effort " + " ".join(f"{r['added_effort_rel']:.3f}" for r in rr))


if __name__ == "__main__":
    main()
