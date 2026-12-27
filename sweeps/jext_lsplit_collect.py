# pylint: disable=invalid-name
"""Collect sweeps/jext_lsplit_run.py (journal J3, job 619904) -> RESULTS/jext_lsplit/summary.json (+ printed tables).

Grid: L_split (clamp_llr) in {2,5,10,15,20,30,60} x prune weight alpha in {1,2,4} at 3.0 dB (batches [0,50) = 1e6
frames), alpha 2 only at 4.0 dB (batches [0,2400) = 4.8e7 frames, 6 shards).  All variants decode the SAME frames
(isit_transfer_common stream "sanity", batch 20000), so every comparison vs the reference L30_a2 is paired.

Per (L, alpha, snr): frames, FE (flagged if < --min-fe, default 200), FER with Clopper-Pearson 95% CI, mean effort
(BP iterations) excl. / incl. scoring (eff + scored_candidates[0] + [1]), latency mean / p99 / max (no per-frame
peak-memory field is logged by the runner), oracle outcome of the errors, a few bsd_diag aggregates, core-h.
Paired vs L30_a2 on common frames: discordant b (only X errs) / c (only ref errs), both s, exact McNemar p
(two-sided binomial on b | b + c, p = 1/2), FER ratio X / ref = (s + b) / (s + c) with the exact conditional 95% CI
of bsd_hard_assign_collect.py, effort ratio (incl. / excl. scoring) with a paired delta-method 95% CI.
Reproduction check: L30_a2 vs config A of RESULTS/bsd_hard_assign (job 619757) on all shared frames: per-frame err,
eff, scored, outcome, conv, latency, stage hash chains, sparse diag rows (excluding the shadow-ranking columns, which
only A computes since A ran with prune_shadow_weights) and the diag column sums; plus .so md5 / lib commit.
  .venv-isit/bin/python sweeps/jext_lsplit_collect.py [--root RESULTS/jext_lsplit]
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.stats import beta, binomtest

BATCH = 20000
LS = (2, 5, 10, 15, 20, 30, 60)
ALPHAS = (1, 2, 4)
REF = "L30_a2"
HA_ROOT = Path("RESULTS/bsd_hard_assign")
OUTCOME = {0: "success", 1: "ml_error", 2: "found_not_selected", 3: "pruned", 4: "survived_not_found", -1: "n/a"}
SHADOW_COLS = ("shadow_diff_stages", "shadow_diff_paths", "cons_lost_shadow")
PER_FRAME = ("err", "eff", "scored", "outcome", "conv", "latency")


def load(rawdir, variant, sparse=False):
    parts = sorted(rawdir.glob(f"{variant}__b*.npz"), key=lambda p: int(p.stem.split("__b")[1]))
    if not parts:
        return None
    metas = [json.load(open(p.with_suffix(".json"))) for p in parts]
    spans = [tuple(m["batches"]) for m in metas]
    for (_, a1), (b0, _) in zip(spans, spans[1:]):
        assert a1 == b0, f"{variant}: non-contiguous shards {spans}"
    for (b0, b1), m in zip(spans, metas):
        assert m["frames"] == (b1 - b0) * BATCH and m["batch"] == BATCH, (variant, m["batches"], m["frames"])
    out = {k: [] for k in PER_FRAME}
    sp = {k: [] for k in ("sp_idx", "sp_diag", "st_idx", "st_kept", "st_cand")}
    dsum, dsh = 0, {}
    for p, m in zip(parts, metas):
        d = np.load(p)
        off = (m["batches"][0] - spans[0][0]) * BATCH
        for k in out:
            out[k].append(d[k])
        dsum = dsum + d["diag_sum"]
        dsh[tuple(m["batches"])] = d["diag_sum"]
        if sparse:
            for k in sp:
                x = d[k]
                sp[k].append(x.astype(np.int64) + off if k in ("sp_idx", "st_idx") else x)
    r = {k: np.concatenate(v) for k, v in out.items()}
    if sparse:
        r.update({k: np.concatenate(v) for k, v in sp.items()})
    r.update(diag_sum=dsum, diag_sum_shards=dsh, cols=metas[0]["diag_columns"], b0=spans[0][0], b1=spans[-1][1],
             so_md5=sorted({m["so_md5"] for m in metas}), lib_commit=sorted({m["lib_commit"] for m in metas}),
             lib_dirty=sorted({m["lib_dirty"] for m in metas}), script_md5=sorted({m["script_md5"] for m in metas}),
             cfg_mods=metas[0]["cfg_mods"], seconds=sum(m["seconds"] for m in metas),
             core_h=sum(m["seconds"] * m["num_threads"] for m in metas) / 3600, shards=len(parts),
             slurm=sorted({str(m.get("slurm")) for m in metas}))
    return r


def cp_interval(k, n, conf=0.95):
    a = 1 - conf
    lo = 0.0 if k == 0 else beta.ppf(a / 2, k, n - k + 1)
    hi = 1.0 if k == n else beta.ppf(1 - a / 2, k + 1, n - k)
    return float(lo), float(hi)


def ratio(x, y):
    return float("inf") if y == 0 else float(x / y)


def outcome_counts(o):
    u, k = np.unique(o, return_counts=True)
    return {OUTCOME.get(int(a), str(a)): int(b) for a, b in zip(u, k)}


def eff_ratio(x, y):
    """Paired ratio of means mean(x) / mean(y) with a delta-method 95% CI."""
    n = len(x)
    mx, my = float(x.mean()), float(y.mean())
    R = mx / my
    d = x.astype(np.float64) - R * y.astype(np.float64)
    se = float(d.std(ddof=1) / np.sqrt(n) / my)
    return dict(ratio=R, ci95=[R - 1.96 * se, R + 1.96 * se])


def cell(X, min_fe):
    fe, n = int(X["err"].sum()), len(X["err"])
    lo, hi = cp_interval(fe, n)
    s = dict(zip(X["cols"], (int(v) for v in X["diag_sum"])))
    inc = X["eff"].astype(np.int64) + X["scored"]
    lat = X["latency"]
    return dict(frames=n, batches=[X["b0"], X["b1"]], shards=X["shards"], fe=fe, fer=fe / n, fer_ci95=[lo / 1, hi / 1],
                fe_ok=fe >= min_fe, effort=float(X["eff"].mean()), effort_incl_scoring=float(inc.mean()),
                scored_mean=float(X["scored"].mean()), latency_mean=float(lat.mean()),
                latency_p99=float(np.percentile(lat, 99)), latency_max=int(lat.max()),
                conv_frac=float(X["conv"].mean()), outcome_of_errors=outcome_counts(X["outcome"][X["err"]]),
                diag=dict(children=s["children"], prune_stages=s["prune_stages"],
                          overturn_rate_intermediate=ratio(s["ov_bits"], s["ov_obs"]),
                          converged_paths_violating_own_assignment=ratio(s["conv_ov_paths"], s["conv_paths"]),
                          cons_lost_frac=ratio(s["cons_lost"], s["cons_stages"]), score_nan=s["score_nan"],
                          bp_conflicts=s["bp_conflicts"]),
                cfg_mods={k: v for k, v in X["cfg_mods"].items() if k != "prune_score_weights"},
                core_h=X["core_h"], so_md5=X["so_md5"], lib_commit=X["lib_commit"])


def paired(X, Y):
    assert X["b0"] == Y["b0"]
    n = min(len(X["err"]), len(Y["err"]))
    ex, ey = X["err"][:n], Y["err"][:n]
    b, c, s = int((ex & ~ey).sum()), int((~ex & ey).sum()), int((ex & ey).sum())
    m = b + c
    p = float(binomtest(b, m, 0.5).pvalue) if m else 1.0
    pL, pU = cp_interval(b, m) if m else (0.0, 1.0)
    ix = X["eff"][:n].astype(np.int64) + X["scored"][:n]
    iy = Y["eff"][:n].astype(np.int64) + Y["scored"][:n]
    return dict(frames=n, fe_x=int(ex.sum()), fe_ref=int(ey.sum()), both=s, b_only_x=b, c_only_ref=c,
                mcnemar_exact_p=p, fer_ratio=ratio(s + b, s + c),
                fer_ratio_ci95=[ratio(s + m * pL, s + m * (1 - pL)), ratio(s + m * pU, s + m * (1 - pU))],
                effort_ratio=eff_ratio(X["eff"][:n], Y["eff"][:n]), effort_incl_scoring_ratio=eff_ratio(ix, iy),
                latency_ratio=ratio(X["latency"][:n].mean(), Y["latency"][:n].mean()),
                outcome_x_on_b=outcome_counts(X["outcome"][:n][ex & ~ey]),
                outcome_ref_on_c=outcome_counts(Y["outcome"][:n][~ex & ey]))


def repro(R, A):
    """L30_a2 (this grid) vs config A (bsd_hard_assign) on all shared frames."""
    n = min(len(R["err"]), len(A["err"]))
    assert R["b0"] == A["b0"] == 0
    res = dict(frames=n, A_frames=len(A["err"]), A_batches=[A["b0"], A["b1"]], fe_L30_a2=int(R["err"][:n].sum()),
               fe_A=int(A["err"][:n].sum()), effort_L30_a2=float(R["eff"][:n].mean()), effort_A=float(A["eff"][:n].mean()),
               effort_incl_L30_a2=float((R["eff"][:n].astype(np.int64) + R["scored"][:n]).mean()),
               effort_incl_A=float((A["eff"][:n].astype(np.int64) + A["scored"][:n]).mean()))
    same = {k: bool(np.array_equal(R[k][:n], A[k][:n])) for k in PER_FRAME}
    for k in ("st", "sp"):
        ri, ai = R[f"{k}_idx"] < n, A[f"{k}_idx"] < n
        same[f"{k}_idx"] = bool(np.array_equal(R[f"{k}_idx"][ri], A[f"{k}_idx"][ai]))
    same["stage_hash_chains"] = bool(same["st_idx"] and np.array_equal(R["st_kept"][R["st_idx"] < n], A["st_kept"][A["st_idx"] < n])
                                     and np.array_equal(R["st_cand"][R["st_idx"] < n], A["st_cand"][A["st_idx"] < n]))
    cols = R["cols"]
    assert cols == A["cols"]
    keep = [i for i, c in enumerate(cols) if c not in SHADOW_COLS]
    if same["sp_idx"]:
        same["sp_diag_non_shadow"] = bool(np.array_equal(R["sp_diag"][R["sp_idx"] < n][:, keep],
                                                         A["sp_diag"][A["sp_idx"] < n][:, keep]))
        sh = [cols.index(c) for c in SHADOW_COLS]
        res["L30_a2_shadow_cols_all_zero"] = bool((R["sp_diag"][:, sh] == 0).all())
    ks = [i for i in keep if i < len(R["diag_sum"])]
    common = sorted(set(R["diag_sum_shards"]) & set(A["diag_sum_shards"]))
    same["diag_sum_non_shadow_per_shard"] = bool(common) and all(
        np.array_equal(R["diag_sum_shards"][k][ks], A["diag_sum_shards"][k][ks]) for k in common)
    res["diag_sum_shards_compared"] = [list(k) for k in common]
    same["so_md5"] = R["so_md5"] == A["so_md5"]
    same["lib_commit"] = R["lib_commit"] == A["lib_commit"]
    res["identical"] = same
    res["all_identical"] = all(same.values())
    if len(R["err"]) > n:
        e = R["err"][n:]
        res["L30_a2_extra_frames"] = dict(frames=int(len(e)), batches=[n // BATCH, R["b1"]], fe=int(e.sum()))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="RESULTS/jext_lsplit")
    ap.add_argument("--min-fe", type=int, default=200)
    a = ap.parse_args()
    root = Path(a.root)
    summary = dict(ref=REF, min_fe=a.min_fe, snr={})
    for snr in (3.0, 4.0):
        rawdir = root / "raw" / f"snr{snr:g}"
        if not rawdir.exists():
            continue
        R = load(rawdir, REF, sparse=True)
        S = dict(cells={}, paired_vs_ref={}, low_fe=[], missing=[])
        for L in LS:
            for al in ALPHAS:
                v = f"L{L}_a{al}"
                X = R if v == REF else load(rawdir, v)
                if X is None:
                    if snr == 3.0 or al == 2:
                        S["missing"].append(v)
                    continue
                S["cells"][v] = dict(L=L, alpha=al, **cell(X, a.min_fe))
                if not S["cells"][v]["fe_ok"]:
                    S["low_fe"].append(v)
                if v != REF:
                    S["paired_vs_ref"][v] = paired(X, R)
                del X
        A = load(HA_ROOT / "raw" / f"snr{snr:g}", "A", sparse=True)
        if A is not None:
            S["reproduction_vs_hard_assign_A"] = repro(R, A)
        summary["snr"][f"{snr:g}"] = S
        print(f"\n=== {snr} dB  (ref {REF}; paired on identical frames) ===")
        print(f"{'cell':7s} {'frames':>9s} {'FE':>5s} {'FER':>9s} {'FERratio [95% CI]':>22s} {'b/c':>9s} {'p_McN':>8s} "
              f"{'eff':>8s} {'eff+sc':>8s} {'effR(+sc)':>9s} {'lat':>7s} {'lat99':>6s} {'core_h':>6s}")
        for v, c in S["cells"].items():
            pr = S["paired_vs_ref"].get(v)
            fr = f"{pr['fer_ratio']:.3f} [{pr['fer_ratio_ci95'][0]:.3f},{pr['fer_ratio_ci95'][1]:.3f}]" if pr else "ref"
            bc = f"{pr['b_only_x']}/{pr['c_only_ref']}" if pr else "-"
            pp = f"{pr['mcnemar_exact_p']:.2g}" if pr else "-"
            er = f"{pr['effort_incl_scoring_ratio']['ratio']:.4f}" if pr else "1"
            print(f"{v:7s} {c['frames']:9d} {c['fe']:5d} {c['fer']:9.3e} {fr:>22s} {bc:>9s} {pp:>8s} {c['effort']:8.3f} "
                  f"{c['effort_incl_scoring']:8.3f} {er:>9s} {c['latency_mean']:7.2f} {c['latency_p99']:6.0f} "
                  f"{c['core_h']:6.2f}{'' if c['fe_ok'] else '  <-- FE < %d' % a.min_fe}")
        if S["missing"]:
            print("MISSING:", S["missing"])
        if "reproduction_vs_hard_assign_A" in S:
            print("reproduction vs A:", json.dumps(S["reproduction_vs_hard_assign_A"]))
    (root / "summary.json").write_text(json.dumps(summary, indent=1))
    print(f"\nwrote {root / 'summary.json'}")


if __name__ == "__main__":
    main()
