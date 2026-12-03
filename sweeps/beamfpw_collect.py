# pylint: disable=invalid-name
"""Collects RESULTS/beam_fpw (sweeps/beamfpw_manifest.csv, job 593950) into RESULTS/beam_fpw/fpw_scan.json,
README.md and three PNGs (FER / P(correct path pruned) / effort vs first_prune_width).

P(correct path eliminated) = fraction of ALL frames whose oracle loss cause is `prune` (the beam path consistent
with the transmitted codeword was discarded by a prune stage before it converged; oracle loss_cause_counts
success+error), split by the lib's prune_stats.prune_loss_first_stage into the first prune stage of the frame
(the one cutting the unpruned <= fpw beam back to bw) vs any later prune.

  .venv-fps/bin/python sweeps/beamfpw_collect.py
"""
import csv
import json
import math
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "RESULTS" / "beam_fpw"
MANIFEST = ROOT / "sweeps" / "beamfpw_manifest.csv"
SNRS = (3.0, 3.5, 4.0, 4.5)
ASCED48 = {3.0: 3.74e-3, 3.5: 4.65e-4, 4.0: 4.38e-5, 4.5: 2.99e-6}
COLORS = {3.0: "#2a78d6", 3.5: "#eb6834", 4.0: "#1baf7a", 4.5: "#eda100"}  # categorical slots 1-4 (fixed order)
FPWS = {16: [16, 32, 64, 128, 256], 64: [64, 128, 256, 512, 1024]}
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"


def point(row_idx, row, res):
    o = res["oracle"]
    ps = o.get("prune_stats")
    t = res["trials"]
    lc = o["loss_cause_counts"]
    bw = int(row["beam_width"])
    p = dict(row=row_idx, tag=row["tag"], bw=bw, fpw=int(float(row["first_prune_width"] or 0)) or bw,
             rule="tc1" if row["tag"].endswith("tc1") else "esD5K5", snr=float(row["snr"]), fer=res["fer"],
             errors=res["errors"], trials=t, wall_seconds=res["wall_seconds"],
             effort=res["average_beam_search_effort"], latency=res["average_beam_search_latency"],
             oracle_outcomes=o["outcome_counts"],
             pruned_share_of_errors=o["outcome_counts"]["PRUNED"] / max(res["errors"], 1),
             p_elim=(lc["success"]["prune"] + lc["error"]["prune"]) / t,
             p_elim_and_error=lc["error"]["prune"] / t, p_elim_but_success=lc["success"]["prune"] / t)
    p["p_elim_cond_error"] = lc["error"]["prune"] / max(res["errors"], 1)
    if ps:
        s = lambda k: ps[k]["success"] + ps[k]["error"]  # noqa: E731
        first = s("prune_loss_first_stage")
        npr = s("first_prune_trials")
        p.update(p_elim_first=first / t, p_elim_later=p["p_elim"] - first / t,
                 p_elim_first_and_error=ps["prune_loss_first_stage"]["error"] / t,
                 frac_trials_pruned=npr / t, frac_trials_first_prune_faced_consistent=s("first_prune_cons_faced") / t,
                 avg_first_prune_candidates=s("first_prune_candidates_sum") / max(npr, 1),
                 peak_active_avg=s("peak_active_paths_sum") / t, peak_active_max=ps["peak_active_paths_max"],
                 first_prune_round_effort_per_frame=s("first_prune_chunk_effort_sum") / t,
                 first_prune_round_effort_per_pruned_frame=s("first_prune_chunk_effort_sum") / max(npr, 1),
                 effort_until_first_prune_per_pruned_frame=s("effort_until_first_prune_sum") / max(npr, 1),
                 effort_error_frames=ps["effort_sum"]["error"] / max(res["errors"], 1))
    return p


