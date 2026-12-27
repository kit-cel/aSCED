# pylint: disable=invalid-name
"""Report for the EC-on-CCSDS-(128,64) study (sweeps/isit_ec128_run.py, job 620252): writes <out>/summary.json.

  .venv-isit/bin/python sweeps/isit_ec128_report.py --out RESULTS/isit_ec128     (NOT `uv run`)

Reads the shard jsons (totals) and the per-batch npz (raw, never committed) of sweeps/isit_ec128_run.py and the
plotted reference curves docs/isit/figures/data/figccsds128_*.dat / figccsds256_*.dat.  summary.json keys:
  collector       the per-point output of sweeps/isit_ec128_collect.py (totals + paired 2x2), unchanged format
  points          per point (main_<snr>, abl_3) and decoder: FE, frames, FER, 95% Clopper-Pearson CI, mean BP it.
                  (effort excl. scoring), scored candidates/frame, effort incl. scoring, mean / max latency, max and
                  mean peak concurrent decoders, FE split (no codeword / wrong codeword ML-type D_out < D_tx / not)
  ec_frequencies  per point and EC variant: direct output after the initial BP (converged <= 8 it.), explored after
                  convergence (9..32 it.), explored from an unconverged root, output source, retries >= 1 / == 2
  paired          per main point: EC vs BSD-256 / retuned 2x2 + exact McNemar p + cross-classification of the
                  discordant frames; ablations vs main EC on the common batches (3.0 dB)
  ablations       3.0 dB: FER / CI / effort per ablation (all ablation batches) + on the common batches
  effort_ratios   EC / BSD-256 and EC / retuned at equal SNR (BP only and incl. scoring)
  horizontal      required Eb/N0 at FER 1e-2 / 1e-3 / 1e-4 (+1e-5 where bracketed): log10 FER linear in dB between
                  the bracketing points (only where bracketed); gains Eb/N0(ref) - Eb/N0(EC) (> 0: EC better);
                  parametric bootstrap 95% CI (FE ~ Poisson per point, independent; + paired multinomial variant)
  ccsds256_vs_128 side-by-side numbers of EC vs BSD-256 on both codes
  provenance      lib commit / .so md5 (runner provenance), job, core-h (sacct; fallback shard seconds)
"""
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy import stats

SWEEPS = Path(__file__).resolve().parent
ROOT = SWEEPS.parent
sys.path.insert(0, str(SWEEPS))
import isit_ec128_collect as col  # noqa: E402

FIG = ROOT / "docs" / "isit" / "figures" / "data"
JOB = "620252"
MAIN_DECS = ("ec", "bsd256", "bsd256rt")
ABL_DECS = ("ec_init5", "ec_nocomp", "ec_we64", "ec_a1")
EC_LIKE = ("ec",) + ABL_DECS
STAGES = ("initial", "exploration", "completion", "retry1", "retry2", "none")
TARGETS = (1e-2, 1e-3, 1e-4, 1e-5)
NBOOT = 20000
SEED = 2026122701


def cp_ci(k, n, a=0.05):
    lo = 0.0 if k == 0 else stats.beta.ppf(a / 2, k, n - k + 1)
    hi = 1.0 if k == n else stats.beta.ppf(1 - a / 2, k + 1, n - k)
    return [float(lo), float(hi)]


def mcnemar_exact(b, c):
    n = b + c
    if n == 0:
        return 1.0
    return float(min(1.0, 2 * stats.binom.cdf(min(b, c), n, 0.5)))


def read_dat(name):
    cols, rows = None, []
    for line in open(FIG / f"{name}.dat"):
        if line.startswith("#") or not line.strip():
            continue
        if cols is None:
            cols = line.split()
            continue
        rows.append(dict(zip(cols, (float(v) for v in line.split()))))
    return rows


