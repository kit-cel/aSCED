"""Figures + derived numbers for the prune-criteria report.

Reads only the JSON / result.json files listed below (never the dump_*.npz files):
  RESULTS/prune_scores/prune_scores.json   (offline losses/AUC per score, FER points, baseline fpw points)
  RESULTS/osd4_5g/snr*/result.json         (OSD-4 reference)
aSCED-48 = pooled reference of sweeps/HANDOFF_beam_search_isit.md section 3.
(The unsat_checks W0 scan inside prune_scores.json -> baseline_points is a copy of RESULTS/beam_fpw/fpw_scan.json.)

Run from anywhere:  /home/pj9034/aSCED/.claude/worktrees/beam_search/.venv-psc/bin/python make_figures.py
Writes vector PDFs to figures/ and numbers.json (derived numbers quoted in the text).
"""
import json
import math
import os

import matplotlib

matplotlib.use("pdf")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = "/home/pj9034/aSCED/.claude/worktrees/beam_search"
R = os.path.join(ROOT, "RESULTS")
FIG = os.path.join(HERE, "figures")
os.makedirs(FIG, exist_ok=True)

# colours: sweeps/PLOTTING_STYLE.md section 3 (light theme tokens)
C_A, C_B, C_BASE, C_EXTRA, C_REF = "#2a78d6", "#eb6834", "#1baf7a", "#4a3aa7", "#14171c"
INK2, INK3, GRID = "#4a505a", "#737a85", "#e7e9ed"

plt.rcParams.update({
    "font.family": "serif", "font.size": 8, "axes.labelsize": 8, "legend.fontsize": 6.6,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "axes.edgecolor": INK2, "lines.linewidth": 1.3, "lines.markersize": 4, "pdf.fonttype": 42,
    "axes.axisbelow": True, "legend.frameon": False,
})

PS = json.load(open(os.path.join(R, "prune_scores", "prune_scores.json")))
DUMPS = PS["offline"]["dumps"]
SNRS = [3.0, 3.5, 4.0, 4.5]
DUMP_SNR = {"dump_fpw1024_snr3": 3.0, "dump_fpw1024_snr3.5": 3.5, "dump_fpw1024_snr4": 4.0}
OSD = {}
for s in SNRS:
    r = json.load(open(os.path.join(R, "osd4_5g", f"snr{s:.1f}", "result.json")))
    OSD[s] = (r["fer"], r["errors"])
# aSCED-48 pooled (handoff section 3): FER, FE
ASCED = {3.0: (3.74e-3, 794), 3.5: (4.67e-4, 725), 4.0: (4.33e-5, 970), 4.5: (2.99e-6, 353)}

NUM = {}


def fer_pts(label=None, bw=None, fpw=None, base=False):
    src = PS["baseline_points"] if base else PS["fer_points"]
    out = {}
    for p in src:
        if (base or p["label"] == label) and p["bw"] == bw and p["fpw"] == fpw:
            out[p["snr"]] = p
    return out


def sig(fer, fe):
    return fer / math.sqrt(fe)


# --------------------------------------------------------------------------------------------------
# Fig 1: offline first-prune loss per frame vs F (bw64), 3 SNRs
# --------------------------------------------------------------------------------------------------
SC_MAIN = [
    ("unsat_checks", "unsat_checks (old)", C_BASE, "-", "o"),
    ("channel_llr", "channel_llr", C_BASE, ":", "s"),
    ("pm_tot", "pm_tot (SCL PM)", INK3, ":", "v"),
    ("pm_ch", "pm_ch", C_B, ":", "^"),
    ("bethe_msg", "bethe_msg", C_B, "--", "D"),
    ("bethe_msg+2pm_ch", "S1 = bethe_msg + 2 pm_ch", C_A, "-", "o"),
    ("clogit_3", "S2 (clogit, 3 feat.)", C_A, "--", "s"),
    ("clogit", "S3 (clogit, 24 feat.)", C_A, ":", "D"),
    ("gbt", "GBT (offline)", C_EXTRA, "-", "*"),
]
FS = [64, 128, 256, 512, 1024]
fig, axs = plt.subplots(1, 3, figsize=(7.0, 2.45), sharey=True)
for ax, (dn, snr) in zip(axs, DUMP_SNR.items()):
    frames = DUMPS[dn]["meta"]["frames"]
    for key, lab, col, ls, mk in SC_MAIN:
        v = DUMPS[dn]["scores"][key]
        ys = [v[f"F{F}_bw64"]["lost"] / frames for F in FS]
        ys = [y if y > 0 else float("nan") for y in ys]
        ax.plot(FS, ys, ls=ls, marker=mk, color=col, label=lab, ms=3.5 if mk != "*" else 5)
    ax.set_xscale("log", base=2)
    ax.set_yscale("log")
    ax.set_xticks(FS)
    ax.set_xticklabels([str(F) for F in FS])
    ax.set_title(f"{snr:.1f} dB ({frames/1e6:g}M frames)", fontsize=8)
    ax.set_xlabel(r"first-prune width $W_0$")
