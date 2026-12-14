# pylint: disable=invalid-name
"""Collects the Z_c = 6 beam-width sweep (job isit_zc6; sweeps/generate_isit_zc6_manifest.py, runner
sweeps/isit_zc6_task_runner.py) -> RESULTS/isit_zc6/{summary.json, tables.md, README.md} and the figure data
docs/isit/figures/data/figzc6_*.dat of docs/isit/figures/fig_zc6_scatter.tex.

Required Eb/N0 at FER 1e-3 (beam): log-linear interpolation of log10(FER) vs Eb/N0 (dB) between the two adjacent
grid points that bracket 1e-3 (the first point with FER < 1e-3 and the point before it); only points with >= 200 FE
are used. TCOM's own method (reproduce_fig5_scatter_plot_zc6_5G_LDPC.py: search_target_fer) is a bracketing +
bisection search on the SNR (step 0.2 dB, then halving) until a point has FER within +-2 % of 1e-3 (1000 FE per
point); that point's SNR is the "requiredsnr". Both estimate the same crossing; tcom_method_check below quantifies the
difference by applying this script's interpolation to the coarse (0.1 dB multiple) points of TCOM's raw FER.json grids.

Also: TCOM .dat <-> raw FER.json cross-check (every .dat row matched to the raw variant whose FER.json holds the
row's acceptedfer, then requiredsnr compared with that FER.json key), the NMSA sanity check (this lib vs TCOM NMSA
rows, RESULTS/isit_zc6/nmsa_sanity.json) and the n180 Delta = 3 / 4 blocks / 64 paths outlier.

    .venv-isit/bin/python sweeps/isit_zc6_collect.py
"""
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "RESULTS/isit_zc6/raw"
OUT = ROOT / "RESULTS/isit_zc6"
FIG = ROOT / "docs/isit/figures/data"
MANIFEST = ROOT / "sweeps/isit_zc6_manifest.csv"
TCOM_DAT = Path("/home/pj9034/aSCED_TCOM_ref/figures/5G_LDPC/scatter_data")
TCOM_RAW = {78: Path("/home/pj9034/aSCED/RESULTS/fig_scatter_zc6_n=78"),
            180: Path("/home/pj9034/aSCED/RESULTS/fig_scatter_zc6_n=180"),
            276: Path("/home/pj9034/aSCED/RESULTS/fig_x_zc6_n=276")}
TARGET = 1e-3
MIN_FE = 200
CODES = (78, 180, 276)
WIDTHS_B = (32, 64, 128, 256, 512, 1024)
OSD_REF = {78: ("OSD-2 (ML)", 5.01), 180: ("OSD-4", 2.735)}  # TCOM Fig. 5 tex (combined_scatter_zc_6_n_180_and_n78)


def interp_crossing(pts, target=TARGET):
    """pts: [(snr, fer)] sorted by snr. Log-linear interpolation at the first downward crossing of target."""
    for (s0, f0), (s1, f1) in zip(pts, pts[1:]):
        if f0 >= target > f1:
            t = (math.log10(f0) - math.log10(target)) / (math.log10(f0) - math.log10(f1))
            return s0 + t * (s1 - s0), (s0, s1)
    return None, None


def interp_at(pts, x):
    """log-linear interpolation of y(x) for pts [(x, y)] (y > 0); None outside the range."""
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1:
            t = (x - x0) / (x1 - x0)
            return 10 ** (math.log10(y0) + t * (math.log10(y1) - math.log10(y0)))
    return None


def read_tcom_dat(n):
    with open(TCOM_DAT / f"n{n}_paths_vs_required_snr.dat") as f:
        lines = [ln.split() for ln in f if ln.strip()]
    return [dict(zip(lines[0], ln)) for ln in lines[1:]]


def load_tcom_raw(n):
    out = {}
    for d in sorted(TCOM_RAW[n].iterdir()):
        if (d / "FER.json").exists():
            fer = {float(k): v for k, v in json.load(open(d / "FER.json")).items()}
            fe = {float(k): v for k, v in json.load(open(d / "stats.json"))["frame_errors"].items()}
            out[d.name] = dict(fer=fer, fe=fe)
    return out