def crossing(xs, fers, target):
    """Eb/N0 where log10 FER crosses target, linear in dB between the first bracketing pair; None if not bracketed."""
    o = np.argsort(xs)
    xs, ly = np.asarray(xs, float)[o], np.log10(np.asarray(fers, float)[o])
    lt = math.log10(target)
    for i in range(len(xs) - 1):
        if ly[i] >= lt >= ly[i + 1] and ly[i] > ly[i + 1]:
            return float(xs[i] + (lt - ly[i]) * (xs[i + 1] - xs[i]) / (ly[i + 1] - ly[i]))
    return None


def crossing_many(xs, F, target):
    """Vectorised crossing over rows of F (draws x points); NaN if not bracketed."""
    xs = np.asarray(xs, float)
    with np.errstate(divide="ignore"):
        L = np.log10(F)
    lt = math.log10(target)
    out = np.full(F.shape[0], np.nan)
    done = np.zeros(F.shape[0], bool)
    for i in range(len(xs) - 1):
        m = ~done & (L[:, i] >= lt) & (L[:, i + 1] <= lt) & (L[:, i] > L[:, i + 1])
        out[m] = xs[i] + (lt - L[m, i]) * (xs[i + 1] - xs[i]) / (L[m, i + 1] - L[m, i])
        done |= m
    return out


def stat_block(t, fe_peak_sum=None):
    f = t["frames"]
    d = dict(fe=t["fe"], frames=f, fer=t["fe"] / f, fer_ci95_cp=cp_ci(t["fe"], f),
             mean_bp_iters=t["effort"] / f, scored_per_frame=t["scored"] / f,
             effort_incl_scoring=(t["effort"] + t["scored"]) / f, latency_mean=t["latency_sum"] / f,
             latency_max=t["latency_max"], peak_max=t["peak_max"],
             fe_split=dict(no_codeword=t["no_cw"], wrong_codeword=t["wrong_cw"], wrong_cw_ml_type=t["wrong_cw_ml"],
                           wrong_cw_not_ml_type=t["wrong_cw_nonml"]),
             tx_found_over_fe=t["tx_found"], outcomes=t["outcomes"], decode_seconds=t["seconds"])
    if fe_peak_sum is not None:
        d["peak_mean"] = fe_peak_sum / f
    return d


def load_batch(p):
    z = np.load(p)
    return {k: z[k] for k in z.files}


def full(z, dec, field, fill):
    v = np.full(int(z["n_frames"]), fill, dtype=z[f"{dec}__{field}"].dtype)
    v[z["idx"]] = z[f"{dec}__{field}"]
    return v


def err_words(z, dec):
    return {int(i): w.tobytes() for i, w in zip(z[f"{dec}__err_idx"], z[f"{dec}__err_dec"])}


def fe_type(z, dec, i_stored):
    """0 no codeword, 1 wrong cw ML-type (D_out < D_tx), 2 wrong cw not ML-type; for stored-frame indices."""
    is_cw = z[f"{dec}__is_cw"][i_stored]
    ml = z[f"{dec}__D_out"][i_stored] < z["D_tx"][i_stored]
    return np.where(~is_cw, 0, np.where(ml, 1, 2))


def scan_group(out, group, snr, decs):
    """Per-frame aggregates over all batches of (group, snr)."""
    B = col.batches_of(out, group, snr)
    agg = {d: dict(peak_sum=0, retry_ge1=0, retry_eq2=0, explored=0,
                   effort_by_class=dict(direct=[0, 0], explored_after_convergence=[0, 0], explored_unconverged=[0, 0]))
           for d in decs}
    for b in sorted(B):
        z = load_batch(B[b])
        n_triv = int(z["n_frames"]) - len(z["idx"])
        for d in decs:
            agg[d]["peak_sum"] += int(z[f"{d}__peak"].astype(np.int64).sum()) + n_triv  # trivial: peak <= 1 -> 1
            if d in EC_LIKE:
                r = z[f"{d}__ec_retries"]
                agg[d]["retry_ge1"] += int((r >= 1).sum())
                agg[d]["retry_eq2"] += int((r == 2).sum())
                agg[d]["explored"] += int(z[f"{d}__ec_explored"].sum())
                # effort (BP it., excl. scoring) by frame class; trivial frames are direct outputs (single path)
                ea = z[f"{d}__ec_explored_after"] == 1
                eu = z[f"{d}__ec_explored"] & ~ea
                dr = ~z[f"{d}__ec_explored"]
                eff = z[f"{d}__effort"].astype(np.int64)
                h = z[f"{d}__triv_effort_hist"]
                ebc = agg[d]["effort_by_class"]
                ebc["direct"][0] += int(dr.sum()) + n_triv
                ebc["direct"][1] += int(eff[dr].sum()) + int((h * np.arange(len(h))).sum())
                ebc["explored_after_convergence"][0] += int(ea.sum())
                ebc["explored_after_convergence"][1] += int(eff[ea].sum())
                ebc["explored_unconverged"][0] += int(eu.sum())
                ebc["explored_unconverged"][1] += int(eff[eu].sum())
    return B, agg


