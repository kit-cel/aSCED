# pylint: disable=invalid-name
"""Collect the Task 1 TEST runs and compare (CCSDS (128,64), common TEST frames, 2.0-4.0 dB).

Sources (per-batch compact npz of isit_ec128_run.compact format; llr_sha1 / n_frames asserted equal for every pair):
  bsd2048rt, bsd2048b256t[, bsd2048rtW]  RESULTS/sec4c_rt2048/test/raw/{paired,ext}/snr*/shard*/b*.npz (this study)
  bsd2048 (transfer)                     paired: <beam_search>/RESULTS/isit_ec128_bigB/raw/b2048 (job 620686, read only)
                                         ext:    RESULTS/sec4c_rt2048/test/raw/ext (this study)
  ec, bsd256, bsd256rt                   <beam_search>/RESULTS/isit_ec128/raw/main (job 620252, read only; paired only)
  literature NBP-D / BP-MBS / NN-MBS     <beam_search>/docs/isit/ec128/ccsds128_references.csv
  ML (database <= 3.5 dB, OSD-4 above)   <beam_search>/docs/isit/figures/data/figccsds128_ml.dat
Per decoder and SNR over ALL its batches: FE / frames / FER + Clopper-Pearson 95% CI, no-cw vs wrong-cw (ML-type =
D(out) < D(tx)), oracle outcome counts (PRUNED share), mean BP it. (excl. scoring), scored, incl. scoring, latency
mean / p99.9 / max (exact: stored frames + trivial-frame histograms), peak max / mean (single-path frames = 1).
Paired 2x2 tables + exact McNemar p on the common batches.  Horizontal values: log10 FER linear in dB between the
bracketing points of each curve, reported only where both curves bracket the target (rule of isit_ec128_compare.py);
gain = Eb/N0(ref) - Eb/N0(decoder).  CIs (20000 draws each): PAIRED = per SNR Poisson draws of the 2x2 cells
(both err, dec only, ref only) on the common frames (curves of both decoders on the common batches); INDEPENDENT =
FE ~ Poisson(observed) per point and decoder on each decoder's full data (as EC128_REPORT section 1 / compare.py).
Writes RESULTS/sec4c_rt2048/test_summary.json, RESULTS/sec4c_rt2048/summary.json (small) and the figure data
docs/isit/sec4c_ccsds128/rt2048/figures/data/*.dat.  NOT `uv run`.
"""
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sec4c_rt2048_common as C  # noqa: E402

SNRS = [2.0, 2.5, 3.0, 3.5, 4.0]
TARGETS = [1e-2, 1e-3, 1e-4]
MINE = C.RESULTS / "test/raw"
BIGB = C.BS_ROOT / "RESULTS/isit_ec128_bigB/raw/b2048"
EC = C.BS_ROOT / "RESULTS/isit_ec128/raw/main"
OUTCOMES = ("SUCCESS", "ML_ERROR", "FOUND_NOT_SELECTED", "PRUNED", "SURVIVED_NOT_FOUND")
LABEL = {"bsd256": "BSD-256 (5G par.)", "bsd256rt": "retuned BSD-256 (a1 s0.675 b5 T130)",
         "bsd2048": "BSD-2048 (5G par.)", "bsd2048b256t": "BSD-2048 (BSD-256-tuned par.)",
         "bsd2048rt": "retuned BSD-2048", "bsd2048rtW": "retuned BSD-2048, W-study pick", "ec": "EC (S1)"}
ND = 20000


def files(root, snr, dec):
    out = {}
    for p in (root / f"snr{snr:g}").glob("shard*/b*.npz"):
        z = np.load(p)
        if f"{dec}__fe" in z.files:
            out[int(p.stem[1:])] = p
    return out