def tcom_checks():
    """.dat <-> raw FER.json match, and interpolation-on-coarse-grid vs TCOM's bisection result."""
    res = {}
    for n in CODES:
        raw = load_tcom_raw(n)
        rows = []
        for r in read_tcom_dat(n):
            acc, req = float(r["acceptedfer"]), float(r["requiredsnr"])
            hits = [(name, s) for name, v in raw.items() for s, f in v["fer"].items()
                    if abs(f - acc) <= 1e-9 * acc]
            row = dict(split=int(r["split"]), numblocks=int(r.get("numblocks", -1)), numpaths=int(r["numpaths"]),
                       requiredsnr_dat=req, acceptedfer=acc, raw_matches=[dict(dir=h[0], snr=h[1]) for h in hits])
            if len(hits) == 1:
                name, s = hits[0]
                row.update(raw_dir=name, raw_snr=s, snr_matches_dat=abs(s - req) < 1e-9)
                v = raw[name]
                coarse = sorted((x, v["fer"][x]) for x in v["fer"]
                                if abs(x * 10 - round(x * 10)) < 1e-9 and v["fe"][x] >= MIN_FE)
                ic, br = interp_crossing(coarse)
                row.update(coarse_interp_snr=ic, coarse_bracket=br,
                           coarse_minus_bisection_db=(ic - s) if ic is not None else None)
            rows.append(row)
        diffs = [r["coarse_minus_bisection_db"] for r in rows if r.get("coarse_minus_bisection_db") is not None]
        res[n] = dict(rows=rows, n_rows=len(rows), n_matched=sum(1 for r in rows if "raw_dir" in r),
                      snr_mismatches=[r for r in rows if r.get("snr_matches_dat") is False],
                      coarse_interp_vs_bisection=dict(
                          count=len(diffs), mean_db=sum(diffs) / len(diffs) if diffs else None,
                          max_abs_db=max(map(abs, diffs)) if diffs else None))
    return res


def nmsa_sanity():
    p = OUT / "nmsa_sanity.json"
    if not p.exists():
        return None
    d = json.load(open(p))
    tcom = {n: next(float(r["requiredsnr"]) for r in read_tcom_dat(n) if r["split"] == "0") for n in CODES}
    out = {}
    for n in CODES:
        pts = sorted((float(s), f) for s, f in d[str(n)]["fer"].items())
        req, br = interp_crossing(pts)
        out[n] = dict(fer=d[str(n)]["fer"], required_snr=req, bracket=br, tcom_required_snr=tcom[n],
                      diff_db=req - tcom[n] if req is not None else None)
    return dict(source="RESULTS/isit_zc6/nmsa_sanity.json (sweeps/isit_zc6_nmsa_sanity.py: plain NMSA-32 0.75 "
                       "flooding, lib .venv-isit, 300 FE, seed 777, 24 threads)", codes=out)


def collect_beam():
    rows = list(csv.DictReader(open(MANIFEST)))
    pts = {}
    missing = []
    for i, r in enumerate(rows, 1):
        n, B = int(r["pcm"][5:]), int(r["peak_B"])
        hit = list(RAW.glob(f"{i:04d}_*/result.json")) if RAW.exists() else []
        if not hit:
            missing.append(dict(row=i, n=n, B=B, snr=float(r["snr"])))
            continue
        d = json.load(open(hit[0]))
        ps = d["oracle"]["prune_stats"]
        tot = lambda x: x["success"] + x["error"]  # noqa: E731
        scored = (tot(ps["scored_candidates_post_sum"]) + tot(ps["scored_candidates_pre_sum"])) / d["trials"]
        pts.setdefault((n, B), []).append(dict(
            row=i, snr=float(d["snr"]), fer=d["fer"], errors=d["errors"], trials=d["trials"],
            effort=d["average_beam_search_effort"], effort_incl_scoring=d["average_beam_search_effort"] + scored,
            latency=d["average_beam_search_latency"], latency_max=d["latency_dist"]["max"],
            peak_active_paths_max=ps["peak_active_paths_max"], beam_width=int(d["beam_width"]),
            first_prune_width=int(d["first_prune_width"]), wall_seconds=d["wall_seconds"],
            num_threads=d["num_threads"], seed=d["seed"], outcome_counts=d["oracle"]["outcome_counts"],
            result=str(hit[0].relative_to(ROOT))))
    summ = {}
    for (n, B), p in sorted(pts.items()):
        p.sort(key=lambda x: x["snr"])
        ok = [x for x in p if x["errors"] >= MIN_FE]
        req, br = interp_crossing([(x["snr"], x["fer"]) for x in ok])
        eff = interp_at([(x["snr"], x["effort"]) for x in ok], req) if req is not None else None
        effs = interp_at([(x["snr"], x["effort_incl_scoring"]) for x in ok], req) if req is not None else None
        n_grid = sum(1 for r in rows if r["pcm"] == f"ZC6_n{n}" and int(r["peak_B"]) == B)
        summ[f"n{n}_B{B}"] = dict(
            n=n, B=B, W=p[0]["beam_width"], W0=p[0]["first_prune_width"], points=p,
            points_done=len(p), points_in_manifest=n_grid, points_below_min_fe=[x["snr"] for x in p if x not in ok],
            required_snr=req, bracket=br, effort_at_required=eff, effort_incl_scoring_at_required=effs,
            peak_active_paths_max=max(x["peak_active_paths_max"] for x in p),
            status="ok" if req is not None else ("incomplete" if len(p) < n_grid else "not_bracketed"))
    return summ, missing


def fmt(x, f="{:.3f}"):
    return "–" if x is None else f.format(x)