def paired_detail(out, snr, ga, da, gb, db, batches=None):
    A, Bm = col.batches_of(out, ga, snr), col.batches_of(out, gb, snr)
    common = sorted(set(A) & set(Bm)) if batches is None else batches
    tab = np.zeros((2, 2), np.int64)
    a_only_type, b_only_type = np.zeros(3, np.int64), np.zeros(3, np.int64)
    a_stage_when_b_only = {}  # source of the (correct) a output on frames only b got wrong
    a_stage_when_a_only = {}
    same_word = 0
    frames = 0
    for b in common:
        za = load_batch(A[b])
        zb = za if A[b] == Bm[b] else load_batch(Bm[b])
        assert str(za["llr_sha1"]) == str(zb["llr_sha1"]) and int(za["n_frames"]) == int(zb["n_frames"])
        ea, eb = full(za, da, "fe", False), full(zb, db, "fe", False)
        frames += len(ea)
        for i in (0, 1):
            for j in (0, 1):
                tab[i, j] += int(((ea == i) & (eb == j)).sum())
        # discordant frames: stored in both npz (fe for some decoder -> stored)
        pos_a = {int(f): k for k, f in enumerate(za["idx"])}
        pos_b = {int(f): k for k, f in enumerate(zb["idx"])}
        ia = np.flatnonzero(ea & ~eb)
        ib = np.flatnonzero(eb & ~ea)
        if len(ia):
            ka = np.array([pos_a[int(f)] for f in ia])
            a_only_type += np.bincount(fe_type(za, da, ka), minlength=3)
            if f"{da}__ec_stage" in za:
                for s in za[f"{da}__ec_stage"][ka]:
                    k = col_stage(s)
                    a_stage_when_a_only[k] = a_stage_when_a_only.get(k, 0) + 1
        if len(ib):
            kb = np.array([pos_b[int(f)] for f in ib])
            b_only_type += np.bincount(fe_type(zb, db, kb), minlength=3)
            if f"{da}__ec_stage" in za:
                for f in ib:
                    if int(f) in pos_a:
                        k = col_stage(za[f"{da}__ec_stage"][pos_a[int(f)]])
                    else:  # a correct by a single path (trivial for a) -> initial-BP output
                        k = "initial(trivial)"
                    a_stage_when_b_only[k] = a_stage_when_b_only.get(k, 0) + 1
        wa, wb = err_words(za, da), err_words(zb, db)
        same_word += sum(1 for f in np.flatnonzero(ea & eb) if wa[int(f)] == wb[int(f)])
    names = ("no_codeword", "wrong_cw_ml_type", "wrong_cw_not_ml_type")
    return dict(a=f"{ga}:{da}", b=f"{gb}:{db}", batches=len(common), frames=frames, both_ok=int(tab[0, 0]),
                a_only_err=int(tab[1, 0]), b_only_err=int(tab[0, 1]), both_err=int(tab[1, 1]),
                fer_a=float((tab[1, 0] + tab[1, 1]) / frames), fer_b=float((tab[0, 1] + tab[1, 1]) / frames),
                mcnemar_exact_p=mcnemar_exact(int(tab[1, 0]), int(tab[0, 1])),
                both_err_same_word=int(same_word),
                a_only_err_type=dict(zip(names, map(int, a_only_type))),
                b_only_err_type=dict(zip(names, map(int, b_only_type))),
                a_output_source_on_b_only_err=a_stage_when_b_only, a_output_source_on_a_only_err=a_stage_when_a_only)