def reused():
    """tc1 refs (beam_scan rows 17-24, H bw64 fpw 64/256) and the old-lib esD5K5 fpw256 run (beam_tc 0057-0060)."""
    out = []
    for sub, rng in (("beam_scan", range(17, 25)), ("beam_tc", range(57, 61))):
        for i in rng:
            d = next((ROOT / "RESULTS" / sub).glob(f"{i:04d}_*"))
            r = json.load(open(d / "result.json"))
            row = {k: str(r[k]) for k in ("tag", "beam_width", "first_prune_width", "snr")}
            if sub == "beam_scan":
                row["tag"] = row["tag"] + "_tc1"
            p = point(i, row, r)
            p["source"] = f"RESULTS/{sub}/{d.name}"
            out.append(p)
    return out


def fmt(x, nd=3):
    return "-" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{nd}g}"


def style(ax):
    ax.grid(True, which="major", color=GRID, lw=0.8)
    ax.tick_params(colors=INK2, labelsize=9)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color(INK2)


def xaxis(ax, fpws):
    ax.set_xscale("log", base=2)
    ax.set_xlim(fpws[0] / 1.25, fpws[-1] * 1.25)
    if not ax.has_data():
        ax.set_ylim(1e-6, 1)
    ax.set_xticks(fpws)
    ax.set_xticklabels([str(f) for f in fpws])
    ax.set_xlabel("first_prune_width (fpw)", color=INK2, fontsize=10)


def series(pts, bw, snr, rule="esD5K5"):
    return sorted((p for p in pts if p["bw"] == bw and p["snr"] == snr and p["rule"] == rule), key=lambda p: p["fpw"])


def series_fpw(pts, bw, fpw):
    return sorted((p for p in pts if p["bw"] == bw and p["fpw"] == fpw and p["rule"] == "esD5K5"),
                  key=lambda p: p["snr"])


def snr_at(snrs, fers, target):
    """SNR where log10(FER) crosses log10(target) (linear interpolation, FER decreasing in SNR)."""
    lf = [-math.log10(f) for f in fers]
    return float(np.interp(-math.log10(target), lf, snrs))


def snr_gain(q, target):
    return (snr_at(list(SNRS), [ASCED48[x] for x in SNRS], target)
            - snr_at([p["snr"] for p in q], [p["fer"] for p in q], target))


FINDINGS = [
    "## Findings", "",
    "* FER falls monotonically with fpw at every SNR for both bw; the gain comes from the first prune: P(correct "
    "path pruned at the first prune) is >= 84 % of P(elim) from fpw = 4 bw on, the later-prune part shrinks ~2-4x "
    "per fpw doubling.",
    "* bw64: fpw 64 -> 256 lowers FER 1.4-1.6x (~+0.1 dB), 256 -> 1024 another 1.3-1.5x (~+0.08-0.1 dB). At 4.0/4.5 dB "
    "it saturates at 512 (512 -> 1024: 8.55e-6 -> 8.22e-6, 1.06e-6 -> 1.02e-6) because the oracle PRUNED share of "
    "errors is down to 14 % / 5 %; the remaining errors are ML / not-found errors. At 3.0/3.5 dB 1024 still helps "
    "(PRUNED share 30 % / 28 %).",
    "* bw16 with fpw 256 reaches nearly the bw64 fpw256 FER (e.g. 1.29e-6 vs 1.35e-6 at 4.5 dB, 1.06e-4 vs 8.7e-5 at "
    "3.5 dB) at the same average effort: the first-prune width, not the steady-state beam width, is what matters.",
    "* Average effort grows little at high SNR (only 1e-4..1e-6 of frames reach the first prune): bw64 4.5 dB 3.9 -> "
    "4.0 for fpw 64 -> 1024, 4.0 dB 7.6 -> 9.4, but 3.0 dB 104 -> 205. Peak cost doubles per fpw step: the "
    "first-prune round runs 2 fpw children (~10 fpw BP iterations per pruned frame, peak active paths 2 fpw).",
    "* tc1 (no early stop) is insensitive to fpw (3.5 dB: 2.7e-4 -> 2.5e-4): its errors are wrong first-frozen "
    "codewords, not prunes (PRUNED share <= 12 %, 0 at fpw 1024).",
]


