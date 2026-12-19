# pylint: disable=invalid-name
"""Numbers for docs/isit/revision/REVISION_RESULTS.md (ISIT revision request, reporting rules) -- generated, not typed.

Reads the figure data (docs/isit/figures/data/*.dat, built by make_isit_figure_data.py) plus the aSCED-384 5-it. pilot
and writes
  REVISION_NUMBERS.json  every number below with its .dat source
  REVISION_TABLES.md     (1) required Eb/N0 at FER 1e-3 / 1e-4 / 1e-5 per curve, (2) horizontal gains of the beams vs
                         every reference, (3) equal-SNR effort and FER ratios on 5G (132,66)
Rules (request): a curve's Eb/N0 at a target FER is reported only if two neighbouring points bracket the target;
log10(FER) is interpolated linearly in dB; gain = Eb/N0(ref) - Eb/N0(proposed), computed from the unrounded values,
then rounded to 2 decimals. Interpolation intervals that use a flagged point (older gate / counter, square in the
figure) are marked "*". Effort comparisons at equal Eb/N0 only.
Run from the repo root:  .venv-qb/bin/python docs/isit/revision/make_revision_numbers.py
"""
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = ROOT / "docs/isit/figures/data"
TARGETS = (1e-3, 1e-4, 1e-5)


def dat(name):
    p = DATA / f"{name}.dat"
    if not p.exists():
        return None
    L = [l.split() for l in p.read_text().splitlines() if l.strip() and not l.startswith("#")]
    rows = [dict(zip(L[0], (float(x) for x in r))) for r in L[1:]]
    flag = set()
    fp = DATA / f"{name}_flag.dat"
    if fp.exists():
        Lf = [l.split() for l in fp.read_text().splitlines() if l.strip() and not l.startswith("#")]
        flag = {float(r[0]) for r in Lf[1:]}
    return rows, flag


def cross(rows, flag, target):
    """(Eb/N0 at target, uses a flagged point) or None if not bracketed."""
    pts = sorted((r["ebn0"], r["fer"]) for r in rows if r["fer"] > 0)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if (y0 - target) * (y1 - target) <= 0 and y0 != y1:
            l0, l1, lt = math.log10(y0), math.log10(y1), math.log10(target)
            return x0 + (lt - l0) * (x1 - x0) / (l1 - l0), (x0 in flag or x1 in flag)
    return None


CURVES = {
    "5G (132,66)": [
        ("fig5g_beam256", "Beam B 256 (proposed)", True), ("fig5g_beam64", "Beam B 64", True),
        ("fig5g_union", "Beam256 + aSCED-48 union (journal cand.)", True),
        ("fig5g_asced48g5", "aSCED-48, 5-it. gate", False), ("fig5g_asced384g5", "aSCED-384, 5-it. gate", False),
        ("fig5g_asced48g", "aSCED-48, 8-it. gate (superseded)", False), ("fig5g_asced384g", "aSCED-384, 8-it. gate (superseded)", False),
        ("fig5g_ye", "Ye et al. (as-is)", False), ("fig5g_aed11", "AED-11 (author)", False),
        ("fig5g_bp155", "NMSA-155", False), ("fig5g_osd4", "OSD-4 (own, 2.0-4.5 dB)", False)],
    "CCSDS (128,64)": [
        ("figccsds128_beam256", "Beam B 256", True), ("figccsds128_bp155", "NMSA-155", False),
        ("figccsds128_aed", "AED-16", False), ("figccsds128_ml", "ML database / OSD-4", False)],
    "CCSDS (256,128)": [
        ("figccsds256_beam256", "Beam B 256", True), ("figccsds256_beam2048", "Beam B 2048 (T 155)", True),
        ("figccsds256_ec", "EC (S1) (gate 8)", False), ("figccsds256_asced31", "aSCED-31 (author, ungated)", False),
        ("figccsds256_aed", "AED-32", False), ("figccsds256_bp155", "NMSA-155", False), ("figccsds256_osd4", "OSD-4 (not ML)", False),
        ("figccsds256_beam2048_T1000", "Beam B 2048 (T 1000, superseded)", False)],
}


def fmt_x(v):
    return "–" if v is None else f"{v[0]:.3f}{'*' if v[1] else ''}"


