# pylint: disable=invalid-name
"""RESULTS/split_stats/: how many splits does the headline beam do? (tables -> summary.json + tables.md)

Sources (exact = counters / per-frame values of the lib, no estimation):
  [CAP] RESULTS/beam_cap/*/result.json (lib feature/beam-cap @2961076, oracle_trace on): trials,
        oracle.trials_with_round0 (= frames that split), oracle.round_reached[success|error][r] (= # frames with
        >= r+1 split rounds; summed over both classes it is the exact split-round histogram), oracle.all_splits_by_vn_type
        (total # split operations), average_beam_search_effort / _latency. latency = 5 (1 + R) frame by frame
        (checked: matches the mean latency of every row to 1e-12).
  [SS]  RESULTS/split_stats/raw/*.json (sweeps/splitstats_run.py, fresh frames): exact per-frame histograms of effort,
        latency, # split operations, peak active paths (decode_batch return_info).
  [BAX] RESULTS/beam_asced_cross/raw/*.npz: per-frame beam effort / latency of every split frame (5G, 1e6-7.3e8 frames),
        cross-check of the [SS] effort percentiles.
Percentile = smallest value v with P(X <= v) >= q (inverted CDF).
"""
import glob
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "RESULTS/split_stats"
QS = (0.5, 0.9, 0.99, 0.999)
CHUNK, T, W, W0 = 5, 1000, 64, 128


def pct_hist(h, qs=QS):
    h = np.asarray(h, dtype=np.float64)
    c = np.cumsum(h) / h.sum()
    return [int(np.searchsorted(c, q - 1e-12)) for q in qs] + [int(np.nonzero(h)[0].max())]


