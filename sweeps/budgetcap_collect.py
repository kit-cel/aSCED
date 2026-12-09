# pylint: disable=invalid-name
"""Tables of RESULTS/peak64 (Task A) and RESULTS/budget_cap (Task B) (sweeps/budgetcap_array.sbatch, runner
sweeps/budgetcap_task_runner.py). References: headline W 64 / W0 128 (B 256) = RESULTS/beam_cap rows 0009-0012
(5G), 0031-0035 (CCSDS128), 0036-0039 (CCSDS256), all T = 1000; fixed peak 32 = RESULTS/prune_scores 0009-0012
(W 16, W0 16). Ratios ±1σ Poisson on independent frames (reference runs used random_device seeding).
"FE caused by T" = oracle SURVIVED_NOT_FOUND subcause max_iter: the transmitted path was still alive when the budget
expired (the trajectory up to T is unchanged by T, so these are exactly the frame errors the smaller budget adds).
Writes RESULTS/peak64/summary.json, RESULTS/budget_cap/summary.json; prints markdown tables.
  python3 sweeps/budgetcap_collect.py
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "RESULTS"
tot = lambda d: d["success"] + d["error"]  # noqa: E731
REF_ROWS = {"H": range(9, 13), "CCSDS128": range(31, 36), "CCSDS256": range(36, 40)}


def latency_dist(r, T, iters=5):
    o, t = r["oracle"], r["trials"]
    hist = {}
    for c in ("success", "error"):
        rr = o["round_reached"][c]
        for R in range(len(rr)):
            n = rr[R] - (rr[R + 1] if R + 1 < len(rr) else 0)
            if n:
                hist[iters * (R + 2)] = hist.get(iters * (R + 2), 0) + n
    hist[iters] = hist.get(iters, 0) + t - o["round_reached"]["success"][0] - o["round_reached"]["error"][0]
    lat = sorted(hist)

    def pct(p):
        acc = 0
        for k in lat:
            acc += hist[k]
            if acc >= p * t:
                return k
        return lat[-1]

    idx = T // iters - 2
    at_T = {c: (o["round_reached"][c][idx] if len(o["round_reached"][c]) > idx else 0) for c in ("success", "error")}
    return dict(max=lat[-1], p99=pct(0.99), p999=pct(0.999), frames_at_budget=at_T)


def load(d, T=1000):
    r = json.load(open(d / "result.json"))
    ps = r["oracle"]["prune_stats"]
    t = r["trials"]
    out = dict(task=d.name, snr=float(r["snr"]), fer=r["fer"], fe=r["errors"], trials=t,
               effort=r["average_beam_search_effort"], latency=r["average_beam_search_latency"],
               peak_max=ps["peak_active_paths_max"], peak_avg=tot(ps["peak_active_paths_sum"]) / t,
               wall=r.get("wall_seconds"), core_h=r.get("wall_seconds", 0) * r.get("num_threads", 32) / 3600,
               T=r.get("max_iterations", T), outcomes=r["oracle"]["outcome_counts"],
               snf_subcauses=r["oracle"].get("survived_not_found_subcause_counts"))
    if "scored_candidates_post_sum" in ps:
        out["scored"] = (tot(ps["scored_candidates_post_sum"]) + tot(ps["scored_candidates_pre_sum"])) / t
        out["effort_incl"] = out["effort"] + out["scored"]
    out["latency_dist"] = r.get("latency_dist") or latency_dist(r, out["T"])
    out["latency_dist"].pop("hist", None)
    return out


def ratio(a, b):
    r = a["fer"] / b["fer"]
    return r, r * math.sqrt(1 / a["fe"] + 1 / b["fe"])


def fmt_r(a, b):
    r, s = ratio(a, b)
    return f"{r:.2f}±{s:.2f}"


def task_a():
    rows = [load(d) for d in sorted((RES / "peak64").glob("[0-9][0-9][0-9][0-9]_*")) if (d / "result.json").exists()]
    head = {i: load(next((RES / "beam_cap").glob(f"{i:04d}_*"))) for i in range(9, 13)}
    p32 = {i: load(next((RES / "prune_scores").glob(f"{i:04d}_*"))) for i in range(9, 13)}
    out = []
    print("\n### Task A: fixed peak 64 (W 32, W0 32), 5G rate 1/2\n")
    print("| Eb/N0 | FER ±1σ (FE) | effort | effort incl. scoring | latency | peak | / headline B 256 | / peak 32 | "
          "headline FER (effort) | peak-32 FER (effort) |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        i = 9 + [3.0, 3.5, 4.0, 4.5].index(r["snr"])
        h, q = head[i], p32[i]
        r.update(vs_headline=ratio(r, h), vs_peak32=ratio(r, q), headline=h, peak32=q)
        out.append(r)
        print(f"| {r['snr']:g} | {r['fer']:.3g} ±{100 / math.sqrt(r['fe']):.0f}% ({r['fe']}) | {r['effort']:.4g} | "
              f"{r['effort_incl']:.4g} | {r['latency']:.3g} | {r['peak_max']} | {fmt_r(r, h)} | {fmt_r(r, q)} | "
              f"{h['fer']:.3g} ({h['effort']:.4g}) | {q['fer']:.3g} ({q['effort']:.4g}) |")
    if out:
        json.dump(dict(peak64=out), open(RES / "peak64/summary.json", "w"), indent=1)


def task_b():
    rows = [load(d) for d in sorted((RES / "budget_cap").glob("[0-9][0-9][0-9][0-9]_*")) if (d / "result.json").exists()]
    refs = {}
    for code, rr in REF_ROWS.items():
        for i in rr:
            x = load(next((RES / "beam_cap").glob(f"{i:04d}_*")))
            refs[f"{code}|{x['snr']}"] = x
    out = {}
    for code in REF_ROWS:
        print(f"\n### Task B: {code}\n")
        print("| T | Eb/N0 | FER ±1σ (FE) | / T 1000 | effort (Δ) | effort incl. scoring | mean latency | max / p99 / "
              "p99.9 latency | frames at T (succ / err) | FE caused by T | core-h |")
        print("|---|---|---|---|---|---|---|---|---|---|---|")
        snrs = sorted({k.split("|")[1] for k in refs if k.startswith(code + "|")}, key=float)
        for s in snrs:
            ref = refs[f"{code}|{s}"]
            ld = ref["latency_dist"]
            print(f"| 1000 (ref {ref['task'][:4]}) | {float(s):g} | {ref['fer']:.3g} ±{100 / math.sqrt(ref['fe']):.0f}% "
                  f"({ref['fe']}) | 1 | {ref['effort']:.4g} | {ref['effort_incl']:.4g} | {ref['latency']:.3g} | "
                  f"{ld['max']} / {ld['p99']} / {ld['p999']} | {ld['frames_at_budget']['success']} / "
                  f"{ld['frames_at_budget']['error']} | {ref['snf_subcauses']['max_iter']} | {ref['core_h']:.1f} |")
            out[f"{code}|1000|{s}"] = ref
            for r in rows:
                if not r["task"][5:].startswith(code + "_T") or abs(r["snr"] - float(s)) > 1e-9:
                    continue
                ld = r["latency_dist"]
                r["vs_T1000"] = ratio(r, ref)
                r["effort_change"] = r["effort"] / ref["effort"] - 1
                out[f"{code}|{r['T']}|{s}"] = r
                print(f"| {r['T']} | {float(s):g} | {r['fer']:.3g} ±{100 / math.sqrt(r['fe']):.0f}% ({r['fe']}) | "
                      f"{fmt_r(r, ref)} | {r['effort']:.4g} ({100 * r['effort_change']:+.0f}%) | "
                      f"{r['effort_incl']:.4g} | {r['latency']:.3g} | {ld['max']} / {ld['p99']} / {ld['p999']} | "
                      f"{ld['frames_at_budget']['success']} / {ld['frames_at_budget']['error']} | {r['snf_subcauses']['max_iter']} | "
                      f"{r['core_h']:.1f} |")
    if rows:
        json.dump(dict(budget_cap=out), open(RES / "budget_cap/summary.json", "w"), indent=1)


if __name__ == "__main__":
    task_a()
    task_b()
