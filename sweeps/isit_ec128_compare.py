# pylint: disable=invalid-name
"""CCSDS (128,64): EC vs BSD-256 / retuned / BSD-1024 / BSD-2048 (all per-frame paired, jobs 620252 + 620686) and
the literature/reference curves (NBP-D(10,4,4), BP-MBS, NN-MBS from docs/isit/ec128/ccsds128_references.csv as
supplied by the author; NMSA-155, AED-16, ML/OSD-4 from docs/isit/figures/data).

Horizontal rule (as in the review package): log10 FER linear in dB between the bracketing points of EACH curve; a
target is reported only if both curves bracket it; gain = Eb/N0(ref) - Eb/N0(decoder).  Bootstrap 95% CIs
(FE ~ Poisson per point, curves drawn independently, 20000 draws) for the simulated-vs-simulated gains only.
Writes RESULTS/isit_ec128/compare.json and prints markdown tables.
  .venv-isit/bin/python sweeps/isit_ec128_compare.py
"""
import csv
import json
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
S = json.load(open(REPO / "RESULTS/isit_ec128/summary.json"))
B = json.load(open(REPO / "RESULTS/isit_ec128_bigB/summary.json"))
SNRS = [2.0, 2.5, 3.0, 3.5, 4.0]
TARGETS = [1e-2, 1e-3, 1e-4]


def key(snr):
    return f"{snr:g}"


sim = {}  # name -> dict(x, fe, frames, effort, effort_incl, peak)
for dec in ("ec", "bsd256", "bsd256rt"):
    rows = [S["points"][f"main_{key(x)}"][dec] for x in SNRS]
    sim[dec] = dict(x=SNRS, fe=[r["fe"] for r in rows], frames=[r["frames"] for r in rows],
                    effort=[r["mean_bp_iters"] for r in rows], effort_incl=[r["effort_incl_scoring"] for r in rows],
                    peak=[r["peak_max"] for r in rows])
for grp, dec in (("b1024", "bsd1024"), ("b2048", "bsd2048")):
    rows = []
    for x in SNRS:
        p = B[f"{grp}_{key(x)}"]
        assert p["missing_paired"] == [] and len(p["batches"]) == p["paired_batches"], (grp, x)
        # same frames as the EC study: the reference decoders' FE on these batches equal the main group's
        for ref in ("ec", "bsd256", "bsd256rt"):
            assert p["paired_fer"][f"ref:{ref}"]["fe"] == S["points"][f"main_{key(x)}"][ref]["fe"], (grp, x, ref)
        rows.append(p["totals"][dec])
    sim[dec] = dict(x=SNRS, fe=[r["fe"] for r in rows], frames=[r["frames"] for r in rows],
                    effort=[r["effort_per_frame"] for r in rows], effort_incl=[r["effort_incl_scoring"] for r in rows],
                    peak=[r["peak_max"] for r in rows])

ext = {}
with open(REPO / "docs/isit/ec128/ccsds128_references.csv") as f:
    rows = list(csv.DictReader(f))
for col, name in (("nbp_d_10_4_4", "NBP-D(10,4,4)"), ("bp_mbs", "BP-MBS"), ("nn_mbs", "NN-MBS")):
    pts = [(float(r["ebn0_db"]), float(r[col])) for r in rows if r[col]]
    ext[name] = ([p[0] for p in pts], [p[1] for p in pts])


def dat(name):
    xs, ys = [], []
    for line in open(REPO / f"docs/isit/figures/data/{name}.dat"):
        if line.startswith("#") or line.startswith("ebn0"):
            continue
        a = line.split()
        xs.append(float(a[0]))
        ys.append(float(a[1]))
    return xs, ys


ext["NMSA-155"] = dat("figccsds128_bp155")
ext["AED-16"] = dat("figccsds128_aed")
ext["ML/OSD-4"] = dat("figccsds128_ml")


def cross(xs, ys, t):
    lt = np.log10(t)
    ly = np.log10(np.asarray(ys, float))
    for i in range(len(xs) - 1):
        if ly[i] >= lt >= ly[i + 1]:
            return xs[i] + (lt - ly[i]) / (ly[i + 1] - ly[i]) * (xs[i + 1] - xs[i])
    return None


def fer(c):
    return [a / b for a, b in zip(c["fe"], c["frames"])]


req = {t: {} for t in TARGETS}
for t in TARGETS:
    for n, c in sim.items():
        req[t][n] = cross(c["x"], fer(c), t)
    for n, (xs, ys) in ext.items():
        req[t][n] = cross(xs, ys, t)

rng = np.random.default_rng(20261227)
ND = 20000
draws = {}
for n, c in sim.items():
    fe = rng.poisson(np.asarray(c["fe"], float), size=(ND, len(SNRS)))
    fe = np.maximum(fe, 0.5)
    draws[n] = fe / np.asarray(c["frames"], float)


