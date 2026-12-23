# pylint: disable=invalid-name
"""Builds the ISIT tables (beam-search BP decoding of short LDPC codes) from RESULTS/*.json -- no hand-typed numbers.

  table_rules.tex       Table I: leave-one-out ablation of the split / prune / stop rules (5G (132,66), 3.0 / 4.0 dB)
  table_complexity.tex  Table II: split fraction, effort, latency and peak-decoder statistics of the headline beam
                        (5G, 2.0-4.5 dB) + NMSA-155 / gated aSCED-48 comparators + the T = 155 worst case
  table_numbers.json    every number of both tables (and the text numbers: state-VN split share, v03 ratio) with
                        its source file

Usage (from the root of the beam_search worktree):
  .venv-isit/bin/python docs/isit/tables/make_isit_tables.py [--collect]
--collect first reruns sweeps/isit_abl_collect.py (refreshes RESULTS/isit_ablation/summary.json from the raw task
outputs). Missing ablation tasks (still running) become \\isittabpending cells; nothing is estimated.

Sources (paths relative to the worktree root):
  Table I  RESULTS/isit_ablation/summary.json (job isit_abl 607703; built by sweeps/isit_abl_collect.py from
           RESULTS/isit_ablation/raw/<row>_<tag>_snr<snr>/result.json, manifest sweeps/isit_abl_manifest.csv);
           alpha = 1 row (v13_alpha1, review 1 task 3): RESULTS/isit_abl_alpha1_tableI/raw/000{1,2}_*/result.json
           (job 619718, manifest sweeps/isit_abl_alpha1_tableI_manifest.csv, same seeds as v00, pm_ch 2 -> 1)
           AUC: RESULTS/prune_scores/offline_pooled.json (dumps.dump_fpw1024_snr3.scores.<score>.F128_bw64) and
           RESULTS/prune_qbeam/offline_new.json (qbeam, same dump, same key)
  Table II RESULTS/beam_cap/summary.json (H|c|snr: mean effort + scored candidates, rows 0009-0012, T 1000),
           RESULTS/latency_dist/summary.json (beam_full_T155: exact T = 155 latency from the [CAP] round histograms),
           RESULTS/split_stats/raw/H.json (per-frame histograms, job 598254, T 1000) + summary.json (bax: max),
           RESULTS/isit_extension/raw/0007, 0010_H_headline_*/result.json (2.0 / 2.5 dB, T 155, job 607704),
           RESULTS/isit_baselines/bp155/5g_bg2_z11_snr*.json (caps.155; job 607672),
           RESULTS/isit_baselines/gasced/asced48_fp/snr*.json gate8 (job 607673) + gasced_rerun35 (3.5 dB, pooled
           frame-weighted as in docs/isit/figures/make_isit_figure_data.py)

ISIT revision (2026-12-18, docs/isit/revision/REVISION_RESULTS.md):
  Table I  effort units: one unit per scored candidate only for the Bethe-based scores (S1 = manuscript S2, Bethe only =
           S0); the #unsat / qbeam / channel LLR / SCL PM rows use BP iterations only (NO_SCORING_UNIT).
           Paired re-runs on common frames (headline vs tc8 at 3.0 dB, vs state VNs excluded at 4.0 dB; T 105 vs T 155):
           RESULTS/isit_revision/beam/summary.json pairs (jobs 617202/617203) -> footnote + table_numbers.json.
  Table II beam 3.0-4.5 dB: RESULTS/isit_revision/beam/summary.json points['B256@<snr>'] (T 155, decode_batch, exact
           per-frame histograms incl. S1 scoring, scored candidates per prune step); 2.0 / 2.5 dB unchanged (extension).
           aSCED-48: 5-it. gate, fixed counter: RESULTS/isit_revision/gasced5/asced48_fp/snr*.json (job 617182).
           The pre-revision Table II sources (beam_cap / split_stats / latency_dist / gasced gate8) are still read and
           kept in table_numbers.json (table_II_pre_revision) for comparison.
"""
import argparse
import ast
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
R = ROOT / "RESULTS"
NUM = {}  # everything that goes into a table / the text, with sources


def rel(p):
    return str(Path(p).resolve().relative_to(ROOT))


def load(p):
    return json.load(open(p))


def lit(v):
    """Some runner outputs store dicts / lists as Python repr strings."""
    return ast.literal_eval(v) if isinstance(v, str) and v[:1] in "[{" else v


def tex_sci(x, d=2):
    e = int(math.floor(math.log10(abs(x))))
    m = x / 10 ** e
    if round(m, d) >= 10:
        m, e = m / 10, e + 1
    return f"${m:.{d}f}{{\\cdot}}10^{{{e}}}$"


def sig3(x):
    """~3 significant digits, no exponent (effort / latency values 1 ... 1e5)."""
    if x >= 1000:
        return f"{x:,.0f}".replace(",", "\\,")
    if x >= 100:
        return f"{x:.0f}"
    if x >= 10:
        return f"{x:.1f}"
    return f"{x:.2f}"


def intc(x):
    return f"{int(round(x)):,}".replace(",", "\\,")