def main():
    out = dict(required_ebn0={}, gains={}, effort_5g={})
    md = ["# ISIT revision: generated numbers (make_revision_numbers.py) -- do not edit", "",
          "Rules: Eb/N0 at a target FER only where two neighbouring points bracket it; log10 FER linear in dB; "
          "gain = Eb/N0(reference) − Eb/N0(proposed), subtracted unrounded, then rounded to 2 decimals (positive = "
          "proposed better). `*` = the interpolation interval uses a flagged point (older gate / counter, square in the figure). "
          "`–` = not bracketed.", ""]
    for code, curves in CURVES.items():
        md += [f"## {code}", "", "### Required Eb/N0 (dB)", "", "| curve | .dat | FER 1e-3 | 1e-4 | 1e-5 |", "|---|---|---|---|---|"]
        X = {}
        for name, lab, _ in curves:
            d = dat(name)
            if d is None:
                continue
            X[name] = {t: cross(d[0], d[1], t) for t in TARGETS}
            md.append(f"| {lab} | `{name}` | " + " | ".join(fmt_x(X[name][t]) for t in TARGETS) + " |")
            out["required_ebn0"][name] = {f"{t:g}": (None if X[name][t] is None else dict(ebn0=X[name][t][0], flagged=X[name][t][1]))
                                          for t in TARGETS}
        md += ["", "### Horizontal gains (dB) of the proposed curves", "", "| proposed | vs reference | FER 1e-3 | 1e-4 | 1e-5 |",
               "|---|---|---|---|---|"]
        for pn, plab, prop in curves:
            if not prop or pn not in X:
                continue
            for rn, rlab, _ in curves:
                if rn == pn or rn not in X or (rn.endswith("T1000") and "2048" not in pn):
                    continue
                cells, g = [], {}
                for t in TARGETS:
                    a, b = X[pn][t], X[rn][t]
                    if a is None or b is None:
                        cells.append("–")
                        g[f"{t:g}"] = None
                        continue
                    val = round(b[0] - a[0], 2)
                    fl = a[1] or b[1]
                    cells.append(f"{val:+.2f}{'*' if fl else ''}")
                    g[f"{t:g}"] = dict(gain_db=val, flagged=fl)
                if any(v is not None for v in g.values()):
                    md.append(f"| {plab} | {rlab} | " + " | ".join(cells) + " |")
                    out["gains"][f"{pn} vs {rn}"] = g
        md.append("")

    # ---- equal-SNR effort / FER, 5G
    S = (2.0, 2.5, 3.0, 3.5, 4.0, 4.5)
    get = lambda name: {r["ebn0"]: r for r in dat(name)[0]}  # noqa: E731
    b256, b256e, b64, b64e, un = (get(n) for n in ("fig5g_beam256", "fig5g_beam256_effort", "fig5g_beam64", "fig5g_beam64_effort", "fig5g_union"))
    a48, a384, a48o, a384o = (get(n) for n in ("fig5g_asced48g5", "fig5g_asced384g5", "fig5g_asced48g", "fig5g_asced384g"))
    flag384 = dat("fig5g_asced384g5")[1]
    a48f, a384f = get("fig5g_asced48g8f"), get("fig5g_asced384g8f")  # [rev 12-19] 8-it. gate, fixed counter (job 617765)
    bp = get("fig5g_bp155")

    def e384(s):
        """aSCED-384 5-it.-gate mean effort: the plotted row if it is a 5-it. row, else the pilot effort (effort5_pilot)."""
        r = a384[s]
        if s in flag384:
            return r["effort5_pilot"], "pilot"
        return r["effort"], "5-it"
    md += ["## 5G (132,66): effort at equal Eb/N0 (mean BP iterations per frame)", "",
           "Beam: BP only / incl. one unit per S1-scored candidate. aSCED: incl. the initial BP (5-it. gate, BP stops at the gate, "
           "fixed counter; aSCED-384 3.0–4.5 dB job 617756, 2.0/2.5 dB pilot 617183). 8-it. columns: [rev 12-19] 8-it. gate "
           "re-run with the fixed counter (job 617765; BP stops at 8, members cap 32, iterations counted once). Union: beam + aSCED-48 (BP only / incl. scoring; 2.0/2.5 dB old aSCED counter, BP only).", "",
           "| Eb/N0 | Beam 256 BP / +scor. | Beam 64 BP / +scor. | union BP / +scor. | aSCED-48 5-it | aSCED-384 5-it | NMSA-155 | aSCED-48 8-it | aSCED-384 8-it |",
           "|---|---|---|---|---|---|---|---|---|"]
    rows = {}
    for s in S:
        e3, how = e384(s)
        ui = un[s].get("effort_incl", float("nan"))
        md.append(f"| {s:g} | {b256e[s]['effort']:.4g} / {b256e[s]['effort_incl']:.4g} | {b64e[s]['effort']:.4g} / {b64e[s]['effort_incl']:.4g} | "
                  f"{un[s]['effort']:.4g} / {'–' if ui != ui else f'{ui:.4g}'} | {a48[s]['effort']:.4g} | {e3:.4g}{' p' if how == 'pilot' else ''} | "
                  f"{bp[s]['effort']:.3g} | {a48f[s]['effort']:.4g} | {a384f[s]['effort']:.4g} |")
        rows[f"{s:g}"] = dict(beam256_bp=b256e[s]["effort"], beam256_incl=b256e[s]["effort_incl"], beam64_bp=b64e[s]["effort"],
                              beam64_incl=b64e[s]["effort_incl"], union_bp=un[s]["effort"], union_incl=None if ui != ui else ui,
                              asced48_g5=a48[s]["effort"], asced384_g5=e3, asced384_g5_from=how, nmsa155=bp[s]["effort"],
                              asced48_g8=a48f[s]["effort"], asced384_g8=a384f[s]["effort"],
                              asced48_g8_old=a48o[s]["effort"], asced384_g8_old=a384o[s]["effort"])
    md += ["", "### Ratios at equal Eb/N0 (beam incl. scoring / reference; FER ratio proposed / reference)", "",
           "| Eb/N0 | FER B256/aSCED-48₅ | effort B256/aSCED-48₅ | FER B256/aSCED-384 | effort B256/aSCED-384₅ | FER B64/aSCED-384 | effort B64/aSCED-384₅ | FER union/B256 | effort union/B256 (+scor.) | FER B256/OSD-4 | FER B256/NMSA-155 |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    osd = get("fig5g_osd4")
    for s in S:
        e3, how = e384(s)
        f384 = a384[s]["fer"]
        fl = "*" if s in flag384 else ""
        p = "p" if how == "pilot" else ""
        ui = un[s].get("effort_incl", float("nan"))
        ue = ui / b256e[s]["effort_incl"] if ui == ui else un[s]["effort"] / b256e[s]["effort"]  # like for like
        r = dict(fer_b256_a48=b256[s]["fer"] / a48[s]["fer"], eff_b256_a48=b256e[s]["effort_incl"] / a48[s]["effort"],
                 fer_b256_a384=b256[s]["fer"] / f384, fer_a384_flagged=bool(fl), eff_b256_a384=b256e[s]["effort_incl"] / e3,
                 fer_b64_a384=b64[s]["fer"] / f384, eff_b64_a384=b64e[s]["effort_incl"] / e3,
                 fer_union_b256=un[s]["fer"] / b256[s]["fer"], eff_union_b256=ue,
                 fer_b256_osd4=b256[s]["fer"] / osd[s]["fer"] if s in osd else None, fer_b256_nmsa=b256[s]["fer"] / bp[s]["fer"])
        rows[f"{s:g}"].update(ratios=r)
        oc = '–' if r['fer_b256_osd4'] is None else f"{r['fer_b256_osd4']:.2f}"
        md.append(f"| {s:g} | {r['fer_b256_a48']:.3f} | {r['eff_b256_a48']:.3f} | {r['fer_b256_a384']:.3f}{fl} | {r['eff_b256_a384']:.4f}{p} | "
                  f"{r['fer_b64_a384']:.3f}{fl} | {r['eff_b64_a384']:.4f}{p} | {r['fer_union_b256']:.3f} | {r['eff_union_b256']:.3f}"
                  f"{'' if ui == ui else ' (BP only)'} | {oc} | {r['fer_b256_nmsa']:.3f} |")
    out["effort_5g"] = rows
    if flag384 or any(e384(s)[1] == "pilot" for s in S):
        md += ["", "`*` aSCED-384 FER is the OLD 8-it.-gate point at that SNR (flagged in the figure); `p` effort from the 5-it. pilot.", ""]
    md += ["", "## 5G (132,66): 8-it.-gate refresh with the fixed counter (job 617765) vs the old 8-it. runs", "",
           "Same decisions frame by frame as the old runs (old: BP to 32, ensemble iff not converged within 8), fresh frames; "
           "z = (FER_new − FER_old) / sd. Effort: new = actual iterations (BP stopped at 8); old = cap+1 counter, BP run to 32.", "",
           "| Eb/N0 | aSCED-48 FER new / old (z) | FE new | effort new / old | aSCED-384 FER new / old (z) | FE new | effort new / old |",
           "|---|---|---|---|---|---|---|"]
    g8 = {}
    for s in S:
        a, b = a48f[s], a384f[s]
        md.append(f"| {s:g} | {a['fer']:.3g} / {a['fer_old8']:.3g} ({a['z_old8']:+.2f}) | {a['fe']:.0f} | {a['effort']:.4g} / {a['effort_old8']:.4g} | "
                  f"{b['fer']:.3g} / {b['fer_old8']:.3g} ({b['z_old8']:+.2f}) | {b['fe']:.0f} | {b['effort']:.4g} / {b['effort_old8']:.4g} |")
        g8[f"{s:g}"] = {k: dict(fer=r["fer"], fe=r["fe"], effort=r["effort"], fer_old8=r["fer_old8"], z_old8=r["z_old8"],
                                effort_old8=r["effort_old8"]) for k, r in (("asced48", a), ("asced384", b))}
    out["gasced8_fixed_5g"] = g8
    md += [""]
    (HERE / "REVISION_NUMBERS.json").write_text(json.dumps(out, indent=1) + "\n")
    (HERE / "REVISION_TABLES.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
