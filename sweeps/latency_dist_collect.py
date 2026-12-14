# pylint: disable=invalid-name
"""ISIT T6: latency distributions of the final decoders -> RESULTS/latency_dist/{summary.json, tables.md}.

Sources (all paths relative to the beam_search worktree):
  [CAP] RESULTS/beam_cap/00{09..12}  5G headline, T = 1000: oracle.round_reached = exact R histogram (R = # split
        rounds; frames with R >= i+1 in entry i); full-chunk latency = 5 (1 + R) (reproduces
        average_beam_search_latency).  At T = 155 the loop stops after 31 chunks; the trajectory before that is
        identical (T multiple of 5), so latency_T155 = 5 (1 + min(R, 30)) frame by frame: EXACT.
  [BC]  RESULTS/budget_cap/00{14..18} (CCSDS128 T 155), 00{23..26} (CCSDS256 T 155): direct T = 155 runs; the same
        round_reached reconstruction is asserted equal to result.json latency_dist.hist.
        Cross-checks (independent frames, statistical): [CAP] 0031-0039 truncated at 30 rounds vs [BC] T 155;
        [CAP] 5G truncated at 20 rounds vs [BC] 0005-0008 (5G T 105).
  [SS]  RESULTS/split_stats/raw/*.json: per-frame effort histograms (eff_all); bins 0..5 = frames whose root BP-5
        converged (R = 0; a split frame costs >= 7) -> exact root-only actual-iteration distribution (sample).
  [LDA] RESULTS/latency_dist/actual.json (sweeps/latency_dist_actual_run.py): headline beam at T = 155, fresh frames,
        per-frame full-chunk AND actual-iteration latency (sum over rounds of the longest path's iterations).
  [LDB] RESULTS/latency_dist/bp.json (sweeps/latency_dist_bp_run.py): plain NMSA BP, caps 32 / 1000, iterations.
  [ECQ] RESULTS/ec_prune_score/equiv_ecps.npz: best EC (ec_split 0007-0009 config), 8000 frames per SNR at
        3.0 / 3.5 / 4.0 dB, per-frame latency (lib: actual-iteration counting). Indicative only (8000 frames).
Percentile = smallest v with P(X <= v) >= q. "split frames" = R >= 1 (beam) / latency >= 10 at full-chunk counting.
python3 sweeps/latency_dist_collect.py   (numpy only)
"""
import glob
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "RESULTS" / "latency_dist"
T = 155
QS = (0.5, 0.9, 0.99, 0.999)
XS = (5, 10, 20, 50, 100)


def rj(p):
    return json.loads(Path(p).read_text())


def one(pat):
    f = sorted(glob.glob(str(ROOT / pat)))
    assert len(f) == 1, (pat, f)
    return f[0]


def rounds_hist(res, cap=None):
    """{R: (n_success, n_error)} from oracle.round_reached; frames with R > cap are put at R = cap."""
    o, t = res["oracle"], res["trials"]
    out = {}
    for ci, c in enumerate(("success", "error")):
        rr = o["round_reached"][c]
        for i in range(len(rr)):
            n = rr[i] - (rr[i + 1] if i + 1 < len(rr) else 0)
            if n:
                R = i + 1 if cap is None else min(i + 1, cap)
                s = out.setdefault(R, [0, 0]); s[ci] += n
    rr_s, rr_e = o["round_reached"]["success"], o["round_reached"]["error"]
    e0 = res["errors"] - (rr_e[0] if rr_e else 0)
    s0 = t - res["errors"] - (rr_s[0] if rr_s else 0)
    assert s0 >= 0 and e0 >= 0
    out[0] = [s0, e0]
    assert sum(a + b for a, b in out.values()) == t
    return out


def lat_hist_from_rounds(rh, it=5):
    h = {}
    for R, (s, e) in rh.items():
        h[it * (R + 1)] = h.get(it * (R + 1), 0) + s + e
    return h