# ======================================================================================================== Table I
ABL_SNRS = (3.0, 4.0)
# (variant, group, label in the table, AUC score key or None)
ROWS_I = [
    ("v00_headline", None, r"Headline ($B{=}256$)", "S1"),
    ("v01_split_minabs", "split", r"least reliable (min$|L|$)", None),
    ("v12_split_ye", "split", r"Ye et al.\ (min$|\sum_t L(t)|$)", None),
    ("v02_no_state_split", "split", r"state VNs excluded", None),
    ("v04_score_unsat", "score", r"\#unsat.\ checks", "unsat_checks"),
    ("v05_score_qbeam", "score", r"qbeam (Ye et al.)", "qbeam"),
    ("v06_score_channel_llr", "score", r"channel LLR", "channel_llr"),
    ("v07_score_pm_tot", "score", r"SCL path metric", "pm_tot"),
    ("v13_alpha1", "score", r"Bethe $+\,1\,$PM$_\mathrm{ch}$ ($\alpha{=}1$)", "S_alpha1"),
    ("v08_score_bethe_msg", "score", r"Bethe only (no PM$_\mathrm{ch}$)", "bethe_msg"),
    ("v09_stop_tc1", "stop", r"first codeword", None),
    ("v10_stop_tc8", "stop", r"8 distinct codewords", None),
]
GROUP_HDR = {
    "split": r"\textit{Split rule} (headline: VN in most unsat.\ checks, all VNs)",
    "score": r"\textit{Prune score} (headline: S1 $=$ Bethe $+\,2\,$PM$_\mathrm{ch}$)",
    "stop": r"\textit{Stop rule} (headline: accept $D\le 5L_c$, else $K{=}5$)",
}
AUC_SRC = {"S1": "offline_pooled:bethe_msg+2pm_ch", "unsat_checks": "offline_pooled:unsat_checks",
           "channel_llr": "offline_pooled:channel_llr", "pm_tot": "offline_pooled:pm_tot",
           "bethe_msg": "offline_pooled:bethe_msg", "qbeam": "offline_new:qbeam",
           "S_alpha1": "offline_pooled:bethe_msg+pm_ch"}
AUC_KEY = "F128_bw64"  # first prune of a W0 = 128 decoder (256 candidates), as in the ablation
# ISIT revision: these prune scores get NO scoring unit (only the Bethe-based S1 / Bethe-only scores do); their effort
# ratio = BP iterations / headline effort incl. scoring
NO_SCORING_UNIT = {"v04_score_unsat", "v05_score_qbeam", "v06_score_channel_llr", "v07_score_pm_tot"}
REV_BEAM = R / "isit_revision/beam/summary.json"
# ISIT review 1, task 3: the alpha = 1 row (Bethe + 1 PM_ch) ran after the ablation job, same seeds / config as the
# v00 rows except pm_ch 2 -> 1 (job 619718, sweeps/isit_abl_alpha1_tableI_manifest.csv)
ALPHA1_RAW = R / "isit_abl_alpha1_tableI/raw"
ALPHA1_MANIFEST = Path(__file__).resolve().parents[3] / "sweeps/isit_abl_alpha1_tableI_manifest.csv"
REV_JOBS = "jobs 617202/617203 (sweeps/isit_rev_beam_run.py, decode_batch, stream role 5, T 155)"


def auc_values():
    pooled = load(R / "prune_scores/offline_pooled.json")["dumps"]["dump_fpw1024_snr3"]["scores"]
    new = load(R / "prune_qbeam/offline_new.json")["dump_fpw1024_snr3"]["scores"]
    out = {}
    for k, src in AUC_SRC.items():
        f, sc = src.split(":")
        base = pooled if f == "offline_pooled" else new
        d = base[sc][AUC_KEY]
        out[k] = dict(auc=d["auc"], events=d["events"], lost=d["lost"], auc_F64=base[sc]["F64_bw64"]["auc"],
                      lost_F64=base[sc]["F64_bw64"]["lost"], events_F64=base[sc]["F64_bw64"]["events"],
                      source=("RESULTS/prune_scores/offline_pooled.json dumps" if f == "offline_pooled"
                              else "RESULTS/prune_qbeam/offline_new.json")
                      + f".dump_fpw1024_snr3.scores.{sc}.{AUC_KEY}")
    s1_new = new["S1"][AUC_KEY]["auc"]  # consistency: S1 in both files
    assert abs(s1_new - out["S1"]["auc"]) < 1e-9, (s1_new, out["S1"]["auc"])
    return out


def ratio(a, fa, b, fb):
    r = a / b
    return r, r * math.sqrt(1 / fa + 1 / fb)


