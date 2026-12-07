"""Figures + derived numbers for the prune-criteria report.

Reads only the JSON / result.json files listed below (never the dump_*.npz files):
  RESULTS/prune_scores/prune_scores.json   (offline losses/AUC per score, FER points, baseline fpw points)
  RESULTS/osd4_5g/snr*/result.json         (OSD-4 reference)
  RESULTS/prune_qbeam/offline_new.json     (offline losses of the quantum beam-search score `qbeam` and `mean_abs`;
                                            3.0 / 3.5 dB on the prune_scores frames, 4.0 dB on a new 12M-frame dump)
  RESULTS/prune_qbeam/prune_qbeam.json     (FER of qbeam at W0 64 / 128 / 1024)
  RESULTS/ccsds_S1/summary.json            (S1 on CCSDS(128,64) / (256,128); A-E configs, OSD, aSCED-31, early stop)
  RESULTS/ccsds_S1_followup/{fer_summary,offline,refit}.json (S1 at W0 256 / 1024 on CCSDS(256,128); first / later
                                            prune losses + AUC on CCSDS256 dumps; robust weight refit)
  RESULTS/ec_prune_score/*/result.json + RESULTS/ec_split/000[789]*/result.json (EC with S1-ranked exploration pruning)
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
QBO = json.load(open(os.path.join(R, "prune_qbeam", "offline_new.json")))
QBF = {(p["label"], p["fpw"], p["snr"]): p for p in json.load(open(os.path.join(R, "prune_qbeam", "prune_qbeam.json")))["fer"]}
CS = json.load(open(os.path.join(R, "ccsds_S1", "summary.json")))
# the new dumps reproduce the prune_scores dumps exactly on the shared frames (3.0 / 3.5 dB)
for _dn in ["dump_fpw1024_snr3", "dump_fpw1024_snr3.5", "dump_bw64_fpw64_all_snr3"]:
    for _a, _b in [("unsat_checks", "unsat_checks"), ("S1", "bethe_msg+2pm_ch")]:
        assert QBO[_dn]["scores"][_a] == DUMPS[_dn]["scores"][_b] or all(
            QBO[_dn]["scores"][_a][c]["lost"] == DUMPS[_dn]["scores"][_b][c]["lost"] for c in QBO[_dn]["scores"][_a]), (_dn, _a)
# qbeam FER rows of prune_qbeam.json copy the FPW / PS points: check against prune_scores.json
for _w in [64, 128, 1024]:
    for _s in [3.0, 3.5, 4.0, 4.5]:
        _b = [p for p in PS["baseline_points"] if p["bw"] == 64 and p["fpw"] == _w and p["snr"] == _s][0]
        assert QBF[("unsat_checks", _w, _s)]["errors"] == _b["errors"], (_w, _s)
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
    qf = QBO[dn]["meta"]["frames"]
    ys = [QBO[dn]["scores"]["qbeam"][f"F{F}_bw64"]["lost"] / qf for F in FS]
    ax.plot(FS, ys, ls="-.", marker="x", color=INK2, label="qbeam (quantum beam search)", ms=4)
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
QB_ROWS = [("qbeam", "qbeam (quantum beam s.)"), ("mean_abs", "mean |LLR| (last it.)")]
GROUP_COL = {"total_llr": C_BASE, "pm_tot": INK3, "disc+pm_tot": INK3, "channel_llr": C_BASE,
             "unsat_trend": C_BASE, "ss_minabs": C_BASE, "pm_ch": C_B, "unsat+slope": C_BASE,
             "unsat_checks": C_BASE, "unsat_min>disc": C_BASE, "soft_syn": C_BASE, "pm_ext": C_B,
             "clogit_s": C_EXTRA, "bethe": C_B, "ss_v2c": C_B, "bethe_msg": C_B, "bethe+pm_ch": C_A,
             "ss_v2c+2pm_ch": C_A, "bethe_msg+pm_ch": C_A, "bethe_msg+2pm_ch": C_A, "clogit_3": C_A,
             "clogit": C_A, "gbt": C_EXTRA, "mlp": C_EXTRA}
fig, (ax, bx) = plt.subplots(1, 2, figsize=(7.0, 3.6), gridspec_kw={"width_ratios": [1.15, 1]})
ys = list(range(len(ALL) + len(QB_ROWS)))
mk = {3.0: "o", 3.5: "s", 4.0: "^"}
for dn, snr in DUMP_SNR.items():
    a = [DUMPS[dn]["scores"][k]["F64_bw64"]["auc"] for k, _ in ALL] + [
        QBO[dn]["scores"][k]["F64_bw64"]["auc"] for k, _ in QB_ROWS]
    cols = [GROUP_COL[k] for k, _ in ALL] + [INK2] * len(QB_ROWS)
    ax.scatter(a, ys, marker=mk[snr], s=12, facecolors=cols if snr == 3.0 else "none",
               edgecolors=cols, linewidths=0.8, label=f"{snr:.1f} dB", zorder=3)
ax.axvline(0.5, color=INK3, ls="--", lw=0.8)
ax.axhline(len(ALL) - 0.5, color=INK3, ls=":", lw=0.6)
ax.set_yticks(ys)
ax.set_yticklabels([l for _, l in ALL] + [l for _, l in QB_ROWS], fontsize=6.3)
ax.set_xlabel("within-stage AUC of the correct path (1st prune, $W_0$=64)")
ax.set_xlim(0.25, 1.0)
ax.legend(loc="lower right", fontsize=6.4, handletextpad=0.2)
ax.set_title("(a) ranking quality per score", fontsize=8)

LT = DUMPS["dump_bw64_fpw64_all_snr3"]["scores"]
sel = [("total_llr", "total_llr"), ("pm_tot", "pm_tot"), ("channel_llr", "channel_llr"),
       ("unsat_checks", "unsat_checks"), ("pm_ch", "pm_ch"), ("pm_ext", "pm_ext"), ("ss_v2c", "ss_v2c"),
       ("bethe_msg", "bethe_msg"), ("bethe", "bethe (belief)"), ("bethe_msg+pm_ch", "bethe_msg+pm_ch"),
       ("bethe_msg+2pm_ch", "S1"), ("clogit_3", "S2"), ("clogit", "S3"), ("gbt", "GBT"), ("mlp", "MLP")]
QLT = QBO["dump_bw64_fpw64_all_snr3"]["scores"]
y2 = list(range(len(sel) + len(QB_ROWS)))
h1 = [LT[k]["first"]["lost"] / LT[k]["first"]["events"] for k, _ in sel] + [
    QLT[k]["first"]["lost"] / QLT[k]["first"]["events"] for k, _ in QB_ROWS]
h2 = [LT[k]["later"]["lost"] / LT[k]["later"]["events"] for k, _ in sel] + [
    QLT[k]["later"]["lost"] / QLT[k]["later"]["events"] for k, _ in QB_ROWS]
bx.barh([y - 0.2 for y in y2], h1, height=0.38, color=C_A,
        label=f"first prune (n={LT['unsat_checks']['first']['events']})")
bx.barh([y + 0.2 for y in y2], h2, height=0.38, color=C_B,
        label=f"later prunes (n={LT['unsat_checks']['later']['events']})")
bx.set_yticks(y2)
bx.set_yticklabels([l for _, l in sel] + [l for _, l in QB_ROWS], fontsize=6.3)
bx.invert_yaxis()
bx.set_xlabel("P(correct path lost | it faces the prune)")
bx.legend(loc="center right", fontsize=6.4)
bx.set_title("(b) real W = $W_0$ = 64 run, 3.0 dB, 300k frames", fontsize=8)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig_auc_and_later.pdf"), bbox_inches="tight")
plt.close(fig)
NUM["later_hazard"] = {k: {"first": [LT[k]["first"]["lost"], LT[k]["first"]["events"]],
                           "later": [LT[k]["later"]["lost"], LT[k]["later"]["events"]]} for k, _ in sel}
for k, _ in QB_ROWS:
    NUM["later_hazard"][k] = {"first": [QLT[k]["first"]["lost"], QLT[k]["first"]["events"]],
                              "later": [QLT[k]["later"]["lost"], QLT[k]["later"]["events"]]}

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
    ("qbeam (quantum beam search)", "QB", False, [64, 128, 1024], INK2, "-.", "x"),
]
fig, axs = plt.subplots(1, 4, figsize=(7.0, 2.3), sharey=True)
for ax, snr in zip(axs, SNRS):
    osd = OSD[snr][0]
    for lab, key, base, ws, col, ls, m in CFG:
        xs, ys_, es = [], [], []
        for w in ws:
            pt = QBF.get(("qbeam", w, snr)) if key == "QB" else fer_pts(key, 64, w, base).get(snr)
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
# ---- quantum beam-search score (RESULTS/prune_qbeam)
QDS = {"dump_fpw1024_snr3": 3.0, "dump_fpw1024_snr3.5": 3.5, "dump_fpw1024_snr4": 4.0}
NUM["qbeam"] = {
    "auc_F64_bw64": {k: [round(QBO[dn]["scores"][k]["F64_bw64"]["auc"], 3) for dn in QDS]
                     for k in ["unsat_checks", "S1", "S2", "mean_abs", "qbeam"]},
    "auc_ranges_all_cells": {k: [round(min(x["auc"] for dn in QDS for x in QBO[dn]["scores"][k].values()), 3),
                                 round(max(x["auc"] for dn in QDS for x in QBO[dn]["scores"][k].values()), 3)]
                             for k in ["unsat_checks", "S1", "mean_abs", "qbeam"]},
    "lost_3dB": {k: {c: QBO["dump_fpw1024_snr3"]["scores"][k][c]["lost"] for c in ["F16_bw16", "F64_bw64", "F128_bw64", "F1024_bw64"]}
                 for k in ["unsat_checks", "S1", "mean_abs", "qbeam"]},
    "frames": {dn: QBO[dn]["meta"]["frames"] for dn in QBO},
    "fer": {}, "ratio_qb_unsat": {}, "ratio_qb_S1": {},
}
for w in [64, 128, 1024]:
    for s_ in SNRS:
        q = QBF[("qbeam", w, s_)]
        NUM["qbeam"]["fer"][f"{w}|{s_}"] = {kk: q[kk] for kk in ["fer", "errors", "effort", "peak_active_max",
                                                                  "p_elim_first", "p_elim_later", "pruned_share_of_errors"]}
        u = QBF[("unsat_checks", w, s_)]
        NUM["qbeam"]["ratio_qb_unsat"][f"{w}|{s_}"] = ratio((q["fer"], q["errors"]), (u["fer"], u["errors"]))
        if ("S1", w, s_) in QBF:
            b = QBF[("S1", w, s_)]
            NUM["qbeam"]["ratio_qb_S1"][f"{w}|{s_}"] = ratio((q["fer"], q["errors"]), (b["fer"], b["errors"]))

# ---- CCSDS (RESULTS/ccsds_S1/summary.json)
CSN = {"CCSDS128": [3.0, 3.5, 4.0, 4.5, 5.0], "CCSDS256": [2.5, 3.0, 3.5, 4.0]}
NUM["ccsds"] = {}
for code, snrs in CSN.items():
    b = CS["beam"]
    d = {"fer": {c: {str(s_): [b[f"{code}|{c}|{s_}"][k] for k in ["fer", "fe", "effort", "first_prune", "pruned_share"]]
                     for s_ in snrs} for c in "ABCDE"},
         "peak_max": {c: b[f"{code}|{c}|{snrs[0]}"]["peak_max"] for c in "ABCDE"}}
    for x, y in [("A", "C"), ("B", "C"), ("A", "D"), ("B", "D")]:
        d[f"{x}/{y}"] = [ratio((b[f"{code}|{x}|{s_}"]["fer"], b[f"{code}|{x}|{s_}"]["fe"]),
                               (b[f"{code}|{y}|{s_}"]["fer"], b[f"{code}|{y}|{s_}"]["fe"])) for s_ in snrs]
        d[f"eff {x}/{y}"] = [round(b[f"{code}|{x}|{s_}"]["effort"] / b[f"{code}|{y}|{s_}"]["effort"], 2) for s_ in snrs]
    d["first_prune C/A"] = [round(b[f"{code}|A|{s_}"]["first_prune"] / b[f"{code}|C|{s_}"]["first_prune"], 2) for s_ in snrs]
    d["asced31"] = {str(s_): CS["asced31"][f"{code}|{s_}"] for s_ in snrs}
    d["A/aSCED31"] = [ratio((b[f"{code}|A|{s_}"]["fer"], b[f"{code}|A|{s_}"]["fe"]),
                            (CS["asced31"][f"{code}|{s_}"]["fer"], CS["asced31"][f"{code}|{s_}"]["fe"])) for s_ in snrs]
    d["osd"] = {k.split("|", 1)[1]: v for k, v in CS["osd"].items() if k.startswith(code)}
    if code == "CCSDS256":
        d["eff A/gated8"] = [round(b[f"{code}|A|{s_}"]["effort"] / CS["asced31"][f"{code}|{s_}"]["gated8"], 2) for s_ in snrs]
        d["eff A/gated_bpfail"] = [round(b[f"{code}|A|{s_}"]["effort"] / CS["asced31"][f"{code}|{s_}"]["gated_bpfail"], 2) for s_ in snrs]
    else:
        d["A/OSD-4"] = [ratio((b[f"{code}|A|{s_}"]["fer"], b[f"{code}|A|{s_}"]["fe"]),
                              (CS["osd"][f"{code}|OSD-4|{s_}"]["fer"], CS["osd"][f"{code}|OSD-4|{s_}"]["fe"]))
                        for s_ in snrs if f"{code}|OSD-4|{s_}" in CS["osd"]]
    NUM["ccsds"][code] = d
NUM["ccsds"]["E/tc1"] = {code: [ratio((CS["beam"][f"{code}|E|{s_}"]["fer"], CS["beam"][f"{code}|E|{s_}"]["fe"]),
                                      (CS["tc1"][f"{code}|{s_}"]["fer"], CS["tc1"][f"{code}|{s_}"]["fe"]))
                                + (round(CS["beam"][f"{code}|E|{s_}"]["effort"] / CS["tc1"][f"{code}|{s_}"]["effort"], 2),)
                                for s_ in snrs if f"{code}|{s_}" in CS["tc1"]] for code, snrs in CSN.items()}
NUM["ccsds"]["earlystop"] = {k: {kk: v[kk] for kk in ["frac_stop_at_r1", "rescued", "lost", "fe_tc1", "effort_ratio_es_over_tc1"]}
                             for k, v in sorted(CS["earlystop"].items())}
# ---- CCSDS(256,128) follow-up (RESULTS/ccsds_S1_followup)
FU = os.path.join(R, "ccsds_S1_followup")
FUF = json.load(open(os.path.join(FU, "fer_summary.json")))
FUO = json.load(open(os.path.join(FU, "offline.json")))
FUR = json.load(open(os.path.join(FU, "refit.json")))
S256 = CSN["CCSDS256"]
fu = {"fer": {c: {str(s_): [round(x["fer"], 10), x["fe"], round(x["eff"], 2)] for s_, x in zip(S256, FUF[c])} for c in FUF}}
for x, y in [("F", "C"), ("G", "C"), ("F", "A"), ("G", "A")]:
    fu[f"{x}/{y}"] = [ratio((a["fer"], a["fe"]), (b["fer"], b["fe"])) for a, b in zip(FUF[x], FUF[y])]
    fu[f"eff {x}/{y}"] = [round(a["eff"] / b["eff"], 2) for a, b in zip(FUF[x], FUF[y])]
fu["first_prune_offline"] = {}
for dn in ["fpw1024_snr3", "fpw1024_snr3.5"]:
    res = FUO["dumps"][dn]["res"]["F"]
    fu["first_prune_offline"][dn] = {F: {"events": res[F]["events"], "absent": res[F]["absent"],
                                         **{k: [res[F]["scores"][k]["lost"], round(res[F]["scores"][k].get("auc") or float("nan"), 3)]
                                            for k in ["unsat_checks", "S1"] if k in res[F]["scores"]}}
                                     for F in ["64", "128", "1024"] if F in res}
fu["refit_ratio"] = {k: round(v["ratio"], 3) for k, v in FUR["clogit_w"]["S1form"].items()}
fu["refit_summary"] = FUR["summary"]
NUM["ccsds_followup"] = fu
# ---- EC with S1-ranked exploration pruning (RESULTS/ec_prune_score; reference rows = RESULTS/ec_split 0007-0009)
import glob  # noqa: E402
ECP = {}
for d in sorted(glob.glob(os.path.join(R, "ec_prune_score", "00*"))) + sorted(glob.glob(os.path.join(R, "ec_split", "000[789]_*"))):
    j = json.load(open(os.path.join(d, "result.json")))
    v = "ref" if ("ec_split" in d or "_ec_ref_" in d) else os.path.basename(d).split("_H_ec_")[1].split("_sg")[0]
    ECP[f"{v}|{j['snr']}"] = {"fer": j["fer"], "fe": j["errors"], "effort": round(j["average_beam_search_effort"], 2),
                              "latency": round(j["average_beam_search_latency"], 2)}
for k in list(ECP):
    v, s_ = k.split("|")
    r = ECP[f"ref|{s_}"]
    ECP[k]["x_ref"] = ratio((ECP[k]["fer"], ECP[k]["fe"]), (r["fer"], r["fe"]))
    ECP[k]["eff_x_ref"] = round(ECP[k]["effort"] / r["effort"], 2)
    o = OSD[float(s_)]
    ECP[k]["x_osd4"] = ratio((ECP[k]["fer"], ECP[k]["fe"]), (o[0], o[1]))
    b = fer_pts("S1", 64, 128)[float(s_)]
    ECP[k]["beam_over_ec"] = ratio((b["fer"], b["errors"]), (ECP[k]["fer"], ECP[k]["fe"]))
    ECP[k]["eff_ec_over_beam"] = round(ECP[k]["effort"] / b["effort"], 2)
NUM["ec_prune_score"] = ECP
json.dump(NUM, open(os.path.join(HERE, "numbers.json"), "w"), indent=1)
print(json.dumps(rat, indent=1))
print(json.dumps(NUM["auc_vs_F_3dB"]))
print(json.dumps(NUM["auc_ranges"]))
print(json.dumps(NUM["weight_scan"]["3.0"]))
print(json.dumps(NUM["qbeam"]["ratio_qb_unsat"]))
print(json.dumps(NUM["qbeam"]["ratio_qb_S1"]))
print(json.dumps(NUM["qbeam"]["auc_F64_bw64"]), json.dumps(NUM["qbeam"]["auc_ranges_all_cells"]))
for code in ["CCSDS128", "CCSDS256"]:
    print(code, {k: v for k, v in NUM["ccsds"][code].items() if "/" in k or "first" in k})
print(NUM["ccsds"]["E/tc1"])