def stats(h, split_from=None):
    """h: {value: count}. Returns mean, percentiles, max, tails; split_from: restrict to values >= split_from."""
    if split_from is not None:
        h = {k: v for k, v in h.items() if k >= split_from}
    ks = np.array(sorted(k for k, v in h.items() if v > 0), dtype=float)
    vs = np.array([h[int(k)] if int(k) in h else h[k] for k in ks], dtype=float)
    N = vs.sum()
    if N == 0:
        return dict(frames=0)
    cdf = np.cumsum(vs) / N
    pct = {f"p{q * 100:g}": float(ks[np.searchsorted(cdf, q - 1e-12)]) for q in QS}
    out = dict(frames=int(N), mean=float((ks * vs).sum() / N), **pct, max=float(ks[-1]))
    out["P_gt"] = {str(x): float(vs[ks > x].sum() / N) for x in XS}
    out["P_eq_T"] = float(vs[ks == T].sum() / N)
    return out


def beam_full():
    """Exact full-chunk latency at T = 155 per code x SNR."""
    rows = []
    srcs = [("5G", "[CAP]", f"RESULTS/beam_cap/{i}_H_c_*") for i in ("0009", "0010", "0011", "0012")]
    srcs += [("CCSDS128", "[BC]", f"RESULTS/budget_cap/{i}_CCSDS128_T155_*") for i in ("0014", "0015", "0016", "0017", "0018")]
    srcs += [("CCSDS256", "[BC]", f"RESULTS/budget_cap/{i}_CCSDS256_T155_*") for i in ("0023", "0024", "0025", "0026")]
    for code, tag, pat in srcs:
        f = one(pat + "/result.json")
        r = rj(f)
        rh_unc = rounds_hist(r)
        h_unc = lat_hist_from_rounds(rh_unc)
        mean_unc = sum(k * v for k, v in h_unc.items()) / r["trials"]
        assert abs(mean_unc - r["average_beam_search_latency"]) < 1e-9, (f, mean_unc)
        rh = rounds_hist(r, cap=30)
        h = lat_hist_from_rounds(rh)
        if tag == "[BC]":
            assert r["max_iterations"] == T
            ld = {int(k): v for k, v in r["latency_dist"]["hist"].items()}
            assert ld == h, f
        at_T = rh.get(30, [0, 0])
        beyond = {R: v for R, v in rh_unc.items() if R > 30}
        row = dict(code=code, snr=r["snr"], source=f"{tag} {Path(f).parent.name}", trials=r["trials"], fer=r["fer"],
                   errors=r["errors"], max_iterations_run=r.get("max_iterations", 1000),
                   exact=True, how=("T = 1000 rounds histogram truncated at 30 rounds" if tag == "[CAP]"
                                    else "direct T = 155 run (round_reached == latency_dist.hist)"),
                   frames_at_T_success_error=at_T,
                   frames_R_gt_30_at_T1000=({str(R): v for R, v in sorted(beyond.items())} if tag == "[CAP]" else None),
                   frac_split=1 - sum(rh[0]) / r["trials"],
                   all=stats(h), split=stats(h, split_from=10),
                   max_R_observed_T1000=(max(rh_unc) if tag == "[CAP]" else None),
                   mean_latency_T1000=(r["average_beam_search_latency"] if tag == "[CAP]" else None))
        rows.append(row)
    return rows


