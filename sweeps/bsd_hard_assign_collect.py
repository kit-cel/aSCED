# pylint: disable=invalid-name
"""Collect sweeps/bsd_hard_assign_run.py -> RESULTS/bsd_hard_assign/summary.json (+ printed tables).

Per SNR and variant: frames, FE, FER, mean effort excl. / incl. scoring (scored_candidates[0] + [1]), oracle outcome
of the errors, diag aggregates (overturns, converged / output assignment violations, feasibility, numerics, prune
decisions, consistent-path survival).  Paired (identical frames) A-B, A-C, B-C: discordant b (only X errs) / c
(only Y errs), z = (b - c) / sqrt(b + c), exact (Clopper-Pearson) 95% CI on p = b / (b + c) mapped to
  - the discordant odds b / c:  [pL / (1 - pL), pU / (1 - pU)]
  - the FER ratio FER_X / FER_Y = (s + b) / (s + c) conditional on s (both err) and n = b + c:
    [(s + n pL) / (s + n (1 - pL)), (s + n pU) / (s + n (1 - pU))]
plus the paired effort difference.  A vs B: first pruning stage whose kept set differs (stage hash chains; the
candidate set at that stage must agree because BP is identical up to the first differing prune decision).
Checks: A == bethe_cp cur_a2 per frame (err, eff) on shared frames; C == C9 per frame (err, eff, scored, outcome,
stage hashes); every reported FER point >= 300 FE.
  .venv-isit/bin/python sweeps/bsd_hard_assign_collect.py [--root RESULTS/bsd_hard_assign]
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.stats import beta

BATCH = 20000
PAIRS = [("A", "B"), ("A", "C"), ("B", "C")]
OUTCOME = {0: "success", 1: "ml_error", 2: "found_not_selected", 3: "pruned", 4: "survived_not_found", -1: "n/a"}
BCP = {3.0: "RESULTS/bethe_cp/raw/snr3", 4.0: "RESULTS/bethe_cp/raw/snr4"}


def load(rawdir, variant):
    parts = sorted(rawdir.glob(f"{variant}__b*.npz"), key=lambda p: int(p.stem.split("__b")[1]))
    if not parts:
        return None
    metas = [json.load(open(p.with_suffix(".json"))) for p in parts]
    spans = [tuple(m["batches"]) for m in metas]
    for (a0, a1), (b0, _) in zip(spans, spans[1:]):
        assert a1 == b0, f"{variant}: non-contiguous shards {spans}"
    out = {k: [] for k in ("err", "eff", "scored", "outcome", "conv", "latency")}
    sp_idx, sp_diag, st_idx, st_kept, st_cand, dsum = [], [], [], [], [], 0
    for p, m in zip(parts, metas):
        d = np.load(p)
        off = (m["batches"][0] - spans[0][0]) * BATCH
        for k in out:
            out[k].append(d[k])
        sp_idx.append(d["sp_idx"].astype(np.int64) + off)
        sp_diag.append(d["sp_diag"])
        st_idx.append(d["st_idx"].astype(np.int64) + off)
        st_kept.append(d["st_kept"])
        st_cand.append(d["st_cand"])
        dsum = dsum + d["diag_sum"]
    r = {k: np.concatenate(v) for k, v in out.items()}
    r.update(sp_idx=np.concatenate(sp_idx), sp_diag=np.concatenate(sp_diag), st_idx=np.concatenate(st_idx),
             st_kept=np.concatenate(st_kept), st_cand=np.concatenate(st_cand), diag_sum=dsum,
             cols=metas[0]["diag_columns"], b0=spans[0][0], b1=spans[-1][1], so_md5={m["so_md5"] for m in metas},
             lib_commit={m["lib_commit"] for m in metas}, seconds=sum(m["seconds"] for m in metas),
             threads={m["num_threads"] for m in metas})
    return r


def cp_interval(k, n, conf=0.95):
    a = 1 - conf
    lo = 0.0 if k == 0 else beta.ppf(a / 2, k, n - k + 1)
    hi = 1.0 if k == n else beta.ppf(1 - a / 2, k + 1, n - k)
    return float(lo), float(hi)


def ratio(x, y):
    return float("inf") if y == 0 else x / y


def paired(X, Y, nx, ny):
    n = min(len(X["err"]), len(Y["err"]))
    assert X["b0"] == Y["b0"], "paired variants must start at the same batch"
    ex, ey = X["err"][:n], Y["err"][:n]
    b, c, s = int((ex & ~ey).sum()), int((~ex & ey).sum()), int((ex & ey).sum())
    m = b + c
    z = (b - c) / np.sqrt(m) if m else 0.0
    pL, pU = cp_interval(b, m) if m else (0.0, 1.0)
    d = X["eff"][:n].astype(np.int64) - Y["eff"][:n].astype(np.int64)
    di = d + X["scored"][:n].astype(np.int64) - Y["scored"][:n].astype(np.int64)
    res = dict(pair=f"{nx}-{ny}", frames=n, fe_x=int(ex.sum()), fe_y=int(ey.sum()), both=s, b_only_x=b,
               c_only_y=c, z=float(z), fer_ratio=ratio(s + b, s + c),
               fer_ratio_ci95=[ratio(s + m * pL, s + m * (1 - pL)), ratio(s + m * pU, s + m * (1 - pU))],
               discordant_odds_ci95=[ratio(pL, 1 - pL), ratio(pU, 1 - pU)],
               effort_diff_mean=float(d.mean()), effort_diff_se=float(d.std(ddof=1) / np.sqrt(n)),
               effort_incl_diff_mean=float(di.mean()), effort_incl_diff_se=float(di.std(ddof=1) / np.sqrt(n)),
               frames_effort_differs=int((d != 0).sum()),
               outcome_x_on_b=outcome_counts(X["outcome"][:n][ex & ~ey]),
               outcome_y_on_c=outcome_counts(Y["outcome"][:n][~ex & ey]))
    if (nx, ny) == ("A", "B"):
        res["divergence"] = divergence(X, Y, n, ex, ey)
    return res


def outcome_counts(o):
    u, k = np.unique(o, return_counts=True)
    return {OUTCOME.get(int(a), str(a)): int(b) for a, b in zip(u, k)}


def stage_map(V, n):
    sel = V["st_idx"] < n
    return {int(f): (kk, cc) for f, kk, cc in zip(V["st_idx"][sel], V["st_kept"][sel], V["st_cand"][sel])}


def divergence(X, Y, n, ex, ey):
    """A vs B (same BP): per frame the first pruning stage whose kept set differs."""
    MX, MY = stage_map(X, n), stage_map(Y, n)
    frames = sorted(set(MX) | set(MY))
    zero = (np.zeros(32, np.uint32), np.zeros(32, np.uint32))
    first, cand_mismatch, diverged = {}, 0, []
    for f in frames:
        kx, cx = MX.get(f, zero)
        ky, cy = MY.get(f, zero)
        dif = np.where(kx != ky)[0]
        if len(dif) == 0:
            continue
        k = int(dif[0])
        first[k] = first.get(k, 0) + 1
        cand_mismatch += int(cx[k] != cy[k])
        diverged.append(f)
    diverged = np.array(diverged, dtype=np.int64)
    disc = np.where(ex ^ ey)[0]
    return dict(frames_with_prune_stage=len(frames), frames_diverged=len(diverged),
                first_divergent_stage_hist={str(k): v for k, v in sorted(first.items())},
                candidate_set_differs_at_first_divergence=cand_mismatch,
                discordant_frames=len(disc), discordant_frames_diverged=int(np.isin(disc, diverged).sum()),
                note="kept-set chain differs at stage k with the same candidate chain = a prune decision changed")


def diag_summary(V):
    cols, s = V["cols"], dict(zip(V["cols"], (int(x) for x in V["diag_sum"])))
    D, idx = V["sp_diag"], V["sp_idx"]
    col = lambda c: D[:, cols.index(c)]
    ok = ~V["err"][idx]
    r = dict(sums=s,
             overturn_rate_intermediate=ratio(s["ov_bits"], s["ov_obs"]),
             pathchunks_with_overturn=ratio(s["ov_pathchunks"], s["pathchunks"]),
             converged_paths_violating_own_assignment=ratio(s["conv_ov_paths"], s["conv_paths"]),
             converged_infeasible=s["conv_infeasible"],
             correct_frames_output_violates_assignment=int((ok & (col("win_ov_bits") > 0)).sum()),
             correct_frames_output_path_infeasible=int((ok & (col("win_infeasible") > 0)).sum()),
             correct_frames_some_converged_candidate_violates=int((ok & (col("conv_ov_paths") > 0)).sum()),
             error_frames_output_violates_assignment=int((~ok & (col("win_ov_bits") > 0)).sum()),
             frames_with_split=int((col("children") > 0).sum()),
             frames_with_prune_stage=int((col("prune_stages") > 0).sum()),
             shadow_diff_stage_frac=ratio(s["shadow_diff_stages"], s["prune_stages"]),
             cons_lost_frac=ratio(s["cons_lost"], s["cons_stages"]),
             cons_lost_shadow_frac=ratio(s["cons_lost_shadow"], s["cons_stages"]),
             max_finite_msg=int(col("max_finite_msg").max()) if len(D) else 0)
    return r


def check_bcp(V, snr):
    d = Path(BCP[snr])
    if not d.exists():
        return "bethe_cp raw missing"
    parts = sorted(d.glob("cur_a2__b*.npz"), key=lambda p: int(p.stem.split("__b")[1]))
    err = np.concatenate([np.load(p)["err"] for p in parts])
    eff = np.concatenate([np.load(p)["eff"] for p in parts])
    b0 = json.load(open(parts[0].with_suffix(".json")))["batches"][0]
    assert b0 == 0 and V["b0"] == 0
    n = min(len(err), len(V["err"]))
    ok = np.array_equal(err[:n], V["err"][:n]) and np.array_equal(eff[:n], np.minimum(V["eff"][:n], 65535).astype(np.uint16))
    return dict(frames=n, identical=bool(ok), fe_bcp=int(err[:n].sum()), fe_A=int(V["err"][:n].sum()))


def check_c9(C, C9):
    n = min(len(C["err"]), len(C9["err"]))
    same = {k: bool(np.array_equal(C[k][:n], C9[k][:n])) for k in ("err", "eff", "scored", "outcome", "latency")}
    same["stage_hashes"] = bool(np.array_equal(C["st_idx"], C9["st_idx"]) and np.array_equal(C["st_kept"], C9["st_kept"]))
    return dict(frames=n, **same, all=all(same.values()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="RESULTS/bsd_hard_assign")
    ap.add_argument("--min-fe", type=int, default=300)
    a = ap.parse_args()
    root = Path(a.root)
    summary = {}
    for snr in (3.0, 4.0):
        rawdir = root / "raw" / f"snr{snr:g}"
        if not rawdir.exists():
            continue
        V = {v: load(rawdir, v) for v in ("A", "B", "C", "C9", "Cnk")}
        V = {k: v for k, v in V.items() if v is not None}
        S = dict(configs={}, paired=[], checks={})
        for k, X in V.items():
            fe, n = int(X["err"].sum()), len(X["err"])
            S["configs"][k] = dict(frames=n, batches=[X["b0"], X["b1"]], fe=fe, fer=fe / n, fe_ok=fe >= a.min_fe,
                                   effort=float(X["eff"].mean()),
                                   effort_incl_scoring=float((X["eff"].astype(np.int64) + X["scored"]).mean()),
                                   latency=float(X["latency"].mean()), outcome_of_errors=outcome_counts(X["outcome"][X["err"]]),
                                   diag=diag_summary(X), so_md5=sorted(X["so_md5"]), lib_commit=sorted(X["lib_commit"]),
                                   core_h=X["seconds"] * max(X["threads"]) / 3600)
        for x, y in PAIRS:
            if x in V and y in V:
                S["paired"].append(paired(V[x], V[y], x, y))
        if "A" in V:
            S["checks"]["A_equals_bethe_cp_cur_a2"] = check_bcp(V["A"], snr)
        if "C" in V and "C9" in V:
            S["checks"]["C_equals_C9"] = check_c9(V["C"], V["C9"])
        summary[f"{snr:g}"] = S
        print(f"\n=== {snr} dB ===")
        print(f"{'cfg':4s} {'frames':>9s} {'FE':>5s} {'FER':>10s} {'eff':>8s} {'eff+sc':>8s} {'ov_rate':>9s} {'conv_viol':>9s} {'killed':>7s} {'core_h':>6s}")
        for k, c in S["configs"].items():
            dg = c["diag"]
            print(f"{k:4s} {c['frames']:9d} {c['fe']:5d} {c['fer']:10.3e} {c['effort']:8.3f} {c['effort_incl_scoring']:8.3f} "
                  f"{dg['overturn_rate_intermediate']:9.2e} {dg['converged_paths_violating_own_assignment']:9.2e} "
                  f"{dg['sums']['killed']:7d} {c['core_h']:6.2f}{'' if c['fe_ok'] else '  <-- FE < %d' % a.min_fe}")
        for p in S["paired"]:
            print(f"{p['pair']}: b {p['b_only_x']} c {p['c_only_y']} both {p['both']} z {p['z']:+.2f} FER ratio "
                  f"{p['fer_ratio']:.3f} CI [{p['fer_ratio_ci95'][0]:.3f}, {p['fer_ratio_ci95'][1]:.3f}]  "
                  f"d_eff {p['effort_diff_mean']:+.3f}+-{p['effort_diff_se']:.3f}")
            if "divergence" in p:
                print("   A-B divergence:", p["divergence"])
        print("checks:", S["checks"])
    (root / "summary.json").write_text(json.dumps(summary, indent=1))
    print(f"\nwrote {root / 'summary.json'}")


if __name__ == "__main__":
    main()
