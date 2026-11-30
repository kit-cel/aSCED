"""Figures for the oracle trajectory-survival diagnostic
(sweeps/collect_oracle_results.py -> sweeps/plot_data/oracle_results.json).

Writes PNGs to sweeps/plots/oracle/ (override with --outdir):
  a_alive_vs_round_<tag>.png   P(consistent path alive after prune | trial reached round r)
                               vs split round, one curve per SNR; panels: frame errors / successes
  b_loss_round.png             histogram of the round the correct trajectory was pruned (frame errors)
  c_loss_by_vn_type.png        prune-loss hazard by split-VN type: losses / prunes faced by a
                               consistent child that had just split on that type
  d_rank_at_loss.png           rank of the consistent child at the prune that lost it, with the
                               beam_width cutoff
  e_outcomes.png               stacked frame-error outcome shares per SNR, one bar per beam width

  .venv/bin/python sweeps/plot_oracle_results.py [--data FILE] [--outdir DIR]

--preset prune_timing (data sweeps/plot_data/oracle_prune_timing_results.json from
`collect_oracle_results.py --preset prune_timing`, PNGs to sweeps/plots/oracle_prune_timing/):
baseline (split_time / channel_llr) vs after_chunk x {channel_llr, total_llr, unsat_checks},
one panel per beam width:
  f_fer_vs_snr.png             FER vs SNR
  g_effort_vs_snr.png          average effort (BP iterations summed over all paths) vs SNR
  h_pruned_share.png           share of frame errors that are PRUNED, and share whose output is
                               a valid (wrong) codeword
  i_prune_hazard.png           per-prune loss hazard of the consistent path
                               (losses / prunes it faced, all trials, +-1 binomial s.e.)
  j_rank_loss_vs_survival.png  CDF of the consistent path's rank over all prunes it faced
                               (pooled over SNRs; legend: median rank at loss / at survival),
                               vs the uniform diagonal: which score separates the correct path
  a_alive_vs_round_<tag>.png   as above, per config

--preset ec (data sweeps/plot_data/oracle_ec_results.json from
`collect_oracle_results.py --preset ec`, PNGs to sweeps/plots/oracle_ec/): explore-then-complete
(architecture=explore_complete) vs the baseline (split_time/channel_llr bw16/bw64) and the best
previous beam config (after_chunk/unsat_checks bw16/bw64):
  k_ec_fer_vs_snr.png              FER vs SNR (baselines dashed)
  l_ec_effort_latency_vs_snr.png   average effort (BP iterations, all paths) and latency (critical
                                   path) vs SNR. NOTE: explore_complete latency counts the iterations
                                   actually run per stage; beam latency adds the nominal chunk per round.
  m_ec_outcomes.png                frame-error outcome shares per SNR and EC config, incl. the
                                   decimation classes
  n_ec_resolution_stage.png        stage of the output codeword: share of the trials NOT resolved by
                                   the initial BP (left) and of the frame errors (right)
  o_ec_first_wrong_step.png        decimation step of the consistent leaf's first wrong clamp
                                   (frame errors, last completion stage), one panel per EC config
  p_ec_fe_valid_codeword.png       share of frame errors whose output is a valid (wrong) codeword
"""
import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
# Categorical palette in fixed order (dataviz reference palette, light mode).
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"
OUTCOMES = [("ML_ERROR", "ML error"), ("FOUND_NOT_SELECTED", "found, not selected"),
            ("PRUNED", "pruned"), ("SURVIVED_NOT_FOUND", "survived, not found")]
VN_TYPES = ("normal", "state", "IR")
MIN_REACHED = 5  # don't plot a round's conditional P(alive) on fewer trials than this

plt.rcParams.update({
    "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.spines.top": False,
    "axes.spines.right": False, "font.size": 10, "legend.frameon": False, "lines.linewidth": 2,
})


def snr_colors(data):
    snrs = sorted({r["snr"] for rs in data.values() for r in rs})
    return {s: SERIES[i % len(SERIES)] for i, s in enumerate(snrs)}


def label(r):
    flag = "" if r["oracle"]["frame_errors"] >= 200 else " (<200 FE)"
    return f"{r['snr']:g} dB (FE={r['oracle']['frame_errors']}){flag}"