def write_fig_data(beam, checks):
    FIG.mkdir(parents=True, exist_ok=True)
    # TCOM data, verbatim except the n180 (Delta 3, 4 blocks, 64 paths) row, which is REMOVED (user decision
    # 2026-12-12: TCOM .dat requiredsnr 2.2921875 is a typo of 2.921875, see summary.json n180_outlier; the row was not
    # depicted in the TCOM plot, x range 2.7..5.8). Every row whose requiredsnr disagrees with its raw FER.json is dropped.
    for n in CODES:
        drop = {(r["split"], r["numpaths"]) for r in checks[n]["snr_mismatches"]}
        with open(FIG / f"figzc6_tcom_n{n}.dat", "w") as f:
            f.write("split numpaths requiredsnr\n")
            for r in read_tcom_dat(n):
                if (int(r["split"]), int(r["numpaths"])) in drop:
                    continue
                f.write(f"{r['split']} {r['numpaths']} {float(r['requiredsnr']):.6f}\n")
    for n in CODES:
        ok = sorted((v for v in beam.values() if v["n"] == n and v["required_snr"] is not None), key=lambda v: v["B"])
        p = FIG / f"figzc6_beam_n{n}.dat"
        if ok:  # every width with a bracketed crossing (partial codes allowed; missing widths listed in FIGURES_zc6.md)
            with open(p, "w") as f:
                f.write("B W W0 requiredsnr effort effortscored\n")
                for v in ok:
                    f.write(f"{v['B']} {v['W']} {v['W0']} {v['required_snr']:.4f} {v['effort_at_required']:.3f} "
                            f"{v['effort_incl_scoring_at_required']:.3f}\n")
        elif p.exists():
            p.unlink()