def plot_fer(pts, path):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), sharey=True)
    for ax, bw in zip(axes, (16, 64)):
        fpws = FPWS[bw]
        for snr in SNRS:
            s = series(pts, bw, snr)
            if not s:
                continue
            ax.plot([p["fpw"] for p in s], [p["fer"] for p in s], "-o", color=COLORS[snr], lw=2, ms=6,
                    label=f"{snr:.1f} dB")
            ax.axhline(ASCED48[snr], color=COLORS[snr], ls="--", lw=1.2)
            if bw == 64:
                t = series(pts, bw, snr, "tc1")
                if t:
                    ax.plot([p["fpw"] for p in t], [p["fer"] for p in t], ":s", color=COLORS[snr], lw=1.2,
                            ms=5, mfc="white")
        ax.set_yscale("log")
        xaxis(ax, fpws)
        style(ax)
        ax.set_title(f"beam width {bw}", color=INK, fontsize=11, loc="left")
    axes[0].set_ylabel("FER", color=INK2, fontsize=10)
    h = [plt.Line2D([], [], color=COLORS[x], marker="o", lw=2) for x in SNRS]
    l = [f"{x:.1f} dB" for x in SNRS]
    h += [plt.Line2D([], [], color=INK2, ls="--"), plt.Line2D([], [], color=INK2, ls=":", marker="s", mfc="white")]
    l += ["aSCED-48", "tc1 (no early stop)"]
    fig.tight_layout(rect=(0, 0, 1, 0.86))
    fig.legend(h, l, loc="upper center", bbox_to_anchor=(0.5, 0.93), ncol=6, frameon=False, fontsize=9)
    fig.suptitle("Beam search (acu_maxunsat, esD5K5, H): FER vs first-prune width", y=0.995, color=INK, fontsize=12)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_elim(pts, path):
    fig, axes = plt.subplots(2, 4, figsize=(15, 7), sharey=True)
    for i, bw in enumerate((16, 64)):
        fpws = FPWS[bw]
        for j, snr in enumerate(SNRS):
            ax = axes[i, j]
            s = series(pts, bw, snr)
            x = [p["fpw"] for p in s]
            ax.plot(x, [p["fer"] for p in s], "-o", color=INK, lw=2, ms=5, label="FER")
            ax.plot(x, [p["p_elim"] or float("nan") for p in s], "-o", color="#2a78d6", lw=2, ms=5,
                    label="P(correct path pruned), total")
            ax.plot(x, [(p.get("p_elim_first") or float("nan")) for p in s], "--^", color="#eb6834", lw=1.6, ms=6,
                    label="... at the first prune")
            ax.plot(x, [(p.get("p_elim_later") or float("nan")) for p in s], "--v", color="#1baf7a", lw=1.6, ms=6,
                    label="... at a later prune")
            ax.axhline(ASCED48[snr], color=INK2, ls=":", lw=1, label="aSCED-48 FER")
            ax.set_yscale("log")
            ax.set_ylim(3e-8, 1e-2)
            xaxis(ax, fpws)
            style(ax)
            ax.set_title(f"bw {bw}, {snr:.1f} dB", color=INK, fontsize=10, loc="left")
            if j == 0:
                ax.set_ylabel("fraction of all frames", color=INK2, fontsize=10)
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    fig.legend(h, l, loc="upper center", bbox_to_anchor=(0.5, 0.95), ncol=5, frameon=False, fontsize=9)
    fig.suptitle("Probability that the transmitted-codeword path is pruned vs first-prune width (esD5K5, H)",
                 y=0.995, color=INK, fontsize=12)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_effort(pts, path):
    fig, axes = plt.subplots(2, 2, figsize=(11, 8), sharex="col")
    for k, bw in enumerate((16, 64)):
        fpws = FPWS[bw]
        for snr in SNRS:
            s = series(pts, bw, snr)
            x = [p["fpw"] for p in s]
            axes[0, k].plot(x, [p["effort"] for p in s], "-o", color=COLORS[snr], lw=2, ms=5, label=f"{snr:.1f} dB")
            axes[0, k].plot(x, [p.get("first_prune_round_effort_per_frame", float("nan")) for p in s], "--",
                            color=COLORS[snr], lw=1.4)
            axes[1, k].plot(x, [p.get("first_prune_round_effort_per_pruned_frame", float("nan")) for p in s],
                            "-o", color=COLORS[snr], lw=2, ms=5)
        for r in (0, 1):
            axes[r, k].set_yscale("log")
            style(axes[r, k])
            xaxis(axes[r, k], fpws)
        axes[0, k].set_title(f"beam width {bw}: avg effort per frame", color=INK, fontsize=11, loc="left")
        axes[1, k].set_title(f"beam width {bw}: first-prune-round effort per pruned frame", color=INK,
                             fontsize=11, loc="left")
    axes[0, 0].set_ylabel("BP iterations (summed over paths)", color=INK2)
    axes[1, 0].set_ylabel("BP iterations (summed over paths)", color=INK2)
    h = [plt.Line2D([], [], color=COLORS[x], marker="o", lw=2) for x in SNRS]
    l = [f"{x:.1f} dB" for x in SNRS]
    h += [plt.Line2D([], [], color=INK2, ls="-"), plt.Line2D([], [], color=INK2, ls="--")]
    l += ["total", "in the first-prune round (avg over all frames)"]
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.legend(h, l, loc="upper center", bbox_to_anchor=(0.5, 0.96), ncol=6, frameon=False, fontsize=9)
    fig.suptitle("Beam search (acu_maxunsat, esD5K5, H): decoding effort vs first-prune width", y=0.995,
                 color=INK, fontsize=12)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def main():
    rows = list(csv.DictReader(open(MANIFEST)))
    pts, missing = [], []
    for i, row in enumerate(rows, 1):
        d = list(RES.glob(f"{i:04d}_*"))
        f = d[0] / "result.json" if d else None
        if not f or not f.exists():
            missing.append(i)
            continue
        p = point(i, row, json.load(open(f)))
        p["source"] = f"RESULTS/beam_fpw/{d[0].name}"
        pts.append(p)
    ref = reused()
    tc1_ref = [p for p in ref if p["rule"] == "tc1"]
    allp = pts + tc1_ref
    low = [(p["tag"], p["snr"], p["errors"]) for p in pts if p["errors"] < 200]
    json.dump(dict(description=__doc__, asced48_fer=ASCED48, missing_rows=missing, points=pts,
                   reused_tc1_beam_scan=tc1_ref, crosscheck_beam_tc_old_lib=[p for p in ref if p["rule"] != "tc1"]),
              open(RES / "fpw_scan.json", "w"), indent=1)
    plot_fer(allp, RES / "fer_vs_fpw.png")
    plot_elim(pts, RES / "p_elim_vs_fpw.png")
    plot_effort(pts, RES / "effort_vs_fpw.png")
    lines = ["# Beam search: first_prune_width (fpw) scan (plain H, acu_maxunsat)", "",
             "Job 593950 (`sweeps/beamfpw_array.sbatch`, manifest `sweeps/generate_beamfpw_manifest.py`), lib "
             "channel-code-lib2 `feature/beam-prune-stats` @d691277 (= feature/beam-tc-earlystop @2d1379e + oracle "
             "`prune_stats`; decoding bit-identical), `.venv-fps`. Config: after_chunk + unsat_checks + max_unsat, "
             "5 it/round, esD5K5 (tc64 distinct + stop_extra_rounds 5 + accept D <= 5 L_c). Target 300 FE, "
             "max_transmissions 1e10.", "",
             "P(elim) = fraction of ALL frames in which the path consistent with the transmitted codeword was pruned "
             "(oracle loss cause `prune`), split into the frame's first prune stage (the cut fpw -> bw) and later "
             "prunes. P(elim & FE) = those frames that also ended in a frame error. PRUNED share = oracle PRUNED "
             "outcome / frame errors. Effort = BP iterations summed over paths per frame; fp-round effort = "
             "effort of the chunk run on the up-to-2*fpw children right before the first prune, averaged over all "
             "frames / over frames that pruned at all. Peak = max #paths running one chunk (avg over frames / max).",
             "", "Plots: `fer_vs_fpw.png`, `p_elim_vs_fpw.png`, `effort_vs_fpw.png`; all numbers: `fpw_scan.json`.",
             ""]
    lines += FINDINGS + ["", "## SNR gain over aSCED-48 (log-FER interpolation between the 4 SNRs) and "
                         "fraction of frames that ever pruned", "",
                         "| bw | fpw | gain @FER 1e-4 [dB] | gain @FER 1e-5 [dB] | frames pruned @3.0/3.5/4.0/4.5 dB |",
                         "|---|---|---|---|---|"]
    for bw in (16, 64):
        for fpw in FPWS[bw]:
            q = series_fpw(pts, bw, fpw)
            if len(q) == len(SNRS):
                g = [snr_gain(q, t) for t in (1e-4, 1e-5)]
                lines.append(f"| {bw} | {fpw} | {g[0]:.2f} | {g[1]:.2f} | "
                             + " / ".join(fmt(p.get("frac_trials_pruned"), 2) for p in q) + " |")
    lines.append("")
    if missing:
        lines += [f"**Missing rows (still running / failed): {missing}**", ""]
    if low:
        lines += [f"**< 200 FE: {low}**", ""]
    hdr = ("| bw | fpw | SNR | FER | FE | aSCED-48 | P(elim) | first | later | P(elim & FE) | PRUNED share | "
           "effort | fp-round eff/frame | fp-round eff/pruned | peak avg | peak max |")
    for bw in (64, 16):
        lines += [f"## bw{bw}, esD5K5", "", hdr, "|" + "---|" * 16]
        for snr in SNRS:
            for p in series(pts, bw, snr):
                lines.append(f"| {bw} | {p['fpw']} | {snr:.1f} | {p['fer']:.3g} | {p['errors']} | {ASCED48[snr]:.3g} | "
                             f"{fmt(p['p_elim'])} | {fmt(p.get('p_elim_first'))} | {fmt(p.get('p_elim_later'))} | "
                             f"{fmt(p['p_elim_and_error'])} | {p['pruned_share_of_errors']:.2f} | {p['effort']:.1f} | "
                             f"{fmt(p.get('first_prune_round_effort_per_frame'))} | "
                             f"{fmt(p.get('first_prune_round_effort_per_pruned_frame'), 4)} | "
                             f"{fmt(p.get('peak_active_avg'))} | {p.get('peak_active_max', '-')} |")
        lines.append("")
    lines += ["## bw64 tc1 (no early stop; fpw 64/256 from RESULTS/beam_scan, old lib)", "",
              "| fpw | SNR | FER | FE | P(elim) | first | later | PRUNED share | effort |", "|" + "---|" * 9]
    for snr in SNRS:
        for p in series(allp, 64, snr, "tc1"):
            lines.append(f"| {p['fpw']} | {snr:.1f} | {p['fer']:.3g} | {p['errors']} | {fmt(p['p_elim'])} | "
                         f"{fmt(p.get('p_elim_first'))} | {fmt(p.get('p_elim_later'))} | "
                         f"{p['pruned_share_of_errors']:.2f} | {p['effort']:.1f} |")
    lines += ["", "## Cross-check: bw64 fpw256 esD5K5, old lib (RESULTS/beam_tc 0057-0060) vs this re-run", "",
              "| SNR | FER old (FE) | FER new (FE) | P(elim) old | P(elim) new |", "|---|---|---|---|---|"]
    for o in (p for p in ref if p["rule"] != "tc1"):
        n = next((p for p in series(pts, 64, o["snr"]) if p["fpw"] == 256), None)
        lines.append(f"| {o['snr']:.1f} | {o['fer']:.3g} ({o['errors']}) | "
                     f"{fmt(n and n['fer'])} ({n and n['errors']}) | {o['p_elim']:.3g} | {fmt(n and n['p_elim'])} |")
    (RES / "README.md").write_text("\n".join(lines) + "\n")
    print(f"{len(pts)} points, missing {missing}, <200FE {low}")


if __name__ == "__main__":
    main()