def fig_alive(data, outdir, colors):
    for tag, rs in data.items():
        fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
        for ax, cls, title in zip(axes, ("error", "success"), ("frame errors", "successes")):
            # Error trials typically run all ~200 rounds after the loss: stop the x axis a few
            # rounds after the last round in which any curve still has a live consistent path.
            xmax = 0
            for r in rs:
                o = r["oracle"]
                reached = np.asarray(o["round_reached"][cls], float)
                alive = np.asarray(o["round_alive_after_prune"][cls], float)
                live = np.flatnonzero((alive > 0) & (reached >= MIN_REACHED))
                ok = np.flatnonzero(reached >= MIN_REACHED)
                if ok.size:
                    xmax = max(xmax, min(int(ok[-1]), (int(live[-1]) if live.size else 0) + 3))
            for r in rs:
                o = r["oracle"]
                reached = np.asarray(o["round_reached"][cls], float)
                alive = np.asarray(o["round_alive_after_prune"][cls], float)
                ok = reached >= MIN_REACHED
                if not ok.any():
                    continue
                ok[xmax + 1:] = False
                x = np.flatnonzero(ok)
                ax.plot(x, alive[ok] / reached[ok], marker="o", ms=4, color=colors[r["snr"]], label=label(r))
            ax.set_title(f"{tag}: {title}", color=INK)
            ax.set_xlabel("split round r")
            ax.set_xlim(left=-0.5)
        axes[0].set_ylabel("P(consistent path alive after prune | reached r)")
        axes[0].set_ylim(-0.03, 1.03)
        axes[0].legend(title="SNR", fontsize=8)
        fig.tight_layout()
        fig.savefig(outdir / f"a_alive_vs_round_{tag}.png", dpi=150)
        plt.close(fig)


def fig_loss_round(data, outdir, colors):
    fig, axes = plt.subplots(1, len(data), figsize=(5.5 * len(data), 4), squeeze=False)
    for ax, (tag, rs) in zip(axes[0], data.items()):
        width = 0.8 / max(len(rs), 1)
        for i, r in enumerate(rs):
            h = np.asarray(r["oracle"]["loss_round_hist"]["error"]["prune"], float)
            if h.sum() == 0:
                continue
            x = np.arange(len(h)) + (i - (len(rs) - 1) / 2) * width
            ax.bar(x, h / h.sum(), width=width * 0.9, color=colors[r["snr"]], label=label(r))
        ax.set_title(f"{tag}: round of prune-loss (frame errors)", color=INK)
        ax.grid(axis="x", visible=False)
        ax.set_xlabel("split round r")
        ax.set_ylabel("fraction of prune losses")
        ax.legend(title="SNR", fontsize=8)
    fig.tight_layout()
    fig.savefig(outdir / "b_loss_round.png", dpi=150)
    plt.close(fig)


def fig_vn_type(data, outdir, colors):
    fig, axes = plt.subplots(1, len(data), figsize=(5.5 * len(data), 4), squeeze=False, sharey=True)
    for ax, (tag, rs) in zip(axes[0], data.items()):
        width = 0.8 / max(len(rs), 1)
        for i, r in enumerate(rs):
            o = r["oracle"]
            loss = np.asarray(o["prune_loss_by_vn_type"]["error"], float) + \
                np.asarray(o["prune_loss_by_vn_type"]["success"], float)
            faced = np.asarray(o["consistent_prunes_by_vn_type"], float)
            hz = np.divide(loss, faced, out=np.full(3, np.nan), where=faced > 0)
            x = np.arange(3) + (i - (len(rs) - 1) / 2) * width
            ax.bar(x, hz, width=width * 0.9, color=colors[r["snr"]], label=label(r))
            for xi, f, h in zip(x, faced, hz):
                ax.annotate(f"n={int(f)}", (xi, 0 if np.isnan(h) else h), xytext=(0, 2),
                            textcoords="offset points", ha="center", va="bottom", fontsize=7, color=INK2)
        ax.set_xticks(range(3), VN_TYPES)
        ax.grid(axis="x", visible=False)
        ax.set_title(f"{tag}: prune-loss hazard by split-VN type", color=INK)
        ax.set_xlabel("type of VN the consistent child had just split on")
    axes[0][0].set_ylabel("P(consistent child pruned | faced a prune)")
    axes[0][0].legend(title="SNR", fontsize=8)
    fig.tight_layout()
    fig.savefig(outdir / "c_loss_by_vn_type.png", dpi=150)
    plt.close(fig)


