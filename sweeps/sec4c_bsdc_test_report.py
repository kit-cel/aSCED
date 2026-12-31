# pylint: disable=invalid-name
"""Task 2 TEST report: BSD + completion (RESULTS/sec4c_bsdc/test, sweeps/sec4c_bsdc_run.py, role test, paired
batches of sweeps/isit_ec128_bigB_batches.json + extension batches) against the per-frame reference decoders on the
SAME TEST frames (llr_sha1 asserted batch by batch):
  bsd256 / bsd256rt / ec   RESULTS/isit_ec128/raw/main      (job 620252)
  bsd1024 / bsd2048        RESULTS/isit_ec128_bigB/raw/b1024, b2048 (job 620686)
and the literature / ML curves (docs/isit/ec128/ccsds128_references.csv: NBP-D(10,4,4), BP-MBS, NN-MBS;
docs/isit/figures/data/figccsds128_ml.dat: ML/OSD-4), and Task 1's retuned BSD-2048 if
RESULTS/sec4c_rt2048/summary.json exists (curve only, read as found).

Rules (as in the EC128 study, sweeps/isit_ec128_report.py): FER CI Clopper-Pearson 95 %; exact McNemar on the
discordant frames; required Eb/N0 = log10 FER linear in dB between the bracketing points, reported only where both
curves bracket the target; gain = Eb/N0(ref) - Eb/N0(decoder) (> 0: decoder better).  Simulated-vs-simulated gains
use the PAIRED frames (the reference batches) for both curves, with 95 % CIs from (i) a paired multinomial bootstrap
over the four 2x2 cells per point and (ii) independent Poisson draws (isit_ec128_report.bootstrap, 20000 draws).
Share of the EC gain retained = gain(decoder vs BSD-256) / gain(EC vs BSD-256), CI from a joint paired bootstrap
over the 8 cells of (decoder, EC, BSD-256) per point.  FER tables also list the totals over all decoded frames
(paired + extension batches; >= 300 FE asserted).  Literature gains: no CI (other frames).
  .venv-isit/bin/python sweeps/sec4c_bsdc_test_report.py [--configs a,b,...] [--out RESULTS/sec4c_bsdc/summary.json]
NOT `uv run`.
"""
import argparse
import csv
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import isit_ec128_report as er  # noqa: E402
import sec4c_bsdc_screen_report as sr  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SNRS = (2.0, 2.5, 3.0, 3.5, 4.0)
TARGETS = (1e-2, 1e-3, 1e-4)
PAIRED = json.load(open(ROOT / "sweeps/isit_ec128_bigB_batches.json"))["points"]
REFS = {"bsd256": ("RESULTS/isit_ec128/raw/main", "BSD-256 (5G parameters)", 620252),
        "bsd256rt": ("RESULTS/isit_ec128/raw/main", "BSD-256 retuned", 620252),
        "ec": ("RESULTS/isit_ec128/raw/main", "EC (S1)", 620252),
        "bsd1024": ("RESULTS/isit_ec128_bigB/raw/b1024", "BSD-1024", 620686),
        "bsd2048": ("RESULTS/isit_ec128_bigB/raw/b2048", "BSD-2048", 620686)}
SAME_WIDTH = {256: "bsd256", 1024: "bsd1024", 2048: "bsd2048"}


def ref_point(dec, snr):
    root = ROOT / REFS[dec][0] / f"snr{snr:g}"
    files = {int(p.stem[1:]): p for p in root.glob("shard*/b*.npz")}
    batches = PAIRED[f"{snr:g}"]["batches"]
    fe, nocw, sha = [], [], {}
    eff = lat_sum = 0
    lat_max = peak = 0
    for b in batches:
        z = np.load(files[b])
        n = int(z["n_frames"])
        idx = z["idx"]
        f = np.zeros(n, bool)
        f[idx] = z[f"{dec}__fe"]
        c = np.zeros(n, bool)
        c[idx] = z[f"{dec}__fe"] & ~z[f"{dec}__conv"].astype(bool)
        fe.append(f)
        nocw.append(c)
        sha[str(b)] = str(z["llr_sha1"])
        th = z[f"{dec}__triv_effort_hist"]
        eff += int(z[f"{dec}__effort"].astype(np.int64).sum()) + int((np.arange(len(th)) * th).sum())
        lh = z[f"{dec}__triv_latency_hist"]
        lat_sum += int(z[f"{dec}__latency"].astype(np.int64).sum()) + int((np.arange(len(lh)) * lh).sum())
        lat_max = max(lat_max, int(z[f"{dec}__latency"].max(initial=0)), len(lh) - 1)
        peak = max(peak, int(z[f"{dec}__peak"].max(initial=1)))
    fe, nocw = np.concatenate(fe), np.concatenate(nocw)
    return dict(fe=fe, nocw=nocw, sha=sha, frames=len(fe), effort=eff / len(fe), latency_mean=lat_sum / len(fe),
                latency_max=lat_max, peak=peak, batches=list(batches))