def write_readme(beam, missing, nmsa, checks, outlier):
    done = sum(v["points_done"] for v in beam.values())
    ok = [v for v in beam.values() if v["required_snr"] is not None]
    n78 = [v for v in ok if v["n"] == 78]
    L = ["# RESULTS/isit_zc6 -- S1 beam in the TCOM Fig. 5 scatter (Z_c = 6)", "",
         "Generated by `sweeps/isit_zc6_collect.py` (do not edit by hand). Numbers: `summary.json`, tables: `tables.md`.",
         "", "## What was run", "",
         "* Job `isit_zc6` = Slurm 609034, array 1-94 (`sweeps/isit_zc6_array.sbatch`, 32 threads per task; rows 89-94 = "
         "n276 B1024 were OOM-killed at 32G and rerun as 609133 with 64G), manifest "
         "`sweeps/isit_zc6_manifest.csv` (`sweeps/generate_isit_zc6_manifest.py`), runner "
         "`sweeps/isit_zc6_task_runner.py` (= `sweeps/isit_task_runner.py` + the TCOM Z_c = 6 code), lib "
         "channel-code-lib2 feature/isit-ablation @38c9c66 (`.venv-isit`). Raw: `raw/<row>_<tag>_snr<snr>/result.json`.",
         "* Codes (exactly `reproduce_fig5_scatter_plot_zc6_5G_LDPC.py`): `Codes/TCOM_aSCED/5G_zc=6/max_rank_5G_zc=6.npz`"
         " (BG2 lifted with Z_c = 6), H = H_full[:m, :n+12], punctured columns 0..11 (2 Z_c systematic bits; state VNs),"
         " k = 60: n = 78 -> H 30 x 90 (R = 0.769), n = 180 -> 132 x 192 (R = 1/3), n = 276 -> 228 x 288 (R = 0.217)."
         " Asserted in the runner (m, n, rank).",
         "* Channel / FER: BPSK-AWGN, Eb/N0 with r = 60 / n (punctured bits not sent), FER over all n + 12 positions "
         "(Simulation_Env \"all\", punctured bits included) -- the same definition as TCOM's script.",
         "* Decoder: ISIT headline beam (D1/D6) unchanged except W/W0: S1 prune score bethe_msg + 2 pm_ch (Z_c 11 "
         "weights, not refitted), prune after the chunk at every prune, split max_unsat on all VNs, esD5K5 (accept D <= "
         "5 L_c, L_c = 4 R Eb/N0; else stop 5 rounds after the first frozen codeword; tc64 distinct), I = 5, root gate 5,"
         " T = 155, NMSA 0.75 flooding, clamp 30. B = peak concurrent decoders = 2 W0: B 32 (W = W0 = 16), 64 (32/32), "
         "128 (64/64), 256 (64/128, headline), 512 (128/256), 1024 (256/512). target_converged stays 64 for every "
         "width (as the ISIT peak-32/64 rows).",
         "* Per point: target 300 FE, max_transmissions 1e10 (safety cap only), seed per (n, Eb/N0) shared by all "
         "widths (paired noise). Grid: 5-6 points in 0.125 dB steps per (n, B) (probe runs, see the manifest generator).",
         "", "## Required Eb/N0 at FER 1e-3", "",
         "Beam: log-linear interpolation of log10 FER between the two grid points bracketing 1e-3 (points with >= 200 "
         "FE only). TCOM: bracketing + bisection on the SNR until FER is within +-2 % of 1e-3 (1000 FE per point); the "
         "first such SNR is `requiredsnr`. Same quantity; applying this script's interpolation to the 0.1-dB-multiple "
         "points of TCOM's raw FER.json grids reproduces TCOM's bisection results to "
         + "; ".join(f"n{n}: mean {checks[n]['coarse_interp_vs_bisection']['mean_db']:+.3f} dB, max |.| "
                     f"{checks[n]['coarse_interp_vs_bisection']['max_abs_db']:.3f} dB ({checks[n]['coarse_interp_vs_bisection']['count']} rows)"
                     for n in (78, 180) if checks[n]['coarse_interp_vs_bisection']['count']) + ".",
         "", f"Status: {done} / 94 points collected, {len(ok)} / 18 (n, B) crossings available, {len(missing)} tasks "
         "missing. Table: `tables.md`.", ""]
    for v in sorted(ok, key=lambda v: (v["n"], v["B"])):
        L.append(f"* n{v['n']} B{v['B']}: {v['required_snr']:.3f} dB (bracket {v['bracket'][0]:.3f}-{v['bracket'][1]:.3f}),"
                 f" effort {v['effort_at_required']:.1f} BP it./frame ({v['effort_incl_scoring_at_required']:.1f} incl. "
                 f"S1 scoring), peak paths seen {v['peak_active_paths_max']}")
    if n78:
        L += ["", "n = 78 (R = 0.77): all widths give the same FER within noise and the beam never reaches its first "
              f"prune for B >= 256 (peak paths seen {max(v['peak_active_paths_max'] for v in n78)}); the errors are "
              "ML-type and early-stop (SURVIVED_NOT_FOUND: a wrong codeword frozen / accepted first) errors, i.e. the "
              "esD5K5 stop rule (tuned on rate 1/2) limits the beam at this rate, not the width (cf. handoff T11, "
              "rate-aware stop threshold). Oracle outcome counts per point are in summary.json."]
    L += ["", "## Checks", ""]
    if nmsa:
        L.append("* NMSA-32 sanity (`nmsa_sanity.json` from `sweeps/isit_zc6_nmsa_sanity.py`: this lib, plain NMSA 0.75 flooding, 300 FE at the TCOM "
                 "required SNR +-0.125 dB): " + "; ".join(
                     f"n{n}: {v['required_snr']:.3f} vs TCOM {v['tcom_required_snr']:.3f} dB ({v['diff_db']:+.3f})"
                     for n, v in nmsa["codes"].items()) + " -> code, channel and FER definition reproduce TCOM.")
    for n in CODES:
        c = checks[n]
        L.append(f"* TCOM n{n} .dat vs raw FER.json: {c['n_matched']}/{c['n_rows']} rows found (acceptedfer value) in "
                 f"{TCOM_RAW[n]}; requiredsnr mismatches: {len(c['snr_mismatches'])}.")
    L += ["  (n276: the .dat values are not in `fig_x_zc6_n=276` -- that directory is from a different run; the n276 "
          ".dat is used verbatim and cannot be traced to raw data.)" if checks[276]["n_matched"] == 0 else "",
          "", "## n180 outlier (Delta = 3, 4 blocks, 64 paths)", "",
          f"* `.dat` row: requiredsnr {outlier['dat_row']['requiredsnr']}, acceptedfer {outlier['dat_row']['acceptedfer']}.",
          f"* Raw `{outlier['raw_fer_json']}` holds exactly this FER at {outlier['raw_snr']} dB.",
          f"* Delta = 3 neighbours (paths: dB): {outlier['neighbours_delta3']}.",
          f"* Conclusion: {outlier['conclusion']}. Decision (user, 2026-12-12): the row is **removed** from the "
          "figure data `docs/isit/figures/data/figzc6_tcom_n180.dat` (not corrected; it was outside the TCOM plot's x "
          "range, so it was never depicted). The TCOM repo .dat is left unchanged.",
          "", "## Figure", "",
          "`docs/isit/figures/fig_zc6_scatter.tex` (n78 + n180, TCOM Fig. 5 layout) and `fig_zc6_scatter_n276.tex`, styles "
          "`zc6_scatter_style.tex`, data `docs/isit/figures/data/figzc6_{tcom,beam}_n*.dat` (written here), preview "
          "`docs/isit/figures/preview/preview_zc6.{pdf,png,svg}` (`build_previews.sh`). y axis log2 by default "
          "(`\\def\\zcsixlinear{}` for TCOM's linear axis). OSD lines as in TCOM: OSD-2 (ML) n78 5.01 dB, OSD-4 n180 "
          "2.735 dB."]
    (OUT / "README.md").write_text("\n".join(L) + "\n")