axs[0].set_ylabel("P(correct path lost at 1st prune)\nper frame, W = 64")
axs[2].legend(loc="upper left", bbox_to_anchor=(1.02, 1.0), fontsize=6.4)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig_offline_loss_vs_w0.pdf"), bbox_inches="tight")
plt.close(fig)

# --------------------------------------------------------------------------------------------------
# Fig 2: (a) within-stage AUC per score at F64 bw64, 3 SNRs; (b) first vs later prune hazard (real W0 64 run)
# --------------------------------------------------------------------------------------------------
ALL = [
    ("total_llr", "total_llr"), ("pm_tot", "pm_tot (SCL PM)"), ("disc+pm_tot", "D + pm_tot"),
    ("channel_llr", "channel_llr (D)"), ("unsat_trend", "unsat trend"), ("ss_minabs", "ss_minabs"),
    ("pm_ch", "pm_ch"), ("unsat+slope", "unsat + slope"), ("unsat_checks", "unsat_checks (old)"),
    ("unsat_min>disc", "unsat_min > D"), ("soft_syn", "soft_syn"), ("pm_ext", "pm_ext"),
    ("clogit_s", "clogit_s (5 old feat.)"), ("bethe", "bethe (belief form)"), ("ss_v2c", "ss_v2c"),
    ("bethe_msg", "bethe_msg"), ("bethe+pm_ch", "bethe + pm_ch"), ("ss_v2c+2pm_ch", "ss_v2c + 2 pm_ch"),
    ("bethe_msg+pm_ch", "bethe_msg + pm_ch"), ("bethe_msg+2pm_ch", "S1"), ("clogit_3", "S2"),
    ("clogit", "S3"), ("gbt", "GBT (offline)"), ("mlp", "MLP (offline)"),
]
GROUP_COL = {"total_llr": C_BASE, "pm_tot": INK3, "disc+pm_tot": INK3, "channel_llr": C_BASE,
             "unsat_trend": C_BASE, "ss_minabs": C_BASE, "pm_ch": C_B, "unsat+slope": C_BASE,
             "unsat_checks": C_BASE, "unsat_min>disc": C_BASE, "soft_syn": C_BASE, "pm_ext": C_B,
             "clogit_s": C_EXTRA, "bethe": C_B, "ss_v2c": C_B, "bethe_msg": C_B, "bethe+pm_ch": C_A,
             "ss_v2c+2pm_ch": C_A, "bethe_msg+pm_ch": C_A, "bethe_msg+2pm_ch": C_A, "clogit_3": C_A,
             "clogit": C_A, "gbt": C_EXTRA, "mlp": C_EXTRA}
fig, (ax, bx) = plt.subplots(1, 2, figsize=(7.0, 3.6), gridspec_kw={"width_ratios": [1.15, 1]})
ys = list(range(len(ALL)))
mk = {3.0: "o", 3.5: "s", 4.0: "^"}
for dn, snr in DUMP_SNR.items():
    a = [DUMPS[dn]["scores"][k]["F64_bw64"]["auc"] for k, _ in ALL]
    cols = [GROUP_COL[k] for k, _ in ALL]
    ax.scatter(a, ys, marker=mk[snr], s=12, facecolors=cols if snr == 3.0 else "none",
               edgecolors=cols, linewidths=0.8, label=f"{snr:.1f} dB", zorder=3)
ax.axvline(0.5, color=INK3, ls="--", lw=0.8)
ax.set_yticks(ys)
ax.set_yticklabels([l for _, l in ALL], fontsize=6.3)
ax.set_xlabel("within-stage AUC of the correct path (1st prune, $W_0$=64)")
ax.set_xlim(0.25, 1.0)
ax.legend(loc="lower right", fontsize=6.4, handletextpad=0.2)
ax.set_title("(a) ranking quality per score", fontsize=8)