def sources(snr):
    """decoder -> {batch: npz path}."""
    src = {}
    for d in ("bsd2048rt", "bsd2048b256t", "bsd2048rtW"):
        m = {}
        for grp in (("pairedW", "extW", "moreW") if d == "bsd2048rtW" else ("paired", "ext")):
            for b, p in files(MINE / grp, snr, d).items():
                assert b not in m, (d, snr, b)
                m[b] = p
        if m:
            src[d] = m
    m = dict(files(BIGB, snr, "bsd2048"))
    for b, p in files(MINE / "ext", snr, "bsd2048").items():
        assert b not in m
        m[b] = p
    src["bsd2048"] = m
    for d in ("ec", "bsd256", "bsd256rt"):
        src[d] = files(EC, snr, d)
    return src


_Z = {}


def load(p):
    if p not in _Z:
        _Z[p] = dict(np.load(p))
    return _Z[p]


def full_fe(z, dec):
    fe = np.zeros(int(z["n_frames"]), bool)
    fe[z["idx"]] = z[f"{dec}__fe"]
    return fe


def stats_of(dec, fm):
    """Aggregate per-frame statistics of decoder dec over the batches fm."""
    fr = fe = nocw = wml = wnon = eff = sc = 0
    lat_hist = np.zeros(1, np.int64)
    peak_max, peak_sum = 0, 0
    oc = {}
    for b in sorted(fm):
        z = load(fm[b])
        n = int(z["n_frames"])
        fr += n
        f, iscw = z[f"{dec}__fe"], z[f"{dec}__is_cw"]
        fe += int(f.sum())
        nocw += int((f & ~iscw).sum())
        wrong = f & iscw
        ml = wrong & (z[f"{dec}__D_out"] < z["D_tx"])
        wml += int(ml.sum())
        wnon += int((wrong & ~ml).sum())
        th = z[f"{dec}__triv_effort_hist"].astype(np.int64)
        eff += int(z[f"{dec}__effort"].astype(np.int64).sum()) + int((th * np.arange(len(th))).sum())
        sc += int(z[f"{dec}__scored"].astype(np.int64).sum()) + int(z[f"{dec}__triv_scored_sum"])
        lh = z[f"{dec}__triv_latency_hist"].astype(np.int64)
        lat = z[f"{dec}__latency"].astype(np.int64)
        h = np.bincount(lat, minlength=1)
        m = max(len(lat_hist), len(lh), len(h))
        lat_hist = np.pad(lat_hist, (0, m - len(lat_hist))) + np.pad(lh, (0, m - len(lh))) + np.pad(h, (0, m - len(h)))
        pk = z[f"{dec}__peak"].astype(np.int64)
        peak_max = max(peak_max, int(pk.max(initial=1)))
        ntriv = n - len(z["idx"])
        peak_sum += int(np.maximum(pk, 1).sum()) + ntriv
        for o, c in zip(*np.unique(z[f"{dec}__outcome"][f], return_counts=True)):
            k = OUTCOMES[o] if 0 <= o < len(OUTCOMES) else str(int(o))
            oc[k] = oc.get(k, 0) + int(c)
    cdf = np.cumsum(lat_hist) / max(fr, 1)
    lo, hi = stats.beta.ppf(0.025, fe, fr - fe + 1) if fe else 0.0, stats.beta.ppf(0.975, fe + 1, fr - fe)
    return dict(frames=fr, fe=fe, fer=fe / fr, fer_ci95=[float(lo), float(hi)], batches=len(fm), no_cw=nocw,
                wrong_cw=fe - nocw, wrong_cw_ml=wml, wrong_cw_nonml=wnon, fe_outcomes=oc,
                pruned_share=oc.get("PRUNED", 0) / max(fe, 1), effort=eff / fr, scored=sc / fr,
                effort_incl_scoring=(eff + sc) / fr, latency_mean=float((lat_hist * np.arange(len(lat_hist))).sum() / fr),
                latency_p999=int(np.searchsorted(cdf, 0.999)), latency_max=int(np.nonzero(lat_hist)[0].max()),
                peak_max=peak_max, peak_mean=peak_sum / fr)