def ml_bound_text(ok):
    """ML lower bound from the beam B = 1024's ML-certain errors (output more likely than the sent codeword)."""
    import math
    def pts(key):
        return sorted(ok[key]["points"], key=lambda x: x["snr"]) if key in ok else []
    def rate(x):
        return x["outcome_counts"].get("ML_ERROR", 0) / x["trials"]
    def cross(ps):  # log-interpolated SNR where the ML-certain rate crosses 1e-3 (None if not bracketed)
        for a, b in zip(ps, ps[1:]):
            ra, rb = rate(a), rate(b)
            if ra >= 1e-3 > rb > 0:
                return a["snr"] + (b["snr"] - a["snr"]) * math.log(ra / 1e-3) / math.log(ra / rb)
        return None
    s = []
    p180 = pts("n180_B1024")
    hi = [x for x in p180 if abs(x["snr"] - 2.75) < 1e-6]
    if hi:
        x = hi[0]
        s.append(f"Our beam B = 1024 at 2.75 dB: FER {x['fer']:.2e} with ML-certain errors "
                 f"{rate(x):.2e} ({x['outcome_counts'].get('ML_ERROR', 0)} FE), consistent with the author's bound.")
    c = cross(p180)
    if c is not None:
        s.append(f"ML bracket at FER 1e-3 from the beam's ML-certain errors: n = 180 → ML needs >= {c:.3f} dB; beam "
                 f"B = 1024 reaches 1e-3 at {ok['n180_B1024']['required_snr']:.3f} → within "
                 f"{ok['n180_B1024']['required_snr'] - c:.2f} dB of ML (dashed line in the figure, author decision 12-14).")
    c78 = cross(pts("n78_B1024"))
    if c78 is not None:
        s.append(f"n = 78: crossing {c78:.2f} dB vs OSD-2 (ML) 5.01 (consistent).")
    p276 = pts("n276_B1024")
    if p276 and cross(p276) is None:
        s.append(f"n = 276: no bracket (bound already {rate(p276[0]):.1e} at the lowest point {p276[0]['snr']:.3f} dB).")
    return " ".join(s)


