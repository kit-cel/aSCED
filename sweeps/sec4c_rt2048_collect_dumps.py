# pylint: disable=invalid-name
"""Collect Task 1 dump stages (search S1/S2, validation VAL, W study WS): pairing check, exact beta x T grids,
paired comparisons vs transfer, search ranking and (VAL) the frozen selection.

  collect  --stages S1,S2 --name search   -> RESULTS/sec4c_rt2048/search_summary.json
  collect  --stages VAL,WS --name valid   -> RESULTS/sec4c_rt2048/valid_summary.json
  select   (reads valid_summary.json)    -> RESULTS/sec4c_rt2048/selection.json (+ copy in the doc folder);
                                            refuses to overwrite an existing selection.json (frozen)

Grid: beta 0..8 step 0.25 x T 25..155 step 5 (exact replays of the beta=0/T=155 dumps; the vectorised prefix-min
evaluation below is asserted equal to isit_transfer_dump.Replayer.frame_level on a sub-grid for every point).
Score (rule of docs/isit/transfer_study/selection.json, applied to BSD-2048): gm = geometric mean over the stage's
SNRs of FE(variant @ beta, T) / FE(transfer a2_s0.75 @ beta 5, T 155) on the paired frames; constraint: mean BP
effort (excl. scoring) <= transfer's at EVERY SNR; T <= 155.  Ties (identical FE at every SNR): lower effort (sum of
effort ratios), then smaller T, then larger beta.  The unconstrained lowest-gm candidate (T <= 155) is reported
separately with its effort penalty.  Paired uncertainty: per SNR the 2x2 table (both err / cand only / transfer only)
from the per-frame replays; Poisson bootstrap of the three cells (20000 draws, seed 20261231) -> 95% CI of gm.
NOT `uv run`.
"""
import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sec4c_rt2048_common as C  # noqa: E402

dm = C.dm
BETAS = np.round(np.arange(0, 8.0001, 0.25), 2)
TS = np.arange(25, 156, 5)
REF = "a2_s0.75"
B256T_TAG = "a1_s0.675"
K_EXTRA, TC_DISTINCT, ITERS = dm.K_EXTRA, dm.TC_DISTINCT, dm.ITERS


def load_stage_dumps(stages):
    """{(role, snr): {variant: merged dump dict}} (shards concatenated in batch order; contiguous coverage asserted)."""
    parts = defaultdict(list)
    for st in stages:
        for js in sorted((C.RESULTS / st / "raw").glob("snr*/*/b*_*.json")):
            r = json.load(open(js))
            if r.get("smoke"):
                continue
            parts[(r["role"], r["snr"], r["variant"])].append((r["b0"], r["b1"], r, js.with_suffix(".npz")))
    out = defaultdict(dict)
    meta = defaultdict(dict)
    for (role, snr, tag), lst in sorted(parts.items()):
        lst.sort(key=lambda x: x[0])
        assert lst[0][0] == 0 and all(lst[i][1] == lst[i + 1][0] for i in range(len(lst) - 1)), (role, snr, tag)
        ds = [dict(np.load(p)) for *_x, p in lst]
        m = {}
        for k in ds[0]:
            if k in ("batch_size", "L_c"):
                assert all(np.asarray(d[k]) == np.asarray(ds[0][k]) for d in ds)
                m[k] = ds[0][k]
            else:
                m[k] = np.concatenate([np.atleast_1d(d[k]) for d in ds])
        out[(role, snr)][tag] = m
        meta[(role, snr)][tag] = dict(stage=sorted({x[2]["stage"] for x in lst}), shards=len(lst),
                                      b1=lst[-1][1], frames=int(len(m["root_eff"])),
                                      seconds=sum(x[2]["seconds"] for x in lst),
                                      core_h=sum(x[2]["seconds"] * x[2]["num_threads"] for x in lst) / 3600,
                                      jobs=sorted({str(x[2]["slurm"].get("array_job") or x[2]["slurm"].get("job"))
                                                   for x in lst}),
                                      readback=lst[0][2]["readback_dump"], params=lst[0][2]["params"],
                                      W=lst[0][2]["W"], diagnostics=[x[2]["diagnostics_dump_run"] for x in lst])
    return out, meta