def paired_tab(da, fa, db, fb):
    common = sorted(set(fa) & set(fb))
    t = np.zeros((2, 2), np.int64)
    for b in common:
        za, zb = load(fa[b]), load(fb[b])
        assert str(za["llr_sha1"]) == str(zb["llr_sha1"]) and int(za["n_frames"]) == int(zb["n_frames"]), b
        ea, eb = full_fe(za, da), full_fe(zb, db)
        for i in (0, 1):
            for j in (0, 1):
                t[i, j] += int(((ea == i) & (eb == j)).sum())
    n10, n01 = int(t[1, 0]), int(t[0, 1])
    p = float(stats.binomtest(n10, n10 + n01, 0.5).pvalue) if n10 + n01 else 1.0
    return dict(a=da, b=db, batches=len(common), frames=int(t.sum()), both_ok=int(t[0, 0]), a_only_err=n10,
                b_only_err=n01, both_err=int(t[1, 1]), fe_a=int(t[1].sum()), fe_b=int(t[:, 1].sum()),
                fer_ratio_a_over_b=float(t[1].sum() / max(t[:, 1].sum(), 1)), mcnemar_p=p)


def cross(xs, ys, t):
    lt = np.log10(t)
    ly = np.log10(np.asarray(ys, float))
    for i in range(len(xs) - 1):
        if ly[i] >= lt >= ly[i + 1]:
            return float(xs[i] + (lt - ly[i]) / (ly[i + 1] - ly[i]) * (xs[i + 1] - xs[i]))
    return None


def cross_batch(xs, Y, t):
    """vectorised crossing over rows of Y [nd, nsnr] (log-linear; first bracketing segment); nan if none."""
    lt = np.log10(t)
    ly = np.log10(Y)
    out = np.full(Y.shape[0], np.nan)
    for i in range(len(xs) - 1):
        m = np.isnan(out) & (ly[:, i] >= lt) & (lt >= ly[:, i + 1])
        out[m] = xs[i] + (lt - ly[m, i]) / (ly[m, i + 1] - ly[m, i]) * (xs[i + 1] - xs[i])
    return out


def ci(g):
    g = g[np.isfinite(g)]
    return [float(np.percentile(g, 2.5)), float(np.percentile(g, 97.5)), float(len(g) / ND)] if len(g) > 0.95 * ND \
        else None


def literature():
    ext = {}
    with open(C.BS_ROOT / "docs/isit/ec128/ccsds128_references.csv") as f:
        rows = list(csv.DictReader(f))
    for col, name in (("nbp_d_10_4_4", "NBP-D(10,4,4)"), ("bp_mbs", "BP-MBS"), ("nn_mbs", "NN-MBS")):
        pts = [(float(r["ebn0_db"]), float(r[col])) for r in rows if r[col]]
        ext[name] = ([p[0] for p in pts], [p[1] for p in pts])
    xs, ys = [], []
    for line in open(C.BS_ROOT / "docs/isit/figures/data/figccsds128_ml.dat"):
        if line.startswith("#") or line.startswith("ebn0"):
            continue
        a = line.split()
        xs.append(float(a[0]))
        ys.append(float(a[1]))
    ext["ML/OSD-4"] = (xs, ys)
    return ext