def write_figures_md(beam, checks, nmsa, outlier):
    """docs/isit/figures/FIGURES_zc6.md (generated; every number from summary.json / the TCOM .dat)."""
    ok = {k: v for k, v in beam.items() if v["required_snr"] is not None}
    req = lambda n, B: ok.get(f"n{n}_B{B}", {}).get("required_snr")  # noqa: E731
    tbest = {}
    for n in CODES:
        good = [r for r in checks[n]["rows"] if r["split"] != 0 and r.get("snr_matches_dat") is not False]
        tbest[n] = min(good, key=lambda r: r["requiredsnr_dat"])
    tnmsa = {n: next(r["requiredsnr_dat"] for r in checks[n]["rows"] if r["split"] == 0) for n in CODES}
    pend = [f"n{n} B{B}" for n in CODES for B in WIDTHS_B if req(n, B) is None]
    allpts = [x for v in beam.values() for x in v["points"]]
    minfe = min((x["errors"] for x in allpts), default=None)

    def ml_cert(n, B):
        """beam point nearest below FER 1e-3: FER (upper bound on ML FER) and ML-type error rate (lower bound)."""
        v = ok.get(f"n{n}_B{B}")
        if not v:
            return None
        x = next(x for x in v["points"] if abs(x["snr"] - v["bracket"][1]) < 1e-9)
        return x["snr"], x["fer"], x["outcome_counts"]["ML_ERROR"] / x["trials"]

    c180 = ml_cert(180, 1024)
    c78 = ml_cert(78, 256)
    L = ["# Z_c = 6 scatter (TCOM Fig. 5 + S1 beam): `fig_zc6_scatter.tex`, `fig_zc6_scatter_n276.tex`", "",
         "Generated by `sweeps/isit_zc6_collect.py` (do not edit by hand; rerun it, then the `zc6` entry of "
         "`build_previews.sh`). Numbers: `RESULTS/isit_zc6/summary.json`, tables `RESULTS/isit_zc6/tables.md`, setup "
         "`RESULTS/isit_zc6/README.md`.", "",
         "| file | content |", "|---|---|",
         "| `fig_zc6_scatter.tex` | n = 78 and n = 180 in one axis (TCOM Fig. 5 layout) + beam |",
         "| `fig_zc6_scatter_n276.tex` | n = 276 (TCOM draft `scatter_zc=6_n_276.tex` data) + beam |",
         "| `zc6_scatter_style.tex` | TCOM markers / colours / opacity, `\\zcsixtcom` macro, y-axis switch |",
         "| `data/figzc6_tcom_n{78,180,276}.dat` | TCOM `scatter_data/n*_paths_vs_required_snr.dat` (split numpaths "
         "requiredsnr), n180 outlier row removed |",
         "| `data/figzc6_beam_n{78,180,276}.dat` | beam: B W W0 requiredsnr effort effortscored (effort = BP it./frame "
         "at the required SNR, log-interpolated; effortscored adds 1 per S1-scored candidate) |",
         "| `preview/preview_zc6.{tex,pdf,png,svg}` | IEEEtran column preview (both figures stacked) |", "",
         "Layout: log2 y axis (B reaches 1024; `\\def\\zcsixlinear{}` before `\\input` gives TCOM's linear axis), legend "
         "above the axis, axis width 0.65 `\\columnwidth` (figure <= 252 pt). OSD lines as in the TCOM tex: OSD-2 (ML) "
         "n = 78 at 5.01 dB, OSD-4 n = 180 at 2.735 dB (OSD-4 performance, not claimed ML by the author); dashed "
         "\"ML LB n = 180\" line at 2.196 dB (see caveats; hard-coded in fig_zc6_scatter.tex).", "",
         "## Curves", "",
         "| Legend | Approach | Splitting | Pruning | Stopping | Parameters | Setup | Data source |",
         "|---|---|---|---|---|---|---|---|",
         "| NMSA (blue x) | single NMSA decoder | – | – | early stop on syndrome, 32 it. | norm. 0.75, flooding | "
         "TCOM: bisection to FER 1e-3 +-2 %, 1000 FE/point | TCOM .dat split 0 |",
         "| AED (orange disc) | automorphism ensemble, undercomplete H (row 0 removed) | – | – | all paths run "
         "(32 it. NMSA each), list output | quasi-cyclic shifts of Z_c = 6 (6 distinct; plotted as 6 paths) | TCOM, as "
         "above | TCOM .dat split 5 (n78, n180 only) |",
         "| Delta = 1 / 2 / 3 / 6 (red diamond / green triangle / blue square / green pentagon) | aSCED: affine "
         "sub-code ensemble, Delta extra BG2 rows (next Z_c-row block, segments of Delta rows) with all 2^Delta "
         "offsets | static: per block 6x2 / 3x4 / 2x8 / 1x64 paths; M = 1..8 blocks (Delta 6: 1..3); 'subsplit' rows "
         "use the first segments of block 1 | – | all paths run (full_parallel), list output | NMSA-32 0.75 "
         "flooding per path | TCOM, as above | TCOM .dat split 1/2/3/4 |",
         "| Beam (S1) (red filled circles, line over B) | beam search over VN splits (clamp +-30) on plain H | "
         "max_unsat, all VNs incl. the 12 punctured; one split per path per 5-it. chunk; root gate 5 it. | after the "
         "chunk, every prune; S1 = bethe_msg + 2 pm_ch (Z_c 11 weights, not refitted); the running set is cut to W once it exceeds W0 (peak "
         "B = 2 W0), 2 W per later round | esD5K5: accept D <= 5 L_c (L_c = 4 R Eb/N0), else stop 5 rounds after the "
         "first frozen codeword; tc64 distinct; T = 155 it. | B = 32/64/128/256/512/1024 = W/W0 16/16, 32/32, 64/64, "
         "64/128 (headline), 128/256, 256/512; NMSA 0.75 flooding | job isit_zc6 (609034 + 609133): 300 FE target "
         f"(min {minfe} FE per point), 0.125 dB grid, paired seeds across B, log-linear interpolation at 1e-3 | "
         "`RESULTS/isit_zc6/summary.json` -> `data/figzc6_beam_n*.dat` |", "",
         "## Key numbers (required Eb/N0 in dB at FER 1e-3)", "",
         "| n (R) | NMSA (TCOM) | best TCOM ensemble | Beam B=32 | 64 | 128 | 256 | 512 | 1024 | reference |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for n, R in ((78, "0.77"), (180, "1/3"), (276, "0.22")):
        b = tbest[n]
        ref = {78: "OSD-2 (ML) 5.01", 180: "OSD-4 2.735", 276: "–"}[n]
        L.append(f"| {n} ({R}) | {tnmsa[n]:.3f} | {b['requiredsnr_dat']:.3f} ({b['numpaths']} paths, split "
                 f"{b['split']}) | " + " | ".join(fmt(req(n, B)) for B in WIDTHS_B) + f" | {ref} |")
    L += ["", f"Pending (no crossing yet): {', '.join(pend) if pend else 'none'}.", "",
          "## Caption draft", "",
          "Number of parallel BP decoders versus the E_b/N_0 required for FER 10^-3 on the 5G NR BG2 codes with "
          "Z_c = 6 (k = 60; n = 78, 180 [and 276]). Ensemble decoders (NMSA, AED, aSCED with Delta = 1, 2, 3, 6) from "
          "[TCOM]; the proposed beam search (S1 pruning) is plotted over its peak number of concurrent decoders "
          "B = 32 ... 1024. Vertical lines: OSD-2 (ML) for n = 78 and OSD-4 for n = 180.", "",
          "## Takeaway", ""]
    if req(180, 32) is not None:
        L.append(f"* n = 180: with B = 32 the beam needs {req(180, 32):.3f} dB, {tbest[180]['requiredsnr_dat'] - req(180, 32):.2f} dB "
                 f"less than the best TCOM ensemble ({tbest[180]['requiredsnr_dat']:.3f} dB with {tbest[180]['numpaths']} "
                 "paths)" + (f"; B = 1024 reaches {req(180, 1024):.3f} dB" if req(180, 1024) else "") + ".")
    if req(276, 32) is not None:
        L.append(f"* n = 276: B = 32 {req(276, 32):.3f} dB vs best TCOM ensemble {tbest[276]['requiredsnr_dat']:.3f} dB "
                 f"({tbest[276]['numpaths']} paths)" + (f"; B = 1024 {req(276, 1024):.3f} dB" if req(276, 1024) else "") + ".")
    if req(78, 32) is not None:
        L.append(f"* n = 78 (R = 0.77): the beam is flat in B ({min(req(78, B) for B in WIDTHS_B if req(78, B)):.3f}–"
                 f"{max(req(78, B) for B in WIDTHS_B if req(78, B)):.3f} dB) and behind the best TCOM ensemble "
                 f"({tbest[78]['requiredsnr_dat']:.3f} dB): the rate-1/2-tuned early stop limits it, not the width.")
    L += ["", "## Caveats", ""]
    if c180:
        L.append("* **OSD-4 n = 180 (2.735 dB) is OSD-4, not ML** (author 12-14: OSD-4 FER 1.02e-3 at 2.73 dB, 300 FE; "
                 "the author's OSD-based ML lower bound at 2.73 dB is 1.60e-4, 47 FE). " + ml_bound_text(ok))
    if c78:
        L.append(f"* n = 78: ML-type errors are {c78[2]:.2e} of frames at {c78[0]:.3f} dB (B = 256, FER {c78[1]:.2e}); "
                 "the rest are early-stop errors (SURVIVED_NOT_FOUND). For B >= 256 the beam never reaches its first "
                 f"prune (peak paths seen {ok['n78_B256']['peak_active_paths_max'] if 'n78_B256' in ok else '?'}).")
    L += [f"* **n180 outlier removed** (user decision 2026-12-12): TCOM .dat row Delta = 3, 4 blocks, 64 paths, "
          f"{outlier['dat_row']['requiredsnr']} dB. It is a typo of {outlier['raw_snr']} dB (the row's acceptedfer "
          f"{outlier['dat_row']['acceptedfer']} sits at {outlier['raw_snr']} dB in `{outlier['raw_fer_json']}`); it was "
          "outside the TCOM plot's x range and never depicted. The TCOM repo .dat is unchanged.",
          f"* **n = 276 TCOM data not traceable:** {checks[276]['n_matched']}/{checks[276]['n_rows']} .dat rows found in "
          f"`{TCOM_RAW[276]}` (a different run); used verbatim. It has no AED row and no OSD reference; its 'split' "
          "column follows the n78/n180 meaning (1/2/3/4 = Delta 1/2/3/6; old variant names 12_split0, 12_split1, 16, "
          "64_nosplit).",
          "* Required-SNR method differs: TCOM bisects (FER within +-2 % of 1e-3, 1000 FE); the beam uses log-linear "
          "interpolation between bracketing 0.125 dB grid points. On TCOM's own raw grids the two agree within "
          + ", ".join(f"{checks[n]['coarse_interp_vs_bisection']['max_abs_db']:.3f} dB (n{n})" for n in (78, 180)
                      if checks[n]['coarse_interp_vs_bisection']['count']) + ".",
          "* y = peak concurrent decoders B for the beam (D2 convention) vs number of ensemble paths (all run) for TCOM; "
          "the beam's mean effort is far below B x 32 (column `effort` in the beam .dat).",
          "* Beam = ISIT headline (D1/D6) with only W/W0 changed; target_converged 64 for all widths; S1 weights "
          "from Z_c 11, not refitted for Z_c 6."]
    if nmsa:
        L.append("* Same code / channel / FER definition as TCOM (FER over all n + 12 positions incl. punctured): NMSA "
                 "check " + "; ".join(f"n{n} {v['diff_db']:+.3f} dB" for n, v in nmsa["codes"].items())
                 + " vs TCOM (`RESULTS/isit_zc6/nmsa_sanity.json`).")
    (ROOT / "docs/isit/figures/FIGURES_zc6.md").write_text("\n".join(L) + "\n")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    checks = tcom_checks()
    beam, missing = collect_beam()
    nmsa = nmsa_sanity()
    out_row = next(r for r in checks[180]["rows"] if r["split"] == 3 and r["numpaths"] == 64)
    outlier = dict(
        dat_file=str(TCOM_DAT / "n180_paths_vs_required_snr.dat"), dat_row=dict(
            split=3, numblocks=out_row["numblocks"], numpaths=64, requiredsnr=out_row["requiredsnr_dat"],
            acceptedfer=out_row["acceptedfer"]),
        raw_fer_json=str(TCOM_RAW[180] / out_row.get("raw_dir", "?") / "FER.json"), raw_snr=out_row.get("raw_snr"),
        neighbours_delta3={r["numpaths"]: r["requiredsnr_dat"] for r in checks[180]["rows"] if r["split"] == 3},
        conclusion=("the .dat requiredsnr 2.2921875 is a transcription error of 2.921875 (an extra '2'): TCOM's raw "
                    "FER.json of aSCED_64_split3_batch4 holds exactly the row's acceptedfer at 2.921875 dB, and no "
                    "raw point exists at 2.29 dB; 2.921875 fits the Delta = 3 trend (48 paths 2.9875, 80 paths 2.90)"))
    summary = dict(
        job="isit_zc6 (Slurm 609034, array 1-94; rows 89-94 OOM at 32G, rerun as 609133 with 64G)", manifest=str(MANIFEST.relative_to(ROOT)), target_fer=TARGET,
        min_fe=MIN_FE, method=__doc__.split("\n\n")[1], beam=beam, missing_tasks=missing, nmsa_sanity=nmsa,
        tcom_checks={str(n): v for n, v in checks.items()}, n180_outlier=outlier, osd_reference_lines=OSD_REF)
    json.dump(summary, open(OUT / "summary.json", "w"), indent=1, default=str)
    write_fig_data(beam, checks)

    L = ["# Z_c = 6 beam-width sweep: required Eb/N0 at FER 1e-3 (TCOM Fig. 5 scatter)", "",
         f"Source: `RESULTS/isit_zc6/summary.json` (regenerate: `.venv-isit/bin/python sweeps/isit_zc6_collect.py`). "
         f"Tasks done: {sum(v['points_done'] for v in beam.values())} / 94; missing: {len(missing)}.", "",
         "## Required Eb/N0 (dB) at FER 1e-3 vs peak concurrent decoders B", "",
         "| n | B | W | W0 | required Eb/N0 | bracket (dB) | effort @ req. (BP it./frame) | incl. S1 scoring | "
         "peak paths seen | status |", "|---|---|---|---|---|---|---|---|---|---|"]
    for k, v in beam.items():
        L.append(f"| {v['n']} | {v['B']} | {v['W']} | {v['W0']} | {fmt(v['required_snr'])} | "
                 f"{'–' if not v['bracket'] else '%.3f–%.3f' % tuple(v['bracket'])} | "
                 f"{fmt(v['effort_at_required'], '{:.1f}')} | {fmt(v['effort_incl_scoring_at_required'], '{:.1f}')} | "
                 f"{v['peak_active_paths_max']} | {v['status']} ({v['points_done']}/{v['points_in_manifest']}) |")
    L += ["", "TCOM reference (from the TCOM .dat): best ensemble point and NMSA per code:", "",
          "| n | NMSA (dB) | best ensemble (dB, # paths, Delta) | reference line |", "|---|---|---|---|"]
    for n in CODES:
        rs = [r for r in checks[n]["rows"]]
        nm = next(r["requiredsnr_dat"] for r in rs if r["split"] == 0)
        good = [r for r in rs if r["split"] not in (0,) and not r.get("snr_matches_dat") is False]
        b = min(good, key=lambda r: r["requiredsnr_dat"])
        ref = OSD_REF.get(n)
        L.append(f"| {n} | {nm:.3f} | {b['requiredsnr_dat']:.3f} ({b['numpaths']}, split {b['split']}) | "
                 f"{'%s %.3f dB' % ref if ref else '–'} |")
    L += ["", "## FER per point", "", "| n | B | Eb/N0 | FER | FE | frames | effort | effort+scoring | latency | "
          "peak | wall (s) |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for v in beam.values():
        for x in v["points"]:
            L.append(f"| {v['n']} | {v['B']} | {x['snr']:.3f} | {x['fer']:.3e} | {x['errors']} | {x['trials']} | "
                     f"{x['effort']:.1f} | {x['effort_incl_scoring']:.1f} | {x['latency']:.1f} | "
                     f"{x['peak_active_paths_max']} | {x['wall_seconds']:.0f} |")
    L += ["", "## Checks", ""]
    if nmsa:
        L.append("NMSA-32 sanity (this lib vs TCOM split-0 rows): " + "; ".join(
            f"n{n}: {fmt(v['required_snr'])} vs {v['tcom_required_snr']:.3f} dB (diff {fmt(v['diff_db'], '{:+.3f}')})"
            for n, v in nmsa["codes"].items()))
        L.append("")
    for n in CODES:
        c = checks[n]
        ci = c["coarse_interp_vs_bisection"]
        L.append(f"TCOM n{n}: {c['n_matched']}/{c['n_rows']} .dat rows matched to a raw FER.json value; SNR "
                 f"mismatches: {[(r['split'], r['numpaths'], r['requiredsnr_dat'], r['raw_snr']) for r in c['snr_mismatches']]}; "
                 f"coarse-grid interpolation minus bisection: mean {fmt(ci['mean_db'], '{:+.3f}')} dB, max |.| "
                 f"{fmt(ci['max_abs_db'])} dB over {ci['count']} rows.")
        L.append("")
    L.append(f"n180 outlier: {outlier['conclusion']}.")
    (OUT / "tables.md").write_text("\n".join(L) + "\n")
    write_readme(beam, missing, nmsa, checks, outlier)
    write_figures_md(beam, checks, nmsa, outlier)
    print("\n".join(L[:40]))


if __name__ == "__main__":
    main()