def own_point(root, cfg, snr):
    vdir = Path(root) / "raw" / cfg / f"snr{snr:g}"
    p = sr.load_point(vdir)
    batches = np.asarray(p["ids"] // 1_000_000)
    paired = np.isin(batches, PAIRED[f"{snr:g}"]["batches"])
    order_ok = np.all(np.diff(p["ids"]) > 0)
    assert order_ok
    return p, paired


def cells(a, b):
    return (int((~a & ~b).sum()), int((a & ~b).sum()), int((~a & b).sum()), int((a & b).sum()))


def joint_retention(pts, rng, nboot=er.NBOOT):
    """pts: per SNR dict(frames, joint=8 counts of (own, ec, bsd256) error patterns, index = 4 own + 2 ec + bsd)."""
    xs = [p["snr"] for p in pts]
    F = {k: np.empty((nboot, len(xs))) for k in ("own", "ec", "bsd")}
    F0 = {k: np.empty(len(xs)) for k in ("own", "ec", "bsd")}
    for j, p in enumerate(pts):
        c = np.asarray(p["joint"], float)
        n = c.sum()
        d = rng.multinomial(int(n), c / n, size=nboot)
        pat = np.arange(8)
        for k, bit in (("own", 4), ("ec", 2), ("bsd", 1)):
            m = (pat & bit) > 0
            F[k][:, j] = d[:, m].sum(axis=1) / n
            F0[k][j] = c[m].sum() / n
    out = {}
    for t in TARGETS:
        x0 = {k: er.crossing(xs, F0[k], t) for k in F0}
        if any(v is None for v in x0.values()):
            out[f"{t:.0e}"] = None
            continue
        g_own0, g_ec0 = x0["bsd"] - x0["own"], x0["bsd"] - x0["ec"]
        xb = {k: er.crossing_many(xs, F[k], t) for k in F}
        g_own, g_ec = xb["bsd"] - xb["own"], xb["bsd"] - xb["ec"]
        r = g_own / g_ec
        ok = np.isfinite(r) & (np.abs(g_ec) > 1e-9)
        out[f"{t:.0e}"] = dict(gain_own_vs_bsd256=g_own0, gain_ec_vs_bsd256=g_ec0, share=g_own0 / g_ec0,
                               share_ci95=[float(np.percentile(r[ok], 2.5)), float(np.percentile(r[ok], 97.5))],
                               gap_to_ec=x0["own"] - x0["ec"],
                               gap_to_ec_ci95=[float(np.percentile((xb["own"] - xb["ec"])[ok], 2.5)),
                                               float(np.percentile((xb["own"] - xb["ec"])[ok], 97.5))],
                               draws=int(ok.sum()))
    return out


def literature():
    ext = {}
    with open(ROOT / "docs/isit/ec128/ccsds128_references.csv") as f:
        rows = list(csv.DictReader(f))
    for col, name in (("nbp_d_10_4_4", "NBP-D(10,4,4)"), ("bp_mbs", "BP-MBS"), ("nn_mbs", "NN-MBS")):
        pts = [(float(r["ebn0_db"]), float(r[col])) for r in rows if r[col]]
        ext[name] = ([p[0] for p in pts], [p[1] for p in pts])
    xs, ys = [], []
    for line in open(ROOT / "docs/isit/figures/data/figccsds128_ml.dat"):
        if line.startswith("#") or line.startswith("ebn0") or not line.strip():
            continue
        a = line.split()
        xs.append(float(a[0]))
        ys.append(float(a[1]))
    ext["ML/OSD-4"] = (xs, ys)
    return ext


def rt2048():
    p = ROOT / "RESULTS/sec4c_rt2048/summary.json"
    if not p.exists():
        return None
    return dict(path=str(p.relative_to(ROOT)), content=json.load(open(p)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="RESULTS/sec4c_bsdc/test")
    ap.add_argument("--configs", default=None)
    ap.add_argument("--out", default="RESULTS/sec4c_bsdc/test_report.json")
    a = ap.parse_args()
    root = ROOT / a.dir
    cfgs = a.configs.split(",") if a.configs else sorted(p.name for p in (root / "raw").iterdir())
    rng = np.random.default_rng(20261231)
    refs = {d: {x: ref_point(d, x) for x in SNRS} for d in REFS}
    for x in SNRS:  # every reference decoded exactly the paired frames
        for d in REFS:
            assert refs[d][x]["sha"] == refs["bsd256"][x]["sha"], (d, x)
    rep = dict(rules=__doc__.split("\n\n")[1], references={d: dict(source=REFS[d][0], label=REFS[d][1], job=REFS[d][2])
                                                             for d in REFS},
               ref_points={d: {f"{x:g}": dict(frames=v["frames"], fe=int(v["fe"].sum()), fer=float(v["fe"].mean()),
                                              nocw=int(v["nocw"].sum()), effort=v["effort"],
                                              latency_mean=v["latency_mean"], latency_max=v["latency_max"],
                                              peak=v["peak"]) for x, v in refs[d].items()} for d in REFS},
               configs={})
    ext = literature()
    req_ext = {n: {f"{t:.0e}": er.crossing(xs, ys, t) for t in TARGETS} for n, (xs, ys) in ext.items()}
    req_ref = {d: {f"{t:.0e}": er.crossing(SNRS, [refs[d][x]["fe"].mean() for x in SNRS], t) for t in TARGETS}
               for d in REFS}
    rep["required_ebn0_refs"] = req_ref
    rep["required_ebn0_literature"] = req_ext
    rep["rt2048"] = rt2048()
    for c in cfgs:
        pts, pair_pts, joint = {}, {d: [] for d in REFS}, []
        for x in SNRS:
            p, paired = own_point(root, c, x)
            meta = p["meta"]
            for b, s in refs["bsd256"][x]["sha"].items():
                assert p["sha"][b] == s, (c, x, b, "llr_sha1 differs from the reference frames")
            fe_p = p["fe"][paired]
            assert fe_p.size == refs["bsd256"][x]["frames"], (c, x, "paired frames missing")
            bc = p["bsdc"]
            trig = bc[:, 0] == 1
            spec = meta["configs"]["spec"]
            B = int(spec["B"])
            sw = refs[SAME_WIDTH[B]][x] if B in SAME_WIDTH else None
            lh = p["lat_hist"]
            pt = dict(frames=p["frames"], fe=int(p["fe"].sum()), fer=float(p["fe"].mean()),
                      fer_ci95_cp=er.cp_ci(int(p["fe"].sum()), p["frames"]), nocw_fe=int(p["nocw"].sum()),
                      paired_frames=int(fe_p.size), paired_fe=int(fe_p.sum()), ext_batches=int(len(set(
                          (p["ids"][~paired] // 1_000_000).tolist()))),
                      mean_effort=p["effort_sum"] / p["frames"], latency_mean=float(
                          (np.arange(len(lh)) * lh).sum() / p["frames"]), latency_max=int(len(lh) - 1),
                      latency_p999=sr.lat_q(lh, 0.999), peak=p["peak"],
                      triggered=int(trig.sum()), trig_rate=float(trig.mean()),
                      trig_cons=int((trig & (bc[:, 7] > 0)).sum()), trig_found=int((trig & (bc[:, 4] > 0)).sum()),
                      trig_correct=int((trig & ~p["fe"]).sum()),
                      comp_effort_per_frame=float(bc[:, 5].sum() / p["frames"]),
                      comp_effort_per_trig=float(bc[trig, 5].mean()) if trig.any() else 0.0,
                      comp_latency_max=int(bc[:, 6].max(initial=0)),
                      jobs=sorted({str(json.load(open(j)).get("slurm", {}).get("array_job"))
                                   for j in (root / "raw" / c / f"snr{x:g}").glob("shard*.json")}))
            assert pt["fe"] >= 300, (c, x, pt["fe"], "fewer than 300 frame errors")
            for d in REFS:
                r = refs[d][x]
                cl = cells(fe_p, r["fe"])
                pair_pts[d].append(dict(snr=x, frames=int(fe_p.size), cells=cl))
                pt.setdefault("paired", {})[d] = dict(cells=cl, mcnemar_p=er.mcnemar_exact(cl[2], cl[1]),
                                                       fe_ratio=(cl[1] + cl[3]) / max(1, cl[2] + cl[3]))
            if sw is not None:
                swf, swn = sw["fe"], sw["nocw"]
                pt["vs_same_width_bsd"] = dict(
                    ref=SAME_WIDTH[B], ref_fe=int(swf.sum()), ref_nocw=int(swn.sum()),
                    nocw_recovered=int((swn & ~fe_p).sum()), wrongcw_recovered=int((swf & ~swn & ~fe_p).sum()),
                    new_errors=int((~swf & fe_p).sum()),
                    effort_ratio=pt["mean_effort"] / sw["effort"], d_effort=pt["mean_effort"] - sw["effort"],
                    ref_effort=sw["effort"], ref_latency_max=sw["latency_max"], ref_peak=sw["peak"])
            pt["effort_ratio_vs_ec"] = pt["mean_effort"] / refs["ec"][x]["effort"]
            pt["effort_ratio_vs_bsd256"] = pt["mean_effort"] / refs["bsd256"][x]["effort"]
            pat = 4 * fe_p.astype(int) + 2 * refs["ec"][x]["fe"].astype(int) + refs["bsd256"][x]["fe"].astype(int)
            joint.append(dict(snr=x, frames=int(fe_p.size), joint=np.bincount(pat, minlength=8).tolist()))
            pts[f"{x:g}"] = pt
        curve_paired = [pts[f"{x:g}"]["paired_fe"] / pts[f"{x:g}"]["paired_frames"] for x in SNRS]
        curve_all = [pts[f"{x:g}"]["fer"] for x in SNRS]
        req = {f"{t:.0e}": dict(paired=er.crossing(SNRS, curve_paired, t), all=er.crossing(SNRS, curve_all, t))
               for t in TARGETS}
        gains = {d: er.bootstrap(pair_pts[d], d, TARGETS, rng) for d in REFS}
        lit = {n: {T: (None if req_ext[n][T] is None or req[T]["paired"] is None else req_ext[n][T] - req[T]["paired"])
                   for T in req} for n in ext}
        rep["configs"][c] = dict(spec=meta["configs"]["spec"], readback=meta["configs"]["readback"],
                                 provenance=meta["provenance"], points=pts, required_ebn0=req,
                                 gains_vs_refs=gains, gains_vs_literature=lit,
                                 ec_gain_retention=joint_retention(joint, rng))
    Path(ROOT / a.out).write_text(json.dumps(rep, indent=1, default=float))
    for c, r in rep["configs"].items():
        print(c)
        for x in SNRS:
            p = r["points"][f"{x:g}"]
            print(f"  {x:g} dB FE {p['fe']}/{p['frames']} FER {p['fer']:.3e} eff {p['mean_effort']:.1f} "
                  f"lat {p['latency_max']} peak {p['peak']} trig {p['triggered']} "
                  f"vs same-width: {p.get('vs_same_width_bsd', {}).get('nocw_recovered')}/"
                  f"{p.get('vs_same_width_bsd', {}).get('ref_nocw')} new {p.get('vs_same_width_bsd', {}).get('new_errors')}")
        for T, g in r["required_ebn0"].items():
            print(f"  {T}: Eb/N0 {g}")
        for d, g in r["gains_vs_refs"].items():
            print(f"  vs {d}: " + "; ".join(
                f"{T} {v['gain']:+.3f} [{v['paired_multinomial']['ci95'][0]:+.3f},{v['paired_multinomial']['ci95'][1]:+.3f}]"
                for T, v in g.items() if v))
        print("  retention:", {T: (None if v is None else (round(v["share"], 3), [round(q, 3) for q in v["share_ci95"]]))
                               for T, v in r["ec_gain_retention"].items()})
        print("  literature:", {n: {T: (None if v is None else round(v, 3)) for T, v in g.items()}
                                for n, g in r["gains_vs_literature"].items()})


if __name__ == "__main__":
    main()
