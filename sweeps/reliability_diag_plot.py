# pylint: disable=invalid-name
"""Plots for RESULTS/reliability_diag from analysis.json. .venv-rel/bin/python sweeps/reliability_diag_plot.py"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "RESULTS" / "reliability_diag"
C = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]
INK, MUTED, GRID = "#1a1a19", "#6b6a63", "#e4e3dd"


def style(ax):
    ax.grid(True, color=GRID, lw=0.6)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(MUTED)
    ax.tick_params(colors=MUTED, labelsize=8)


def plot_b(res):
    snrs = [s for s in ("3.5", "4", "4.5") if s in res]
    fig, axs = plt.subplots(1, len(snrs), figsize=(4.2 * len(snrs), 3.8))
    for ax, s in zip(axs, snrs):
        r = res[s]
        F, fix = r["frames"], r["wrong_fixable"]
        fam = {"iters > a": [], "iters > 8 OR D/Lc >= t": [], "iters > 8 OR Dnorm >= t": [], "D/Lc >= t alone": []}
        cur = None
        for row in r["rules"]:
            n = row["rule"]
            pt = (row["explore_frac_frames"], (fix - row["catch_fixable"]) / F)
            if n.startswith("iters > 8 OR D/Lc"):
                fam["iters > 8 OR D/Lc >= t"].append(pt)
            elif n.startswith("iters > 8 OR Dnorm"):
                fam["iters > 8 OR Dnorm >= t"].append(pt)
            elif n.startswith("D/Lc"):
                fam["D/Lc >= t alone"].append(pt)
            elif n.startswith("iters >") and "OR" not in n:
                fam["iters > a"].append(pt)
                if "current" in n:
                    cur = pt
        for (lab, pts), col in zip(fam.items(), C):
            pts = sorted(p for p in pts if p[1] > 0)  # 0 = every fixable event caught (not drawable on log axis)
            ax.plot([p[0] for p in pts], [p[1] for p in pts], "-o", color=col, lw=2, ms=4, label=lab)
        ax.plot(*cur, "s", color=INK, ms=8, mfc="none", mew=1.5)
        ax.annotate("current gate (iters > 8)", cur, textcoords="offset points", xytext=(6, 8), fontsize=7, color=INK)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_title(f"{float(s):g} dB", fontsize=10, color=INK)
        ax.set_xlabel("fraction of frames explored after initial BP", fontsize=8, color=MUTED)
        style(ax)
    axs[0].set_ylabel("fixable wrong codewords accepted / frame", fontsize=8, color=MUTED)
    hs, ls = axs[0].get_legend_handles_labels()
    fig.legend(hs, ls, fontsize=8, frameon=False, loc="lower center", ncol=4)
    fig.suptitle("Check B: initial-BP acceptance rules (lower-left is better)", fontsize=11, color=INK)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(OUT / "checkB_gate_tradeoff.png", dpi=130)


def plot_a(res):
    snrs = [s for s in ("3.5", "4") if s in res]
    names = ["score (current)", "|L_total|", "|L_ch|", "min |L_total| (10 it)", "sign flips (10 it)", "unsat checks",
             "# c2v against", "VN degree", "unsat, then score", "flips(10), then score",
             "logistic magnitude only (L_ch, E, degree, step; x-fit)", "logistic magnitude + new features (x-fit)"]
    short = ["score (current)", "|L_total|", "|L_ch|", "min |L| 10 it", "sign flips", "unsat checks", "# c2v against",
             "VN degree", "unsat, then score", "flips, then score", "calibrated magnitude", "calibrated + new features"]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    h = 0.38
    for i, (s, col) in enumerate(zip(snrs, C)):
        vals = [res[s]["step_metrics"][n]["topk_has_wrong"] for n in names]
        ax.barh([j + (i - 0.5) * h for j in range(len(names))], vals, height=h * 0.9, color=col, label=f"{float(s):g} dB")
    ax.axvline(res[snrs[0]]["step_metrics"]["score (current)"]["topk_has_wrong"], color=MUTED, lw=0.8, ls="--")
    ax.set_yticks(range(len(names)))
    ax.set_yticklabels(short, fontsize=8, color=INK)
    ax.invert_yaxis()
    ax.set_xlabel("P(the step's top-k under this ranking contains a wrong VN)", fontsize=8, color=MUTED)
    ax.legend(fontsize=8, frameon=False)
    ax.set_title("Check A: decimation ranking by feature (consistent leaf, normal VNs)", fontsize=10, color=INK)
    style(ax)
    fig.tight_layout()
    fig.savefig(OUT / "checkA_ranking.png", dpi=130)


if __name__ == "__main__":
    allres = json.loads((OUT / "analysis.json").read_text())
    if "B" in allres:
        plot_b(allres["B"])
    if "A" in allres:
        plot_a(allres["A"])