LT = DUMPS["dump_bw64_fpw64_all_snr3"]["scores"]
sel = [("total_llr", "total_llr"), ("pm_tot", "pm_tot"), ("channel_llr", "channel_llr"),
       ("unsat_checks", "unsat_checks"), ("pm_ch", "pm_ch"), ("pm_ext", "pm_ext"), ("ss_v2c", "ss_v2c"),
       ("bethe_msg", "bethe_msg"), ("bethe", "bethe (belief)"), ("bethe_msg+pm_ch", "bethe_msg+pm_ch"),
       ("bethe_msg+2pm_ch", "S1"), ("clogit_3", "S2"), ("clogit", "S3"), ("gbt", "GBT"), ("mlp", "MLP")]
y2 = list(range(len(sel)))
h1 = [LT[k]["first"]["lost"] / LT[k]["first"]["events"] for k, _ in sel]
h2 = [LT[k]["later"]["lost"] / LT[k]["later"]["events"] for k, _ in sel]
bx.barh([y - 0.2 for y in y2], h1, height=0.38, color=C_A,
        label=f"first prune (n={LT['unsat_checks']['first']['events']})")
bx.barh([y + 0.2 for y in y2], h2, height=0.38, color=C_B,
        label=f"later prunes (n={LT['unsat_checks']['later']['events']})")
bx.set_yticks(y2)
bx.set_yticklabels([l for _, l in sel], fontsize=6.3)
bx.invert_yaxis()
bx.set_xlabel("P(correct path lost | it faces the prune)")
bx.legend(loc="lower right", fontsize=6.4)
bx.set_title("(b) real W = $W_0$ = 64 run, 3.0 dB, 300k frames", fontsize=8)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig_auc_and_later.pdf"), bbox_inches="tight")
plt.close(fig)
NUM["later_hazard"] = {k: {"first": [LT[k]["first"]["lost"], LT[k]["first"]["events"]],
                           "later": [LT[k]["later"]["lost"], LT[k]["later"]["events"]]} for k, _ in sel}

# --------------------------------------------------------------------------------------------------
# Fig 3: weight on pm_ch: bethe_msg + k pm_ch, k = 0,1,2,3, pm_ch alone; belief form k = 0,1
# --------------------------------------------------------------------------------------------------
fig, axs = plt.subplots(1, 2, figsize=(7.0, 2.2))
for ax, cell in zip(axs, ["F64_bw64", "F16_bw16"]):
    for dn, snr in DUMP_SNR.items():
        S = DUMPS[dn]["scores"]
        ev = S["bethe_msg"][cell]["events"]
        keys = ["bethe_msg", "bethe_msg+pm_ch", "bethe_msg+2pm_ch", "bethe_msg+3pm_ch", "pm_ch"]
        y = [S[k][cell]["lost"] / ev for k in keys]
        col = {3.0: C_A, 3.5: C_B, 4.0: C_EXTRA}[snr]
        ax.plot([0, 1, 2, 3, 4], y, marker="o", color=col, label=f"bethe_msg + k pm_ch, {snr:.1f} dB")
        yb = [S["bethe"][cell]["lost"] / ev, S["bethe+pm_ch"][cell]["lost"] / ev]
        ax.plot([0, 1], yb, marker="x", ls="--", color=col, lw=0.9, label=f"bethe (belief) + k pm_ch, {snr:.1f} dB")
        yu = S["unsat_checks"][cell]["lost"] / ev
        ax.plot([5.0], [yu], marker="s", color=col, ms=3.5, ls="none")
    ax.set_xticks([0, 1, 2, 3, 4, 5.0])
    ax.set_xticklabels(["0", "1", "2", "3", "pm_ch\nonly", "unsat\n(old)"], fontsize=6.3)
    ax.set_xlabel("weight k on pm_ch")
    ax.set_yscale("log")
    ax.set_title({"F64_bw64": "(a) $W_0$ = 64, W = 64", "F16_bw16": "(b) $W_0$ = 16, W = 16"}[cell], fontsize=8)
