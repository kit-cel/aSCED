# pylint: disable=invalid-name
"""Collect WCC (Goal A beta / W isolation, Goal B 4.25 dB) together with the Task 1 TEST results; write the summary
JSON, the provenance JSON and the candidate figure data (docs/isit/width_round/wcc/figures/data/wcc_*.dat).

Per-frame sources (compact npz of isit_ec128_run.compact; llr_sha1 / n_frames asserted equal for every paired batch):
  Task 1 (read only, <beam_search>/RESULTS/sec4c_rt2048/test/raw):
    bsd2048rt, bsd2048b256t   paired (origin "paired"), ext ("ext")
    bsd2048                   paired: <beam_search>/RESULTS/isit_ec128_bigB/raw/b2048 (job 620686), ext ("ext")
    bsd2048rtW                pairedW ("paired"), extW ("ext"), moreW ("moreW")
  WCC (this tree, RESULTS/isit_wcc/test/raw/<group>): origin of every batch = shard json batches_kind
    (paired / ext / moreW = the Task 1 batch it re-uses, new = first use of the TEST stream at that SNR)
  BSD-256* 2.0 dB and effort sample: <beam_search>/RESULTS/isit_ec128/raw/main (job 620252, decoder bsd256rt)
  published curves (FER only; read only): <beam_search>/docs/isit/figures/data/figccsds128_{ded256,beam256,ec,ml}.dat
Statistics per decoder and SNR: FE / frames / FER + Clopper-Pearson 95 % CI, frames per origin, no-cw / wrong-cw /
ML-type (D(out) < D(tx)), effort = BP it. per frame excl. scoring and incl. scoring (1 BP-it. equivalent per Bethe
score evaluation): mean / p99 / p99.9 / max (exact: stored frames + trivial-frame histograms; trivial frames have
scored = 0, asserted via triv_scored_sum), latency (= parallel BP-iteration depth) mean / p99 / p99.9 / max, peak
concurrent decoders max / mean.  Theoretical per-frame bounds from the round structure (root chunk, unpruned
doubling to 2 W0 children, then 2 W children per round, I = 5, T): effort 5 + 5 (2^(R0+1) - 2 + (R - R0) 2 W) with
R0 = log2(2 W0) = 11, R = (T - 5) / 5; scored 2^R0 + (R - R0 - 1) 2 W (prunes after rounds R0 .. R-1); latency T;
peak 2 max(W0, W) = 2048.  (The Task 1 observed maxima equal these bounds exactly.)
Paired tables (common batches): 2x2 counts, exact McNemar p, FER ratio a/b with a 95 % log-Wald CI
(var ln R = (n10 + n01) / ((n11 + n10)(n11 + n01)), exact delta method for paired proportions).
Goal A interaction (W effect at beta 6.5 / W effect at beta 5): batch bootstrap (20000 draws, seed 20270101).
Horizontal values at FER 1e-5 only (log10 FER linear between the bracketing points): full curves with independent
Poisson-bootstrap CIs; paired common-frame CIs where all points are on common frames (the three W 64 configurations).
  .venv-isit/bin/python sweeps/isit_wcc_collect.py
NOT `uv run`.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
import isit_wcc_common as W  # noqa: E402
import sec4c_rt2048_collect_test as T1  # noqa: E402  (read-only helpers: cross, cross_batch, ci, literature)

C = W.C
BIGB = W.BS_ROOT / "RESULTS/isit_ec128_bigB/raw/b2048"
EC128 = W.BS_ROOT / "RESULTS/isit_ec128/raw/main"
FIGD = W.BS_ROOT / "docs/isit/figures/data"
MINE = W.OUT / "test/raw"
OUTCOMES = T1.OUTCOMES
ND = 20000
PARAMS = {"bsd2048": dict(W=64, W0=1024, alpha=2.0, ms_scale=0.75, beta=5.0, T=155),
          "bsd2048b256t": dict(W=64, W0=1024, alpha=1.0, ms_scale=0.675, beta=5.0, T=130),
          "bsd2048rt": dict(W=64, W0=1024, alpha=1.25, ms_scale=0.675, beta=5.0, T=130),
          "bsd2048rtW": dict(W=1024, W0=1024, alpha=1.25, ms_scale=0.675, beta=6.5, T=130),
          "bsd2048rt_b6.5": dict(W=64, W0=1024, alpha=1.25, ms_scale=0.675, beta=6.5, T=130),
          "bsd2048rtW_b5": dict(W=1024, W0=1024, alpha=1.25, ms_scale=0.675, beta=5.0, T=130),
          "bsd256rt": dict(W=64, W0=128, alpha=1.0, ms_scale=0.675, beta=5.0, T=130)}
LABEL = dict(W.LABEL, bsd256rt="BSD-256*: W 64, W0 128, alpha 1, NMSA 0.675, beta 5, T 130")


def bounds(p):
    R0 = int(np.log2(2 * p["W0"]))
    R = (p["T"] - 5) // 5
    eff = 5 + 5 * (2 ** (R0 + 1) - 2 + (R - R0) * 2 * p["W"])
    # prunes after rounds R0 .. R-1 (none after the last round): 2 W0 children at the first, 2 W afterwards
    scored = 2 ** R0 + (R - R0 - 1) * 2 * p["W"]
    return dict(effort=int(eff), scored=int(scored), effort_incl=int(eff + scored), latency=int(p["T"]),
                peak=int(2 * max(p["W0"], p["W"])), rounds=R, unpruned_rounds=R0)


# ------------------------------------------------------------------ sources
def _npz_in(root, snr, dec):
    out = {}
    for p in (root / f"snr{snr:g}").glob("shard*/b*.npz"):
        if ".tmp" in p.name:
            continue
        with np.load(p) as z:
            if f"{dec}__fe" in z.files:
                out[int(p.stem[1:])] = p
    return out


def sources(snr):
    """decoder -> {batch: (npz path, origin)}."""
    src = {}

    def add(d, b, p, o):
        m = src.setdefault(d, {})
        assert b not in m, (d, snr, b, p, m[b])
        m[b] = (p, o)

    for d in ("bsd2048rt", "bsd2048b256t", "bsd2048"):
        for grp in ("paired", "ext"):
            for b, p in _npz_in(W.RT_RAW / grp, snr, d).items():
                add(d, b, p, grp)
    for b, p in _npz_in(BIGB, snr, "bsd2048").items():
        add("bsd2048", b, p, "paired")
    for grp, o in (("pairedW", "paired"), ("extW", "ext"), ("moreW", "moreW")):
        for b, p in _npz_in(W.RT_RAW / grp, snr, "bsd2048rtW").items():
            add("bsd2048rtW", b, p, o)
    for gdir in sorted(MINE.glob("*")):
        vdir = gdir / f"snr{snr:g}"
        for js in sorted(vdir.glob("shard*.json")):  # only batches committed to a shard json
            s = json.load(open(js))
            assert not s.get("smoke"), js
            for b in s["batches_done"]:
                p = vdir / js.stem / f"b{b:06d}.npz"
                for d in s["decoders"]:
                    add(d, b, p, s["batches_kind"][str(b)])
    return src


_Z = {}


def load(p):
    p = str(p)
    if p not in _Z:
        with np.load(p) as z:
            _Z[p] = {k: z[k] for k in z.files}
    return _Z[p]


def full(z, dec, key, fill):
    a = np.full(int(z["n_frames"]), fill, dtype=z[f"{dec}__{key}"].dtype)
    a[z["idx"]] = z[f"{dec}__{key}"]
    return a


def _addh(h, v):
    m = max(len(h), len(v))
    return np.pad(h, (0, m - len(h))) + np.pad(v, (0, m - len(v)))


def _q(h, q):
    n = int(h.sum())
    k = int(np.ceil(q * n))
    return int(np.searchsorted(np.cumsum(h), max(k, 1)))


def stats_of(dec, fm, batches=None):
    """Aggregate statistics of dec over the batches fm (subset `batches` if given)."""
    bs = sorted(fm if batches is None else batches)
    fr = fe = nocw = wml = wnon = 0
    he, hi, hl = (np.zeros(1, np.int64) for _ in range(3))
    peak_max, peak_sum, eff, sc, triv_sc = 0, 0, 0, 0, 0
    oc, origin = {}, {}
    for b in bs:
        p, o = fm[b]
        z = load(p)
        n = int(z["n_frames"])
        fr += n
        origin[o] = origin.get(o, 0) + n
        f, iscw = z[f"{dec}__fe"], z[f"{dec}__is_cw"]
        fe += int(f.sum())
        nocw += int((f & ~iscw).sum())
        wrong = f & iscw
        ml = wrong & (z[f"{dec}__D_out"] < z["D_tx"])
        wml += int(ml.sum())
        wnon += int((wrong & ~ml).sum())
        e = z[f"{dec}__effort"].astype(np.int64)
        s = z[f"{dec}__scored"].astype(np.int64)
        te = z[f"{dec}__triv_effort_hist"].astype(np.int64)
        tl = z[f"{dec}__triv_latency_hist"].astype(np.int64)
        triv_sc += int(z[f"{dec}__triv_scored_sum"])
        eff += int(e.sum()) + int((te * np.arange(len(te))).sum())
        sc += int(s.sum()) + int(z[f"{dec}__triv_scored_sum"])
        he = _addh(he, _addh(np.bincount(e, minlength=1), te))
        hi = _addh(hi, _addh(np.bincount(e + s, minlength=1), te))
        hl = _addh(hl, _addh(np.bincount(z[f"{dec}__latency"].astype(np.int64), minlength=1), tl))
        pk = z[f"{dec}__peak"].astype(np.int64)
        peak_max = max(peak_max, int(pk.max(initial=1)))
        peak_sum += int(np.maximum(pk, 1).sum()) + n - len(z["idx"])
        for oo, c in zip(*np.unique(z[f"{dec}__outcome"][f], return_counts=True)):
            k = OUTCOMES[oo] if 0 <= oo < len(OUTCOMES) else str(int(oo))
            oc[k] = oc.get(k, 0) + int(c)
    assert triv_sc == 0, (dec, triv_sc)  # trivial frames carry no scoring -> incl.-scoring histogram exact
    assert int(he.sum()) == fr == int(hl.sum()), (dec, fr)
    lo = float(stats.beta.ppf(0.025, fe, fr - fe + 1)) if fe else 0.0
    hi_ = float(stats.beta.ppf(0.975, fe + 1, fr - fe))
    ar = np.arange
    return dict(frames=fr, fe=fe, fer=fe / fr, fer_ci95=[lo, hi_], batches=len(bs), frames_by_origin=origin,
                no_cw=nocw, wrong_cw=fe - nocw, wrong_cw_ml=wml, wrong_cw_nonml=wnon, fe_outcomes=oc,
                effort=eff / fr, effort_p99=_q(he, 0.99), effort_p999=_q(he, 0.999), effort_max=int(np.nonzero(he)[0].max()),
                scored=sc / fr, effort_incl_scoring=(eff + sc) / fr, effort_incl_p99=_q(hi, 0.99),
                effort_incl_p999=_q(hi, 0.999), effort_incl_max=int(np.nonzero(hi)[0].max()),
                latency_mean=float((hl * ar(len(hl))).sum() / fr), latency_p99=_q(hl, 0.99),
                latency_p999=_q(hl, 0.999), latency_max=int(np.nonzero(hl)[0].max()),
                peak_max=peak_max, peak_mean=peak_sum / fr)


def ratio_ci(n11, n10, n01):
    fa, fb = n11 + n10, n11 + n01
    if not fa or not fb:
        return None
    r = fa / fb
    se = np.sqrt((n10 + n01) / (fa * fb))
    return [float(r * np.exp(-1.96 * se)), float(r * np.exp(1.96 * se))]


def paired_tab(da, fa, db, fb, batches=None):
    common = sorted(set(fa) & set(fb)) if batches is None else sorted(batches)
    t = np.zeros((2, 2), np.int64)
    per_b = []
    for b in common:
        za, zb = load(fa[b][0]), load(fb[b][0])
        assert str(za["llr_sha1"]) == str(zb["llr_sha1"]) and int(za["n_frames"]) == int(zb["n_frames"]), b
        ea, eb = full(za, da, "fe", False), full(zb, db, "fe", False)
        c = [[int(((ea == i) & (eb == j)).sum()) for j in (0, 1)] for i in (0, 1)]
        t += np.asarray(c)
        per_b.append((int(ea.sum()), int(eb.sum())))
    n11, n10, n01 = int(t[1, 1]), int(t[1, 0]), int(t[0, 1])
    p = float(stats.binomtest(n10, n10 + n01, 0.5).pvalue) if n10 + n01 else 1.0
    return dict(a=da, b=db, batches=len(common), frames=int(t.sum()), both_ok=int(t[0, 0]), a_only_err=n10,
                b_only_err=n01, both_err=n11, fe_a=n11 + n10, fe_b=n11 + n01,
                fer_a=(n11 + n10) / t.sum(), fer_b=(n11 + n01) / t.sum(),
                fer_ratio_a_over_b=float((n11 + n10) / max(n11 + n01, 1)), fer_ratio_ci95=ratio_ci(n11, n10, n01),
                mcnemar_p=p), per_b


# ------------------------------------------------------------------ published curves (read only)
def read_dat(name):
    rows, hdr = [], None
    for line in open(FIGD / name):
        if line.startswith("#"):
            continue
        a = line.split()
        if hdr is None:
            hdr = a
            continue
        rows.append({k: float(v) for k, v in zip(hdr, a)})
    return rows


def git_head(path):
    try:
        return subprocess.run(["git", "-C", str(path), "rev-parse", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception as e:  # pragma: no cover
        return f"ERROR {e}"


def sacct(jobs):
    out = {}
    try:
        r = subprocess.run(["sacct", "-X", "-P", "-n", "-j", ",".join(map(str, jobs)),
                            "--format=JobID,State,Elapsed,CPUTimeRAW"], capture_output=True, text=True, check=True)
        for line in r.stdout.strip().splitlines():
            jid, st, el, cpu = line.split("|")
            out[jid] = dict(state=st, elapsed=el, core_h=int(cpu) / 3600)
    except Exception as e:  # pragma: no cover
        out["error"] = str(e)
    return out


# ------------------------------------------------------------------ main
def main():
    t0 = time.time()
    rng = np.random.default_rng(20270101)
    snrs_all = [2.0, 2.5, 3.0, 3.5, 4.0, 4.25, 4.5]
    src = {s: sources(s) for s in snrs_all}
    snrs = [s for s in snrs_all if src[s]]
    per = {}
    for s in snrs:
        for d, fm in src[s].items():
            per.setdefault(d, {})[f"{s:g}"] = stats_of(d, fm)
        W.log("snr", s, {d: (per[d][f"{s:g}"]["fe"], per[d][f"{s:g}"]["frames"]) for d in src[s]})

    # ---- Goal A: 2 x 2 on the frames shared by all four cells
    cells = ["bsd2048rt", "bsd2048rt_b6.5", "bsd2048rtW_b5", "bsd2048rtW"]
    goal_a = {}
    for s in (3.0, 3.5):
        fm = {d: src[s][d] for d in cells}
        common = sorted(set.intersection(*(set(fm[d]) for d in cells)))
        origin = {}
        for b in common:
            o = fm["bsd2048rtW"][b][1]
            origin[o] = origin.get(o, 0) + W.BSZ
        cstats = {d: stats_of(d, fm[d], common) for d in cells}
        comps = {}
        perb = {}
        for key, a, b in (("W_effect_beta5", "bsd2048rtW_b5", "bsd2048rt"),
                          ("W_effect_beta6.5", "bsd2048rtW", "bsd2048rt_b6.5"),
                          ("beta_effect_W64", "bsd2048rt_b6.5", "bsd2048rt"),
                          ("beta_effect_W1024", "bsd2048rtW", "bsd2048rtW_b5"),
                          ("combined_W1024b6.5_vs_W64b5", "bsd2048rtW", "bsd2048rt")):
            comps[key], perb[key] = paired_tab(a, fm[a], b, fm[b], common)
        # interaction: (W effect at beta 6.5) / (W effect at beta 5) = [D/B] / [C/A]; batch bootstrap
        fe_cell = {}
        for d in cells:
            fe_cell[d] = np.asarray([int(load(fm[d][b][0])[f"{d}__fe"].sum()) for b in common], float)
        A, B, Cc, D = (fe_cell[d] for d in cells)
        inter = (D.sum() / B.sum()) / (Cc.sum() / A.sum())
        idx = rng.integers(0, len(common), size=(ND, len(common)))
        ib = (D[idx].sum(1) / B[idx].sum(1)) / (Cc[idx].sum(1) / A[idx].sum(1))
        comps["interaction_Weffect_b6.5_over_b5"] = dict(value=float(inter),
                                                         ci95_batch_bootstrap=[float(np.percentile(ib, 2.5)),
                                                                               float(np.percentile(ib, 97.5))])
        ibeta = (D.sum() / Cc.sum()) / (B.sum() / A.sum())
        comps["interaction_beta_effect_W1024_over_W64"] = dict(value=float(ibeta))
        goal_a[f"{s:g}"] = dict(common_batches=len(common), common_frames=len(common) * W.BSZ,
                                frames_by_origin=origin, cells={d: dict(W=PARAMS[d]["W"], beta=PARAMS[d]["beta"],
                                                                        **cstats[d]) for d in cells},
                                comparisons=comps)
        W.log("goal A", s, {d: (cstats[d]["fe"], cstats[d]["frames"]) for d in cells})

    # ---- Goal B and the W 64 curves: paired tables on common frames per SNR
    trio = ["bsd2048rt", "bsd2048b256t", "bsd2048"]
    paired = {}
    for a, b in (("bsd2048rt", "bsd2048"), ("bsd2048rt", "bsd2048b256t"), ("bsd2048b256t", "bsd2048"),
                 ("bsd2048rtW", "bsd2048rt"), ("bsd2048rtW", "bsd2048b256t"), ("bsd2048rtW", "bsd2048")):
        paired[f"{a}|{b}"] = {f"{s:g}": paired_tab(a, src[s][a], b, src[s][b])[0] for s in snrs
                              if src[s].get(a) and src[s].get(b)}

    # ---- curves, required Eb/N0 at 1e-5
    curves = {d: dict(x=[s for s in snrs if f"{s:g}" in per.get(d, {})]) for d in ("bsd2048rt", "bsd2048b256t",
                                                                                   "bsd2048", "bsd2048rtW")}
    for d, c in curves.items():
        c.update(fer=[per[d][f"{x:g}"]["fer"] for x in c["x"]], fe=[per[d][f"{x:g}"]["fe"] for x in c["x"]],
                 frames=[per[d][f"{x:g}"]["frames"] for x in c["x"]])
    # BSD-256* candidate (published ded256 2.5-4.5 + verified 2.0 dB of job 620252)
    ded = read_dat("figccsds128_ded256.dat")
    e2 = json.load(open(EC128 / "snr2/shard0.json"))["totals"]["bsd256rt"]
    star = [dict(ebn0=2.0, fer=e2["fe"] / e2["frames"], fe=e2["fe"], frames=e2["frames"], effort=e2["effort"] / e2["frames"])]
    star += [dict(ebn0=r["ebn0"], fer=r["fer"], fe=int(r["fe"]), frames=int(r["frames"]), effort=r["effort"]) for r in ded]
    curves["bsd256star"] = dict(x=[r["ebn0"] for r in star], fer=[r["fer"] for r in star], fe=[r["fe"] for r in star],
                                frames=[r["frames"] for r in star])
    pub = {}
    for nm, f in (("EC", "figccsds128_ec.dat"), ("BSD-256", "figccsds128_beam256.dat"),
                  ("NMSA-155", "figccsds128_bp155.dat")):
        rows = read_dat(f)
        pub[nm] = dict(x=[r["ebn0"] for r in rows], fer=[r["fer"] for r in rows], fe=[int(r["fe"]) for r in rows],
                       frames=[int(r["frames"]) if "frames" in r else int(round(r["fe"] / r["fer"])) for r in rows])
    lit = T1.literature()
    target = 1e-5
    req = {d: T1.cross(c["x"], c["fer"], target) for d, c in {**curves, **pub}.items()}
    req.update({n: T1.cross(v[0], v[1], target) for n, v in lit.items()})
    draws = {}
    for d, c in {**curves, **pub}.items():
        fe = np.maximum(rng.poisson(np.asarray(c["fe"], float), size=(ND, len(c["x"]))), 0.5)
        draws[d] = (c["x"], fe / np.asarray(c["frames"], float))
    gains = {}
    for d in ("bsd2048rtW", "bsd2048rt", "bsd2048b256t"):
        for r in ("bsd2048rt", "bsd2048b256t", "bsd2048", "bsd256star", "EC", "BSD-256", "ML/OSD-4"):
            if r == d or req.get(d) is None or req.get(r) is None:
                continue
            e = dict(gain=req[r] - req[d], req_dec=req[d], req_ref=req[r])
            if r in draws:
                e["ci95_independent"] = T1.ci(T1.cross_batch(draws[r][0], draws[r][1], target)
                                              - T1.cross_batch(draws[d][0], draws[d][1], target))
            tabs = paired.get(f"{d}|{r}")
            xs = curves[d]["x"]
            if tabs and xs == curves[r]["x"] and all(f"{s:g}" in tabs for s in xs):
                n11 = np.asarray([tabs[f"{s:g}"]["both_err"] for s in xs], float)
                n10 = np.asarray([tabs[f"{s:g}"]["a_only_err"] for s in xs], float)
                n01 = np.asarray([tabs[f"{s:g}"]["b_only_err"] for s in xs], float)
                N = np.asarray([tabs[f"{s:g}"]["frames"] for s in xs], float)
                ga, gb = T1.cross(xs, (n11 + n10) / N, target), T1.cross(xs, (n11 + n01) / N, target)
                D11, D10, D01 = (rng.poisson(v, size=(ND, len(xs))) for v in (n11, n10, n01))
                Aa = np.maximum(D11 + D10, 0.5) / N
                Bb = np.maximum(D11 + D01, 0.5) / N
                e["paired_common_frames"] = dict(
                    gain=None if ga is None or gb is None else gb - ga,
                    ci95=T1.ci(T1.cross_batch(xs, Bb, target) - T1.cross_batch(xs, Aa, target)),
                    frames=[int(v) for v in N], note="shared portion: both curves re-estimated on their common frames")
            gains.setdefault(d, {})[r] = e

    # ---- BSD-256* effort statistics (same configuration / stream, isit_ec128 sample of job 620252)
    star_eff = {}
    for s in (2.0, 2.5, 3.0, 3.5, 4.0):
        fm = {b: (p, "paired") for b, p in _npz_in(EC128, s, "bsd256rt").items()}
        star_eff[f"{s:g}"] = stats_of("bsd256rt", fm)

    # ---- theoretical bounds
    bnd = {d: bounds(p) for d, p in PARAMS.items()}

    jobs = [623419, 623420, 623421] + json.load(open(W.OUT / "extra_jobs.json"))["jobs"] \
        if (W.OUT / "extra_jobs.json").exists() else [623419, 623420, 623421]
    acct = sacct(jobs)
    core_h = sum(v["core_h"] for k, v in acct.items() if isinstance(v, dict) and "core_h" in v)
    prov = dict(W.provenance(), beam_search_head=git_head(W.BS_ROOT), collector=__file__,
                sources=dict(task1=str(W.RT_RAW), bsd2048_paired=str(BIGB) + " (job 620686)",
                             ec128=str(EC128) + " (job 620252)", wcc=str(MINE), published=str(FIGD)),
                verify=json.load(open(W.OUT / "verify/verdict.json"))["ok"])
    summ = dict(created=time.strftime("%Y-%m-%d %H:%M:%S %Z"), doc=__doc__.split("\n\n")[1], labels=LABEL, params=PARAMS,
                bounds=bnd, per_snr=per, goal_a=goal_a, paired=paired, curves=curves, published=pub,
                bsd256star=dict(points=star, effort_sample_ec128=star_eff,
                                reuse_check=json.load(open(W.OUT / "verify/verdict.json"))["bsd256star_2.0"]),
                required_ebn0_1e5=req, gains_1e5=gains, jobs=acct, core_h_total=core_h, seconds=time.time() - t0)
    W.write_json(W.OUT / "summary.json", summ)
    W.write_json(W.OUT / "provenance.json", dict(provenance=prov, jobs=acct, core_h_total=core_h,
                                                 manifest_md5=W.md5(W.HERE / "isit_wcc_manifest.csv")))
    write_dat(per, star, star_eff)
    W.log(f"done in {time.time() - t0:.0f} s; core-h {core_h:.1f}")


# ------------------------------------------------------------------ figure data
COLS = ("ebn0 fer fe frames fer_lo fer_hi frames_paired frames_ext frames_more frames_new no_cw wrong_cw wrong_cw_ml "
        "effort effort_p99 effort_p999 effort_max effort_incl effort_incl_p99 effort_incl_p999 effort_incl_max "
        "latency_mean latency_p99 latency_p999 latency_max peak_max peak_mean")


def _row(s, p):
    o = p["frames_by_origin"]
    return (f"{s:g} {p['fer']:.6e} {p['fe']} {p['frames']} {p['fer_ci95'][0]:.6e} {p['fer_ci95'][1]:.6e} "
            f"{o.get('paired', 0)} {o.get('ext', 0)} {o.get('moreW', 0)} {o.get('new', 0)} {p['no_cw']} "
            f"{p['wrong_cw']} {p['wrong_cw_ml']} {p['effort']:.4f} {p['effort_p99']} {p['effort_p999']} "
            f"{p['effort_max']} {p['effort_incl_scoring']:.4f} {p['effort_incl_p99']} {p['effort_incl_p999']} "
            f"{p['effort_incl_max']} {p['latency_mean']:.4f} {p['latency_p99']} {p['latency_p999']} "
            f"{p['latency_max']} {p['peak_max']} {p['peak_mean']:.4f}\n")


HEAD = ("# streams: TEST role 3 (seed [20261215, 3, round(1000 Eb/N0), 3, b], 20000 frames per batch); frames_paired = "
        "original paired-plan batches (sweeps/isit_ec128_bigB_batches.json), frames_ext = Task 1 extension batches, "
        "frames_more = Task 1 W-pick extension (moreW) batches, frames_new = WCC batches at an SNR never drawn before "
        "(4.25 dB)\n# effort = BP it./frame excl. scoring; effort_incl = + 1 BP-it. equivalent per Bethe score "
        "evaluation; p99 / p999 / max = observed per-frame quantiles / maximum; latency = parallel BP-iteration depth; "
        "peak = concurrent decoders\n")


def write_dat(per, star, star_eff):
    fd = W.DOCS / "figures/data"
    fd.mkdir(parents=True, exist_ok=True)
    made = "# written by sweeps/isit_wcc_collect.py (WCC, width round 2027-01-01); candidate only, not a plotted curve\n"
    for d, name, extra in (
            ("bsd2048", "wcc_bsd2048.dat", "BSD-2048 transfer control (5G parameters); replaces nothing: the published "
             "figccsds128_beam2048.dat (paired batches, job 620686) stays unchanged"),
            ("bsd2048b256t", "wcc_bsd2048b256t.dat", "BSD-2048 with the BSD-256* parameters"),
            ("bsd2048rt", "wcc_bsd2048rt.dat", "BSD-2048 dedicated W 64 retune (frozen selection.json)"),
            ("bsd2048rtW", "wcc_bsd2048rtW_W1024_b6.5_a1.25.dat",
             "SEPARATE CANDIDATE: W = W0 = 1024 (no second narrowing), beta 6.5, alpha 1.25 (frozen w_selection.json); "
             "no WCC runs (Task 1 data, 2.0-4.0 dB, reaches 3.28e-6 at 4.0 dB)")):
        p = PARAMS[d]
        with open(fd / name, "w") as f:
            f.write(made)
            f.write(f"# {LABEL[d]}\n# {extra}\n# CCSDS (128,64); B 2048 (peak); T {p['T']} incl. root; K 5; max_unsat split; "
                    f"inherited messages; post-round pruning; no completion; lib 06e3651\n")
            f.write(HEAD)
            f.write(COLS + "\n")
            for s in sorted(float(k) for k in per[d]):
                f.write(_row(s, per[d][f"{s:g}"]))
    with open(fd / "wcc_bsd256star.dat", "w") as f:
        f.write(made)
        f.write(f"# {LABEL['bsd256rt']}\n# = docs/isit/figures/data/figccsds128_ded256.dat (2.5-4.5 dB, job 617121, TEST "
                "batches 0..n-1, values copied unchanged) + 2.0 dB from RESULTS/isit_ec128/raw/main/snr2 (job 620252_1, "
                "decoder bsd256rt, TEST batch 0); same configuration, lib and TEST stream rule verified "
                "(RESULTS/isit_wcc/verify/verdict.json, bsd256star_2.0)\n# effort = BP it./frame excl. scoring (as published); "
                "effort statistics: wcc_bsd256star_effort.dat\n")
        f.write("ebn0 fer fe frames effort source_job\n")
        for r in star:
            job = 620252 if r["ebn0"] == 2.0 else 617121
            f.write(f"{r['ebn0']:g} {r['fer']:.6e} {r['fe']} {r['frames']} {r['effort']:.4f} {job}\n")
    with open(fd / "wcc_bsd256star_effort.dat", "w") as f:
        f.write(made)
        f.write(f"# {LABEL['bsd256rt']}: effort / error statistics on the per-frame sample of job 620252 "
                "(RESULTS/isit_ec128/raw/main, paired-plan TEST batches; same configuration and stream as "
                "wcc_bsd256star.dat; at 2.5 dB the same frames, at 3.0-4.0 dB a superset of its batches). 4.5 dB: no "
                "per-frame data exist (job 617121 stored totals only; mean effort 2.576 in wcc_bsd256star.dat)\n")
        f.write(HEAD)
        f.write(COLS + "\n")
        for s in sorted(float(k) for k in star_eff):
            f.write(_row(s, star_eff[f"{s:g}"]))


if __name__ == "__main__":
    main()