def col_stage(s):
    return {-1: "none", 0: "initial", 1: "exploration", 2: "completion", 3: "retry1", 4: "retry2"}[int(s)]


def ec_freq(t, agg_d):
    e, f = t["ec"], t["frames"]
    rs = e.get("resolved_stage", {})
    explored = e["explored"]
    ex_unconv = explored - e["explored_after_convergence"]
    assert agg_d["explored"] == explored, (agg_d["explored"], explored)
    assert sum(v[0] for v in agg_d["effort_by_class"].values()) == f
    assert sum(v[1] for v in agg_d["effort_by_class"].values()) == t["effort"], (agg_d["effort_by_class"], t["effort"])
    # retries derived from the stage (runner ec_derived): >= 1 iff retry1 / retry2 / none-after-exploration
    assert agg_d["retry_ge1"] == rs.get("retry1", 0) + rs.get("retry2", 0) + rs.get("none", 0) or \
        t.get("_nocomp"), (agg_d, rs)
    return dict(frames=f,
                direct_output_initial_bp_le8=e["direct_output"] / f,
                initial_converged_le32=e["initial_converged"] / f,
                explored=explored / f,
                explored_after_convergence_9_32=e["explored_after_convergence"] / f,
                explored_from_unconverged_root=ex_unconv / f,
                completion_run=explored / f,
                output_source={s: rs.get(s, 0) / f for s in STAGES},
                output_source_counts={s: rs.get(s, 0) for s in STAGES},
                output_source_on_fe=e.get("resolved_stage_fe", {}),
                output_from_completion_stages=(rs.get("completion", 0) + rs.get("retry1", 0) + rs.get("retry2", 0)) / f,
                retry_ge1=agg_d["retry_ge1"] / f, retry_eq2=agg_d["retry_eq2"] / f,
                retry_ge1_count=agg_d["retry_ge1"], retry_eq2_count=agg_d["retry_eq2"],
                retry_ge1_given_explored=agg_d["retry_ge1"] / max(explored, 1),
                leaves_per_explored_frame=e["leaves_total"] / max(explored, 1),
                candidates_per_frame=e["candidates"] / f,
                effort_by_class={k: dict(frames=v[0], frac_frames=v[0] / f, mean_bp_iters=v[1] / max(v[0], 1),
                                         share_of_total_effort=v[1] / max(t["effort"], 1))
                                 for k, v in agg_d["effort_by_class"].items()},
                note_stage="ec_resolved_stage is 0 ('initial') for every frame whose initial BP converged (<= 32 it.), "
                           "also when it was explored after convergence (counts equal at every point)")


def horiz(curves, targets):
    res = {}
    for t in targets:
        r = {}
        for name, (xs, fers) in curves.items():
            r[name] = crossing(xs, fers, t)
        res[f"{t:.0e}"] = r
    return res


def bootstrap(pt, ref, targets, rng):
    """pt: list of dict(snr, frames, cells=(both_ok, ec_only, ref_only, both)) for the paired points."""
    xs = [p["snr"] for p in pt]
    fr = np.array([p["frames"] for p in pt], float)
    fe_ec = np.array([p["cells"][1] + p["cells"][3] for p in pt], float)
    fe_rf = np.array([p["cells"][2] + p["cells"][3] for p in pt], float)
    # (i) independent Poisson per point and decoder (ignores the positive pairing correlation -> conservative)
    Pe = rng.poisson(fe_ec, size=(NBOOT, len(xs))) / fr
    Pr = rng.poisson(fe_rf, size=(NBOOT, len(xs))) / fr
    # (ii) paired: multinomial over the four 2x2 cells per point
    Me, Mr = np.empty((NBOOT, len(xs))), np.empty((NBOOT, len(xs)))
    for j, p in enumerate(pt):
        c = np.array(p["cells"], float)
        draw = rng.multinomial(int(c.sum()), c / c.sum(), size=NBOOT)
        Me[:, j] = (draw[:, 1] + draw[:, 3]) / c.sum()
        Mr[:, j] = (draw[:, 2] + draw[:, 3]) / c.sum()
    out = {}
    for t in targets:
        xe0 = crossing(xs, fe_ec / fr, t)
        xr0 = crossing(xs, fe_rf / fr, t)
        if xe0 is None or xr0 is None:
            out[f"{t:.0e}"] = None
            continue
        res = dict(gain=xr0 - xe0)
        for tag, (E, Rr) in (("poisson_indep", (Pe, Pr)), ("paired_multinomial", (Me, Mr))):
            g = crossing_many(xs, Rr, t) - crossing_many(xs, E, t)
            ok = np.isfinite(g)
            res[tag] = dict(ci95=[float(np.percentile(g[ok], 2.5)), float(np.percentile(g[ok], 97.5))],
                            sd=float(np.std(g[ok])), draws=int(ok.sum()), draws_not_bracketed=int((~ok).sum()))
        out[f"{t:.0e}"] = res
    return out