class Fast:
    """Exact beta/T replay via prefix minima (same rule as dm.Replayer.frame_level)."""

    def __init__(self, d):
        self.R = R = dm.Replayer(d)
        self.d = d
        n, ncol = R.minD.shape
        pm = np.full((n, ncol), np.inf)
        pok = np.zeros((n, ncol), bool)
        cur, cok = np.full(n, np.inf), np.zeros(n, bool)
        for c in range(ncol):
            upd = R.minD[:, c] < cur  # strict: the earliest round keeps a tie (lib: first minimum-D freeze)
            cur = np.where(upd, R.minD[:, c], cur)
            cok = np.where(upd, R.minok[:, c], cok)
            pm[:, c], pok[:, c] = cur, cok
        self.pm, self.pok = pm, pok
        self.S0_base = np.minimum.reduce([R.last, R.first_freeze + K_EXTRA, R.first_distinct])
        big = 10 ** 6
        # first round whose min-D freeze is <= thr, for every beta of the grid at once
        self.acc = {}
        for b in BETAS:
            thr = b * R.L_c
            self.acc[float(b)] = np.where(R.minD <= thr, R.cols, big).min(1)
        self.rows = np.arange(n)
        self.gid = np.asarray(d["rec_gid"], np.int64)

    def frame_level(self, beta, T):
        R = self.R
        acc = self.acc.get(float(beta))
        if acc is None:
            acc = np.where(R.minD <= beta * R.L_c, R.cols, 10 ** 6).min(1)
        S = np.minimum(np.minimum(self.S0_base, acc), T // ITERS)
        ok = np.isfinite(self.pm[self.rows, S]) & self.pok[self.rows, S]
        cw = np.isfinite(self.pm[self.rows, S])  # output is a codeword (a freeze exists by S)
        eff = R.cum[self.rows, S]
        ok = np.where(R.has_re, ok, R.base_ok)
        cw = np.where(R.has_re, cw, R.base_ok | np.asarray(self.d["rec_conv"], bool))
        eff = np.where(R.has_re, eff, R.base_eff)
        return ok, eff, cw

    def aggregate(self, beta, T):
        ok, eff, cw = self.frame_level(beta, T)
        return int((~ok).sum()), int(eff.sum()) + R_root(self), int((~ok & ~cw).sum()), int((~ok & cw).sum())

    def fe_gids(self, beta, T):
        ok, _e, _c = self.frame_level(beta, T)
        return set(self.gid[~ok].tolist())


def R_root(f):
    return f.R.root_eff_sum


def check_fast(f):
    for T in (25, 60, 115, 155):
        for b in (0.0, 2.75, 5.0, 8.0):
            ok_r, eff_r = f.R.frame_level(b, T)
            ok_f, eff_f, _cw = f.frame_level(b, T)
            assert np.array_equal(ok_r, ok_f) and np.array_equal(eff_r, eff_f), (b, T)


def collect(stages, name):
    t0 = time.time()
    dumps, meta = load_stage_dumps(stages)
    summ = dict(stages=stages, created=time.strftime("%Y-%m-%d %H:%M:%S"), betas=BETAS.tolist(), Ts=TS.tolist(),
                points={}, provenance=C.provenance())
    for (role, snr), vs in sorted(dumps.items()):
        ref = vs[REF] if REF in vs else next(iter(vs.values()))
        pt = dict(role=role, snr=snr, n_variants=len(vs), variants={}, paired=True)
        for tag, d in sorted(vs.items()):
            same = (len(d["root_eff"]) == len(ref["root_eff"]) and list(d["batch_sha1"]) == list(ref["batch_sha1"])
                    and list(d["batches"]) == list(ref["batches"]))
            # variants with fewer batches (e.g. extra frames for the leaders) are paired on the common prefix only
            if not same:
                pt["paired"] = False
            f = Fast(d)
            check_fast(f)
            fe = np.zeros((len(TS), len(BETAS)), np.int64)
            eff = np.zeros((len(TS), len(BETAS)))
            nocw = np.zeros((len(TS), len(BETAS)), np.int64)
            for i, T in enumerate(TS):
                for j, b in enumerate(BETAS):
                    a, e, nc, _wc = f.aggregate(float(b), int(T))
                    fe[i, j], eff[i, j], nocw[i, j] = a, e / f.R.N, nc
            pt["variants"][tag] = dict(meta[(role, snr)][tag], fe=fe.tolist(), effort=eff.tolist(),
                                       no_cw=nocw.tolist(), batch_sha1_head=list(d["batch_sha1"][:2]))
            C.log(f"{name} {role} {snr:g} {tag}: frames {f.R.N}, FE(5,155) {fe[-1, 20]}, eff {eff[-1, 20]:.2f}, "
                  f"FE(0,155) {fe[-1, 0]}")
        summ["points"][f"{role}|{snr:g}"] = pt
    summ["collect_seconds"] = time.time() - t0
    C.write_json(C.RESULTS / f"{name}_summary.json", summ)
    return summ


def ix(beta, T):
    return int(np.where(TS == T)[0][0]), int(np.where(np.isclose(BETAS, beta))[0][0])


def rank(summ, snrs, role, W=64, constrained=True, variants=None):
    """Best (beta, T) per variant under the rule; returns list sorted by (gm, effort sum, T, -beta)."""
    pts = {s: summ["points"][f"{role}|{s:g}"] for s in snrs}
    ref = {s: pts[s]["variants"][REF] for s in snrs}
    i5, j5 = ix(5.0, 155)
    ref_fe = {s: ref[s]["fe"][i5][j5] for s in snrs}
    ref_eff = {s: ref[s]["effort"][i5][j5] for s in snrs}
    tags = set.intersection(*[set(pts[s]["variants"]) for s in snrs])
    out = []
    for tag in sorted(tags):
        if variants is not None and tag not in variants:
            continue
        if pts[snrs[0]]["variants"][tag]["W"] != W:
            continue
        fe = np.stack([np.asarray(pts[s]["variants"][tag]["fe"], float) for s in snrs])      # [snr, T, beta]
        ef = np.stack([np.asarray(pts[s]["variants"][tag]["effort"], float) for s in snrs])
        rfe = np.asarray([ref_fe[s] for s in snrs], float)[:, None, None]
        ref_ = np.asarray([ref_eff[s] for s in snrs], float)[:, None, None]
        ratio = np.maximum(fe, 0.5) / rfe
        gm = np.exp(np.log(ratio).mean(0))
        er = ef / ref_
        feas = (er <= 1.0 + 1e-12).all(0) if constrained else np.ones(gm.shape, bool)
        if not feas.any():
            continue
        # lexicographic: gm, sum of effort ratios, T, -beta
        cand = [(round(float(gm[i, j]), 12), float(er[:, i, j].sum()), int(TS[i]), -float(BETAS[j]), i, j)
                for i, j in zip(*np.nonzero(feas))]
        g, es, T, mb, i, j = min(cand)
        out.append(dict(variant=tag, beta=-mb, T=T, gm=g, fe=[int(x) for x in fe[:, i, j]],
                        ref_fe=[int(ref_fe[s]) for s in snrs], fe_ratio=[float(x) for x in ratio[:, i, j]],
                        effort=[float(x) for x in ef[:, i, j]], ref_effort=[float(ref_eff[s]) for s in snrs],
                        effort_ratio=[float(x) for x in er[:, i, j]], effort_ratio_sum=es, snrs=list(snrs),
                        fe_at_b5_T155=[int(x) for x in fe[:, i5, j5]],
                        effort_at_b5_T155=[float(x) for x in ef[:, i5, j5]]))
    out.sort(key=lambda r: (r["gm"], r["effort_ratio_sum"], r["T"], -r["beta"]))
    return out


def paired_gm_ci(stages, snrs, role, cands, nd=20000, seed=20261231):
    """2x2 per SNR (cand vs transfer @ 5/155) from per-frame replays; Poisson bootstrap of gm."""
    dumps, _meta = load_stage_dumps(stages)
    rng = np.random.default_rng(seed)
    res = []
    fast = {}
    for c in cands:
        cells = []
        for s in snrs:
            vs = dumps[(role, s)]
            for tag in (REF, c["variant"]):
                if (s, tag) not in fast:
                    fast[(s, tag)] = Fast(vs[tag])
            a = fast[(s, c["variant"])].fe_gids(c["beta"], c["T"])
            r = fast[(s, REF)].fe_gids(5.0, 155)
            cells.append((len(a & r), len(a - r), len(r - a)))
        cl = np.asarray(cells, float)  # [snr, 3]
        draws = rng.poisson(cl[None, :, :], size=(nd,) + cl.shape)
        num = np.maximum(draws[:, :, 0] + draws[:, :, 1], 0.5)
        den = np.maximum(draws[:, :, 0] + draws[:, :, 2], 0.5)
        g = np.exp(np.log(num / den).mean(1))
        res.append(dict(variant=c["variant"], beta=c["beta"], T=c["T"], cells_both_cand_ref=cells,
                        gm=float(np.exp(np.log(np.maximum(cl[:, 0] + cl[:, 1], .5) / (cl[:, 0] + cl[:, 2])).mean())),
                        gm_ci95=[float(np.percentile(g, 2.5)), float(np.percentile(g, 97.5))]))
    return res


def fixed_point(summ, snrs, role, tag, beta, T):
    """FE / effort of variant tag at a fixed (beta, T) vs transfer, on the stage's frames."""
    i, j = ix(beta, T)
    i5, j5 = ix(5.0, 155)
    out = dict(variant=tag, beta=beta, T=T, fe=[], ref_fe=[], fe_ratio=[], effort=[], effort_ratio=[])
    for s in snrs:
        pt = summ["points"][f"{role}|{s:g}"]["variants"]
        fe, rf = pt[tag]["fe"][i][j], pt[REF]["fe"][i5][j5]
        ef, re_ = pt[tag]["effort"][i][j], pt[REF]["effort"][i5][j5]
        out["fe"].append(fe)
        out["ref_fe"].append(rf)
        out["fe_ratio"].append(fe / rf)
        out["effort"].append(ef)
        out["effort_ratio"].append(ef / re_)
    out["gm"] = float(np.exp(np.mean(np.log(np.maximum(out["fe"], 0.5) / np.asarray(out["ref_fe"], float)))))
    return out


def select(a, summ, rk, rku):
    """Apply the rule on the VALIDATION stream and freeze RESULTS/sec4c_rt2048/selection.json (never overwritten)."""
    sel_path = C.RESULTS / "selection.json"
    if sel_path.exists():
        raise SystemExit(f"{sel_path} exists (frozen); refusing to overwrite")
    snrs = [float(x) for x in a.snrs.split(",")]
    assert a.role == "rt2048_valid" and snrs == [3.0, 3.5, 4.0], (a.role, snrs)
    stages = a.stages.split(",")
    best = rk[0] if rk else None
    fallback = best is None or best["variant"] == REF and best["beta"] == 5.0 and best["T"] == 155
    ci_rows = paired_gm_ci(stages, snrs, a.role, rk[:8] + rku[:1])
    # T binding check for the unconstrained optimum: does FE drop from T-5 to T = 155?
    u = rku[0]
    i155, jb = ix(u["beta"], 155)
    i150, _ = ix(u["beta"], 150)
    tbind = {f"{s:g}": [summ["points"][f"{a.role}|{s:g}"]["variants"][u["variant"]]["fe"][i150][jb],
                        summ["points"][f"{a.role}|{s:g}"]["variants"][u["variant"]]["fe"][i155][jb]] for s in snrs}
    sel = dict(
        frozen_at=time.strftime("%Y-%m-%d %H:%M:%S %Z"),
        rule=("validation stream rt2048_valid (role 10), 3.0 / 3.5 / 4.0 dB, BSD-2048 (W0 1024 / W 64): minimize the "
              "geometric-mean FE ratio vs transfer (a2_s0.75, beta 5, T 155) subject to mean BP effort (excl. scoring) "
              "<= transfer at EVERY SNR; beta 0..8 step 0.25, T 25..155 step 5 by exact replay; exact ties -> lower "
              "effort (sum of effort ratios), then smaller T, then larger beta; transfer is the fallback "
              "(rule of docs/isit/transfer_study/selection.json)"),
        source=str(C.RESULTS / "valid_summary.json"), stages=stages,
        frames={f"{s:g}": summ["points"][f"{a.role}|{s:g}"]["variants"][REF]["frames"] for s in snrs},
        retuned=None if best is None else dict(
            variant=best["variant"], alpha=C.parse_vtag(best["variant"])[0]["alpha"],
            ms_scale=C.parse_vtag(best["variant"])[0]["ms_scale"], beta=best["beta"], T=best["T"], gm=best["gm"],
            val_fe=dict(zip([f"{s:g}" for s in snrs], zip(best["fe"], best["ref_fe"]))),
            val_ratio=dict(zip([f"{s:g}" for s in snrs], best["fe_ratio"])),
            val_effort_ratio=dict(zip([f"{s:g}" for s in snrs], best["effort_ratio"])),
            val_effort=dict(zip([f"{s:g}" for s in snrs], best["effort"])), fallback_to_transfer=fallback),
        b256t_on_validation=fixed_point(summ, snrs, a.role, B256T_TAG, 5.0, 130),
        transfer_on_validation=fixed_point(summ, snrs, a.role, REF, 5.0, 155),
        unconstrained_lowest_fer=dict(u, label="UNCONSTRAINED (effort not limited, T <= 155) -- not the selection",
                                      fe_at_T150_vs_T155=tbind,
                                      T_binding=any(v[1] < v[0] for v in tbind.values())),
        ranking_constrained_top10=rk[:10], ranking_unconstrained_top5=rku[:5], paired_gm_ci=ci_rows,
        provenance=C.provenance())
    C.write_json(sel_path, sel)
    C.DOCS.mkdir(parents=True, exist_ok=True)
    C.write_json(C.DOCS / "selection.json", sel)
    print(json.dumps({k: sel[k] for k in ("frozen_at", "retuned", "unconstrained_lowest_fer")}, indent=1, default=str))
    for r in ci_rows:
        print(f"  paired gm {r['variant']} b{r['beta']:g} T{r['T']}: {r['gm']:.3f} "
              f"[{r['gm_ci95'][0]:.3f}, {r['gm_ci95'][1]:.3f}] cells {r['cells_both_cand_ref']}")


def print_rank(title, rk, n=30):
    print(f"\n### {title}")
    print("| # | variant | beta | T | gm | FE (ref) | FE ratio | effort ratio |")
    print("|---|---|---|---|---|---|---|---|")
    for k, r in enumerate(rk[:n]):
        print(f"| {k + 1} | {r['variant']} | {r['beta']:g} | {r['T']} | {r['gm']:.3f} | "
              + ", ".join(f"{a} ({b})" for a, b in zip(r["fe"], r["ref_fe"])) + " | "
              + ", ".join(f"{x:.3f}" for x in r["fe_ratio"]) + " | "
              + ", ".join(f"{x:.3f}" for x in r["effort_ratio"]) + " |")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("collect", "rank", "select"))
    ap.add_argument("--stages", default="S1")
    ap.add_argument("--name", default="search")
    ap.add_argument("--snrs", default="3.0,3.5")
    ap.add_argument("--role", default="rt2048_search")
    a = ap.parse_args()
    stages = a.stages.split(",")
    snrs = [float(x) for x in a.snrs.split(",")]
    if a.cmd == "collect":
        collect(stages, a.name)
    summ = json.load(open(C.RESULTS / f"{a.name}_summary.json"))
    rk = rank(summ, snrs, a.role)
    rku = rank(summ, snrs, a.role, constrained=False)
    print_rank(f"{a.name}: constrained (effort <= transfer at every SNR), SNRs {snrs}", rk)
    print_rank(f"{a.name}: unconstrained (T <= 155)", rku, n=10)
    out = dict(constrained=rk, unconstrained=rku, snrs=snrs, role=a.role, stages=stages,
               created=time.strftime("%Y-%m-%d %H:%M:%S"))
    if a.cmd == "select":
        return select(a, summ, rk, rku)
    if a.cmd in ("rank", "collect"):
        top = rk[:6]
        out["paired_ci_top"] = paired_gm_ci(stages, snrs, a.role, top + rku[:1])
        for r in out["paired_ci_top"]:
            print(f"  paired gm {r['variant']} b{r['beta']:g} T{r['T']}: {r['gm']:.3f} "
                  f"[{r['gm_ci95'][0]:.3f}, {r['gm_ci95'][1]:.3f}] cells {r['cells_both_cand_ref']}")
        C.write_json(C.RESULTS / f"{a.name}_rank.json", out)


if __name__ == "__main__":
    main()
