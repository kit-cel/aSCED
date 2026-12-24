# pylint: disable=invalid-name
"""Review 1 Task 6: the abstract claim at equal FER 1e-3 on 5G BG2 (132,66).
BSD-256 (headline, jobs isit_eqfer_beam) at 2.73/2.78/2.83 dB vs 5-it.-gated aSCED-48 (as in Fig. 2, jobs
isit_eqfer_asced) at 3.27/3.32/3.37 dB.  Effort conventions (manuscript): BSD = BP iterations over all paths + scored
candidates (effort_incl); aSCED = gate BP + ensemble iterations (fixed counter).
Per decoder: weighted LS fit of log10 FER and of ln(mean effort) vs Eb/N0 over its three points; the FER 1e-3
crossing x*, the effort at x*.  Gain = x*_aSCED - x*_BSD; effort reduction = 1 - E_BSD(x*_BSD) / E_aSCED(x*_aSCED).
Uncertainty: parametric bootstrap (FE ~ Poisson(FE), mean effort ~ Normal(mean, SE from the exact per-frame effort
histograms)), 95 % percentile intervals.  Cross-check: plain log-linear interpolation between the two bracketing
points.  Writes RESULTS/isit_review1/eqfer/summary.json.
  python3 docs/isit/review1/scripts/task6_eqfer_collect.py [--root RESULTS/isit_review1/eqfer]
"""
import argparse
import glob
import json
import os
from collections import defaultdict

import numpy as np

TARGET = 1e-3
FIG2 = dict(BSD=dict(snr=2.782, effort=199.59), aSCED=dict(snr=3.317, effort=353.10))  # writing agent's estimate


def hist_stats(pairs):
    v = np.array([p[0] for p in pairs], float)
    c = np.array([p[1] for p in pairs], float)
    n = c.sum()
    m = (v * c).sum() / n
    var = (c * (v - m) ** 2).sum() / (n - 1)
    return n, m, np.sqrt(var / n)


def load_beam(root):
    acc = defaultdict(lambda: dict(frames=0, fe=0, hist=defaultdict(int), hist_bp=defaultdict(int), files=[]))
    for f in sorted(glob.glob(os.path.join(root, "beam/raw/snr*/B256__shard*.json"))):
        d = json.load(open(f))
        a = acc[round(d["snr"], 3)]
        a["frames"] += d["frames"]
        a["fe"] += d["fe"]
        for k, c in d["hist"]["effort_incl"].items():
            a["hist"][int(k)] += c
        for k, c in d["hist"]["effort"].items():
            a["hist_bp"][int(k)] += c
        a["files"].append(os.path.relpath(f, root))
        assert d["provenance"]["lib_head"].startswith("06e3651") and d["readback"]["T"] == 155, f
        assert d["widths"] == {"W": 64, "W0": 128}, f
    out = {}
    for snr, a in sorted(acc.items()):
        n, m, se = hist_stats(a["hist"].items())
        _, mbp, _ = hist_stats(a["hist_bp"].items())
        assert n == a["frames"], (snr, n, a["frames"])
        out[snr] = dict(frames=a["frames"], fe=a["fe"], effort=m, effort_se=se, effort_bp_only=mbp, files=a["files"])
    return out


def load_asced(root):
    out = {}
    for f in sorted(glob.glob(os.path.join(root, "asced48/snr*.json"))):
        d = json.load(open(f))
        assert d["gate_it"] == 5 and d["member_cap"] == 32 and d["sched"] == "fp" and d["paths"] == 48, f
        assert d["lib_commit"].startswith("e756c3e"), f
        h = d["hist"]["total_effort"]
        n, m, se = hist_stats(list(enumerate(h)) if isinstance(h, list) else [(int(k), c) for k, c in h.items()])
        assert n == d["frames"] and abs(m - d["mean_effort"]) < 1e-6 * max(1, m), (f, n, m, d["mean_effort"])
        out[round(d["snr_db"], 3)] = dict(frames=d["frames"], fe=d["frame_errors"], effort=m, effort_se=se,
                                          p_gate=d["p_gate"], effort_gate_bp=d["mean_effort_bp"],
                                          effort_ens=d["mean_effort_ens"], stop=d["stop"],
                                          files=[os.path.relpath(f, root)])
    return out


def crossing(snr, fe, frames, eff):
    """WLS fit of log10 FER (weights FE) and ln effort vs snr; returns x*, effort(x*)."""
    snr, fe, frames, eff = map(np.asarray, (snr, fe, frames, eff))
    y = np.log10(fe / frames)
    A = np.vstack([np.ones_like(snr), snr]).T
    W = np.diag(fe.astype(float))
    a, b = np.linalg.solve(A.T @ W @ A, A.T @ W @ y)
    x = (np.log10(TARGET) - a) / b
    c, d = np.polyfit(snr, np.log(eff), 1)
    return x, float(np.exp(c * x + d)), (a, b)