def state_split_share():
    """Fraction of split operations on the 22 punctured state VNs (vn_type 1)."""
    out = {}
    abl = load(R / "isit_ablation/summary.json")
    for t in abl["tasks"]:
        if t["variant"] not in ("v00_headline", "v01_split_minabs"):
            continue
        p = R / "isit_ablation/raw" / t["task"] / "result.json"
        r = load(p)
        sv = r["split_counts_by_vn_type"]
        cs = r["oracle"]["consistent_splits_by_vn_type"]
        out[f"{t['variant']}|{t['snr']:g}"] = dict(
            share_all_split_ops=sv[1] / sum(sv), split_ops_by_vn_type=sv,
            share_consistent_path_splits=cs[1] / sum(cs), consistent_splits_by_vn_type=cs,
            vn_type_names=r["oracle"]["vn_type_names"], T=r["max_iterations"], source=rel(p)
            + " split_counts_by_vn_type, oracle.consistent_splits_by_vn_type")
    ss = load(R / "split_stats/summary.json")["cap"]["H_c (W0 128, B 256)"]
    for x in ss:
        sv = x["split_ops_by_vn_type"]
        out[f"CAP_headline_T1000|{x['snr']:g}"] = dict(
            share_all_split_ops=sv[1] / sum(sv), split_ops_by_vn_type=sv, T=1000,
            source=f"RESULTS/split_stats/summary.json cap['H_c (W0 128, B 256)'] row {x['row']} (= RESULTS/beam_cap/"
                   f"{x['row']}/result.json oracle.all_splits_by_vn_type)")
    return out