def provenance(pts):
    prov = {}
    for (g, snr), shards in pts.items():
        for s in shards:
            p = s["provenance"]
            prov.setdefault("lib_head", set()).add(p["lib_head"])
            prov.setdefault("lib_branch", set()).add(p["lib_branch"])
            prov.setdefault("so_md5", set()).add(p["so_md5"])
            prov.setdefault("so_path", set()).add(p["so_path"])
            prov.setdefault("asced_head", set()).add(p["asced_head"])
            prov.setdefault("lib_tracked_dirty", set()).add(p["lib_tracked_dirty"])
            prov.setdefault("array_tasks", set()).add(f"{s['slurm']['array_job']}_{s['slurm']['array_task']}")
            prov.setdefault("nodes", set()).add(s["slurm"]["node"])
    prov = {k: sorted(v) for k, v in prov.items()}
    shard_core_s = sum(s["num_threads"] * sum(t["seconds"] for t in s["totals"].values())
                       for shards in pts.values() for s in shards)
    prov["core_h_decode_from_shard_seconds"] = shard_core_s / 3600
    try:
        txt = subprocess.run(["sacct", "-j", JOB, "-X", "-n", "-P", "--format=JobID,CPUTimeRAW,State,Elapsed,AllocCPUS"],
                             capture_output=True, text=True, timeout=60).stdout
        rows = [ln.split("|") for ln in txt.strip().splitlines() if ln]
        prov["sacct"] = [dict(job=r[0], cpu_s=int(r[1]), state=r[2], elapsed=r[3], cpus=int(r[4])) for r in rows]
        prov["core_h_sacct"] = sum(int(r[1]) for r in rows) / 3600
    except Exception as exc:  # noqa: BLE001
        prov["sacct_error"] = repr(exc)
    prov["job"] = JOB
    return prov


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="RESULTS/isit_ec128")
    a = ap.parse_args()
    out = Path(a.out)
    rng = np.random.default_rng(SEED)
    pts = col.load_points(out)
    S = dict(description=__doc__.split("\n")[0], collector={}, points={}, ec_frequencies={}, paired={}, ablations={},
             effort_ratios={}, horizontal={}, ccsds256_vs_128={})
    tots = {}
    for (g, snr), shards in sorted(pts.items()):
        key = f"{g}_{snr:g}"
        tot = col.merge(shards)
        tots[key] = tot
        decs = MAIN_DECS if g == "main" else ABL_DECS
        _B, agg = scan_group(out, g, snr, decs)
        S["collector"][key] = dict(group=g, snr=snr, shards=len(shards),
                                   batches=sorted(b for s in shards for b in s["batches_done"]), totals=tot)
        S["points"][key] = {d: stat_block(tot[d], agg[d]["peak_sum"]) for d in decs}
        S["ec_frequencies"][key] = {}
        for d in decs:
            if d in EC_LIKE:
                t = dict(tot[d], _nocomp=(d == "ec_nocomp"))
                S["ec_frequencies"][key][d] = ec_freq(t, agg[d])
        if g == "main":
            S["paired"][key] = [paired_detail(out, snr, g, "ec", g, r) for r in ("bsd256", "bsd256rt")]
            S["effort_ratios"][key] = {
                f"ec/{r}": dict(bp=tot["ec"]["effort"] / tot["ec"]["frames"] / (tot[r]["effort"] / tot[r]["frames"]),
                                incl_scoring=(tot["ec"]["effort"] + tot["ec"]["scored"]) / tot["ec"]["frames"]
                                / ((tot[r]["effort"] + tot[r]["scored"]) / tot[r]["frames"]),
                                fer_ratio=tot["ec"]["fe"] / tot[r]["fe"] * tot[r]["frames"] / tot["ec"]["frames"])
                for r in ("bsd256", "bsd256rt")}
    # ablations vs main EC on the common batches (3.0 dB)
    if ("abl", 3.0) in pts and ("main", 3.0) in pts:
        Ba, Bm = col.batches_of(out, "abl", 3.0), col.batches_of(out, "main", 3.0)
        common = sorted(set(Ba) & set(Bm))
        ab = dict(common_batches=common, abl_batches=sorted(Ba), main_batches=sorted(Bm), variants={})
        for d in ABL_DECS:
            pdt = paired_detail(out, 3.0, "abl", d, "main", "ec", common)
            ab["variants"][d] = dict(all_abl_batches=S["points"]["abl_3"][d],
                                     common=dict(frames=pdt["frames"], fe_abl=pdt["a_only_err"] + pdt["both_err"],
                                                 fe_ec=pdt["b_only_err"] + pdt["both_err"],
                                                 fer_abl=pdt["fer_a"], fer_ec=pdt["fer_b"],
                                                 fer_ratio_abl_over_ec=pdt["fer_a"] / pdt["fer_b"],
                                                 fer_abl_ci95_cp=cp_ci(pdt["a_only_err"] + pdt["both_err"], pdt["frames"])),
                                     paired_vs_main_ec=pdt,
                                     paired_vs_main_bsd={r: paired_detail(out, 3.0, "abl", d, "main", r, common)
                                                         for r in ("bsd256", "bsd256rt")},
                                     effort_ratio_vs_main_ec=dict(
                                         bp=S["points"]["abl_3"][d]["mean_bp_iters"] / S["points"]["main_3"]["ec"]["mean_bp_iters"],
                                         incl_scoring=S["points"]["abl_3"][d]["effort_incl_scoring"]
                                         / S["points"]["main_3"]["ec"]["effort_incl_scoring"]))
        S["ablations"]["3.0"] = ab
        S["paired"]["abl_3"] = [ab["variants"][d]["paired_vs_main_ec"] for d in ABL_DECS]
    # horizontal comparisons (128,64)
    main_keys = sorted((k for k in S["points"] if k.startswith("main_")), key=lambda k: float(k[5:]))
    xs = [float(k[5:]) for k in main_keys]
    curves = {d: (xs, [S["points"][k][d]["fer"] for k in main_keys]) for d in MAIN_DECS}
    ref = {"nmsa155": "figccsds128_bp155", "aed16": "figccsds128_aed", "ml_osd4": "figccsds128_ml",
           "na": "figccsds128_na", "plotted_beam256": "figccsds128_beam256", "plotted_ded256": "figccsds128_ded256",
           "plotted_xfer256test": "figccsds128_xfer256test"}
    for nm, f in ref.items():
        rows = read_dat(f)
        curves[nm] = ([r["ebn0"] for r in rows], [r["fer"] for r in rows])
    H = horiz(curves, TARGETS)
    gains = {}
    for t, r in H.items():
        if r["ec"] is None:
            continue
        gains[t] = {nm: (None if r[nm] is None else r[nm] - r["ec"]) for nm in r if nm != "ec"}
    paired_pts = {}
    for r_ in ("bsd256", "bsd256rt"):
        lst = []
        for k in main_keys:
            p = next(q for q in S["paired"][k] if q["b"] == f"main:{r_}")
            lst.append(dict(snr=float(k[5:]), frames=p["frames"],
                            cells=(p["both_ok"], p["a_only_err"], p["b_only_err"], p["both_err"])))
        paired_pts[r_] = lst
    S["horizontal"]["ccsds128"] = dict(
        rule="log10 FER linear in dB between the bracketing points; None = not bracketed; gain = Eb/N0(ref) - Eb/N0(EC)",
        sources={**{d: "RESULTS/isit_ec128 main group (paired, same TEST frames)" for d in MAIN_DECS},
                 **{nm: f"docs/isit/figures/data/{f}.dat" for nm, f in ref.items()}},
        ebn0=H, gain_ref_minus_ec=gains,
        bootstrap=dict(nboot=NBOOT, seed=SEED,
                       note="poisson_indep = requested parametric bootstrap (FE ~ Poisson(observed FE) per point, EC "
                            "and BSD independent: ignores the pairing -> conservative); paired_multinomial = the four "
                            "2x2 cells per point resampled jointly",
                       ec_vs_bsd256=bootstrap(paired_pts["bsd256"], "bsd256", TARGETS, rng),
                       ec_vs_bsd256rt=bootstrap(paired_pts["bsd256rt"], "bsd256rt", TARGETS, rng)))
    # (256,128) side by side (plotted curves; EC there is NOT paired with the beam: random codewords, other seeds)
    c256 = {}
    for nm, f in {"ec": "figccsds256_ec", "beam256": "figccsds256_beam256", "ded256": "figccsds256_ded256",
                  "beam2048": "figccsds256_beam2048", "osd4": "figccsds256_osd4", "na": "figccsds256_na"}.items():
        rows = read_dat(f)
        c256[nm] = ([r["ebn0"] for r in rows], [r["fer"] for r in rows],
                    {r["ebn0"]: r for r in rows})
    H256 = horiz({k: v[:2] for k, v in c256.items()}, TARGETS)
    g256 = {t: {nm: (None if r[nm] is None or r["ec"] is None else r[nm] - r["ec"]) for nm in r if nm != "ec"}
            for t, r in H256.items()}
    by256 = {}
    for x, r in c256["ec"][2].items():
        b = c256["beam256"][2].get(x)
        o = c256["osd4"][2].get(x)
        if b:
            by256[f"{x:g}"] = dict(fer_ratio_ec_over_beam256=r["fer"] / b["fer"],
                                   effort_ratio_bp=r["effort"] / b["effort"],
                                   effort_ratio_incl=r["effort_incl"] / b["effort_incl"],
                                   fer_ratio_ec_over_osd4=(r["fer"] / o["fer"]) if o else None)
    ml = {r["ebn0"]: r for r in read_dat("figccsds128_ml")}
    by128 = {}
    for k in main_keys:
        x = float(k[5:])
        er = S["effort_ratios"][k]["ec/bsd256"]
        by128[f"{x:g}"] = dict(fer_ratio_ec_over_bsd256=er["fer_ratio"], effort_ratio_bp=er["bp"],
                               effort_ratio_incl=er["incl_scoring"],
                               fer_ratio_ec_over_ml=(S["points"][k]["ec"]["fer"] / ml[x]["fer"]) if x in ml else None)
    S["ccsds256_vs_128"] = dict(
        ccsds256=dict(ebn0=H256, gain_ref_minus_ec=g256, per_snr=by256,
                      sources="docs/isit/figures/data/figccsds256_{ec,beam256,ded256,beam2048,osd4,na}.dat "
                              "(EC vs beam NOT paired there; OSD-4 is not ML on (256,128))"),
        ccsds128=dict(per_snr=by128, note="paired BSD-256 rows of this study; ML = database <= 3.5 dB, OSD-4 at 4.0 dB"))
    S["provenance"] = provenance(pts)
    S["provenance"]["runner"] = "sweeps/isit_ec128_run.py (manifest sweeps/isit_ec128_manifest.csv rows 1-9, 20-21)"
    json.dump(S, open(out / "summary.json", "w"), indent=1, default=float)
    print(f"wrote {out / 'summary.json'}")


if __name__ == "__main__":
    main()