axs[0].set_ylabel("P(lost | event), 1st prune")
axs[1].legend(loc="upper left", bbox_to_anchor=(1.02, 1.0), fontsize=6.2)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig_weight_scan.pdf"), bbox_inches="tight")
plt.close(fig)
NUM["weight_scan"] = {
    str(snr): {cell: {k: round(DUMPS[dn]["scores"][k][cell]["lost"], 2) for k in
                      ["bethe_msg", "bethe_msg+pm_ch", "bethe_msg+2pm_ch", "bethe_msg+3pm_ch", "pm_ch", "bethe",
                       "bethe+pm_ch", "ss_v2c", "ss_v2c+pm_ch", "ss_v2c+2pm_ch", "unsat_checks"]}
               | {"events": DUMPS[dn]["scores"]["bethe_msg"][cell]["events"]}
               for cell in ["F16_bw16", "F64_bw64", "F128_bw64", "F1024_bw64"]}
    for dn, snr in DUMP_SNR.items()}

# --------------------------------------------------------------------------------------------------
# Fig 4: in-decoder FER vs W0 (W = 64) per score, 4 SNRs, normalised to OSD-4
# --------------------------------------------------------------------------------------------------
CFG = [
    ("unsat_checks (old)", None, True, [64, 128, 256, 512, 1024], C_BASE, "-", "o"),
    ("S1", "S1", False, [64, 128], C_A, "-", "o"),
    ("S2", "S2", False, [64], C_B, "none", "s"),
    ("S1, 1st prune only (S1F)", "S1F", False, [64], C_A, "none", "v"),
    ("genie, 1st prune only (G1)", "G1", False, [64, 128], C_EXTRA, ":", "^"),
    ("genie, every prune (GA)", "GA", False, [64], C_EXTRA, "none", "*"),
]
fig, axs = plt.subplots(1, 4, figsize=(7.0, 2.3), sharey=True)
for ax, snr in zip(axs, SNRS):
    osd = OSD[snr][0]
    for lab, key, base, ws, col, ls, m in CFG:
        xs, ys_, es = [], [], []
        for w in ws:
            pt = fer_pts(key, 64, w, base).get(snr)
            if pt is None:
                continue
            xs.append(w)
            ys_.append(pt["fer"] / osd)
            es.append(sig(pt["fer"], pt["errors"]) / osd)
        if not xs:
            continue
        ax.errorbar(xs, ys_, yerr=es, ls=ls, marker=m, color=col, label=lab, capsize=1.5, elinewidth=0.7,
                    ms=3.5 if m != "*" else 6)
    ax.set_xscale("log", base=2)
    ax.set_xticks([64, 128, 256, 512, 1024])
    ax.set_xticklabels(["64", "128", "256", "512", "1024"], fontsize=6.3)
    ax.set_title(f"{snr:.1f} dB", fontsize=8)
    ax.set_xlabel(r"$W_0$")
    ax.axhline(1, color=C_REF, ls="-.", lw=0.9)
axs[0].set_yscale("log")
axs[0].set_ylim(0.8, 7.5)
axs[0].set_yticks([1, 2, 3, 5, 7])
axs[0].set_yticklabels(["1", "2", "3", "5", "7"])
axs[0].minorticks_off()
axs[0].set_ylabel("FER / FER(OSD-4)")
h, l = axs[0].get_legend_handles_labels()
axs[3].legend(h, l, loc="upper left", bbox_to_anchor=(1.02, 1.0), fontsize=6.2)
fig.tight_layout(w_pad=0.4)
fig.savefig(os.path.join(FIG, "fig_fer_vs_w0.pdf"), bbox_inches="tight")
plt.close(fig)

# --------------------------------------------------------------------------------------------------
# Fig 5: (a) waterfall; (b) error decomposition by oracle outcome at 3.0 and 4.0 dB
# --------------------------------------------------------------------------------------------------
WF = [
    ("aSCED-48 (pooled)", None, C_BASE, "--", "o"),
    ("old: unsat_checks, $W_0$=1024 (peak 2048)", ("base", 1024), C_BASE, "-", "s"),
    ("S1, $W_0$=128 (peak 256)", ("S1", 128), C_A, "-", "o"),
    ("S2, $W_0$=64 (peak 128)", ("S2", 64), C_B, "--", "s"),
    ("genie every prune, $W_0$=64 (peak 128)", ("GA", 64), C_EXTRA, ":", "*"),
    ("OSD-4 (≈ ML)", "osd", C_REF, "-.", "."),
]
fig, (ax, bx) = plt.subplots(1, 2, figsize=(7.0, 2.9), gridspec_kw={"width_ratios": [1, 1.25]})
for lab, key, col, ls, m in WF:
    if key is None:
        d = ASCED
    elif key == "osd":
        d = OSD
    elif key[0] == "base":
        d = {s: (p["fer"], p["errors"]) for s, p in fer_pts(None, 64, key[1], True).items()}
    else:
        d = {s: (p["fer"], p["errors"]) for s, p in fer_pts(key[0], 64, key[1]).items()}
    xs = sorted(d)
    ax.errorbar(xs, [d[s][0] for s in xs], yerr=[sig(*d[s]) for s in xs], ls=ls, marker=m, color=col, label=lab,
                capsize=1.5, elinewidth=0.7, ms=4 if m != "*" else 6, lw=2 if key == "osd" else 1.3)