def table_rules():
    abl = load(R / "isit_ablation/summary.json")
    tasks = {(t["variant"], t["snr"]): t for t in abl["tasks"]}
    missing = {(m["variant"], m["snr"]) for m in abl["missing"]}
    sys.path.insert(0, str(ALPHA1_MANIFEST.parent))
    from isit_abl_collect import load_dir  # noqa: E402
    a1, a1_missing = load_dir(ALPHA1_RAW, ALPHA1_MANIFEST)
    raw_dir = {k: "RESULTS/isit_ablation/raw" for k in tasks}
    for t in a1:
        tasks[(t["variant"], t["snr"])] = t
        raw_dir[(t["variant"], t["snr"])] = "RESULTS/isit_abl_alpha1_tableI/raw"
    missing |= {(m["variant"], m["snr"]) for m in a1_missing}
    auc = auc_values()
    NUM["table_I"] = dict(source="RESULTS/isit_ablation/summary.json (job 607703); row v13_alpha1: "
                                 "RESULTS/isit_abl_alpha1_tableI/raw (job 619718)",
                          missing=sorted(f"{v} {s:g} dB" for v, s in missing),
                          auc_config=f"offline replay, 3.0 dB, {AUC_KEY}", rows={})
    head = {s: tasks[("v00_headline", s)] for s in ABL_SNRS}
    L, pend, cur_group = [], [], None
    for var, grp, label, auc_key in ROWS_I:
        if grp != cur_group or var == "v00_headline":
            L.append(r"\midrule")
            if grp:
                L.append(rf"\multicolumn{{6}}{{@{{}}l}}{{{GROUP_HDR[grp]}}}\\")
            cur_group = grp
        rowd, fer_cells, eff_cells = {}, [], []
        for s in ABL_SNRS:
            t = tasks.get((var, s))
            if t is None:
                assert (var, s) in missing, (var, s)
                fer_cells.append(r"\isittabpending")
                eff_cells.append(r"\isittabpending")
                rowd[f"{s:g}"] = dict(status="pending (task missing from summary.json)")
                pend.append(f"{var} {s:g} dB")
                continue
            assert t["fe"] >= 300, (var, s, t["fe"])  # caption says ">= 300 frame errors per cell"
            h = head[s]
            d = dict(fer=t["fer"], fe=t["fe"], trials=t["trials"], effort=t["effort"], scored=t["scored"],
                     effort_incl=t["effort_incl"], peak_max=t["peak_max"], T=t["T"], seed=t["seed"],
                     latency_mean=t["latency"], latency_p99=t["latency_p99"], latency_max=t["latency_max"],
                     task=f"{raw_dir[(var, s)]}/{t['task']}/result.json", flag=t["flag"])
            if var == "v00_headline":
                fer_cells.append(tex_sci(t["fer"]))
                eff_cells.append(sig3(t["effort_incl"]))
            else:
                r, sg = ratio(t["fer"], t["fe"], h["fer"], h["fe"])
                own = t["effort"] if var in NO_SCORING_UNIT else t["effort_incl"]
                er = own / h["effort_incl"]
                d.update(effort_incl_ratio_with_all_scoring_units=t["effort_incl"] / h["effort_incl"],
                         effort_counted=("BP only (no scoring unit)" if var in NO_SCORING_UNIT else "BP + 1 per scored candidate"))
                insig = abs(r - 1) < 2 * sg
                d.update(fer_ratio=r, sigma=sg, z=(r - 1) / sg, insignificant_2sigma=insig, effort_incl_ratio=er)
                txt = (f"${r:.2f}\\,{{\\scriptstyle\\pm{sg:.2f}}}$" if r < 9.995 else f"${r:.1f}\\,{{\\scriptstyle\\pm{sg:.1f}}}$")
                txt = txt.replace("pm0.", "pm.")
                fer_cells.append(rf"\isittabns{{{txt}}}" if insig else txt)
                eff_cells.append(f"{er:.2f}" if er < 9.995 else f"{er:.1f}")
            rowd[f"{s:g}"] = d
        a = auc.get(auc_key) if auc_key else None
        if a:
            rowd["auc"] = a
        NUM["table_I"]["rows"][var] = rowd
        ind = "" if var == "v00_headline" else r"\quad "
        L.append(f"{ind}{label} & " + " & ".join(fer_cells + eff_cells) + f" & {a['auc']:.3f}\\\\" if a else
                 f"{ind}{label} & " + " & ".join(fer_cells + eff_cells) + " & --\\\\")
    # v03 (not a row, D7) and the state-VN share: numbers for the text
    v03 = {}
    for s in ABL_SNRS:
        t = tasks.get(("v03_prune_split_time", s))
        if t:
            r, sg = ratio(t["fer"], t["fe"], head[s]["fer"], head[s]["fe"])
            v03[f"{s:g}"] = dict(fer=t["fer"], fe=t["fe"], fer_ratio=r, sigma=sg,
                                 effort_incl_ratio=t["effort_incl"] / head[s]["effort_incl"], peak_max=t["peak_max"],
                                 task=f"RESULTS/isit_ablation/raw/{t['task']}/result.json")
    NUM["text_v03_prune_before_bp"] = v03
    NUM["text_state_vn_split_share"] = state_split_share()
    NUM["table_I"]["pending"] = pend
    paired = paired_rows()
    NUM["table_I_paired"] = paired
    pst, ptc = paired["v02_nostate@4"], paired["v10_tc8@3"]

    def pfmt(p, lab):
        return (rf"{lab}: {p['fe_variant']} vs {p['fe_headline']} FE on {tex_sci(p['frames'], 1)} common frames "
                rf"(only variant / only headline wrong {p['only_variant']} / {p['only_headline']}), ratio "
                rf"{p['ratio']:.2f} [{p['ci95'][0]:.2f}, {p['ci95'][1]:.2f}], McNemar $p={p_tex(p['mcnemar_p'])}$")
    paired_note = (r"Paired re-runs (common frames; exact conditional 95\,\% CI): " + pfmt(pst, r"state VNs excluded, 4.0\,dB")
                   + "; " + pfmt(ptc, r"8 distinct codewords, 3.0\,dB") + ".")

    body = "\n".join(L)
    tex = rf"""% Table I (ISIT beam search): leave-one-out ablation of the split / prune / stop rules, 5G NR (132,66).
% GENERATED by docs/isit/tables/make_isit_tables.py from RESULTS/isit_ablation/summary.json (job 607703),
% RESULTS/isit_abl_alpha1_tableI/raw (alpha = 1 row, job 619718) and the offline AUC files (see TABLES.md)
% -- do not edit by hand. Needs booktabs + xcolor.
% \isittabpending = cell of a task that has not finished (draft: red "pending"; \isittabdraftfalse -> "--").
% \isittabns = FER ratio within 2 sigma of 1 (grey).
\providecommand{{\isittabns}}[1]{{\textcolor{{black!45}}{{#1}}}}
\ifdefined\ifisittabdraft\else\newif\ifisittabdraft\isittabdrafttrue\fi
\providecommand{{\isittabpending}}{{\ifisittabdraft\textcolor{{red}}{{\textit{{pending}}}}\else--\fi}}
\begin{{table}}[t]
\caption{{Rule ablation on the 5G NR (132,66) code. Each row changes one rule of the headline decoder
($W{{=}}64$, $W_0{{=}}128$, i.e., $B{{=}}256$; $T{{=}}155$) and is simulated on the same noise.
Headline row: FER and effort (BP iterations per frame incl.\ one per S1-scored candidate); other rows:
ratios to the headline; FER ratio $\pm1\sigma$ (Poisson, unpaired, hence conservative), grey if within $2\sigma$
of~1; $\ge 300$ frame errors per cell. Effort: one extra unit per evaluation of S1, its $\alpha{{=}}1$ variant, or the
Bethe-only score; the other scores add none. AUC: offline ranking quality of the transmitted path among the 256
candidates of the first prune (3.0\,dB, separate frames).}}
\label{{tab:rules}}
\centering\footnotesize
\setlength{{\tabcolsep}}{{2.6pt}}
\begin{{tabular}}{{@{{}}l cc cc c@{{}}}}
\toprule
 & \multicolumn{{2}}{{c}}{{FER ratio}} & \multicolumn{{2}}{{c}}{{Effort ratio}} & \\
\cmidrule(lr){{2-3}}\cmidrule(lr){{4-5}}
Rule & 3.0\,dB & 4.0\,dB & 3.0\,dB & 4.0\,dB & AUC \\
{body}
\bottomrule
\end{{tabular}}

\vspace{{2pt}}
\parbox{{\columnwidth}}{{\scriptsize {paired_note}}}
\end{{table}}
"""
    (HERE / "table_rules.tex").write_text(tex)
    return pend


def p_tex(p):
    if p >= 0.01:
        return f"{p:.2f}"
    if p >= 0.001:
        return f"{p:.3f}"
    e = int(math.floor(math.log10(p)))
    return f"{p / 10 ** e:.0f}{{\\cdot}}10^{{{e}}}"


