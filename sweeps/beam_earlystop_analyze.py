# pylint: disable=invalid-name
"""Offline evaluation of early-stop rules from sweeps/beam_earlystop_diag.py dumps
(RESULTS/beam_earlystop/diag_*.npz). Exact replay (see the diag doc): any rule that stops at round r1 + k,
k <= KMAX, r1 = round of the first freeze; output = min-D frozen codeword so far, effort = cumulative effort.

Prints / returns: (1) per-feature separability of "first-convergence selection correct vs wrong" (AUC),
(2) FER / effort per rule vs tc=1 (k=0) and the KMAX ceiling.
  .venv-tce2/bin/python sweeps/beam_earlystop_analyze.py RESULTS/beam_earlystop/diag_*.npz [--md out.md]
"""
import argparse
import json
from pathlib import Path

import numpy as np


def auc(score, label):
    """P(score[label] > score[~label]) (ties 1/2); label True = wrong first codeword."""
    s = np.asarray(score, float)
    ok = np.isfinite(s)
    s, y = s[ok], np.asarray(label)[ok]
    if y.sum() == 0 or (~y).sum() == 0:
        return float("nan")
    order = np.argsort(s, kind="mergesort")
    ranks = np.empty(len(s))
    ss = s[order]
    # average ranks for ties
    i = 0
    r = np.arange(1, len(s) + 1, dtype=float)
    while i < len(s):
        j = i
        while j + 1 < len(s) and ss[j + 1] == ss[i]:
            j += 1
        r[i:j + 1] = (i + j + 2) / 2.0
        i = j + 1
    ranks[order] = r
    n1, n0 = y.sum(), (~y).sum()
    return float((ranks[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


class Diag:
    def __init__(self, path):
        d = np.load(path, allow_pickle=False)
        self.info = json.loads(str(d["info"]))
        self.d = {k: d[k] for k in d.files if k != "info"}
        self.N = self.info["frames"]
        self.K = self.info["kmax"]
        d = self.d
        self.hf = d["has_freeze"]
        # errors outside the replay: trivial frames + non-trivial frames without any freeze
        self.base_err = self.info["trivial_errors"] + int((~self.hf & d["final_error"]).sum())
        self.base_eff = self.info["trivial_effort_sum"] + float(d["final_effort"][~self.hf].sum())

    def evaluate(self, kstop):
        """kstop: int array (per non-trivial frame with a freeze) of the stop offset k in 0..K."""
        d, hf = self.d, self.hf
        idx = np.nonzero(hf)[0]
        k = np.clip(np.asarray(kstop), 0, self.K)
        corr = d["correct"][idx, k]
        eff = d["effort"][idx, k]
        fe = self.base_err + int((corr == 0).sum())
        return dict(fe=fe, fer=fe / self.N, effort=(self.base_eff + eff.sum()) / self.N)

    def feats(self):
        d, hf = self.d, self.hf
        f = {k: d[k][hf] for k in ("r1", "n_r1", "ndist_r1", "disc", "num_flips", "min_abs_llr", "min_abs_llr_tx",
                                   "mean_abs_llr", "iters_since_split", "rounds_since_split", "depth",
                                   "overridden", "num_active", "effort_r1", "latency_r1")}
        f["disc_over_Lc"] = d["disc"][hf] / d["L_c"][hf]
        f["disc_over_sumabs"] = d["disc"][hf] / d["sumabs"][hf]
        f["fast(iters_since_split<=5)"] = (d["iters_since_split"][hf] <= 5).astype(float)
        return f

    def stop_first_k(self, cond):
        """index of the first k with cond[:, k] True (else K)."""
        c = np.asarray(cond)
        has = c.any(axis=1)
        return np.where(has, c.argmax(axis=1), self.K)


def rules(D):
    d, hf = D.d, D.hf
    K = D.K
    n = int(hf.sum())
    out = []

    def add(name, kstop, inexact=None):
        r = D.evaluate(kstop)
        r["rule"] = name
        if inexact is not None:
            r["inexact_frac"] = float(np.mean(inexact))
        out.append(r)

    for k in range(K + 1):
        add(f"K={k} extra rounds" if k else "tc=1 (K=0)", np.full(n, k))
    ndist, nfroz, ended = d["ndist"][hf], d["nfrozen"][hf], d["ended"][hf].astype(bool)
    for N in (2, 3, 4, 8):
        cond = (ndist >= N) | ended
        add(f"tc={N} distinct (cap K={K})", D.stop_first_k(cond), ~cond.any(axis=1))
        cond = (nfroz >= N) | ended
        add(f"tc={N} non-distinct (cap K={K})", D.stop_first_k(cond), ~cond.any(axis=1))
    # stagnation: stop when no new distinct codeword in the last M rounds
    for M in (1, 2, 3):
        cond = np.zeros_like(ndist, dtype=bool)
        cond[:, M:] = ndist[:, M:] == ndist[:, :-M]
        add(f"stop after {M} round(s) w/o new distinct", D.stop_first_k(cond | ended))
    f = D.feats()
    wrong = d["correct"][hf, 0] == 0
    # accept-at-first rules: accept if feature passes, else run Kc rounds
    dbest_y = d["dbest"][hf] / d["L_c"][hf][:, None]  # best D so far, in |y| units
    for Kc in (2, 3, 5):
        for t in (4, 5, 6, 7, 8, 10):
            add(f"accept if D/L_c<={t} else K={Kc}", np.where(f["disc_over_Lc"] <= t, 0, Kc))
            # lib rule (target_converged large + stop_extra_rounds Kc + accept_max_discrepancy t*L_c):
            # stop at the first round whose best frozen codeword has D/L_c <= t, else at r1 + Kc
            cond = (dbest_y <= t) | ended
            cond[:, Kc:] = True
            add(f"LIB accept D/L_c<={t} any round, cap K={Kc}", D.stop_first_k(cond))
        for q in (0.5, 0.7, 0.9):
            t = np.quantile(f["min_abs_llr"], 1 - q)
            add(f"accept if min|LLR|>={t:.2f} (q{q:g}) else K={Kc}", np.where(f["min_abs_llr"] >= t, 0, Kc))
        add(f"accept if fast (<=5 it after split) else K={Kc}",
            np.where(f["fast(iters_since_split<=5)"] > 0, 0, Kc))
        add(f"accept if not fast else K={Kc}", np.where(f["fast(iters_since_split<=5)"] > 0, Kc, 0))
        for r in (2, 3, 4):
            add(f"accept if r1<={r} else K={Kc}", np.where(f["r1"] <= r, 0, Kc))
    # Taipale-Pursley: ML certified if disc <= tp[d - w - 1]
    tp = d["tp"][hf]
    w = d["num_flips"][hf].astype(int)
    for dmin in (8, 10, 12, 16):
        j = dmin - w - 1
        okj = (j >= 0) & (j < tp.shape[1])
        cert = np.zeros(n, dtype=bool)
        cert[okj] = d["disc"][hf][okj] <= tp[np.nonzero(okj)[0], j[okj]]
        for Kc in (3, 5):
            add(f"TP certificate (d={dmin}) else K={Kc} [cert {cert.mean():.3f}]", np.where(cert, 0, Kc))
    return out, f, wrong


def report(path):
    D = Diag(path)
    out, f, wrong = rules(D)
    i = D.info
    lines = [f"### {Path(path).name}: {i['pcm']} bw{i['bw']} fpw{i['fpw']} {i['snr']} dB, K_max={i['kmax']}",
             f"frames {i['frames']:,}, non-trivial {i['nontrivial_frames']:,} "
             f"(with a freeze {int(D.hf.sum()):,}), first-selection wrong {int(wrong.sum())}, "
             f"errors outside replay {D.base_err}", "",
             "| feature at first convergence | AUC (wrong vs correct) | median correct | median wrong |",
             "|---|---|---|---|"]
    for k, v in f.items():
        a = auc(v, wrong)
        lines.append(f"| {k} | {a:.3f} | {np.nanmedian(v[~wrong]):.3g} | {np.nanmedian(v[wrong]):.3g} |")
    base = out[0]
    lines += ["", "| rule | FE | FER | effort/frame | FER / tc=1 | effort / tc=1 | note |", "|---|---|---|---|---|---|---|"]
    for r in out:
        note = f"truncated {r['inexact_frac']:.3f}" if r.get("inexact_frac") else ""
        lines.append(f"| {r['rule']} | {r['fe']} | {r['fer']:.3g} | {r['effort']:.1f} | "
                     f"{r['fer'] / base['fer']:.3f} | {r['effort'] / base['effort']:.2f} | {note} |")
    return "\n".join(lines), out, D


SUMMARY_RULES = ("tc=1 (K=0)", "K=1 extra rounds", "K=2 extra rounds", "K=3 extra rounds", "K=5 extra rounds",
                 "K=10 extra rounds", "tc=2 distinct (cap K=10)", "tc=4 distinct (cap K=10)",
                 "tc=8 distinct (cap K=10)", "tc=2 non-distinct (cap K=10)", "stop after 2 round(s) w/o new distinct",
                 "accept if min|LLR|", "LIB accept D/L_c<=5 any round, cap K=3",
                 "LIB accept D/L_c<=6 any round, cap K=3", "LIB accept D/L_c<=5 any round, cap K=5",
                 "LIB accept D/L_c<=6 any round, cap K=5", "LIB accept D/L_c<=7 any round, cap K=5")
SUMMARY_FEATS = ("disc_over_Lc", "disc_over_sumabs", "num_flips", "effort_r1", "r1", "depth", "num_active",
                 "iters_since_split", "min_abs_llr_tx", "min_abs_llr", "mean_abs_llr", "ndist_r1", "overridden",
                 "rounds_since_split")


def summary(files):
    res = []
    for p in files:
        D = Diag(p)
        out, f, wrong = rules(D)
        res.append((D, out, f, wrong))
    hdr = [f"{D.info['pcm']} bw{D.info['bw']} {D.info['snr']:g}dB" for D, _, _, _ in res]
    lines = ["| feature at first convergence (AUC wrong-vs-correct; 0.5 = useless, <0.5 = lower when wrong) | "
             + " | ".join(hdr) + " |", "|---" * (len(hdr) + 1) + "|"]
    for k in SUMMARY_FEATS:
        lines.append(f"| {k} | " + " | ".join(f"{auc(f[k], w):.3f}" for _, _, f, w in res) + " |")
    lines += ["", "| rule (FER / tc=1, effort / tc=1) | " + " | ".join(hdr) + " |", "|---" * (len(hdr) + 1) + "|"]
    for name in SUMMARY_RULES:
        cells = []
        for _, out, _, _ in res:
            r = next((r for r in out if r["rule"].startswith(name) and (name != "accept if min|LLR|" or "q0.7) else K=5" in r["rule"])), None)
            cells.append(f"{r['fer'] / out[0]['fer']:.2f} / {r['effort'] / out[0]['effort']:.2f}" if r else "")
        lab = "accept if min|LLR| >= q30 else K=5" if name == "accept if min|LLR|" else name
        lines.append(f"| {lab} | " + " | ".join(cells) + " |")
    lines.append("| (tc=1: FE, FER, effort/frame) | " + " | ".join(
        f"{o[0]['fe']}, {o[0]['fer']:.3g}, {o[0]['effort']:.1f}" for _, o, _, _ in res) + " |")
    lines.append("| (#wrong first selections / frames) | " + " | ".join(
        f"{int(w.sum())} / {D.N:,}" for D, _, _, w in res) + " |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--md", default=None)
    ap.add_argument("--summary", action="store_true")
    a = ap.parse_args()
    if a.summary:
        print(summary(a.files))
        return
    txt = []
    for p in a.files:
        t, _, _ = report(p)
        print(t, "\n")
        txt.append(t)
    if a.md:
        Path(a.md).write_text("\n\n".join(txt) + "\n")


if __name__ == "__main__":
    main()