ax.set_yscale("log")
ax.set_xlabel("$E_b/N_0$ [dB]")
ax.set_ylabel("FER")
ax.set_xticks(SNRS)
ax.set_ylim(3e-9, 1e-2)
ax.legend(fontsize=5.9, loc="lower left")
ax.set_title("(a) FER, W = 64, ±1σ (Poisson)", fontsize=8)

DEC = [("old $W_0$=64", ("base", 64)), ("old $W_0$=1024", ("base", 1024)), ("S1 $W_0$=64", ("S1", 64)),
       ("S1 $W_0$=128", ("S1", 128)), ("S2 $W_0$=64", ("S2", 64)), ("S1F $W_0$=64", ("S1F", 64)),
       ("G1 $W_0$=64", ("G1", 64)), ("GA $W_0$=64", ("GA", 64))]
NUM["decomp"] = {}
width = 0.38
for j, snr in enumerate([3.0, 4.0]):
    osd = OSD[snr][0]
    for i, (lab, (k, w)) in enumerate(DEC):
        p = (fer_pts(None, 64, w, True) if k == "base" else fer_pts(k, 64, w)).get(snr)
        x = i + (j - 0.5) * width
        if p is None:
            continue
        oc, fe = p["oracle_outcomes"], p["errors"]
        parts = [p["fer"] * oc["PRUNED"] / fe / osd, p["fer"] * oc["SURVIVED_NOT_FOUND"] / fe / osd,
                 p["fer"] * oc["ML_ERROR"] / fe / osd]
        NUM["decomp"][f"{k}{w}|{snr}"] = {"fer": p["fer"], "FE": fe, **oc}
        b = 0
        for part, col, hl in zip(parts, [C_B, C_A, INK3], ["correct path pruned", "alive, not found (stop rule)",
                                                          "ML error"]):
            bx.bar(x, part, bottom=b, width=width * 0.95, color=col, alpha=1.0 if snr == 3.0 else 0.5,
                   label=hl if (i == 0 and j == 0) else None, edgecolor="white", lw=0.3)
            b += part
bx.axhline(1, color=C_REF, ls="-.", lw=0.9)
bx.set_xticks(range(len(DEC)))
bx.set_xticklabels([l for l, _ in DEC], rotation=35, ha="right", fontsize=6.3)
bx.set_ylabel("FER / FER(OSD-4)")
bx.legend(fontsize=6.2, loc="upper right")
bx.set_title("(b) errors by oracle outcome; left bar 3.0 dB, right (pale) 4.0 dB", fontsize=7.5)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig_waterfall_decomp.pdf"), bbox_inches="tight")
plt.close(fig)

# --------------------------------------------------------------------------------------------------
# derived numbers for the text / tables
# --------------------------------------------------------------------------------------------------
KEYS = ["fer", "errors", "trials", "effort", "peak_active_max", "peak_active_avg", "pruned_share_of_errors",
        "p_elim_first", "p_elim_later", "wall_seconds"]
tab = {}
for name, (k, bw, w) in {"S1_64": ("S1", 64, 64), "S1_128": ("S1", 64, 128), "S2_64": ("S2", 64, 64),
                         "S1F_64": ("S1F", 64, 64), "G1_64": ("G1", 64, 64), "G1_128": ("G1", 64, 128),
                         "GA_64": ("GA", 64, 64), "S1_bw16_16": ("S1", 16, 16), "S3_bw16_16": ("S3", 16, 16),
                         "S1_bw16_64": ("S1", 16, 64)}.items():
    tab[name] = {str(s): {kk: p[kk] for kk in KEYS} for s, p in fer_pts(k, bw, w).items()}