def paired_rows():
    """Table I paired re-runs + T 105 vs T 155 (RESULTS/isit_revision/beam/summary.json pairs), as variant / headline
    (the collector stores A / B with A = headline for the Table I pairs; inverted here, CI bounds inverted)."""
    out = {}
    for p in load(REV_BEAM)["pairs"]:
        key = f"{p['B'] if p['A'] == 'B256' else p['A']}@{p['snr']:g}"
        if p["A"] == "B256":  # Table I pairs: variant = B
            d = dict(fe_variant=p["fe_B"], fe_headline=p["fe_A"], only_variant=p["only_B_wrong"], only_headline=p["only_A_wrong"],
                     both=p["both_wrong"], ratio=1 / p["ratio"], ci95=[1 / p["ci95"][1], 1 / p["ci95"][0]],
                     effort_bp_variant=p["effort_B"], effort_bp_headline=p["effort_A"], effort_incl_variant=p["effort_incl_B"],
                     effort_incl_headline=p["effort_incl_A"])
        else:  # T105 (A) vs T155 (B)
            d = dict(fe_variant=p["fe_A"], fe_headline=p["fe_B"], only_variant=p["only_A_wrong"], only_headline=p["only_B_wrong"],
                     both=p["both_wrong"], ratio=p["ratio"], ci95=p["ci95"], effort_bp_variant=p["effort_A"],
                     effort_bp_headline=p["effort_B"], effort_incl_variant=p["effort_incl_A"], effort_incl_headline=p["effort_incl_B"])
        d.update(label=p["label"], snr=p["snr"], frames=p["frames"], mcnemar_p=p["mcnemar_p"],
                 fer_variant=d["fe_variant"] / p["frames"], fer_headline=d["fe_headline"] / p["frames"],
                 effort_incl_ratio=d["effort_incl_variant"] / d["effort_incl_headline"],
                 source=f"RESULTS/isit_revision/beam/summary.json pairs[{p['label']!r}, {p['snr']:g} dB] ({REV_JOBS})",
                 ci_note="exact conditional 95% CI (Clopper-Pearson on the discordant split, both-wrong count fixed)")
        out[key] = d
    return out


# ======================================================================================================= Table II
SNRS_II = (2.0, 2.5, 3.0, 3.5, 4.0, 4.5)
CHUNK, T155, W, W0 = 5, 155, 64, 128
QS = (0.5, 0.9, 0.99, 0.999)


def pct_hist(h, qs=QS):
    """smallest v with P(X <= v) >= q (as sweeps/splitstats_collect.py) + max"""
    h = np.asarray(h, dtype=np.float64)
    c = np.cumsum(h) / h.sum()
    return [int(np.searchsorted(c, q - 1e-12)) for q in qs] + [int(np.nonzero(h)[0].max())]


def worst_case(T=T155):
    """Every path survives and nothing freezes: chunk k runs min(2^(k-1), 2 W0) paths until the first prune, then
    2W per chunk. Returns (BP iterations, latency, peak decoders, S1 evaluations if a prune follows every chunk from
    the first prune on -- an upper bound). Handoff 6.5: 5 (511 + 22 128) = 16,635 at T = 155. The decoder stops
    when the budget T is used up, before the (after-chunk) prune: no prune after the last chunk (lib
    Beam_Search_Decoder::decode, 'budget exhausted' break precedes prune_stage), so S1 <= 256 + 21 128 = 2,944."""
    P, eff, peak, pruned, scored = 1, 0, 0, False, 0
    n_chunks = T // CHUNK
    for k in range(n_chunks):
        eff += CHUNK * P
        peak = max(peak, P)
        if k == n_chunks - 1:
            break  # budget exhausted: no prune, no split
        if P > (W if pruned else W0):
            scored += P
            P, pruned = W, True
        P *= 2
    return eff, T, peak, scored