def hard_bound(n):
    """Worst case of the decoder parameters: every path survives, nothing freezes, all 200 chunks run.
    Every unfrozen path splits every round, so all paths have depth = # split rounds so far; a path with all n VNs
    clamped cannot split (select_split_vns returns nothing) -> split rounds <= min(199, n)."""
    P, eff, splits, rounds, first_done, peak = 1, 0, 0, 0, False, 0
    for r in range(1, T // CHUNK + 1):
        eff += CHUNK * P
        peak = max(peak, P)
        if r == T // CHUNK:
            break
        lim = W0 if not first_done else W
        if P > lim:
            P, first_done = W, True
        if r <= n:  # depth r-1 < n
            splits += P
            rounds += 1
            P *= 2
    return dict(latency=T, chunks=T // CHUNK, split_rounds=rounds, effort=eff, split_ops=splits, peak_paths=peak)


def cap_row(d):
    r = json.load(open(d / "result.json"))
    o = r["oracle"]
    rr = np.zeros(400)
    for c in ("success", "error"):
        h = np.asarray(o["round_reached"][c], dtype=np.float64)
        rr[:len(h)] += h
    Tn, S = r["trials"], o["trials_with_round0"]
    assert rr[0] == S
    # exact histogram of R (# split rounds) over all frames
    hR = np.zeros(401)
    hR[0] = Tn - S
    hR[1:401] = rr - np.append(rr[1:], 0)
    hR = hR[:int(np.nonzero(hR)[0].max()) + 1]
    Rmean = float(np.dot(np.arange(len(hR)), hR) / Tn)
    lat = float(r["average_beam_search_latency"])
    assert abs(CHUNK * (1 + Rmean) - lat) < 1e-9 * lat
    splits = float(sum(o["all_splits_by_vn_type"]))
    hRs = hR.copy()
    hRs[0] = 0
    return dict(row=d.name, snr=r["snr"], n=r["n"], frames=Tn, split_frames=S, frac_split=S / Tn,
                fer=r["fer"], fe=r["errors"],
                rounds_mean_all=Rmean, rounds_mean_split=float(rr.sum() / S),
                rounds_pct_split=pct_hist(hRs), rounds_pct_all=pct_hist(hR), rounds_max=len(hR) - 1,
                latency_mean=lat, latency_pct_split=[CHUNK * (1 + x) for x in pct_hist(hRs)],
                latency_pct_all=[CHUNK * (1 + x) for x in pct_hist(hR)],
                split_ops_mean_all=splits / Tn, split_ops_mean_split=splits / S,
                split_ops_by_vn_type=o["all_splits_by_vn_type"],
                effort_mean=r["average_beam_search_effort"], effort_mean_split_est=None,
                peak_max=o["prune_stats"]["peak_active_paths_max"],
                frac_frames_peak_2W0=None, rounds_hist=hR.astype(int).tolist())


def ss_point(p):
    t = p["tally"]
    h = p["hist"]
    out = dict(frames=t["frames"], split_frames=t["split"], frac_split=t["split"] / t["frames"], errors=t["errors"],
               no_codeword=t["no_cw"])
    for k, name in (("eff_s", "effort"), ("lat_s", "latency"), ("ns_s", "split_ops"), ("peak_s", "peak")):
        hh = np.asarray(h[k], dtype=np.float64)
        out[name + "_pct_split"] = pct_hist(hh)
        out[name + "_mean_split"] = float(np.dot(np.arange(len(hh)), hh) / hh.sum())
    for k, name in (("eff_all", "effort"), ("lat_all", "latency"), ("ns_all", "split_ops")):
        hh = np.asarray(h[k], dtype=np.float64)
        out[name + "_pct_all"] = pct_hist(hh)
        out[name + "_mean_all"] = float(np.dot(np.arange(len(hh)), hh) / hh.sum())
    hp = np.asarray(h["peak_s"], dtype=np.float64)
    out["peak_hist_split"] = {int(v): int(c) for v, c in enumerate(hp) if c}
    he = np.asarray(h["eff_err"], dtype=np.float64)
    if he.sum():
        out["effort_mean_errors"] = float(np.dot(np.arange(len(he)), he) / he.sum())
        out["latency_pct_errors"] = pct_hist(np.asarray(h["lat_err"], np.float64))
    return out


def bax_point(snr):
    fs = sorted(glob.glob(str(ROOT / f"RESULTS/beam_asced_cross/raw/snr{snr:g}_s*.npz")))
    if not fs:
        return None
    eff, lat, N = [], [], 0
    for f in fs:
        d = np.load(f)
        N += json.loads(str(d["info"]))["agg"]["frames"]
        s = d["g_split"]
        eff.append(d["g_b_eff"][s].astype(np.int64))
        lat.append(d["g_b_lat"][s].astype(np.int64))
    eff, lat = np.concatenate(eff), np.concatenate(lat)
    return dict(frames=N, split_frames=len(eff), frac_split=len(eff) / N,
                effort_pct_split=pct_hist(np.bincount(eff)), latency_pct_split=pct_hist(np.bincount(lat)),
                effort_mean_split=float(eff.mean()))


def main():
    rows = {}
    for d in sorted((ROOT / "RESULTS/beam_cap").glob("00*")):
        rows[d.name] = cap_row(d)
    groups = {"H_c (W0 128, B 256)": [f"00{i:02d}" for i in (9, 10, 11, 12)],
              "H_b (W0 64, B 128)": [f"00{i:02d}" for i in (5, 6, 7, 8)],
              "CCSDS128_c (W0 128)": [f"00{i:02d}" for i in (31, 32, 33, 34, 35)],
              "CCSDS256_c (W0 128)": [f"00{i:02d}" for i in (36, 37, 38, 39)]}
    ss = {}
    for code in ("H", "CCSDS128", "CCSDS256"):
        f = OUT / "raw" / f"{code}.json"
        if f.exists():
            ss[code] = {k: ss_point(v) for k, v in json.load(open(f))["points"].items()}
    summary = dict(hard_bound={"H (n 154)": hard_bound(154), "CCSDS128 (n 128)": hard_bound(128),
                               "CCSDS256 (n 256)": hard_bound(256)}, cap={}, ss=ss, bax={})
    for g, ids in groups.items():
        summary["cap"][g] = [next(v for k, v in rows.items() if k.startswith(i)) for i in ids]
    for snr in (3.0, 3.5, 4.0, 4.5):
        summary["bax"][str(snr)] = bax_point(snr)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1))

    L = []
    fmt = lambda xs: " / ".join(f"{x:g}" for x in xs)  # noqa: E731
    for g, rs in summary["cap"].items():
        code = "H" if g.startswith("H") else g.split("_")[0]
        L.append(f"\n### {g}: split rounds / split operations / latency (exact, [CAP] {rs[0]['row'][:4]}-{rs[-1]['row'][:4]})\n")
        L.append("| Eb/N0 | frames | split frames | rounds mean all / split | rounds p50 / p90 / p99 / p99.9 / max (split frames) | rounds p99 / p99.9 (all frames) | split ops / frame: all / split frame | latency mean | latency p50 / p90 / p99 / p99.9 / max (split frames) | effort mean |")
        L.append("|---|---|---|---|---|---|---|---|---|---|")
        for r in rs:
            L.append(f"| {r['snr']:g} | {r['frames']:.3g} | {r['frac_split']:.4f} | {r['rounds_mean_all']:.3f} / {r['rounds_mean_split']:.2f} | "
                     f"{fmt(r['rounds_pct_split'])} | {r['rounds_pct_all'][2]} / {r['rounds_pct_all'][3]} | "
                     f"{r['split_ops_mean_all']:.3g} / {r['split_ops_mean_split']:.1f} | {r['latency_mean']:.3f} | "
                     f"{fmt(r['latency_pct_split'])} | {r['effort_mean']:.4g} |")
        if g.endswith("(W0 64, B 128)") or code not in ss:
            continue
        L.append(f"\n### {g}: per-frame distributions over SPLIT frames (exact histograms, [SS] fresh frames)\n")
        L.append("| Eb/N0 | frames | split frames | split ops mean / p50 / p90 / p99 / p99.9 / max | effort mean / p50 / p90 / p99 / p99.9 / max | latency p50 / p90 / p99 / p99.9 / max | peak paths p50 / p90 / p99 / p99.9 / max | effort p99.9 / max (all frames) | FE / no codeword |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        for snr, p in ss[code].items():
            L.append(f"| {float(snr):g} | {p['frames']:.3g} | {p['split_frames']} | {p['split_ops_mean_split']:.1f} / {fmt(p['split_ops_pct_split'])} | "
                     f"{p['effort_mean_split']:.1f} / {fmt(p['effort_pct_split'])} | {fmt(p['latency_pct_split'])} | {fmt(p['peak_pct_split'])} | "
                     f"{p['effort_pct_all'][3]} / {p['effort_pct_all'][4]} | {p['errors']} / {p['no_codeword']} |")
        if code == "H":
            L.append("\n[BAX] cross-check (independent frames, lib @b673d77, S1 bit-identical): split-frame effort mean / p50 / p90 / p99 / p99.9 / max; latency p50..max\n")
            L.append("| Eb/N0 | frames | split frames | effort | latency |")
            L.append("|---|---|---|---|---|")
            for snr, p in summary["bax"].items():
                if p:
                    L.append(f"| {float(snr):g} | {p['frames']:.3g} | {p['split_frames']} | {p['effort_mean_split']:.1f} / {fmt(p['effort_pct_split'])} | {fmt(p['latency_pct_split'])} |")
    L.append("\n### Hard worst case implied by the parameters (T 1000, 5 it/chunk, W 64, W0 128, no cap)\n")
    L.append("| code | latency | chunks | split rounds | split operations | effort (BP it.) | peak paths |")
    L.append("|---|---|---|---|---|---|---|")
    for c, b in summary["hard_bound"].items():
        L.append(f"| {c} | {b['latency']} | {b['chunks']} | {b['split_rounds']} | {b['split_ops']} | {b['effort']} | {b['peak_paths']} |")
    (OUT / "tables.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