def fig_rank(data, outdir, colors):
    fig, axes = plt.subplots(1, len(data), figsize=(5.5 * len(data), 4), squeeze=False)
    for ax, (tag, rs) in zip(axes[0], data.items()):
        bw = rs[0]["beam_width"]
        for r in rs:
            h = np.asarray(r["oracle"]["rank_at_prune_loss"]["error"], float)
            if h.sum() == 0:
                continue
            ax.step(np.arange(len(h)), np.cumsum(h) / h.sum(), where="post", color=colors[r["snr"]],
                    label=label(r))
        ax.axvline(bw - 0.5, color=INK, ls="--", lw=1)
        ax.annotate(f"beam_width={bw}", (bw - 0.5, 0.02), xytext=(-4, 0), textcoords="offset points",
                    rotation=90, ha="right", va="bottom", fontsize=8, color=INK)
        ax.set_xlim(0, 2 * bw)
        ax.set_ylim(0, 1.02)
        ax.set_title(f"{tag}: rank of consistent child at loss", color=INK)
        ax.set_xlabel(f"rank among candidates (0 = best; {2 * bw} candidates for k=1)")
        ax.set_ylabel("CDF over prune losses (frame errors)")
        ax.legend(title="SNR", fontsize=8, loc="lower right")
    fig.tight_layout()
    fig.savefig(outdir / "d_rank_at_loss.png", dpi=150)
    plt.close(fig)


def fig_outcomes(data, outdir):
    tags = list(data)
    snrs = sorted({r["snr"] for rs in data.values() for r in rs})
    fig, ax = plt.subplots(figsize=(max(6, 1.6 * len(snrs) * len(tags)), 4.5))
    width = 0.8 / len(tags)
    for j, tag in enumerate(tags):
        by_snr = {r["snr"]: r for r in data[tag]}
        for i, snr in enumerate(snrs):
            if snr not in by_snr:
                continue
            o = by_snr[snr]["oracle"]
            fe = o["frame_errors"]
            x = i + (j - (len(tags) - 1) / 2) * width
            bottom = 0.0
            for k, (key, name) in enumerate(OUTCOMES):
                v = o["outcome_counts"][key] / fe if fe else 0.0
                ax.bar(x, v, bottom=bottom, width=width * 0.92, color=SERIES[k], edgecolor="white", linewidth=1,
                       label=name if (i == 0 and j == 0) else None)
                bottom += v
            ax.annotate(f"{tag}\nFE={fe}", (x, 1.0), xytext=(0, 3), textcoords="offset points", ha="center",
                        va="bottom", fontsize=7, color=INK2)
    ax.set_xticks(range(len(snrs)), [f"{s:g} dB" for s in snrs])
    ax.set_ylim(0, 1.15)
    ax.set_ylabel("share of frame errors")
    ax.set_title("Frame-error outcome per SNR and beam width", color=INK)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=4, fontsize=8)
    ax.grid(axis="x", visible=False)
    fig.tight_layout()
    fig.savefig(outdir / "e_outcomes.png", dpi=150)
    plt.close(fig)


# ---- prune-timing / score comparison -------------------------------------------------------
CONFIG_SERIES = [  # (prune_timing, score_policy) -> label, fixed colour order
    (("split_time", "channel_llr"), "split_time / channel_llr (baseline)"),
    (("after_chunk", "channel_llr"), "after_chunk / channel_llr"),
    (("after_chunk", "total_llr"), "after_chunk / total_llr"),
    (("after_chunk", "unsat_checks"), "after_chunk / unsat_checks"),
]


def by_config(data):
    """{beam_width: {(prune_timing, score_policy): [points sorted by snr]}}"""
    out = {}
    for rs in data.values():
        for r in rs:
            key = (r.get("prune_timing", "split_time"), r.get("score_policy", "channel_llr"))
            out.setdefault(r["beam_width"], {}).setdefault(key, []).append(r)
    for d in out.values():
        for rs in d.values():
            rs.sort(key=lambda r: r["snr"])
    return dict(sorted(out.items()))


def series_style(key):
    keys = [k for k, _ in CONFIG_SERIES]
    i = keys.index(key) if key in keys else len(keys)
    lab = dict(CONFIG_SERIES).get(key, f"{key[0]} / {key[1]}")
    return SERIES[i % len(SERIES)], lab, ("--" if key[0] == "split_time" else "-")