def crosschecks():
    out = []
    pairs = [(f"RESULTS/beam_cap/{a}_*", f"RESULTS/budget_cap/{b}_*", 30) for a, b in
             zip(["0031", "0032", "0033", "0034", "0035", "0036", "0037", "0038", "0039"],
                 ["0014", "0015", "0016", "0017", "0018", "0023", "0024", "0025", "0026"])]
    pairs += [(f"RESULTS/beam_cap/{a}_H_c_*", f"RESULTS/budget_cap/{b}_H_T105_*", 20) for a, b in
              zip(["0009", "0010", "0011", "0012"], ["0005", "0006", "0007", "0008"])]
    for a, b, cap in pairs:
        ra, rb = rj(one(a + "/result.json")), rj(one(b + "/result.json"))
        assert ra["snr"] == rb["snr"] and rb["max_iterations"] == 5 * (cap + 1)
        sa = stats(lat_hist_from_rounds(rounds_hist(ra, cap=cap)))
        sb = stats({int(k): v for k, v in rb["latency_dist"]["hist"].items()})
        out.append(dict(pred=Path(one(a)).name, meas=Path(one(b)).name, T=5 * (cap + 1), snr=ra["snr"],
                        mean_pred=sa["mean"], mean_meas=sb["mean"], p99_pred=sa["p99"], p99_meas=sb["p99"],
                        p999_pred=sa["p99.9"], p999_meas=sb["p99.9"],
                        P_eq_T_pred=float(sum(v for R, v in rounds_hist(ra, cap=cap).items() if R == cap for v in v)
                                          / ra["trials"]),
                        P_eq_T_meas=rb["latency_dist"]["hist"].get(str(5 * (cap + 1)), 0) / rb["trials"]))
    return out


def root_actual():
    """[SS] eff_all bins 0..5 = root-only frames (R = 0): actual latency = root iterations."""
    out = {}
    for code, key in (("5G", "H"), ("CCSDS128", "CCSDS128"), ("CCSDS256", "CCSDS256")):
        d = rj(ROOT / f"RESULTS/split_stats/raw/{key}.json")
        for snr, p in d["points"].items():
            h = np.array(p["hist"]["eff_all"][:7], dtype=float)
            assert h[6] == 0, (code, snr)  # no frame with effort 6: <= 5 is root-only, >= 7 split
            n0 = h[:6].sum()
            assert int(n0) == p["tally"]["frames"] - p["tally"]["split"], (code, snr)
            out[(code, float(snr))] = dict(frames=p["tally"]["frames"], root_frames=int(n0),
                                           mean_root_iters=float((np.arange(6) * h[:6]).sum() / n0),
                                           root_iter_dist=[float(x) for x in h[:6] / n0])
    return out


def hist_of(lst):
    return {i: int(v) for i, v in enumerate(lst) if v}


def beam_actual():
    p = OUT / "actual.json"
    if not p.exists():
        return None
    d = rj(p)
    out = []
    for code, pts in d["points"].items():
        for snr, q in pts.items():
            H = q["hist"]
            fa, aa = hist_of(H["full_all"]), hist_of(H["act_all"])
            fs, as_ = hist_of(H["full_s"]), hist_of(H["act_s"])
            ds = hist_of(H["delta_s"])
            ns = sum(ds.values())
            out.append(dict(code={"H": "5G"}.get(code, code), snr=float(snr), tally=q["tally"],
                            full_all=stats(fa), actual_all=stats(aa), full_split=stats(fs), actual_split=stats(as_),
                            mean_delta_all=stats(fa)["mean"] - stats(aa)["mean"],
                            split_frac_delta_gt0=(1 - ds.get(0, 0) / ns) if ns else None,
                            split_mean_delta=(sum(k * v for k, v in ds.items()) / ns) if ns else None,
                            delta_split_hist=ds, a_last_hist=hist_of(H["a_last_s"])))
    return dict(info=d["info"], rows=out)


def bp():
    p = OUT / "bp.json"
    if not p.exists():
        return None
    d = rj(p)
    out = []
    for code, pts in d["points"].items():
        for snr, q in pts.items():
            for cap, r in q.items():
                h = hist_of(r["hist"])
                s = stats(h)
                s.pop("P_eq_T")
                s["P_eq_cap"] = h.get(int(cap), 0) / sum(h.values())
                out.append(dict(code={"5g_bg2_z11": "5G", "ccsds_128": "CCSDS128", "ccsds_256": "CCSDS256"}[code],
                                snr=float(snr), cap=int(cap), tally=r["tally"], stats=s))
    return dict(info=d["info"], rows=out)


