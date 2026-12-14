# pylint: disable=invalid-name
"""Rounds histogram of the headline 5G beam at FER ~1e-3 -> RESULTS/isit_rounds/{summary.json, README.md, *.dat}.

Eb/N0 choice: log-linear interpolation of the headline FER at 2.5 dB (RESULTS/isit_extension/raw/0010_*, T 155)
and 3.0 dB (RESULTS/prune_scores/0005_*, T 1000; FER-equivalent per D6) to FER 1e-3, rounded to 0.05 dB.
Inputs (job isit_rounds, sweeps/isit_rounds.sbatch):
  [ROW] RESULTS/isit_rounds/raw/0001_*/result.json  (sweeps/isit_task_runner.py, seed 2026121428): oracle.round_reached
        [success|error][r] = # frames with >= r+1 split rounds, trials_with_round0 = # frames that split
  [PF]  RESULTS/isit_rounds/raw/perframe_snr2.8.json (sweeps/isit_rounds_run.py, seed 2026121429): per-frame R per
        class, D_t = # BP decoders running in round t, joint (R, peak)
t = R = # split rounds performed (t = 0: root BP only). P(R >= t), P(R = t) over all frames and per class.
Upper bound on D_t from the decoder (lib Beam_Search_Decoder.cpp, W 64, W0 128): 2^t while no prune has fired
(prune fires after a chunk iff > W0 = 128 paths are active -> first at t = 8 if nothing froze), then 2W = 128.

  .venv-isit/bin/python sweeps/isit_rounds_collect.py   (NOT `uv run`)
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
P25 = ROOT / "RESULTS/isit_extension/raw/0010_H_headline_bw64_fpw128_max_unsat_after_chunk_linear_tc64d_K5_es_all_c30_T155_snr2.5/result.json"
P30 = ROOT / "RESULTS/prune_scores/0005_H_bw64_fpw128_esD5K5_S1_snr3/result.json"
CLS = ("success", "error")


def rel(f):
    try:
        return str(Path(f).resolve().relative_to(ROOT))
    except ValueError:
        return str(f)


def bound(t):
    return 2 ** t if t <= 8 else 128


def interp():
    a, b = json.loads(P25.read_text()), json.loads(P30.read_text())
    x0, y0, x1, y1 = a["snr"], math.log10(a["fer"]), b["snr"], math.log10(b["fer"])
    x = x0 + (x1 - x0) * (-3 - y0) / (y1 - y0)
    return dict(fer_2p5=a["fer"], fe_2p5=a["errors"], src_2p5=str(P25.relative_to(ROOT)), fer_3p0=b["fer"],
                fe_3p0=b["errors"], src_3p0=str(P30.relative_to(ROOT)), ebn0_fer1e3=x, chosen=round(x * 20) / 20)


def tail(h):
    h = np.asarray(h, float)
    return (h[::-1].cumsum()[::-1]).tolist()


def row_stats(f):
    r = json.loads(f.read_text())
    o = r["oracle"]
    N, S = r["trials"], o["trials_with_round0"]
    out = dict(file=rel(f), snr=r["snr"], seed=r.get("seed"), T=r["max_iterations"], frames=N,
               fe=r["errors"], fer=r["fer"], split_frames=S, effort=r["average_beam_search_effort"],
               latency=r["average_beam_search_latency"], peak_max=o["prune_stats"]["peak_active_paths_max"],
               scored_per_frame=sum(o["prune_stats"]["scored_candidates_post_sum"].values()) / N)
    hist = {}
    for c in CLS:
        rr = np.asarray(o["round_reached"][c], float)
        n_c = r["errors"] if c == "error" else N - r["errors"]
        h = np.zeros(len(rr) + 1)
        h[0] = n_c - (rr[0] if len(rr) else 0)
        h[1:] = rr - np.append(rr[1:], 0)
        hist[c] = h.astype(int).tolist()
    m = max(len(h) for h in hist.values())
    hist = {c: h + [0] * (m - len(h)) for c, h in hist.items()}
    allh = (np.asarray(hist["success"]) + np.asarray(hist["error"])).tolist()
    assert allh[0] == N - S
    lat_mean = sum(5 * (1 + t) * n for t, n in enumerate(allh)) / N
    assert abs(lat_mean - out["latency"]) < 1e-9 * out["latency"], (lat_mean, out["latency"])
    out["R_hist"] = dict(hist, all=allh)
    return out


def pf_stats(f):
    p = json.loads(f.read_text())
    hR = {c: np.asarray(p["R_hist"][c]) for c in CLS}
    hR["all"] = hR["success"] + hR["error"]
    m = int(np.nonzero(hR["all"])[0].max()) + 1
    hR = {c: h[:m] for c, h in hR.items()}
    D = {c: np.asarray(p["decoders_hist"][c]) for c in CLS}
    D["all"] = D["success"] + D["error"]
    pk = {c: np.asarray(p["peak_by_R"][c]) for c in CLS}
    pk["all"] = pk["success"] + pk["error"]
    v = np.arange(D["all"].shape[1])
    per_t = []
    for t in range(D["all"].shape[0]):
        n = int(D["all"][t].sum())
        if not n:
            continue
        h = D["all"][t]
        c = np.cumsum(h) / n
        per_t.append(dict(t=t, frames=n, bound=bound(t), mean=float((h * v).sum() / n),
                          min=int(v[h > 0].min()), max=int(v[h > 0].max()), mode=int(h.argmax()),
                          p10=int(np.searchsorted(c, 0.1 - 1e-12)), p50=int(np.searchsorted(c, 0.5 - 1e-12)),
                          p90=int(np.searchsorted(c, 0.9 - 1e-12)), frac_at_bound=float(h[bound(t)] / n),
                          frac_above_bound=float(h[bound(t) + 1:].sum() / n),
                          mean_error=float((D["error"][t] * v).sum() / max(1, D["error"][t].sum()))))
    peak = []
    for R in range(pk["all"].shape[0]):
        n = int(pk["all"][R].sum())
        if n:
            peak.append(dict(R=R, frames=n, mean_peak=float((pk["all"][R] * v).sum() / n),
                             frac_peak_256=float(pk["all"][R][256] / n), max_peak=int(v[pk["all"][R] > 0].max())))
    t_ = p["tally"]
    return dict(file=rel(f), seed=p["info"]["seed"], frames=t_["frames"], fe=t_["errors"],
                fer=t_["fer"], no_codeword=t_["no_codeword"], split_frames=t_["split_frames"],
                effort={c: p["effort_sum"][c] / max(1, p["frames_by_class"][c]) for c in CLS},
                effort_all=sum(p["effort_sum"].values()) / t_["frames"],
                R_hist={c: hR[c].tolist() for c in hR}, decoders_per_round=per_t, peak_by_R=peak,
                frames_peak_256=int(pk["all"][:, 256].sum()))


def table(R_hist, n_by):
    m = max(len(h) for h in R_hist.values())
    L = ["| t | P(R ≥ t) | P(R = t) | # frames R = t | P(R ≥ t \\| success) | P(R ≥ t \\| error) | # error frames R = t |",
         "|---|---|---|---|---|---|---|"]
    T = {c: tail(R_hist[c] + [0] * (m - len(R_hist[c]))) for c in R_hist}
    for t in range(m):
        h = (R_hist["all"] + [0] * m)[t]
        he = (R_hist["error"] + [0] * m)[t]
        L.append(f"| {t} | {T['all'][t] / n_by['all']:.4g} | {h / n_by['all']:.4g} | {h} | "
                 f"{T['success'][t] / n_by['success']:.4g} | {T['error'][t] / n_by['error']:.4g} | {he} |")
    return L


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=str(ROOT / "RESULTS/isit_rounds/raw"))
    ap.add_argument("--out", default=str(ROOT / "RESULTS/isit_rounds"))
    a = ap.parse_args()
    raw, out = Path(a.raw), Path(a.out)
    S = dict(choice=interp())
    rows = sorted(raw.glob("0001_*/result.json"))
    pfs = sorted(raw.glob("perframe_snr*.json"))
    S["row"] = row_stats(rows[0]) if rows else None
    S["perframe"] = pf_stats(pfs[0]) if pfs else None
    L = ["# Rounds histogram, headline 5G beam (S1, W 64, W0 128 → B 256, esD5K5, T 155) at FER ≈ 1e-3", ""]
    c = S["choice"]
    L.append(f"Eb/N0 for FER 1e-3 (log-linear between {c['fer_2p5']:.3e} @ 2.5 dB and {c['fer_3p0']:.3e} @ 3.0 dB): "
             f"{c['ebn0_fer1e3']:.3f} dB → run at **{c['chosen']:.2f} dB**.")
    L.append("t = R = number of split rounds performed (t = 0: root BP only); latency = 5·(1 + R).")
    for key, src in (("row", "[ROW] official runner row"), ("perframe", "[PF] per-frame run")):
        s = S[key]
        if not s:
            L += ["", f"## {src}: pending"]
            continue
        n_by = dict(all=s["frames"], error=s["fe"], success=s["frames"] - s["fe"])
        L += ["", f"## {src} — `{s['file']}`", "",
              f"FER {s['fer']:.3e} ({s['fe']} FE / {s['frames']} frames), split frames {s['split_frames'] / s['frames']:.3f}"
              + (f", mean effort {s['effort']:.1f} BP it./frame, peak max {s['peak_max']}" if key == "row" else
                 f", mean effort {s['effort_all']:.1f} (success {s['effort']['success']:.1f}, error "
                 f"{s['effort']['error']:.1f}), no-codeword frames {s['no_codeword']}, frames with peak 256 "
                 f"{s['frames_peak_256']}"), ""]
        L += table(s["R_hist"], n_by)
    pf = S["perframe"]
    if pf:
        L += ["", "## Concurrent decoders per round D_t ([PF], over frames reaching round t)", "",
              "| t | frames | bound (2^t / 128) | mean | p10 | p50 | p90 | min | max | mode | frac at bound | mean (error frames) |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for d in pf["decoders_per_round"]:
            L.append(f"| {d['t']} | {d['frames']} | {d['bound']} | {d['mean']:.1f} | {d['p10']} | {d['p50']} | {d['p90']} | "
                     f"{d['min']} | {d['max']} | {d['mode']} | {d['frac_at_bound']:.3f} | {d['mean_error']:.1f} |")
            assert d["frac_above_bound"] == 0, d
        L += ["", "## Peak concurrent decoders by R ([PF])", "", "| R | frames | mean peak | frac peak = 256 | max |",
              "|---|---|---|---|---|"]
        for d in pf["peak_by_R"]:
            L.append(f"| {d['R']} | {d['frames']} | {d['mean_peak']:.1f} | {d['frac_peak_256']:.3f} | {d['max_peak']} |")
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(S, indent=1))
    (out / "README.md").write_text("\n".join(L) + "\n")
    for key in ("row", "perframe"):
        s = S[key]
        if s:
            m = len(s["R_hist"]["all"])
            T = {k: tail(s["R_hist"][k]) for k in ("all", "success", "error")}
            n = dict(all=s["frames"], error=s["fe"], success=s["frames"] - s["fe"])
            with open(out / f"rounds_{key}.dat", "w") as f:
                f.write(f"# source: {s['file']} (sweeps/isit_rounds_collect.py)\n")
                f.write("t p_ge p_eq p_ge_success p_ge_error n_eq n_eq_error\n")
                for t in range(m):
                    f.write(f"{t} {T['all'][t] / n['all']:.6g} {s['R_hist']['all'][t] / n['all']:.6g} "
                            f"{T['success'][t] / n['success']:.6g} {T['error'][t] / n['error']:.6g} "
                            f"{s['R_hist']['all'][t]} {s['R_hist']['error'][t]}\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
