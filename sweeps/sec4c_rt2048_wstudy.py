# pylint: disable=invalid-name
"""Task 1 W study (reported separately from the fixed-W study): beam width W in {32, 64, 128, 256} at the selected
(alpha, ms_scale) = selection.json "retuned", W0 = 1024 fixed (peak 2048 unchanged), on the VALIDATION frames
(role rt2048_valid; W 64 = the VAL dump, W != 64 = the WS dumps; same batches -> paired).

Per W: (a) the fixed selected point (beta, T of the selection), (b) the constrained optimum under the same rule
(gm FE ratio vs transfer a2_s0.75 @ beta 5 / T 155, effort <= transfer at every SNR, beta 0..8 / T 25..155 by exact
replay).  Paired comparison vs the selected W 64 configuration: per SNR 2x2 cells, gm ratio with Poisson bootstrap
95% CI (20000 draws).  "Meaningful" (decided before looking at test data): gm ratio vs selected W 64 <= 0.90 with the
CI upper bound < 1 at equal-or-lower effort constraint -> only then a 4.0 dB extension / test run.
  .venv-isit/bin/python sweeps/sec4c_rt2048_wstudy.py [--snrs 3.0,3.5]  -> RESULTS/sec4c_rt2048/wstudy.json
NOT `uv run`.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sec4c_rt2048_common as C  # noqa: E402
import sec4c_rt2048_collect_dumps as cd  # noqa: E402

REF = cd.REF


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snrs", default="3.0,3.5")
    ap.add_argument("--widths", default="32,64,128,256,512")
    ap.add_argument("--freeze", action="store_true",
                    help="write the frozen W-study pick RESULTS/sec4c_rt2048/w_selection.json (3 SNRs required)")
    a = ap.parse_args()
    snrs = [float(x) for x in a.snrs.split(",")]
    sel = json.load(open(C.RESULTS / "selection.json"))
    r = sel["retuned"]
    base_tag = r["variant"]
    dumps, meta = cd.load_stage_dumps(["VAL", "WS"])
    role = "rt2048_valid"
    tags = {W: (base_tag if W == 64 else f"{base_tag}_W{W}") for W in map(int, a.widths.split(","))}
    fast = {}
    grids = {}
    for s in snrs:
        vs = dumps[(role, s)]
        ref_sha = list(vs[REF]["batch_sha1"])
        for W, tag in list(tags.items()) + [(0, REF)]:
            if tag not in vs:
                continue
            assert list(vs[tag]["batch_sha1"]) == ref_sha, (s, tag)
            f = cd.Fast(vs[tag])
            cd.check_fast(f)
            fast[(s, tag)] = f
            fe = np.zeros((len(cd.TS), len(cd.BETAS)), np.int64)
            ef = np.zeros((len(cd.TS), len(cd.BETAS)))
            for i, T in enumerate(cd.TS):
                for j, b in enumerate(cd.BETAS):
                    x, e, _nc, _wc = f.aggregate(float(b), int(T))
                    fe[i, j], ef[i, j] = x, e / f.R.N
            grids[(s, tag)] = (fe, ef)
    i5, j5 = cd.ix(5.0, 155)
    isel, jsel = cd.ix(r["beta"], r["T"])
    ref_fe = np.asarray([grids[(s, REF)][0][i5, j5] for s in snrs], float)
    ref_ef = np.asarray([grids[(s, REF)][1][i5, j5] for s in snrs], float)
    rng = np.random.default_rng(20261231)
    out = dict(created=time.strftime("%Y-%m-%d %H:%M:%S"), snrs=snrs, selection=r, W0=C.W0_DEF, rows={},
               rule=__doc__.split("\n\n")[1])
    base_gids = {s: fast[(s, base_tag)].fe_gids(r["beta"], r["T"]) for s in snrs}
    for W, tag in sorted(tags.items()):
        if not all((s, tag) in grids for s in snrs):
            continue
        fe = np.stack([grids[(s, tag)][0] for s in snrs]).astype(float)
        ef = np.stack([grids[(s, tag)][1] for s in snrs])
        ratio = np.maximum(fe, 0.5) / ref_fe[:, None, None]
        gm = np.exp(np.log(ratio).mean(0))
        er = ef / ref_ef[:, None, None]
        feas = (er <= 1 + 1e-12).all(0)
        cand = [(round(float(gm[i, j]), 12), float(er[:, i, j].sum()), int(cd.TS[i]), -float(cd.BETAS[j]), i, j)
                for i, j in zip(*np.nonzero(feas))]
        g, _es, T, mb, i, j = min(cand)
        rowd = dict(W=W, variant=tag, fixed_point=dict(beta=r["beta"], T=r["T"], fe=fe[:, isel, jsel].tolist(),
                                                       effort=ef[:, isel, jsel].tolist(),
                                                       effort_ratio=er[:, isel, jsel].tolist(),
                                                       gm=float(gm[isel, jsel])),
                    constrained=dict(beta=-mb, T=T, gm=g, fe=fe[:, i, j].tolist(), effort=ef[:, i, j].tolist(),
                                     effort_ratio=er[:, i, j].tolist()),
                    frames=[meta[(role, s)][tag]["frames"] for s in snrs],
                    dump_core_h=sum(meta[(role, s)][tag]["core_h"] for s in snrs),
                    peak_max=max(d["peak_max"] for s in snrs for d in meta[(role, s)][tag]["diagnostics"]))
        # paired vs the selected W 64 point, for (a) fixed point and (b) the constrained optimum
        for key, (bb, TT) in (("fixed_point", (r["beta"], r["T"])), ("constrained", (-mb, T))):
            cells = []
            for s in snrs:
                ga = fast[(s, tag)].fe_gids(bb, TT)
                gb = base_gids[s]
                cells.append((len(ga & gb), len(ga - gb), len(gb - ga)))
            cl = np.asarray(cells, float)
            dr = rng.poisson(cl[None], size=(20000,) + cl.shape)
            gr = np.exp(np.log(np.maximum(dr[:, :, 0] + dr[:, :, 1], .5) / np.maximum(dr[:, :, 0] + dr[:, :, 2], .5))
                        .mean(1))
            pt = float(np.exp(np.log(np.maximum(cl[:, 0] + cl[:, 1], .5) / np.maximum(cl[:, 0] + cl[:, 2], .5)).mean()))
            rowd[key]["vs_selected_W64"] = dict(cells_both_W_W64=cells, gm_ratio=pt,
                                                ci95=[float(np.percentile(gr, 2.5)), float(np.percentile(gr, 97.5))])
        c = rowd["constrained"]["vs_selected_W64"]
        rowd["meaningful"] = bool(W != 64 and c["gm_ratio"] <= 0.90 and c["ci95"][1] < 1.0)
        out["rows"][str(W)] = rowd
        print(f"W {W:>3}: fixed b{r['beta']:g}/T{r['T']}: FE {rowd['fixed_point']['fe']} eff.ratio "
              f"{np.round(rowd['fixed_point']['effort_ratio'], 3).tolist()} gm {rowd['fixed_point']['gm']:.3f} vs W64 "
              f"{rowd['fixed_point']['vs_selected_W64']['gm_ratio']:.3f} {np.round(rowd['fixed_point']['vs_selected_W64']['ci95'], 3).tolist()}"
              f" | constrained b{-mb:g}/T{T}: FE {rowd['constrained']['fe']} eff.ratio "
              f"{np.round(rowd['constrained']['effort_ratio'], 3).tolist()} gm {g:.3f} vs W64 {c['gm_ratio']:.3f} "
              f"{np.round(c['ci95'], 3).tolist()} meaningful={rowd['meaningful']} core-h {rowd['dump_core_h']:.1f}")
    out["any_meaningful"] = any(v["meaningful"] for v in out["rows"].values())
    C.write_json(C.RESULTS / f"wstudy_{'_'.join(f'{s:g}' for s in snrs)}.json", out)
    if a.freeze:
        path = C.RESULTS / "w_selection.json"
        if path.exists():
            raise SystemExit(f"{path} exists (frozen)")
        assert snrs == [3.0, 3.5, 4.0], snrs
        rows = sorted(out["rows"].values(), key=lambda v: (v["constrained"]["gm"], sum(v["constrained"]["effort_ratio"]),
                                                          v["constrained"]["T"], v["W"]))
        best = rows[0]
        ws = dict(frozen_at=time.strftime("%Y-%m-%d %H:%M:%S %Z"),
                  rule=("W study (separate from the fixed-W selection): W in " + a.widths + " at the selected alpha / "
                        "scale, W0 1024; per W the selection rule (gm FE ratio vs transfer, effort <= transfer at every "
                        "validation SNR 3.0 / 3.5 / 4.0 dB, beta / T by exact replay); pick = lowest gm over W (ties: "
                        "lower effort, smaller T, smaller W); taken to test only if 'meaningful' vs the selected W 64 "
                        "(gm ratio <= 0.90 and paired 95% CI upper bound < 1)"),
                  W=best["W"], alpha=r["alpha"], ms_scale=r["ms_scale"], beta=best["constrained"]["beta"],
                  T=best["constrained"]["T"], gm=best["constrained"]["gm"], val_fe=best["constrained"]["fe"],
                  val_effort_ratio=best["constrained"]["effort_ratio"],
                  vs_selected_W64=best["constrained"]["vs_selected_W64"], take_to_test=bool(best["meaningful"]),
                  table=out["rows"], provenance=C.provenance())
        C.write_json(path, ws)
        C.write_json(C.DOCS / "w_selection.json", ws)
        print("FROZEN", json.dumps({k: ws[k] for k in ("frozen_at", "W", "alpha", "ms_scale", "beta", "T", "gm",
                                                         "val_fe", "val_effort_ratio", "take_to_test")}))


if __name__ == "__main__":
    main()