def ec():
    f = ROOT / "RESULTS/ec_prune_score/equiv_ecps.npz"
    z = np.load(f)
    out = []
    for snr in ("3.0", "3.5", "4.0"):
        lat = z[f"ec_snr{snr}_lat"].astype(int)
        s = stats(hist_of(np.bincount(lat)))
        s.pop("P_eq_T")
        out.append(dict(snr=float(snr), stats=s, mean_effort=float(z[f"ec_snr{snr}_eff"].mean())))
    return out


def asced_check():
    """RESULTS/latency_dist/asced48_gated_effort_check: paper aSCED-48 (mpg 16, tc 6) behind the BP-32 gate, effort only
    (unpatched lib: ensemble latency not available). Compared with [GATED] (full ensemble, no stopping)."""
    gated_ref = {3.0: (160, 36.8), 3.5: (56.5, 11.4), 4.0: (16.9, 5.14), 4.5: (5.87, 3.64)}  # handoff §6.4 [GATED]
    beam = {3.0: 115.1, 3.5: 29.26, 4.0: 7.845, 4.5: 3.936}  # [CAP] 0009-0012 average_beam_search_effort
    out = []
    for f in sorted(glob.glob(str(OUT / "asced48_gated_effort_check" / "*.json"))):
        r = rj(f)
        h, t = r["hist"], r["tally"]

        def m(k):
            a = np.array(h[k], dtype=float)
            return float((a * np.arange(len(a))).sum() / a.sum())
        snr = float(r["snr"])
        g8, gbp = m("eff_g8"), m("eff_gbp")
        out.append(dict(snr=snr, frames=t["frames"], p_gate8=t["gated_g8"] / t["frames"],
                        p_gatebp=t["gated_gbp"] / t["frames"], mean_gate_bp_iters=m("gate_it"),
                        eff_g8=g8, eff_gbp=gbp, ens_eff_given_gate8=m("ens_eff"),
                        fer_g8=t["fe_g8"] / t["frames"], fe_g8=t["fe_g8"], fer_gbp=t["fe_gbp"] / t["frames"],
                        fe_gbp=t["fe_gbp"], hd_valid=t.get("hd_valid"),
                        GATED_full_ensemble_eff_g8_gbp=gated_ref.get(snr),
                        beam_over_eff_g8=beam[snr] / g8, beam_over_eff_gbp=beam[snr] / gbp,
                        beam_over_GATED_g8_gbp=(beam[snr] / gated_ref[snr][0], beam[snr] / gated_ref[snr][1])))
    return out


def fmt(x):
    if x is None:
        return "–"
    if isinstance(x, float) and x != int(x):
        return f"{x:.3g}" if abs(x) < 1e-2 else f"{x:.2f}"
    return f"{int(x)}" if isinstance(x, float) else str(x)


def ptail(s):
    return " / ".join(f"{s['P_gt'][str(x)]:.2e}" if s['P_gt'][str(x)] else "0" for x in XS)