for w in [64, 128, 256, 512, 1024]:
    tab[f"old_{w}"] = {str(s): {kk: p[kk] for kk in KEYS} for s, p in fer_pts(None, 64, w, True).items()}
tab["old_bw16_16"] = {str(s): {kk: p[kk] for kk in KEYS} for s, p in fer_pts(None, 16, 16, True).items()}
NUM["fer"] = tab
NUM["osd4"] = {str(s): v for s, v in OSD.items()}
NUM["asced48_pooled"] = {str(s): v for s, v in ASCED.items()}


def ratio(a, b):
    r = a[0] / b[0]
    return round(r, 3), round(r * math.sqrt(1 / a[1] + 1 / b[1]), 3)


rat = {}
for s in SNRS:
    ss = str(s)

    def g(n):
        return tab[n][ss]["fer"], tab[n][ss]["errors"]

    def fshare(n):
        a, b = tab[n][ss]["p_elim_first"], tab[n][ss]["p_elim_later"]
        return round(a / (a + b), 3) if a + b > 0 else None

    rat[ss] = {
        "S1_128/old_1024": ratio(g("S1_128"), g("old_1024")),
        "S2_64/old_1024": ratio(g("S2_64"), g("old_1024")),
        "S1_64/old_64": ratio(g("S1_64"), g("old_64")),
        "S1_64/old_1024": ratio(g("S1_64"), g("old_1024")),
        "GA_64/S1_64": ratio(g("GA_64"), g("S1_64")),
        "GA_64/S1_128": ratio(g("GA_64"), g("S1_128")),
        "GA_64/S2_64": ratio(g("GA_64"), g("S2_64")),
        "GA_64/old_1024": ratio(g("GA_64"), g("old_1024")),
        "G1_64/S1_64": ratio(g("G1_64"), g("S1_64")),
        "S1_128/OSD": ratio(g("S1_128"), OSD[s]),
        "S2_64/OSD": ratio(g("S2_64"), OSD[s]),
        "old_1024/OSD": ratio(g("old_1024"), OSD[s]),
        "GA_64/OSD": ratio(g("GA_64"), OSD[s]),
        "S1_128/aSCED48": ratio(g("S1_128"), ASCED[s]),
        "old_bw16_16/S1_bw16_16": ratio(g("old_bw16_16"), g("S1_bw16_16")),
        "S3/S1_bw16_16": ratio(g("S3_bw16_16"), g("S1_bw16_16")),
        "eff S1_128/old_1024": round(tab["S1_128"][ss]["effort"] / tab["old_1024"][ss]["effort"], 3),
        "first_share_old_64": fshare("old_64"), "first_share_old_1024": fshare("old_1024"),
        "first_share_S1_64": fshare("S1_64"), "first_share_S1_128": fshare("S1_128"),
        "wall_per_frame S1_64/old_64": round((tab["S1_64"][ss]["wall_seconds"] / tab["S1_64"][ss]["trials"]) /
                                             (tab["old_64"][ss]["wall_seconds"] / tab["old_64"][ss]["trials"]), 2),
    }
NUM["ratios"] = rat
NUM["clogit_weights"] = PS["offline"]["clogit_weights"]
NUM["auc_ranges"] = {}
for k in ["unsat_checks", "channel_llr", "total_llr", "pm_tot", "pm_ch", "pm_ext", "bethe_msg", "bethe", "ss_v2c",
          "bethe_msg+2pm_ch", "clogit_3", "clogit", "gbt", "mlp", "unsat_trend", "soft_syn", "ss_minabs"]:
    a = [x["auc"] for dn in DUMP_SNR for x in DUMPS[dn]["scores"][k].values()]
    NUM["auc_ranges"][k] = [round(min(a), 3), round(max(a), 3)]
NUM["auc_vs_F_3dB"] = {k: {F: round(DUMPS["dump_fpw1024_snr3"]["scores"][k][f"F{F}_bw64"]["auc"], 3)
                           for F in [64, 128, 256, 512, 1024]}
                       for k in ["unsat_checks", "channel_llr", "pm_ch", "bethe_msg", "bethe_msg+2pm_ch"]}
json.dump(NUM, open(os.path.join(HERE, "numbers.json"), "w"), indent=1)
print(json.dumps(rat, indent=1))
print(json.dumps(NUM["auc_vs_F_3dB"]))
print(json.dumps(NUM["auc_ranges"]))
print(json.dumps(NUM["weight_scan"]["3.0"]))