def main():
    t0 = time.time()
    rng = np.random.default_rng(20261231)
    decs = ["bsd2048rt", "bsd2048b256t", "bsd2048", "ec", "bsd256", "bsd256rt"]
    src = {s: sources(s) for s in SNRS}
    if any("bsd2048rtW" in src[s] for s in SNRS):
        decs.insert(1, "bsd2048rtW")
    per = {d: {} for d in decs}
    for s in SNRS:
        for d in decs:
            if d in src[s] and src[s][d]:
                per[d][f"{s:g}"] = stats_of(d, src[s][d])
        C.log("snr", s, {d: (per[d][f"{s:g}"]["fe"], per[d][f"{s:g}"]["frames"]) for d in decs if f"{s:g}" in per[d]})
    # consistency with the published job totals (reused decoders, paired batches)
    pairs = [("bsd2048rt", "bsd2048"), ("bsd2048rt", "bsd2048b256t"), ("bsd2048b256t", "bsd2048"),
             ("bsd2048rt", "bsd256"), ("bsd2048rt", "bsd256rt"), ("bsd2048rt", "ec"), ("bsd2048b256t", "ec"),
             ("bsd2048", "ec"), ("bsd2048b256t", "bsd256rt"), ("bsd2048b256t", "bsd256")]
    if "bsd2048rtW" in decs:
        pairs += [("bsd2048rtW", "bsd2048rt"), ("bsd2048rtW", "bsd2048"), ("bsd2048rtW", "bsd2048b256t"),
                  ("bsd2048rtW", "ec"), ("bsd2048rtW", "bsd256"), ("bsd2048rtW", "bsd256rt")]
    paired = {}
    for a, b in pairs:
        paired[f"{a}|{b}"] = {f"{s:g}": paired_tab(a, src[s][a], b, src[s][b]) for s in SNRS
                              if src[s].get(a) and src[s].get(b)}
    ext = literature()
    curves = {d: dict(x=[s for s in SNRS if f"{s:g}" in per[d]],
                      fer=[per[d][f"{s:g}"]["fer"] for s in SNRS if f"{s:g}" in per[d]],
                      fe=[per[d][f"{s:g}"]["fe"] for s in SNRS if f"{s:g}" in per[d]],
                      frames=[per[d][f"{s:g}"]["frames"] for s in SNRS if f"{s:g}" in per[d]]) for d in decs}
    req = {f"{t:.0e}": {} for t in TARGETS}
    for t in TARGETS:
        for d in decs:
            req[f"{t:.0e}"][d] = cross(curves[d]["x"], curves[d]["fer"], t) if len(curves[d]["x"]) == 5 else None
        for n, (xs, ys) in ext.items():
            req[f"{t:.0e}"][n] = cross(xs, ys, t)
    # independent Poisson bootstrap draws on full curves
    draws = {}
    for d in decs:
        if len(curves[d]["x"]) != 5:
            continue
        fe = np.maximum(rng.poisson(np.asarray(curves[d]["fe"], float), size=(ND, 5)), 0.5)
        draws[d] = fe / np.asarray(curves[d]["frames"], float)
    gains = {}
    main_decs = [d for d in ("bsd2048rt", "bsd2048rtW", "bsd2048b256t", "bsd2048") if d in decs]
    refs_sim = ["bsd2048", "bsd2048b256t", "bsd2048rt", "bsd256", "bsd256rt", "ec"]
    for t in TARGETS:
        T = f"{t:.0e}"
        gains[T] = {}
        for d in main_decs:
            gains[T][d] = {}
            for r in refs_sim + list(ext):
                if r == d or req[T].get(d) is None or req[T].get(r) is None:
                    continue
                e = dict(gain=req[T][r] - req[T][d], req_dec=req[T][d], req_ref=req[T][r])
                if r in draws and d in draws:
                    e["ci95_independent"] = ci(cross_batch(SNRS, draws[r], t) - cross_batch(SNRS, draws[d], t))
                    key = f"{d}|{r}"
                    tabs = paired.get(key)
                    if tabs and len(tabs) == 5:
                        n11 = np.asarray([tabs[f"{s:g}"]["both_err"] for s in SNRS], float)
                        n10 = np.asarray([tabs[f"{s:g}"]["a_only_err"] for s in SNRS], float)
                        n01 = np.asarray([tabs[f"{s:g}"]["b_only_err"] for s in SNRS], float)
                        N = np.asarray([tabs[f"{s:g}"]["frames"] for s in SNRS], float)
                        fa, fb = (n11 + n10) / N, (n11 + n01) / N
                        ga, gb = cross(SNRS, fa, t), cross(SNRS, fb, t)
                        D11, D10, D01 = (rng.poisson(v, size=(ND, 5)) for v in (n11, n10, n01))
                        A = np.maximum(D11 + D10, 0.5) / N
                        B = np.maximum(D11 + D01, 0.5) / N
                        e["paired_common_frames"] = dict(
                            gain=None if ga is None or gb is None else gb - ga,
                            ci95=ci(cross_batch(SNRS, B, t) - cross_batch(SNRS, A, t)),
                            batches=[tabs[f"{s:g}"]["batches"] for s in SNRS])
                gains[T][d][r] = e
    summ = dict(created=time.strftime("%Y-%m-%d %H:%M:%S"), rule=__doc__.split("\n\n")[1], snrs=SNRS, labels=LABEL,
                per_snr=per, paired=paired, curves=curves, literature={n: dict(x=v[0], fer=v[1]) for n, v in ext.items()},
                required_ebn0=req, gains=gains,
                sources=dict(mine=str(MINE), bsd2048_paired=str(BIGB) + " (job 620686)",
                             ec_bsd256=str(EC) + " (job 620252)"),
                provenance=C.provenance(), seconds=time.time() - t0)
    C.write_json(C.RESULTS / "test_summary.json", summ)
    # figure data
    fd = C.DOCS / "figures/data"
    fd.mkdir(parents=True, exist_ok=True)
    for d in decs:
        if len(curves[d]["x"]) != 5:
            continue
        with open(fd / f"rt2048_{d}.dat", "w") as f:
            f.write(f"# {LABEL[d]}: CCSDS (128,64) TEST frames; written by sweeps/sec4c_rt2048_collect_test.py\n")
            f.write("ebn0 fer fe frames effort effort_incl latency_mean latency_max peak_max\n")
            for s in SNRS:
                p = per[d][f"{s:g}"]
                f.write(f"{s:g} {p['fer']:.6e} {p['fe']} {p['frames']} {p['effort']:.3f} {p['effort_incl_scoring']:.3f} "
                        f"{p['latency_mean']:.3f} {p['latency_max']} {p['peak_max']}\n")
    for n, (xs, ys) in ext.items():
        nm = {"NBP-D(10,4,4)": "nbpd", "BP-MBS": "bpmbs", "NN-MBS": "nnmbs", "ML/OSD-4": "ml"}[n]
        with open(fd / f"rt2048_ref_{nm}.dat", "w") as f:
            f.write(f"# {n}: copied from {'docs/isit/ec128/ccsds128_references.csv' if nm != 'ml' else 'docs/isit/figures/data/figccsds128_ml.dat'}\n")
            f.write("ebn0 fer\n")
            for x, y in zip(xs, ys):
                f.write(f"{x:g} {y:.6e}\n")
    # markdown
    print("| Eb/N0 | decoder | FE / frames | FER [95% CI] | no cw / wrong cw (ML-type) | PRUNED | BP it./fr | incl. "
          "scoring | latency mean / p99.9 / max | peak max / mean |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for s in SNRS:
        for d in decs:
            p = per[d].get(f"{s:g}")
            if not p:
                continue
            print(f"| {s:g} | {d} | {p['fe']} / {p['frames']} | {p['fer']:.3e} [{p['fer_ci95'][0]:.3e}, "
                  f"{p['fer_ci95'][1]:.3e}] | {p['no_cw']} / {p['wrong_cw']} ({p['wrong_cw_ml']}) | "
                  f"{p['pruned_share']:.2f} | {p['effort']:.1f} | {p['effort_incl_scoring']:.1f} | "
                  f"{p['latency_mean']:.1f} / {p['latency_p999']} / {p['latency_max']} | {p['peak_max']} / "
                  f"{p['peak_mean']:.1f} |")
    print("\nRequired Eb/N0:", json.dumps(req, indent=0))
    for T in gains:
        for d in gains[T]:
            for r, e in gains[T][d].items():
                pc = e.get("paired_common_frames", {})
                print(f"{T} {d} vs {r}: {e['gain']:+.3f} indep {e.get('ci95_independent')} paired "
                      f"{pc.get('gain')} {pc.get('ci95')}")


if __name__ == "__main__":
    main()