def beam_rows():
    out = {}
    cap = load(R / "beam_cap/summary.json")["beam_cap"]
    lat = {x["snr"]: x for x in load(R / "latency_dist/summary.json")["beam_full_T155"] if x["code"] == "5G"}
    ssraw = load(R / "split_stats/raw/H.json")
    ssum = load(R / "split_stats/summary.json")
    for s in (3.0, 3.5, 4.0, 4.5):
        c, lt = cap[f"H|c|{s:.1f}"], lat[s]
        p = ssraw["points"][f"{s:.1f}"]
        tally, hist = lit(p["tally"]), lit(p["hist"])
        eff = pct_hist(hist["eff_all"])
        latss = pct_hist(hist["lat_all"])
        pk = np.asarray(hist["peak_s"], dtype=np.float64)
        pk_all = pk.copy()
        pk_all[1] += tally["frames"] - tally["split"]  # frames that never split run one decoder
        bax = ssum["bax"][f"{s:.1f}"]
        assert latss[-1] <= T155 and bax["latency_pct_split"][-1] <= T155, \
            "a sampled frame ran past T = 155: its effort would change at T = 155"
        out[s] = dict(
            split_frac=lt["frac_split"], effort=c["effort"], scored=c["scored"], effort_incl=c["effort_incl"],
            effort_p999=eff[3], effort_max=max(eff[-1], bax["effort_pct_split"][-1]), effort_max_ss=eff[-1],
            effort_max_bax=bax["effort_pct_split"][-1],
            lat_mean=lt["all"]["mean"], lat_p99=lt["all"]["p99"], lat_p999=lt["all"]["p99.9"], lat_max=lt["all"]["max"],
            frames_at_T_succ_err=lt["frames_at_T_success_error"], frames_R_gt_30_at_T1000=lt["frames_R_gt_30_at_T1000"],
            peak_p99=pct_hist(pk_all)[2], peak_p999=pct_hist(pk_all)[3], peak_p99_split_frames=pct_hist(pk)[2],
            peak_max=c["peak_max"], frames_cap=c["trials"], frames_ss=tally["frames"], frames_bax=bax["frames"],
            ss_latency_max=latss[-1], bax_latency_max=bax["latency_pct_split"][-1],
            src=dict(split_frac_latency=f"RESULTS/latency_dist/summary.json beam_full_T155 {lt['source']} (exact: "
                                        "T 1000 round histogram truncated at 30 rounds)",
                     effort_mean=f"RESULTS/beam_cap/summary.json beam_cap['H|c|{s:.1f}'] (RESULTS/beam_cap/{c['task']}"
                                 "/result.json, T 1000)",
                     effort_p999_peak=f"RESULTS/split_stats/raw/H.json points['{s:.1f}'] hist eff_all / peak_s "
                                      f"(job {ssraw['info'].get('slurm_job')}, seed {ssraw['info'].get('seed')}, T 1000)",
                     effort_max="max of [SS] RESULTS/split_stats/raw/H.json eff_all and [BAX] "
                                f"RESULTS/split_stats/summary.json bax['{s:.1f}'].effort_pct_split[-1]"))
    for s, row in ((2.0, "0007"), (2.5, "0010")):
        d = next((R / "isit_extension/raw").glob(f"{row}_H_headline_*"))
        r = load(d / "result.json")
        ps, t, ld = r["oracle"]["prune_stats"], r["trials"], r["latency_dist"]
        sc = (sum(ps["scored_candidates_post_sum"].values()) + sum(ps["scored_candidates_pre_sum"].values())) / t
        assert abs(float(r["snr"]) - s) < 1e-9 and int(r["max_iterations"]) == T155
        out[s] = dict(split_frac=1 - ld["hist"]["5"] / t, effort=r["average_beam_search_effort"], scored=sc,
                      effort_incl=r["average_beam_search_effort"] + sc, effort_p999=None, effort_max=None,
                      lat_mean=ld["mean"], lat_p99=ld["p99"], lat_p999=ld["p999"], lat_max=ld["max"],
                      frames_at_T_succ_err=[ld["frames_at_budget"]["success"], ld["frames_at_budget"]["error"]],
                      peak_p99=None, peak_max=ps["peak_active_paths_max"], frames=t, fer=r["fer"], fe=r["errors"],
                      src=dict(all=f"{rel(d)}/result.json (T 155; latency_dist, average_beam_search_effort, "
                                   "oracle.prune_stats.scored_candidates_*; job 607704)"))
    return out


def beam_rows_rev(pre):
    """ISIT revision: 3.0-4.5 dB from the T 155 decode_batch runs (B256 points); 2.0 / 2.5 dB = the pre-revision
    (extension, T 155) cells."""
    pts = load(REV_BEAM)["points"]
    out = {}
    for s in SNRS_II:
        p = pts.get(f"B256@{s:g}")
        if p is None:
            b = dict(pre[s])
            b.update(effort_bp=b["effort"], effort_p99=None, peak_max=b.get("peak_max"), cand_first=None, cand_later=None,
                     frac_pruned=None)
            out[s] = b
            continue
        steps = p["per_step"]
        later = [(v["frames"], v["cand_mean"]) for k, v in steps.items() if int(k) >= 2]
        assert p["peak_max"] == 256 and p["latency_max"] <= T155
        out[s] = dict(split_frac=p["split_fraction"], effort_bp=p["effort_mean"], effort=p["effort_mean"],
                      effort_incl=p["effort_incl_mean"], scored=p["scored_per_frame"],
                      effort_p99=p["effort_pct"]["p99"], effort_p999=p["effort_pct"]["p99.9"], effort_max=p["effort_pct"]["max"],
                      effort_incl_p99=p["effort_incl_pct"]["p99"], effort_incl_p999=p["effort_incl_pct"]["p99.9"],
                      effort_incl_max=p["effort_incl_pct"]["max"],
                      peak_mean=p["peak_pct"]["mean"], peak_p99=p["peak_pct"]["p99"], peak_p999=p["peak_pct"]["p99.9"],
                      peak_max=p["peak_max"], latency_max=p["latency_max"],
                      frac_pruned=steps["1"]["frac_of_frames"], cand_first=steps["1"]["cand_mean"], cand_first_max=steps["1"]["cand_max"],
                      cand_later=sum(f * c for f, c in later) / sum(f for f, _ in later),
                      cand_per_step={k: dict(frames=v["frames"], mean=v["cand_mean"], max=v["cand_max"]) for k, v in steps.items()},
                      frames=p["frames"], fe=p["fe"], fer=p["fer"],
                      src=f"RESULTS/isit_revision/beam/summary.json points['B256@{s:g}'] ({REV_JOBS})")
    return out


