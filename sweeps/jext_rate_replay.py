# pylint: disable=invalid-name
"""Journal Z4: rate-aware post-split stop threshold beta(R) by EXACT replay of beta = 0 / T = 155 dumps.

Inputs (no new decoding in the default mode):
  5G BG2 K 66 rate family, job 620162 (sweeps/jext_rate_dump_run.py):  RESULTS/jext_rate/raw/<code>/snr<s>/<role>_b*.npz
      BG2_r13_66 (R 1/3), BG2_132_66 (R 1/2), BG2_r23_66 (R 2/3); search + valid streams, shards summed per point
  transfer-study P1 / validation dumps of the same config a2_s0.75 (alpha 2, NMSA 0.75, B 256, T 155, TC 64):
      RESULTS/isit_transfer/{p1 = search, val = valid}/raw/<code>/snr<s>/a2_s0.75.npz
      ZC6_78_60 (R 0.77, = Z1), CCSDS_128_64 and CCSDS_256_128 (R 1/2)
Replay rule = Z1 (sweeps/jext_zc6_beta_replay.ReplayerK, P0-validated):
  S = min(first round with a freeze D <= beta L_c, first-freeze round + K, first round with >= 64 distinct words,
          T / I, last dump round);  output = first minimum-D freeze in rounds <= S;  BP effort = cum. effort at S.
Effort = BP effort only (scoring excluded, as Z1).  Reference = transfer point beta 5, K 5 (paired b / c per point).

Per-shard checks (always): replay(beta 5, K 5) == Replayer.frame_level(5, 155) frame by frame and == the dump-run
JSON aggregates (at_beta5_T155, and at_beta0_T155 where stored); replay(beta 0, K 5) == the dump decode's own
per-frame decision and BP effort (rec_ok / rec_effort; beta = 0 IS the decoded configuration).
--direct: additionally decodes batch 0 of the search stream of each BG2 rate DIRECTLY (overlay lib, needs
  PYTHONPATH=<overlay pkg>) at several (beta, K) and compares per-frame decision + BP effort with the replay;
  writes RESULTS/jext_rate/z4_direct_check.json (small, local; ~1 core-min per rate).

Required Eb/N0 at FER 1e-3 (and 1e-4): log-linear interpolation of FER between the bracketing SNRs (extrapolation
from the two nearest SNRs is flagged).  Selection per code: (beta, K) minimizing required Eb/N0 subject to BP
effort ratio <= budget (1.0 = the beta 5 effort; 1.1; none) at the SNRs used for the interpolation; selected on
search -> reported on valid, and on the pooled (search + valid) stream.  Fit of beta* (the loosest beta within
0.005 dB of the best) and beta* L_c vs R over the codes where beta matters; rules c(1-R), c(1-R)^2, a+bR, const and
c * median(D/L_c of the min-D word of the first freeze round, frames that reach a freeze) tested against every
code's near-optimal beta set.
Writes RESULTS/jext_rate/z4_replay.json (full grid) and RESULTS/jext_rate/z4_summary.json.
  .venv-isit/bin/python sweeps/jext_rate_replay.py [--direct]
NOT `uv run`.
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
from scipy.stats import beta as beta_dist

SWEEPS = Path(__file__).resolve().parent
sys.path.insert(0, str(SWEEPS))
import isit_transfer_dump as dm  # noqa: E402  (pure numpy)
from jext_zc6_beta_replay import ReplayerK, T  # noqa: E402  (Z1 replay, T = 155)

CODES = {  # code -> (R, source)
    "BG2_r13_66": (66 / 198, "z4"), "BG2_132_66": (66 / 132, "z4"), "BG2_r23_66": (66 / 99, "z4"),
    "ZC6_78_60": (60 / 78, "transfer"), "CCSDS_128_64": (64 / 128, "transfer"), "CCSDS_256_128": (128 / 256, "transfer")}
FAMILY = ("BG2_r13_66", "BG2_132_66", "BG2_r23_66")
Z4_ROOT = Path("RESULTS/jext_rate")
TRANSFER_ROOT = {"search": Path("RESULTS/isit_transfer/p1"), "valid": Path("RESULTS/isit_transfer/val")}
BETAS = (0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.5, 10.0)
KS = (0, 1, 2, 3, 4, 5)
REF = (5.0, 5)
TARGETS = (1e-3, 1e-4)
BUDGETS = (1.0, 1.1, None)
TOLS_DB = (0.005, 0.01)  # near-optimal beta set: gain within tol of the best (same budget, same K set)
CCSDS_RETUNED = {"CCSDS_128_64": 5.0, "CCSDS_256_128": 7.5}  # selection.json (joint alpha / NMSA / beta / T retune)
DIRECT = (("BG2_r13_66", 2.6), ("BG2_132_66", 3.5), ("BG2_r23_66", 5.2), ("BG2_132_66", 2.5), ("BG2_r23_66", 4.0))
DIRECT_GRID = ((5.0, 5), (0.0, 5), (1.5, 2), (0.5, 1), (3.0, 5))


def shards():
    """(code, snr, stream, npz path) for every dump shard."""
    out = []
    for code, (_, src) in CODES.items():
        for stream in ("search", "valid"):
            if src == "z4":
                pat = Z4_ROOT / "raw" / code
                files = sorted(pat.glob(f"snr*/{stream}_b*.npz"))
                files = [f for f in files if re.fullmatch(rf"{stream}_b\d+-\d+\.npz", f.name)]
            else:
                files = sorted((TRANSFER_ROOT[stream] / "raw" / code).glob("snr*/a2_s0.75.npz"))
            for f in files:
                out.append((code, float(f.parent.name[3:]), stream, f))
    return out


def replay_shard(f):
    d = dict(np.load(f))
    R = ReplayerK(d)
    js = json.load(open(f.with_suffix(".json")))
    # --- checks ---
    ok5, eff5 = R.frame_level(5.0, T)
    okr, effr = R.frame_level_k(*REF)
    assert np.array_equal(ok5, okr) and np.array_equal(eff5, effr), f
    chk = {}
    for key, b in (("at_beta5_T155", 5.0), ("at_beta0_T155", 0.0)):
        if key in js:
            a = R.aggregate(b, T)
            assert a["fe"] == js[key]["fe"] and a["effort_sum"] == js[key]["effort_sum"], (f, key, a, js[key])
            chk[key] = True
    ok0, eff0 = R.frame_level_k(0.0, 5)
    dec_ok, dec_eff = R.base_ok, R.base_eff  # the beta = 0 dump decode itself
    assert np.array_equal(ok0, dec_ok) and np.array_equal(eff0, dec_eff), f
    chk["beta0_equals_dump_decode_frames"] = int(R.has_re.sum())
    root = np.asarray(d["root_eff"], dtype=np.int64)
    root_sq = int((root * root).sum())
    res = {}
    for K in KS:
        for b in BETAS:
            ok, eff = R.frame_level_k(b, K)
            e = eff.astype(np.int64)
            res[(b, K)] = dict(fe=int((~ok).sum()), es=int(e.sum()) + R.root_eff_sum,
                               es2=int((e * e).sum()) + root_sq,
                               b=int((~okr & ok).sum()), c=int((okr & ~ok).sum()))
    m = R.has_re & (R.first_freeze < 10 ** 6)
    rows = np.flatnonzero(m)
    dff = (R.minD[rows, R.first_freeze[m]] / R.L_c).astype(np.float32)  # D / L_c of the first-freeze-round min-D word
    return dict(N=R.N, L_c=R.L_c, res=res, checks=chk, frames_sha1=list(d["batch_sha1"]), dff=dff,
                job=js.get("slurm", {}).get("array_job"))


def cp(k, n, a=0.05):
    lo = 0.0 if k == 0 else float(beta_dist.ppf(a / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta_dist.ppf(1 - a / 2, k + 1, n - k))
    return lo, hi


def point_rows(acc):
    """acc = dict(N, L_c, res) summed over shards -> list of grid rows."""
    N = acc["N"]
    ref = acc["res"][REF]
    rows = []
    for (b, K), r in sorted(acc["res"].items(), key=lambda x: (x[0][1], x[0][0])):
        m = r["es"] / N
        sd = np.sqrt(max(r["es2"] / N - m * m, 0.0))
        lo, hi = cp(r["fe"], N)
        rows.append(dict(beta=b, K=K, fe=r["fe"], fer=r["fe"] / N, fer_ci95=[lo, hi], effort=m,
                         effort_ci95=[m - 1.96 * sd / np.sqrt(N), m + 1.96 * sd / np.sqrt(N)],
                         fer_ratio=r["fe"] / ref["fe"], effort_ratio=r["es"] / ref["es"], b=r["b"], c=r["c"],
                         z=(r["c"] - r["b"]) / np.sqrt(r["b"] + r["c"]) if r["b"] + r["c"] else 0.0,
                         below_200_fe=r["fe"] < 200))
    return rows


def crossing(snrs, fers, target):
    """Required SNR by log-linear interpolation; (snr, i, j, w, flag) with snr = w*s_i + (1-w)*s_j."""
    s = np.asarray(snrs, float)
    lf = np.log10(np.maximum(np.asarray(fers, float), 1e-300))
    lt = np.log10(target)
    for i in range(len(s) - 1):
        if lf[i] >= lt >= lf[i + 1] and lf[i] > lf[i + 1]:
            w = (lt - lf[i + 1]) / (lf[i] - lf[i + 1])
            return float(s[i + 1] + w * (s[i] - s[i + 1])), i, i + 1, float(w), "interp"
    i, j, flag = (0, 1, "extrap_low") if lf[0] < lt else (len(s) - 2, len(s) - 1, "extrap_high")
    if lf[i] <= lf[j]:
        return float("nan"), i, j, 0.0, "nonmonotone"
    w = (lt - lf[j]) / (lf[i] - lf[j])
    return float(s[j] + w * (s[i] - s[j])), i, j, float(w), flag


def curves(points, code, stream):
    """Per (beta, K): required SNR at each target, gain vs REF, approx 1-sigma, effort ratios at used SNRs."""
    pts = sorted([p for p in points if p["code"] == code and p["stream"] == stream], key=lambda p: p["snr"])
    snrs = [p["snr"] for p in pts]
    grid = {(r["beta"], r["K"]): [] for r in pts[0]["rows"]}
    for p in pts:
        for r in p["rows"]:
            grid[(r["beta"], r["K"])].append(r)
    out = {}
    refrows = grid[REF]
    for tgt in TARGETS:
        sref, i0, j0, w0, fl0 = crossing(snrs, [r["fer"] for r in refrows], tgt)
        slope = abs(np.log10(refrows[i0]["fer"]) - np.log10(refrows[j0]["fer"])) / abs(snrs[j0] - snrs[i0])
        lc_ref = 4 * CODES[code][0] * 10 ** (sref / 10)
        for key, rs in grid.items():
            sv, i, j, w, fl = crossing(snrs, [r["fer"] for r in rs], tgt)
            used = sorted({i, j, i0, j0})
            var = 0.0  # delta method on the paired log FER ratio at the two SNRs used
            for k, wk in ((i, w), (j, 1 - w)):
                var += wk * wk * (rs[k]["b"] + rs[k]["c"]) / max(refrows[k]["fe"], 1) ** 2 / np.log(10) ** 2
            out.setdefault(key, {})[f"{tgt:g}"] = dict(
                snr_req=sv, flag=fl, gain_db=sref - sv, gain_sigma_db=float(np.sqrt(var) / slope),
                snr_req_ref=sref, flag_ref=fl0, L_c_at_ref=lc_ref,
                snrs_used=[snrs[k] for k in used], effort_ratio_max=max(rs[k]["effort_ratio"] for k in used),
                min_fe_used=min(rs[k]["fe"] for k in used))
    return snrs, out


def select(cv, tgt, budget, Ks):
    cands = []
    for (b, K), v in cv.items():
        if K not in Ks:
            continue
        x = v[f"{tgt:g}"]
        if not np.isfinite(x["snr_req"]) or (budget is not None and x["effort_ratio_max"] > budget + 1e-12):
            continue
        cands.append(((round(-x["gain_db"], 9), x["effort_ratio_max"]), b, K, x))
    if not cands:
        return None
    cands.sort(key=lambda c: c[0])
    _, b, K, x = cands[0]
    near = {f"{t:g}": [c[1] for c in cands if c[3]["gain_db"] >= x["gain_db"] - t] for t in TOLS_DB}
    bstar = max(near[f"{TOLS_DB[0]:g}"])  # loosest near-optimal beta
    return dict(beta=b, K=K, gain_db=x["gain_db"], gain_sigma_db=x["gain_sigma_db"], flag=x["flag"],
                effort_ratio_max=x["effort_ratio_max"], min_fe_used=x["min_fe_used"],
                near_opt_beta={t: [min(v), max(v)] for t, v in near.items()}, beta_star=bstar,
                beta_star_Lc=bstar * x["L_c_at_ref"], flat=bstar >= max(BETAS), beta_Lc=b * x["L_c_at_ref"],
                L_c_at_ref=x["L_c_at_ref"], snr_req_ref=x["snr_req_ref"], flag_ref=x["flag_ref"])


def near_sets(cv, tgt, budget, Ks):
    """Per tol: sorted betas (any K in Ks) whose best gain under the budget is within tol of the overall best."""
    best = {}
    for (b, K), v in cv.items():
        x = v[f"{tgt:g}"]
        if K in Ks and np.isfinite(x["snr_req"]) and (budget is None or x["effort_ratio_max"] <= budget + 1e-12):
            best[b] = max(best.get(b, -np.inf), x["gain_db"])
    g = max(best.values())
    return {f"{t:g}": sorted(b for b, v in best.items() if v >= g - t) for t in TOLS_DB}


def direct_check(out_path):
    import finetune_task_runner  # noqa: F401  (needs overlay lib on PYTHONPATH)
    import isit_transfer_common as itc
    itc.PCM.update({"BG2_r13_66": "H_r13", "BG2_r23_66": "H_r23"})
    itc.CODE_ID.update({"BG2_r13_66": 5, "BG2_r23_66": 6})
    pv = itc.require_overlay()
    res = []
    for code_name, snr in DIRECT:
        f = next((Z4_ROOT / "raw" / code_name / f"snr{snr:g}").glob("search_b0-*.npz"))
        d = dict(np.load(f))
        bs = int(d["batch_size"])
        R = ReplayerK(d)
        code = itc.build_code(code_name)
        G = itc.generator(code)
        cw, llr, L_c = itc.frames(code, G, snr, "search", 0, bs)
        assert dm.batch_hash(cw, llr) == d["batch_sha1"][0], "frames differ from the dump"
        for b, K in DIRECT_GRID:
            t0 = time.time()
            row = itc.make_row(code, snr, dict(itc.TRANSFER, beta=b, T=T))
            row["stop_extra_rounds"] = str(K)
            _, cfg = itc.config_from_row(row)
            rb = itc.readback(cfg)
            assert rb["stop_extra_rounds"] == K and abs(rb["accept_max_discrepancy"] - b * L_c) < 1e-9, rb
            r = itc.decode(cfg, cw, llr, L_c, num_threads=16)
            ok_r, eff_r = dm.dense(d, *R.frame_level_k(b, K))
            ok_r, eff_r = ok_r[:bs], eff_r[:bs]  # batch 0 is first in run order
            eq = bool(np.array_equal(ok_r, r["ok"]) and np.array_equal(eff_r, r["effort"]))
            res.append(dict(code=code_name, snr=snr, stream="search", batch=0, frames=bs, beta=b, K=K, equal=eq,
                            fe_direct=int((~r["ok"]).sum()), fe_replay=int((~ok_r).sum()),
                            effort_direct=int(r["effort"].sum()), effort_replay=int(eff_r.sum()),
                            seconds=time.time() - t0))
            print("direct", res[-1], flush=True)
    json.dump(dict(passed=all(x["equal"] for x in res), cases=res, provenance=pv), open(out_path, "w"), indent=1,
              default=str)


def fit(table):
    """Least-squares fits of beta* (loosest near-optimal beta) and beta* L_c vs R over the codes where beta matters
    (beta* below the grid maximum); each rule's prediction is then tested against every code's near-optimal set."""
    use = [t for t in table if not t["flat"]]
    if len(use) < 2:
        return dict(n=len(use), note="fewer than 2 codes where beta matters; no LS fit", feasible_c=feasible(table))
    R = np.array([t["R"] for t in use])
    out = dict(n=len(use), codes=[t["code"] for t in use])
    for key in ("beta_star", "beta_star_Lc"):
        y = np.array([t[key] for t in use], float)
        c1 = float((y * (1 - R)).sum() / ((1 - R) ** 2).sum())  # y = c (1 - R)
        c2 = float((y * (1 - R) ** 2).sum() / ((1 - R) ** 4).sum())  # y = c (1 - R)^2
        A = np.vstack([np.ones_like(R), R]).T
        (a, b), *_ = np.linalg.lstsq(A, y, rcond=None)
        c0 = float(y.mean())  # y = const
        md = np.array([t["med_D_Lc"] for t in use]) * (1.0 if key == "beta_star" else
                                                        np.array([t["L_c_at_ref"] for t in use]))
        c3 = float((y * md).sum() / (md * md).sum())  # y = c * median first-freeze D / L_c (resp. D)
        out[key] = dict(
            prop_1mR=dict(c=c1, pred=list(c1 * (1 - R)), rms=float(np.sqrt(((y - c1 * (1 - R)) ** 2).mean()))),
            prop_1mR2=dict(c=c2, pred=list(c2 * (1 - R) ** 2),
                           rms=float(np.sqrt(((y - c2 * (1 - R) ** 2) ** 2).mean()))),
            linear=dict(a=float(a), b=float(b), pred=list(a + b * R), rms=float(np.sqrt(((y - a - b * R) ** 2).mean()))),
            const=dict(c=c0, pred=[c0] * len(R), rms=float(np.sqrt(((y - c0) ** 2).mean()))),
            prop_medD=dict(c=c3, pred=list(c3 * md), rms=float(np.sqrt(((y - c3 * md) ** 2).mean()))))
        for rule, f in out[key].items():  # does the rule land in every code's near-optimal set (tol 0.005 / 0.01)?
            tests = []
            for t in table:
                yp = (f["c"] * (1 - t["R"]) if rule == "prop_1mR" else f["c"] * (1 - t["R"]) ** 2
                      if rule == "prop_1mR2" else f["c"] * t["med_D_Lc"] * (
                          1.0 if key == "beta_star" else t["L_c_at_ref"]) if rule == "prop_medD" else
                      f["a"] + f["b"] * t["R"] if rule == "linear" else f["c"])
                bp = yp / t["L_c_at_ref"] if key == "beta_star_Lc" else yp
                bg = min(BETAS, key=lambda v: abs(v - bp))
                tests.append(dict(code=t["code"], beta_pred=bp, beta_grid=bg,
                                  **{f"in_near_{tol}": bool(bg in t["near_set"][tol]) for tol in t["near_set"]}))
            f["tests"] = tests
    out["feasible_c"] = feasible(table)
    return out


SCAN = {  # one-parameter rules beta(c; code) and the scanned range of c
    "beta=c(1-R)": (lambda c, t: c * (1 - t["R"]), (0.0, 40.0)),
    "beta=c(1-R)^2": (lambda c, t: c * (1 - t["R"]) ** 2, (0.0, 80.0)),
    "beta=c": (lambda c, t: c, (0.0, 10.0)),
    "beta*L_c=c (fixed D threshold)": (lambda c, t: c / t["L_c_at_ref"], (0.0, 120.0)),
    "beta=c*median(D/L_c)": (lambda c, t: c * t["med_D_Lc"], (0.0, 4.0)),
}


def feasible(table, n=4001):
    """Per rule and tol: the c intervals for which the rule's beta (rounded to the grid) lies in the near-optimal
    set of EVERY code (flat codes included)."""
    out = {}
    for name, (fn, (lo, hi)) in SCAN.items():
        cs = np.linspace(lo, hi, n)
        out[name] = {}
        for tol in table[0]["near_set"]:
            ok = np.array([all(min(BETAS, key=lambda v: abs(v - fn(c, t))) in t["near_set"][tol] for t in table)
                           for c in cs])
            runs, start = [], None
            for c, o in zip(cs, ok):
                if o and start is None:
                    start = c
                if not o and start is not None:
                    runs.append([float(start), float(prev)])
                    start = None
                prev = c
            if start is not None:
                runs.append([float(start), float(cs[-1])])
            out[name][tol] = runs
        r = out[name][f"{TOLS_DB[0]:g}"]
        if r:  # the rule at its largest feasible c (loosest = cheapest): per code beta, gain, effort ratio (K 5)
            c = r[-1][1]
            out[name]["at_cmax"] = dict(c=c, codes=[dict(code=t["code"], beta=(bg := min(BETAS, key=lambda v: abs(
                v - fn(c, t)))), gain_db=t["by_beta_K5"][bg][0], effort_ratio_max=t["by_beta_K5"][bg][1])
                for t in table])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--direct", action="store_true")
    a = ap.parse_args()
    if a.direct:
        direct_check(Z4_ROOT / "z4_direct_check.json")
    acc, checks, jobs, dff = {}, [], set(), {}
    for code, snr, stream, f in shards():
        t0 = time.time()
        s = replay_shard(f)
        jobs.add(s["job"])
        checks.append(dict(file=str(f), N=s["N"], **s["checks"]))
        for st in (stream, "pooled"):
            k = (code, snr, st)
            if k not in acc:
                acc[k] = dict(N=0, L_c=s["L_c"], res={g: dict(fe=0, es=0, es2=0, b=0, c=0) for g in s["res"]})
            acc[k]["N"] += s["N"]
            dff.setdefault(k, []).append(s["dff"])
            for g, r in s["res"].items():
                for x in r:
                    acc[k]["res"][g][x] += r[x]
        print(f"{code:14s} {snr:6g} {stream:6s} {f.name:24s} N {s['N']:9d}  FE b5K5 {s['res'][REF]['fe']:4d} "
              f"b0K5 {s['res'][(0.0, 5)]['fe']:4d}  {time.time() - t0:.1f}s", flush=True)
    points = []
    for (code, snr, st), v in sorted(acc.items()):
        x = np.concatenate(dff[(code, snr, st)]).astype(np.float64)
        dstat = dict(n=len(x), q10=float(np.quantile(x, 0.1)), q25=float(np.quantile(x, 0.25)),
                     median=float(np.median(x)), q75=float(np.quantile(x, 0.75)), q90=float(np.quantile(x, 0.9)),
                     frac_gt5=float((x > 5).mean()))
        points.append(dict(code=code, R=CODES[code][0], snr=snr, stream=st, frames=v["N"], L_c=v["L_c"],
                           first_freeze_D_over_Lc=dstat, rows=point_rows(v)))
    cv = {}
    for code in CODES:
        for st in ("search", "valid", "pooled"):
            snrs, c = curves(points, code, st)
            cv[(code, st)] = c
    json.dump(dict(points=points, betas=BETAS, Ks=KS, ref=REF, checks=checks, jobs=sorted(map(str, jobs)),
                   curves={f"{k[0]}|{k[1]}": {f"b{b:g}_K{K}": v for (b, K), v in c.items()} for k, c in cv.items()},
                   note=__doc__.split("\n")[0]), open(Z4_ROOT / "z4_replay.json", "w"), indent=1, default=float)
    # --- selection ---
    sel = {}
    for code in CODES:
        for tgt in TARGETS:
            for budget in BUDGETS:
                for kname, Ks in (("K5", (5,)), ("K1-5", (1, 2, 3, 4, 5))):
                    key = f"{code}|{tgt:g}|{budget}|{kname}"
                    s_search = select(cv[(code, "search")], tgt, budget, Ks)
                    s_pool = select(cv[(code, "pooled")], tgt, budget, Ks)
                    on_valid = None
                    if s_search is not None:
                        x = cv[(code, "valid")][(s_search["beta"], s_search["K"])][f"{tgt:g}"]
                        on_valid = dict(gain_db=x["gain_db"], gain_sigma_db=x["gain_sigma_db"], flag=x["flag"],
                                        effort_ratio_max=x["effort_ratio_max"], min_fe_used=x["min_fe_used"])
                    sel[key] = dict(search=s_search, valid_at_search_choice=on_valid, pooled=s_pool)
    # --- fit table (pooled, FER 1e-3, budget 1.0) ---
    fits = {}
    for budget in BUDGETS:
        for kname in ("K5", "K1-5"):
            table = []
            for code, (R, _) in CODES.items():
                s = sel[f"{code}|0.001|{budget}|{kname}"]["pooled"]
                x = cv[(code, "pooled")][REF]["0.001"]
                pp = min((q for q in points if q["code"] == code and q["stream"] == "pooled"),
                         key=lambda q: abs(q["snr"] - x["snr_req_ref"]))
                near_set = near_sets(cv[(code, "pooled")], 0.001, budget, (5,) if kname == "K5" else (1, 2, 3, 4, 5))
                table.append(dict(code=code, R=R, beta=s["beta"], K=s["K"], beta_Lc=s["beta_Lc"],
                                  L_c_at_ref=x["L_c_at_ref"], snr_req_ref=x["snr_req_ref"], flag_ref=x["flag_ref"],
                                  near_opt_beta=s["near_opt_beta"], beta_star=s["beta_star"],
                                  beta_star_Lc=s["beta_star_Lc"], flat=s["flat"], near_set=near_set,
                                  gain_db=s["gain_db"], gain_sigma_db=s["gain_sigma_db"], flag=s["flag"],
                                  effort_ratio_max=s["effort_ratio_max"], min_fe_used=s["min_fe_used"],
                                  med_D_Lc=pp["first_freeze_D_over_Lc"]["median"], med_D_snr=pp["snr"],
                                  by_beta_K5={b: (cv[(code, "pooled")][(b, 5)]["0.001"]["gain_db"],
                                                  cv[(code, "pooled")][(b, 5)]["0.001"]["effort_ratio_max"])
                                              for b in BETAS}))
            fits[f"{budget}|{kname}"] = dict(table=table, fit=fit(table))
    direct = None
    dp = Z4_ROOT / "z4_direct_check.json"
    if dp.exists():
        dj = json.load(open(dp))
        direct = dict(passed=dj["passed"], cases=[{k: c[k] for k in ("code", "snr", "beta", "K", "frames", "equal",
                                                                      "fe_direct", "effort_direct")}
                                                   for c in dj["cases"]])
    summ = dict(
        stage="Z4", note=__doc__.split("\n")[0], ref=dict(beta=REF[0], K=REF[1], T=T, TC=64), jobs=sorted(map(str, jobs)),
        selection_rule=("min required Eb/N0 at the target FER (log-linear interpolation, flags extrap_*) subject to "
                        "BP-effort ratio vs (beta 5, K 5) <= budget at the SNRs used for the interpolation (variant "
                        "and reference brackets); ties -> lower effort; near_opt_beta = betas within "
                        f"{TOLS_DB} dB of the best (same budget, same K set); beta_star = loosest near-optimal beta (tol "
                        f"{TOLS_DB[0]}); flat = beta_star at the grid maximum (beta does not matter); fit on beta_star "
                        "of the non-flat codes, pooled stream, FER 1e-3"),
        checks=dict(shards=len(checks), replay_b5K5_eq_frame_level=True, json_aggregates_reproduced=True,
                    beta0_replay_eq_dump_decode=True, direct=direct),
        ccsds_retuned_beta=CCSDS_RETUNED,
        points=[dict(code=p["code"], R=p["R"], snr=p["snr"], stream=p["stream"], frames=p["frames"], L_c=p["L_c"],
                     first_freeze_D_over_Lc=p["first_freeze_D_over_Lc"],
                     rows=[{k: r[k] for k in ("beta", "K", "fe", "fer", "fer_ci95", "effort", "fer_ratio",
                                              "effort_ratio", "b", "c", "below_200_fe")}
                           for r in p["rows"] if r["K"] in (1, 2, 5)])
                for p in points],
        selection=sel, fits=fits)
    json.dump(summ, open(Z4_ROOT / "z4_summary.json", "w"), indent=1, default=float)
    print_tables(points, cv, sel, fits)


def print_tables(points, cv, sel, fits):
    for code in CODES:
        print(f"\n== {code}  R {CODES[code][0]:.3f}")
        for p in points:
            if p["code"] != code or p["stream"] != "pooled":
                continue
            ref = next(r for r in p["rows"] if (r["beta"], r["K"]) == REF)
            dq = p["first_freeze_D_over_Lc"]
            print(f"  {p['snr']:6g} dB pooled N {p['frames']:9d} L_c {p['L_c']:.2f}  first-freeze D/Lc q10/50/90 "
                  f"{dq['q10']:.2f}/{dq['median']:.2f}/{dq['q90']:.2f} >5: {dq['frac_gt5']:.3f}  FER(b5) {ref['fer']:.3e} "
                  f"({ref['fe']} FE) eff {ref['effort']:.2f}")
            for r in p["rows"]:
                if r["K"] == 5 and r["beta"] in (0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 7.5):
                    print(f"     b {r['beta']:4g} K5: FE {r['fe']:5d} ({r['fer_ratio']:.3f}x) eff {r['effort_ratio']:.3f}x"
                          f"{'  <200FE' if r['below_200_fe'] else ''}")
        for budget in BUDGETS:
            for kname in ("K5", "K1-5"):
                s = sel[f"{code}|0.001|{budget}|{kname}"]
                ps, vs, ss = s["pooled"], s["valid_at_search_choice"], s["search"]
                print(f"  1e-3 budget {budget} {kname}: pooled b {ps['beta']:g} K {ps['K']} gain {ps['gain_db']:+.4f}"
                      f"+-{ps['gain_sigma_db']:.4f} [{ps['flag']}] eff {ps['effort_ratio_max']:.3f} b* {ps['beta_star']:g}"
                      f" near {ps['near_opt_beta']} minFE {ps['min_fe_used']}"
                      f" | search b {ss['beta']:g} K {ss['K']} -> valid {vs['gain_db']:+.4f}")
    for k, v in fits.items():
        print(f"\nfit {k}:")
        for t in v["table"]:
            print(f"   {t['code']:14s} R {t['R']:.3f} b {t['beta']:5g} K {t['K']} b* {t['beta_star']:g} "
                  f"b*Lc {t['beta_star_Lc']:.2f} Lc {t['L_c_at_ref']:.2f} flat {t['flat']} near {t['near_set']} "
                  f"gain {t['gain_db']:+.4f}")
        for name, r in v["fit"].get("feasible_c", {}).items():
            print(f"     feasible c for {name}: { {k: v for k, v in r.items() if k != 'at_cmax'} }")
            if "at_cmax" in r:
                print("        at c_max " + " ".join(f"{x['code'][:9]}:b{x['beta']:g}/{x['gain_db']:+.3f}dB/"
                                                  f"eff{x['effort_ratio_max']:.2f}" for x in r["at_cmax"]["codes"]))
        if "codes" not in v["fit"]:
            print("   ", v["fit"])
            continue
        for y in ("beta_star", "beta_star_Lc"):
            f = v["fit"][y]
            for rule in ("prop_1mR", "prop_1mR2", "linear", "const", "prop_medD"):
                print(f"     {y} {rule}: in-near(0.005) " + " ".join(
                    f"{t['code'][:9]}:{t['beta_grid']:g}{'Y' if t['in_near_0.005'] else 'n'}" for t in f[rule]["tests"]))
        for y, f in ((k, v["fit"][k]) for k in ("beta_star", "beta_star_Lc")):
            print(f"   {y}: c(1-R) c={f['prop_1mR']['c']:.3f} rms {f['prop_1mR']['rms']:.3f} | c(1-R)^2 "
                  f"c={f['prop_1mR2']['c']:.3f} rms {f['prop_1mR2']['rms']:.3f} | c medD c={f['prop_medD']['c']:.3f} rms "
                  f"{f['prop_medD']['rms']:.3f} | a+bR "
                  f"{f['linear']['a']:.3f}{f['linear']['b']:+.3f}R rms {f['linear']['rms']:.3f} | const "
                  f"{f['const']['c']:.3f} rms {f['const']['rms']:.3f}")


if __name__ == "__main__":
    main()