def sorted_series(series):
    order = [k for k, _ in CONFIG_SERIES]
    return sorted(series.items(), key=lambda kv: order.index(kv[0]) if kv[0] in order else len(order))


def prune_hazard(o):
    if "consistent_prunes_faced" in o:
        return o["consistent_prunes_lost"], o["consistent_prunes_faced"]
    lost = o["loss_cause_counts"]["error"]["prune"] + o["loss_cause_counts"]["success"]["prune"]
    return lost, sum(o["consistent_prunes_by_vn_type"])


def add_hist(acc, h):
    if len(acc) < len(h):
        acc = acc + [0] * (len(h) - len(acc))
    return [a + (h[i] if i < len(h) else 0) for i, a in enumerate(acc)]


def fig_vs_snr(cfg, outdir, fname, ylabel, value, logy=False, err=None, ylim=None):
    fig, axes = plt.subplots(1, len(cfg), figsize=(5.5 * len(cfg), 4), squeeze=False, sharey=True)
    for ax, (bw, series) in zip(axes[0], cfg.items()):
        for key, rs in sorted_series(series):
            color, lab, ls = series_style(key)
            x = np.array([r["snr"] for r in rs])
            y = np.array([value(r) for r in rs], float)
            e = np.array([err(r) for r in rs], float) if err else None
            ax.errorbar(x, y, yerr=e, color=color, ls=ls, marker="o", ms=4, capsize=2, label=lab)
            for xi, yi, r in zip(x, y, rs):
                if r["oracle"]["frame_errors"] < 200 and np.isfinite(yi):
                    ax.annotate("<200 FE", (xi, yi), xytext=(3, 3), textcoords="offset points", fontsize=6,
                                color=INK2)
        if logy:
            ax.set_yscale("log")
        if ylim:
            ax.set_ylim(*ylim)
        ax.set_title(f"beam_width = {bw}", color=INK)
        ax.set_xlabel("Eb/N0 [dB]")
    axes[0][0].set_ylabel(ylabel)
    axes[0][0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(outdir / fname, dpi=150)
    plt.close(fig)


def fig_pruned_share(cfg, outdir):
    fig, axes = plt.subplots(2, len(cfg), figsize=(5.5 * len(cfg), 7), squeeze=False, sharey="row", sharex=True)
    for j, (bw, series) in enumerate(cfg.items()):
        for key, rs in sorted_series(series):
            color, lab, ls = series_style(key)
            x = [r["snr"] for r in rs]
            pr = [r["oracle"]["outcome_counts"]["PRUNED"] / max(r["oracle"]["frame_errors"], 1) for r in rs]
            cw = [r.get("frac_fe_output_codeword", np.nan) for r in rs]
            axes[0][j].plot(x, pr, color=color, ls=ls, marker="o", ms=4, label=lab)
            axes[1][j].plot(x, cw, color=color, ls=ls, marker="o", ms=4, label=lab)
        axes[0][j].set_title(f"beam_width = {bw}", color=INK)
        axes[1][j].set_xlabel("Eb/N0 [dB]")
    axes[0][0].set_ylabel("PRUNED share of frame errors")
    axes[1][0].set_ylabel("share of frame errors with a\nvalid (wrong) codeword output")
    for ax in axes.flat:
        ax.set_ylim(-0.03, 1.03)
    axes[0][0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(outdir / "h_pruned_share.png", dpi=150)
    plt.close(fig)


def fig_rank_loss_vs_survival(cfg, outdir):
    """CDF of the consistent path's rank over ALL prunes it faced (survived: rank < bw, lost:
    rank >= bw, so CDF(bw) = 1 - hazard). Uninformative score -> close to the uniform diagonal
    (k=1: 2*bw candidates); a separating score piles up near rank 0."""
    fig, axes = plt.subplots(1, len(cfg), figsize=(5.5 * len(cfg), 4.4), squeeze=False)
    for ax, (bw, series) in zip(axes[0], cfg.items()):
        ax.plot([0, 2 * bw], [0, 1], color=GRID, lw=1.5, ls="-", zorder=0)
        ax.annotate("uniform (k=1)", (1.5 * bw, 0.75), xytext=(4, -10), textcoords="offset points", fontsize=7,
                    color=INK2)
        for key, rs in sorted_series(series):
            color, lab, ls = series_style(key)
            loss, surv = [], []
            for r in rs:
                o = r["oracle"]
                loss = add_hist(add_hist(loss, o["rank_at_prune_loss"]["error"]), o["rank_at_prune_loss"]["success"])
                surv = add_hist(surv, o["rank_at_prune_survival"])
            h = np.asarray(add_hist(list(loss), surv), float)
            if h.sum() == 0:
                continue
            med = lambda hh: int(np.searchsorted(np.cumsum(hh) / hh.sum(), 0.5)) if np.sum(hh) else -1  # noqa: E731
            ax.step(np.arange(len(h)), np.cumsum(h) / h.sum(), where="post", color=color, ls=ls,
                    label=f"{lab}\n  n={int(h.sum())}, med rank loss={med(np.asarray(loss, float))}, "
                          f"surv={med(np.asarray(surv, float))}")
        ax.axvline(bw - 0.5, color=INK, ls="--", lw=1)
        ax.annotate(f"beam_width={bw}", (bw - 0.5, 0.98), xytext=(4, 0), textcoords="offset points",
                    ha="left", va="top", fontsize=8, color=INK)
        ax.set_xlim(0, 2 * bw)
        ax.set_ylim(0, 1.02)
        ax.set_title(f"beam_width = {bw}: consistent path's rank at prune (pooled over SNR)", color=INK,
                     fontsize=9)
        ax.set_xlabel("rank among candidates (0 = best); left of the dashed line = survived")
        ax.set_ylabel("CDF over prunes the consistent path faced")
        ax.legend(fontsize=6, loc="lower right")
    fig.tight_layout()
    fig.savefig(outdir / "j_rank_loss_vs_survival.png", dpi=150)
    plt.close(fig)


def comparison_figures(data, outdir):
    cfg = by_config(data)

    def hz(r):
        lost, faced = prune_hazard(r["oracle"])
        return lost / faced if faced else np.nan

    def hz_se(r):
        lost, faced = prune_hazard(r["oracle"])
        if not faced:
            return np.nan
        p = lost / faced
        return np.sqrt(p * (1 - p) / faced)

    fig_vs_snr(cfg, outdir, "f_fer_vs_snr.png", "FER", lambda r: r["fer"], logy=True)
    fig_vs_snr(cfg, outdir, "g_effort_vs_snr.png", "avg effort (BP iterations, all paths)",
               lambda r: r.get("average_beam_search_effort", np.nan), logy=True)
    fig_pruned_share(cfg, outdir)
    fig_vs_snr(cfg, outdir, "i_prune_hazard.png", "P(consistent path lost | it faced a prune)", hz, err=hz_se,
               ylim=(-0.03, 1.03))
    fig_rank_loss_vs_survival(cfg, outdir)


# ---- explore-then-complete comparison ----------------------------------------------------------
EC_BASELINES = [  # (tag, label) in fixed order; drawn dashed
    ("bw16", "beam split_time/channel_llr bw16 (baseline)"),
    ("bw64", "beam split_time/channel_llr bw64 (baseline)"),
    ("ac_unsat_bw16", "beam after_chunk/unsat_checks bw16"),
    ("ac_unsat_bw64", "beam after_chunk/unsat_checks bw64"),
]
EC_OUTCOMES = [("ML_ERROR", "ML error"), ("INITIAL_BP_WRONG", "initial BP wrong cw"),
               ("CONSISTENT_DECIMATION_WRONG", "consistent leaf: wrong decimation clamp"),
               ("CONSISTENT_CONVERGED_WRONG", "consistent leaf: converged wrong"),
               ("CONSISTENT_NOT_CONVERGED", "consistent leaf: not converged"),
               ("FOUND_NOT_SELECTED", "found, not selected"), ("EC_OTHER", "other")]
GREYS = ["#8a8984", "#b5b4ae", "#52514e", "#d6d5cf"]


def ec_split(data):
    ec = {t: rs for t, rs in data.items() if rs and rs[0].get("architecture") == "explore_complete"}
    base = [(t, lab) for t, lab in EC_BASELINES if t in data]
    return ec, base


def ec_label(tag, rs):
    c = rs[0]["explore_complete"]["config"]
    hard = "" if c["ec_hard_decimation"] else ", soft"
    return f"EC R={c['ec_explore_rounds']} chunks={c['ec_chunks']}{hard} ({tag})"


def ec_series(data):
    """[(rs, label, color, linestyle)] -- baselines (grey, dashed) then EC configs (palette, solid)."""
    ec, base = ec_split(data)
    out = [(data[t], lab, GREYS[i % len(GREYS)], "--") for i, (t, lab) in enumerate(base)]
    out += [(rs, ec_label(t, rs), SERIES[i % len(SERIES)], "-") for i, (t, rs) in enumerate(ec.items())]
    return out


def fe_valid_share(r):
    o = r["oracle"]
    if "ec" in o:
        return o["ec"]["output_is_codeword"]["error"] / max(o["frame_errors"], 1)
    return r.get("frac_fe_output_codeword", np.nan)


def ec_line_panel(ax, data, value, logy=False):
    for rs, lab, color, ls in ec_series(data):
        x = [r["snr"] for r in rs]
        y = [value(r) for r in rs]
        ax.plot(x, y, color=color, ls=ls, marker="o", ms=4, label=lab)
        for xi, yi, r in zip(x, y, rs):
            if r["oracle"]["frame_errors"] < 200 and np.isfinite(yi):
                ax.annotate("<200 FE", (xi, yi), xytext=(3, 3), textcoords="offset points", fontsize=6, color=INK2)
    if logy:
        ax.set_yscale("log")
    ax.set_xlabel("Eb/N0 [dB]")


def ec_stacked(ax, ec, keys_names, frac_of, title):
    tags = list(ec)
    snrs = sorted({r["snr"] for rs in ec.values() for r in rs})
    width = 0.8 / max(len(tags), 1)
    labelled = set()
    for j, tag in enumerate(tags):
        by_snr = {r["snr"]: r for r in ec[tag]}
        for i, snr in enumerate(snrs):
            if snr not in by_snr:
                continue
            vals = frac_of(by_snr[snr])
            x = i + (j - (len(tags) - 1) / 2) * width
            bottom = 0.0
            for k, (v, (_, name)) in enumerate(zip(vals, keys_names)):
                ax.bar(x, v, bottom=bottom, width=width * 0.92, color=SERIES[k % len(SERIES)], edgecolor="white",
                       linewidth=1, label=name if k not in labelled else None)
                labelled.add(k)
                bottom += v
            ax.annotate(tag.replace("ec_", ""), (x, 1.0), xytext=(0, 3), textcoords="offset points", ha="center",
                        va="bottom", fontsize=6, color=INK2, rotation=90)
    ax.set_xticks(range(len(snrs)), [f"{s:g} dB" for s in snrs])
    ax.set_ylim(0, 1.25)
    ax.set_title(title, color=INK, fontsize=10)
    ax.grid(axis="x", visible=False)


def ec_figures(data, outdir):
    ec, _ = ec_split(data)
    if not ec:
        raise SystemExit("no explore_complete points in the data (run collect_oracle_results.py --preset ec)")

    fig, ax = plt.subplots(figsize=(7.5, 5))
    ec_line_panel(ax, data, lambda r: r["fer"], logy=True)
    ax.set_ylabel("FER")
    ax.set_title("Explore-then-complete vs beam search", color=INK)
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(outdir / "k_ec_fer_vs_snr.png", dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    ec_line_panel(axes[0], data, lambda r: r.get("average_beam_search_effort", np.nan), logy=True)
    axes[0].set_ylabel("avg effort (BP iterations, all paths)")
    ec_line_panel(axes[1], data, lambda r: r.get("average_beam_search_latency", np.nan))
    axes[1].set_ylabel("avg latency (critical-path BP iterations)")
    axes[1].set_title("EC: actual iterations per stage; beam: nominal chunk per round", fontsize=8, color=INK2)
    axes[0].legend(fontsize=6)
    fig.tight_layout()
    fig.savefig(outdir / "l_ec_effort_latency_vs_snr.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(max(7, 1.8 * 4 * len(ec) / 2), 5))
    ec_stacked(ax, ec, EC_OUTCOMES,
               lambda r: [r["oracle"]["outcome_counts"].get(k, 0) / max(r["oracle"]["frame_errors"], 1)
                          for k, _ in EC_OUTCOMES],
               "Frame-error outcomes (explore_complete)")
    ax.set_ylabel("share of frame errors")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=3, fontsize=7)
    fig.tight_layout()
    fig.savefig(outdir / "m_ec_outcomes.png", dpi=150)
    plt.close(fig)

    names = next(iter(ec.values()))[0]["explore_complete"]["stage_names"]
    stage_kn = [(n, n) for n in names]

    def beyond_initial(r):
        f = r["explore_complete"]["frac_trials_resolved"]
        rest = 1.0 - f[0]
        return [0.0] + [v / rest if rest > 0 else 0.0 for v in f[1:]]

    def of_fe(r):
        h = r["oracle"]["ec"]["resolved_stage_counts"]["error"]
        tot = max(sum(h), 1)
        return [v / tot for v in h]

    fig, axes = plt.subplots(1, 2, figsize=(14, 5), sharey=True)
    ec_stacked(axes[0], ec, stage_kn, beyond_initial, "Resolution stage: trials not resolved by initial BP")
    ec_stacked(axes[1], ec, stage_kn, of_fe, "Resolution stage: frame errors")
    axes[0].set_ylabel("share")
    axes[0].legend(loc="upper center", bbox_to_anchor=(1.0, -0.08), ncol=len(names), fontsize=7)
    fig.tight_layout()
    fig.savefig(outdir / "n_ec_resolution_stage.png", dpi=150)
    plt.close(fig)

    colors = snr_colors(ec)
    fig, axes = plt.subplots(1, len(ec), figsize=(4.5 * len(ec), 4), squeeze=False, sharey=True)
    for ax, (tag, rs) in zip(axes[0], ec.items()):
        chunks = rs[0]["explore_complete"]["config"]["ec_chunks"]
        width = 0.8 / max(len(rs), 1)
        for i, r in enumerate(rs):
            h = np.asarray(r["oracle"]["ec"]["first_wrong_step_hist"]["error"], float)
            if h.sum() == 0:
                continue
            x = np.arange(len(h)) + (i - (len(rs) - 1) / 2) * width
            ax.bar(x, h / h.sum(), width=width * 0.9, color=colors[r["snr"]],
                   label=f"{r['snr']:g} dB (n={int(h.sum())})")
        ax.set_xlim(-0.6, chunks - 0.4)
        ax.set_title(ec_label(tag, rs), color=INK, fontsize=9)
        ax.set_xlabel(f"decimation step (0 .. {chunks - 1})")
        ax.grid(axis="x", visible=False)
        ax.legend(title="SNR", fontsize=7)
    axes[0][0].set_ylabel("share of FE with a wrong clamp on\nthe consistent leaf (first wrong step)")
    fig.tight_layout()
    fig.savefig(outdir / "o_ec_first_wrong_step.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    ec_line_panel(ax, data, fe_valid_share)
    ax.set_ylim(-0.03, 1.03)
    ax.set_ylabel("share of frame errors with a\nvalid (wrong) codeword output")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(outdir / "p_ec_fe_valid_codeword.png", dpi=150)
    plt.close(fig)


PRESETS = {
    "ec": (REPO_ROOT / "sweeps" / "plot_data" / "oracle_ec_results.json", REPO_ROOT / "sweeps" / "plots" / "oracle_ec"),
    "oracle": (REPO_ROOT / "sweeps" / "plot_data" / "oracle_results.json", REPO_ROOT / "sweeps" / "plots" / "oracle"),
    "prune_timing": (REPO_ROOT / "sweeps" / "plot_data" / "oracle_prune_timing_results.json",
                     REPO_ROOT / "sweeps" / "plots" / "oracle_prune_timing"),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", choices=sorted(PRESETS), default="oracle")
    ap.add_argument("--data", default=None, help="overrides the preset's data file")
    ap.add_argument("--outdir", default=None, help="overrides the preset's output dir")
    args = ap.parse_args()
    data = json.load(open(args.data or PRESETS[args.preset][0]))
    outdir = Path(args.outdir or PRESETS[args.preset][1])
    outdir.mkdir(parents=True, exist_ok=True)
    colors = snr_colors(data)
    if args.preset == "ec":
        ec_figures(data, outdir)
    else:
        fig_alive(data, outdir, colors)
    if args.preset == "ec":
        pass
    elif args.preset == "prune_timing":
        comparison_figures(data, outdir)
    else:
        fig_loss_round(data, outdir, colors)
        fig_vn_type(data, outdir, colors)
        fig_rank(data, outdir, colors)
        fig_outcomes(data, outdir)
    print(f"Wrote figures to {outdir}:")
    for p in sorted(outdir.glob("*.png")):
        print(f"  {p.name}")


if __name__ == "__main__":
    main()