def gain_ci(ref, dec, t):
    g = []
    for i in range(ND):
        a = cross(SNRS, draws[ref][i], t)
        b = cross(SNRS, draws[dec][i], t)
        if a is not None and b is not None:
            g.append(a - b)
    g = np.asarray(g)
    return [float(np.percentile(g, 2.5)), float(np.percentile(g, 97.5))] if len(g) > 0.95 * ND else None


DECS = ["ec", "bsd1024", "bsd2048", "bsd256", "bsd256rt"]
REFS_SIM = ["bsd256", "bsd256rt", "bsd1024", "bsd2048"]
REFS_EXT = ["NBP-D(10,4,4)", "BP-MBS", "NN-MBS", "NMSA-155", "AED-16", "ML/OSD-4"]
out = dict(rule=__doc__.split("\n\n")[1], required_ebn0={f"{t:.0e}": req[t] for t in TARGETS}, gains={}, ci={},
           curves={n: dict(c, fer=fer(c)) for n, c in sim.items()},
           external={n: dict(x=v[0], fer=v[1]) for n, v in ext.items()},
           effort_ratio_vs_bsd256={n: [a / b for a, b in zip(sim[n]["effort"], sim["bsd256"]["effort"])]
                                   for n in sim},
           effort_incl_ratio_vs_bsd256={n: [a / b for a, b in zip(sim[n]["effort_incl"], sim["bsd256"]["effort_incl"])]
                                        for n in sim},
           sources=dict(ec_bsd256_rt="RESULTS/isit_ec128/summary.json points main_* (job 620252)",
                        bsd1024_2048="RESULTS/isit_ec128_bigB/summary.json (job 620686, same frames)",
                        literature="docs/isit/ec128/ccsds128_references.csv (author-supplied)",
                        others="docs/isit/figures/data/figccsds128_{bp155,aed,ml}.dat"))
for t in TARGETS:
    T = f"{t:.0e}"
    out["gains"][T] = {}
    out["ci"][T] = {}
    for d in DECS:
        out["gains"][T][d] = {}
        out["ci"][T][d] = {}
        for r in REFS_SIM + REFS_EXT:
            if r == d:
                continue
            a, b = req[t][r], req[t][d]
            out["gains"][T][d][r] = None if a is None or b is None else a - b
            if r in sim and a is not None and b is not None and d in ("ec", "bsd1024", "bsd2048"):
                out["ci"][T][d][r] = gain_ci(r, d, t)
json.dump(out, open(REPO / "RESULTS/isit_ec128/compare.json", "w"), indent=1)


def f(v, ci=None):
    if v is None:
        return "–"
    s = f"{v:+.3f}"
    if ci:
        s += f" [{ci[0]:+.3f}, {ci[1]:+.3f}]"
    return s


print("## Required Eb/N0 (dB)\n| curve | " + " | ".join(f"{t:.0e}" for t in TARGETS) + " |\n|---|---|---|---|")
for n in DECS + REFS_EXT:
    print(f"| {n} | " + " | ".join("–" if req[t][n] is None else f"{req[t][n]:.3f}" for t in TARGETS) + " |")
for d in ("ec", "bsd1024", "bsd2048"):
    print(f"\n## Gain of {d} = Eb/N0(ref) - Eb/N0({d}) (dB), 95% CI where both simulated here")
    print("| ref | " + " | ".join(f"{t:.0e}" for t in TARGETS) + " |\n|---|---|---|---|")
    for r in REFS_SIM + REFS_EXT:
        if r == d:
            continue
        print(f"| {r} | " + " | ".join(f(out['gains'][f'{t:.0e}'][d][r], out['ci'][f'{t:.0e}'][d].get(r))
                                        for t in TARGETS) + " |")
print("\n## Effort per frame (BP it.; incl. scoring) and ratio to BSD-256")
print("| Eb/N0 | " + " | ".join(DECS) + " |\n|---|" + "---|" * len(DECS))
for i, x in enumerate(SNRS):
    print(f"| {x:g} | " + " | ".join(f"{sim[n]['effort'][i]:.1f} ({sim[n]['effort_incl'][i]:.1f}); "
                                      f"{out['effort_ratio_vs_bsd256'][n][i]:.2f}x" for n in DECS) + " |")
print("\n## FER (FE)")
print("| Eb/N0 | " + " | ".join(DECS) + " |\n|---|" + "---|" * len(DECS))
for i, x in enumerate(SNRS):
    print(f"| {x:g} | " + " | ".join(f"{fer(sim[n])[i]:.3e} ({sim[n]['fe'][i]})" for n in DECS) + " |")