def asced5_rows():
    """aSCED-48 behind the 5-it. gate (BP cap 5, stops at the gate), fixed counter (job 617182)."""
    out = {}
    for s in SNRS_II:
        p = R / f"isit_revision/gasced5/asced48_fp/snr{s:.1f}.json"
        d = load(p)
        assert d["gate_it"] == 5 and d["stop"] == "target", p
        out[s] = dict(effort=d["mean_effort"], effort_bp=d["mean_effort_bp"], effort_ens=d["mean_effort_ens"], p_gate=d["p_gate"],
                      p999=d["total_effort_pct"]["99.9"], max=d["total_effort_pct"]["100"], frames=d["frames"],
                      fe=d["frame_errors"], fer=d["fer"], source=rel(p) + f" (job {d['slurm_job']})")
    return out


def bp_rows():
    out = {}
    for s in SNRS_II:
        p = R / f"isit_baselines/bp155/5g_bg2_z11_snr{s:.2f}.json"
        c = {k: lit(v) for k, v in load(p)["caps"]["155"].items()}
        hist = np.asarray(c["hist"])
        out[s] = dict(mean=float(c["mean_iters"]), p99=c["iters_pct"]["99"], p999=c["iters_pct"]["99.9"],
                      max=int(np.nonzero(hist)[0].max()), frames=int(c["frames"]), fe=int(c["fe"]),
                      source=f"{rel(p)} caps.155 (mean_iters, iters_pct, hist)")
    return out


def asced_rows():
    out = {}
    for s in SNRS_II:
        p = R / f"isit_baselines/gasced/asced48_fp/snr{s:.1f}.json"
        d = load(p)
        g = lit(d["gate8"])
        F, eff, srcs = int(d["frames"]), g["effort"] * int(d["frames"]), [rel(p)]
        p2 = R / f"isit_baselines/gasced_rerun35/asced48_fp/snr{s:.1f}.json"
        if p2.exists():  # pooled frame-weighted, as Fig. 2 (make_isit_figure_data.py gated_curve)
            d2 = load(p2)
            g2 = lit(d2["gate8"])
            F2 = int(d2["frames"])
            eff += g2["effort"] * F2
            F += F2
            srcs.append(rel(p2) + " (pooled)")
        out[s] = dict(effort=eff / F, frames=F, p999_primary_run=g["total_effort_pct"]["99.9"],
                      max_primary_run=g["total_effort_pct"]["100"], source=" + ".join(x + " gate8" for x in srcs))
    return out