def interp(snr, fer, eff):
    ly = np.log10(fer)
    for i in range(len(snr) - 1):
        if (ly[i] - np.log10(TARGET)) * (ly[i + 1] - np.log10(TARGET)) <= 0:
            t = (np.log10(TARGET) - ly[i]) / (ly[i + 1] - ly[i])
            return snr[i] + t * (snr[i + 1] - snr[i]), float(np.exp(np.log(eff[i]) + t * np.log(eff[i + 1] / eff[i])))
    return None, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="RESULTS/isit_review1/eqfer")
    ap.add_argument("--boot", type=int, default=20000)
    a = ap.parse_args()
    dec = dict(BSD=load_beam(a.root), aSCED=load_asced(a.root))
    rng = np.random.default_rng(20261224)
    res = dict(target_fer=TARGET, fig2_estimate=FIG2, decoders={})
    boot = {}
    for name, pts in dec.items():
        s = np.array(sorted(pts))
        fe = np.array([pts[k]["fe"] for k in s])
        fr = np.array([pts[k]["frames"] for k in s])
        ef = np.array([pts[k]["effort"] for k in s])
        se = np.array([pts[k]["effort_se"] for k in s])
        x, e, (ia, ib) = crossing(s, fe, fr, ef)
        xi, ei = interp(s, fe / fr, ef)
        bx, be = [], []
        for _ in range(a.boot):
            fe_b = np.maximum(rng.poisson(fe), 1)
            xb, eb, _ = crossing(s, fe_b, fr, rng.normal(ef, se))
            bx.append(xb)
            be.append(eb)
        boot[name] = (np.array(bx), np.array(be))
        for k in s:
            p = pts[k]
            p["fer"] = p["fe"] / p["frames"]
            p["fer_rel_se"] = 1 / np.sqrt(p["fe"])
            p["fer_ci95"] = [p["fer"] * (1 - 1.96 / np.sqrt(p["fe"])), p["fer"] * (1 + 1.96 / np.sqrt(p["fe"]))]
        res["decoders"][name] = dict(
            points={f"{k:g}": pts[k] for k in s},
            fit=dict(log10_fer_intercept=ia, log10_fer_slope_per_dB=ib),
            snr_at_target=x, snr_at_target_ci95=list(np.percentile(boot[name][0], [2.5, 97.5])),
            effort_at_target=e, effort_at_target_ci95=list(np.percentile(boot[name][1], [2.5, 97.5])),
            interp_bracketing=dict(snr=xi, effort=ei),
            brackets_target=bool(xi is not None), min_fe=int(fe.min()))
    g = boot["aSCED"][0] - boot["BSD"][0]
    r = 1 - boot["BSD"][1] / boot["aSCED"][1]
    D = res["decoders"]
    res["gain_dB"] = D["aSCED"]["snr_at_target"] - D["BSD"]["snr_at_target"]
    res["gain_dB_ci95"] = list(np.percentile(g, [2.5, 97.5]))
    res["effort_ratio"] = D["BSD"]["effort_at_target"] / D["aSCED"]["effort_at_target"]
    res["effort_reduction"] = 1 - res["effort_ratio"]
    res["effort_reduction_ci95"] = list(np.percentile(r, [2.5, 97.5]))
    if D["BSD"]["interp_bracketing"]["snr"] is not None and D["aSCED"]["interp_bracketing"]["snr"] is not None:
        res["interp_check"] = dict(
            gain_dB=D["aSCED"]["interp_bracketing"]["snr"] - D["BSD"]["interp_bracketing"]["snr"],
            effort_reduction=1 - D["BSD"]["interp_bracketing"]["effort"] / D["aSCED"]["interp_bracketing"]["effort"])
    res["fig2_estimate"]["gain_dB"] = FIG2["aSCED"]["snr"] - FIG2["BSD"]["snr"]
    res["fig2_estimate"]["effort_reduction"] = 1 - FIG2["BSD"]["effort"] / FIG2["aSCED"]["effort"]
    out = os.path.join(a.root, "summary.json")
    json.dump(res, open(out, "w"), indent=1, default=float)
    for name in D:
        print(name, f"x*={D[name]['snr_at_target']:.3f} dB CI {np.round(D[name]['snr_at_target_ci95'], 3)}",
              f"E*={D[name]['effort_at_target']:.1f} CI {np.round(D[name]['effort_at_target_ci95'], 1)}",
              "min FE", D[name]["min_fe"])
        for k, p in D[name]["points"].items():
            print(f"   {k} dB: FER {p['fer']:.3e} ({p['fe']} FE / {p['frames']}), effort {p['effort']:.1f} ± {p['effort_se']:.1f}")
    print(f"gain {res['gain_dB']:.3f} dB CI {np.round(res['gain_dB_ci95'], 3)}; effort reduction "
          f"{100 * res['effort_reduction']:.1f}% CI {np.round(100 * np.array(res['effort_reduction_ci95']), 1)}")
    print("interp check", res.get("interp_check"), "->", out)


if __name__ == "__main__":
    main()