def main():
    full = beam_full()
    cc = crosschecks()
    root = root_actual()
    act = beam_actual()
    bpd = bp()
    ecd = ec()
    acheck = asced_check()
    for r in full:
        rr = root.get((r["code"], float(r["snr"])))
        if rr:
            # actual-iteration mean estimate on the exact source: root frames -> mean root iterations ([SS]);
            # split frames -> full-chunk latency minus the sampled mean final-round shortfall ([LDA]).
            dlt = None
            if act:
                m = [a for a in act["rows"] if a["code"] == r["code"] and a["snr"] == float(r["snr"])]
                dlt = m[0]["split_mean_delta"] if m else None
            p0 = 1 - r["frac_split"]
            r["actual_mean_est"] = (p0 * rr["mean_root_iters"] + r["frac_split"] *
                                    (r["split"]["mean"] - (dlt or 0.0)))
            r["root_mean_iters_SS"] = rr["mean_root_iters"]
            r["split_mean_delta_LDA"] = dlt
    summ = dict(T=T, beam_full_T155=full, crosschecks=cc, root_actual_SS={f"{k[0]} {k[1]}": v for k, v in root.items()},
                beam_actual_LDA=act, bp_LDB=bpd, ec_ECQ=ecd, asced48_gated_effort_check=acheck)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(summ, indent=1))

    L = ["# latency_dist tables (generated by sweeps/latency_dist_collect.py; do not edit)", ""]
    L += ["## 1. Headline beam at T = 155, full-chunk latency (BP iterations, sequential), exact", "",
          "Latency = 5·(1 + R), R = split rounds (≤ 30). 'split' = frames with R ≥ 1. Tails P(L > x), x = 5 / 10 / 20 / 50 / 100.", "",
          "| code | Eb/N0 | source | frames | split frac. | ALL: mean · p50 · p90 · p99 · p99.9 · max | SPLIT: mean · p50 · p90 · p99 · p99.9 · max | P(L > 5 / 10 / 20 / 50 / 100) | P(L = 155) | at T (succ / err) |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for r in full:
        a, s = r["all"], r["split"]
        L.append(f"| {r['code']} | {r['snr']} | {r['source'].split()[0]} {r['source'].split()[1][:4]} | {r['trials']:.3g} | "
                 f"{r['frac_split']:.3g} | {a['mean']:.2f} · {fmt(a['p50'])} · {fmt(a['p90'])} · {fmt(a['p99'])} · "
                 f"{fmt(a['p99.9'])} · {fmt(a['max'])} | {s['mean']:.1f} · {fmt(s['p50'])} · {fmt(s['p90'])} · "
                 f"{fmt(s['p99'])} · {fmt(s['p99.9'])} · {fmt(s['max'])} | {ptail(a)} | "
                 f"{a['P_eq_T']:.2e} | {r['frames_at_T_success_error'][0]} / {r['frames_at_T_success_error'][1]} |")
    L += ["", "5G rows: T = 1000 runs truncated at 30 rounds (exact). Frames with R > 30 at T = 1000 (now latency 155): " +
          "; ".join(f"{r['snr']} dB: {r['frames_R_gt_30_at_T1000'] or 'none'} (max R {r['max_R_observed_T1000']})"
                    for r in full if r["code"] == "5G"), ""]
    L += ["### Cross-check: histogram truncation vs direct reruns (independent frames)", "",
          "| T1000 row (truncated) | direct rerun | T | Eb/N0 | mean pred / meas | p99 pred / meas | p99.9 pred / meas | P(L = T) pred / meas |",
          "|---|---|---|---|---|---|---|---|"]
    for c in cc:
        L.append(f"| {c['pred'][:30]} | {c['meas'][:30]} | {c['T']} | {c['snr']} | {c['mean_pred']:.3f} / {c['mean_meas']:.3f} | "
                 f"{fmt(c['p99_pred'])} / {fmt(c['p99_meas'])} | {fmt(c['p999_pred'])} / {fmt(c['p999_meas'])} | "
                 f"{c['P_eq_T_pred']:.2e} / {c['P_eq_T_meas']:.2e} |")
    if act:
        L += ["", "## 2. Beam: full-chunk vs actual-iteration latency (T = 155, fresh frames [LDA])", "",
              "actual = Σ_rounds max_p (iterations path p ran in that round) (EC / aSCED convention). "
              "δ = full − actual on split frames.", "",
              "| code | Eb/N0 | frames | split | ALL full: mean · p50 · p90 · p99 · p99.9 · max | ALL actual: mean · p50 · p90 · p99 · p99.9 · max | SPLIT full: mean · p99 · max | SPLIT actual: mean · p99 · max | split frames with δ > 0 | mean δ (split) |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for a in act["rows"]:
            fa, aa, fs, as_ = a["full_all"], a["actual_all"], a["full_split"], a["actual_split"]
            g = lambda s: f"{s['mean']:.2f} · {fmt(s['p50'])} · {fmt(s['p90'])} · {fmt(s['p99'])} · {fmt(s['p99.9'])} · {fmt(s['max'])}"
            h = lambda s: (f"{s['mean']:.1f} · {fmt(s['p99'])} · {fmt(s['max'])}" if s.get("frames") else "–")
            L.append(f"| {a['code']} | {a['snr']} | {a['tally']['frames']:.3g} | {a['tally']['split']} | {g(fa)} | {g(aa)} | "
                     f"{h(fs)} | {h(as_)} | {fmt(a['split_frac_delta_gt0'])} | {fmt(a['split_mean_delta'])} |")
        L += ["", "### Actual-iteration mean on the exact sources (root frames from [SS], split frames full − mean δ [LDA])", "",
              "| code | Eb/N0 | full-chunk mean (exact) | mean root BP it. given R = 0 [SS] | actual mean (est.) |", "|---|---|---|---|---|"]
        for r in full:
            if "actual_mean_est" in r:
                L.append(f"| {r['code']} | {r['snr']} | {r['all']['mean']:.3f} | {r['root_mean_iters_SS']:.3f} | {r['actual_mean_est']:.3f} |")
    if bpd:
        L += ["", "## 3. Plain BP (NMSA 0.75 flooding), iterations until the syndrome check [LDB]", "",
              "| code | Eb/N0 | cap | frames | FER | mean · p50 · p90 · p99 · p99.9 · max | P(L > 5 / 10 / 20 / 50 / 100) | P(L = cap) |",
              "|---|---|---|---|---|---|---|---|"]
        for b in bpd["rows"]:
            s = b["stats"]
            L.append(f"| {b['code']} | {b['snr']} | {b['cap']} | {b['tally']['frames']:.3g} | {b['tally']['fe'] / b['tally']['frames']:.2e} | "
                     f"{s['mean']:.2f} · {fmt(s['p50'])} · {fmt(s['p90'])} · {fmt(s['p99'])} · {fmt(s['p99.9'])} · {fmt(s['max'])} | "
                     f"{ptail(s)} | {s['P_eq_cap']:.2e} |")
    L += ["", "## 4. EC (best config, ec_split 0007-0009), per-frame latency, 8000 frames per SNR [ECQ] — indicative", "",
          "| Eb/N0 | mean · p50 · p90 · p99 · max | P(L > 5 / 10 / 20 / 50 / 100) | mean effort |", "|---|---|---|---|"]
    for e in ecd:
        s = e["stats"]
        L.append(f"| {e['snr']} | {s['mean']:.2f} · {fmt(s['p50'])} · {fmt(s['p90'])} · {fmt(s['p99'])} · {fmt(s['max'])} | {ptail(s)} | {e['mean_effort']:.1f} |")
    if acheck:
        L += ["", "## 5. Side check: gated aSCED-48 as in the FER reference (fixed_sequential mpg 16, tc 6) vs [GATED] (full ensemble)", "",
              "Effort only (BP it./frame, ensemble efforts as the lib counts them, non-converged member = 33). g8 = ensemble iff BP-32 "
              "not converged or > 8 it.; gbp = iff BP-32 not converged. FE are a by-product (too few for FER claims at 4.0-4.5 dB).", "",
              "| Eb/N0 | frames | P(gate8) | effort g8 (mpg16 tc6) | [GATED] g8 (full) | effort gbp (mpg16 tc6) | [GATED] gbp (full) | beam / g8 (mpg16) | beam / g8 [GATED] | FER g8 (FE) |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for c in acheck:
            gr = c["GATED_full_ensemble_eff_g8_gbp"]
            L.append(f"| {c['snr']} | {c['frames']:.3g} | {c['p_gate8']:.3g} | {c['eff_g8']:.2f} | {gr[0]} | {c['eff_gbp']:.2f} | {gr[1]} | "
                     f"{c['beam_over_eff_g8']:.2f} | {c['beam_over_GATED_g8_gbp'][0]:.2f} | {c['fer_g8']:.2e} ({c['fe_g8']}) |")
    (OUT / "tables.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