def table_complexity():
    pre, bp, asc8 = beam_rows(), bp_rows(), asced_rows()
    beam, asc = beam_rows_rev(pre), asced5_rows()
    wc_eff, wc_lat, wc_peak, wc_scored = worst_case()
    assert (wc_eff, wc_lat, wc_peak) == (16635, 155, 256), (wc_eff, wc_lat, wc_peak)
    asced_wc_eff, asced_wc_lat = 5 + 48 * 32, 5 + 32
    B = [beam[s] for s in SNRS_II]
    ov = [b["scored"] / b["effort"] for b in B]
    NUM["table_II"] = dict(beam={f"{k:g}": v for k, v in beam.items()}, nmsa155={f"{k:g}": v for k, v in bp.items()},
                           asced48_gate5={f"{k:g}": v for k, v in asc.items()},
                           scoring_overhead_pct={f"{s:g}": 100 * o for s, o in zip(SNRS_II, ov)},
                           worst_case_beam_T155=dict(effort=wc_eff, latency=wc_lat, peak=wc_peak,
                                                     s1_evaluations_upper_bound=wc_scored,
                                                     source="make_isit_tables.py worst_case() (= handoff 6.5)"),
                           worst_case_asced48_gate5=dict(effort=asced_wc_eff, latency_full_parallel=asced_wc_lat,
                                                         note="5 gate it. (BP stops at the gate) + 48 members x 32 it.; latency 5 + 32"))
    NUM["table_II_pre_revision"] = dict(
        note="Table II before the ISIT revision (3.0-4.5 dB from T 1000 runs [CAP]/[SS]/[BAX]; aSCED-48 8-it. gate, old counter)",
        beam={f"{k:g}": v for k, v in pre.items()}, asced48_gate8={f"{k:g}": v for k, v in asc8.items()},
        worst_case_asced48_gate8=dict(effort=8 + 48 * 32, note="8 gate it. + 48 x 32 (the old runner ran BP-32 to the end and "
                                                              "counted cap+1: measured max 1,617)"))
    lo, hi = 100 * min(ov), 100 * max(ov)
    ovtxt = f"{lo:.1f}--{hi:.1f}"
    fr = [b["frames"] for b in B[2:]]
    nfr = f"{tex_sci(min(fr), 0)}--{tex_sci(max(fr), 0)}".replace("$--$", "$--$")

    def row(label, vals, bound="", fmt=sig3):
        return f"{label} & " + " & ".join("--" if v is None else fmt(v) for v in vals) + f" & {bound}\\\\"

    pct = lambda x: f"{100 * x:.1f}"  # noqa: E731
    L = [
        r"\multicolumn{8}{@{}l}{\textit{Beam search, $B{=}256$}}\\",
        row(r"Split frames (\%)", [b["split_frac"] for b in B], "", pct),
        r"Effort & & & & & & & \\",
        row(r"\quad mean, BP only", [b["effort_bp"] for b in B]),
        row(r"\quad mean, + scoring$^\mathrm{a}$", [b["effort_incl"] for b in B]),
        row(r"\quad p99$^\mathrm{b}$", [b["effort_p99"] for b in B], "", intc),
        row(r"\quad p99.9$^\mathrm{b}$", [b["effort_p999"] for b in B], "", intc),
        row(r"\quad max$^\mathrm{b}$", [b["effort_max"] for b in B], intc(wc_eff), intc),
        row(r"Peak decoders, p99$^\mathrm{b}$", [b["peak_p99"] for b in B], intc(wc_peak), intc),
        row(r"Pruned fr.\ (\%)$^\mathrm{b}$", [b["frac_pruned"] for b in B], "", lambda x: f"{100 * x:.2g}"),
        row(r"Cand./prune: 1st$^\mathrm{b}$", [b["cand_first"] for b in B], "256", lambda x: f"{x:.0f}"),
        row(r"\quad later$^\mathrm{b}$", [b["cand_later"] for b in B], "128", lambda x: f"{x:.0f}"),
        r"\midrule",
        r"\multicolumn{8}{@{}l}{\textit{NMSA-155}}\\",
        row(r"\quad mean effort", [bp[s]["mean"] for s in SNRS_II]),
        row(r"\quad max effort", [bp[s]["max"] for s in SNRS_II], intc(155), intc),
        r"\midrule",
        r"\multicolumn{8}{@{}l}{\textit{aSCED-48, 5-it.\ gate}$^\mathrm{c}$}\\",
        row(r"\quad ensemble (\%)", [asc[s]["p_gate"] for s in SNRS_II], "", pct),
        row(r"\quad mean effort", [asc[s]["effort"] for s in SNRS_II], intc(asced_wc_eff)),
    ]
    body = "\n".join(L)
    tex = rf"""% Table II (ISIT beam search): complexity (effort, peak decoders) of the headline beam on the 5G NR (132,66) code.
% GENERATED by docs/isit/tables/make_isit_tables.py (sources: TABLES.md, table_numbers.json) -- do not edit.
% Needs booktabs.
\begin{{table}}[t]
\caption{{Complexity of the beam search on the 5G NR (132,66) code ($W{{=}}64$, $W_0{{=}}128$, $T{{=}}155$),
in BP iterations, over all frames. Last column: worst case implied by the parameters.}}
\label{{tab:complexity}}
\centering\footnotesize
\setlength{{\tabcolsep}}{{2.4pt}}
\begin{{tabular}}{{@{{}}l rrrrrr r@{{}}}}
\toprule
$E_\mathrm{{b}}/N_0$ (dB) & 2.0 & 2.5 & 3.0 & 3.5 & 4.0 & 4.5 & worst\\
\midrule
{body}
\bottomrule
\end{{tabular}}

\vspace{{2pt}}
\parbox{{\columnwidth}}{{\scriptsize
$^\mathrm{{a}}$Incl.\ one unit per S1-scored candidate (+{ovtxt}\,\%).
$^\mathrm{{b}}$BP iterations only; {nfr} frames per point (the max depends on the sample size); not recorded at 2.0
and 2.5\,dB. Peak max 256 at every $E_\mathrm{{b}}/N_0$. Pruned fr.: frames with $\ge 1$ prune; Cand./prune: mean number of S1-scored candidates per prune.
$^\mathrm{{c}}$BP stops after 5 it.; iff it has not converged, 48 decoders ($\le 32$ it.\ each) run; effort incl.\
the 5 gate iterations. The latency of the beam is at most $T{{=}}155$ BP iterations.}}
\end{{table}}
"""
    (HERE / "table_complexity.tex").write_text(tex)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--collect", action="store_true", help="rerun sweeps/isit_abl_collect.py first")
    a = ap.parse_args()
    if a.collect:
        subprocess.run([sys.executable, str(ROOT / "sweeps/isit_abl_collect.py")], check=True, cwd=ROOT,
                       stdout=subprocess.DEVNULL)
    pend = table_rules()
    table_complexity()
    json.dump(NUM, open(HERE / "table_numbers.json", "w"), indent=1, default=float)
    print("wrote table_rules.tex, table_complexity.tex, table_numbers.json; pending cells:", pend or "none")
    for k, v in NUM["text_state_vn_split_share"].items():
        print(f"  state-VN split share {k}: all split ops {100 * v['share_all_split_ops']:.1f}%"
              + (f", consistent-path splits {100 * v['share_consistent_path_splits']:.1f}%"
                 if "share_consistent_path_splits" in v else ""))


if __name__ == "__main__":
    main()
