# pylint: disable=invalid-name
"""Tables of the ISIT fine-tuning sweep (sweeps/generate_finetune_manifest.py):
  Part 1 RESULTS/finetune_chunk (chunk I = 2/3/8/10) + I = 5 from RESULTS/beam_cap 0009-0012 (same decoder),
  Part 2 RESULTS/rates_5g (beam, plain BP caps 32/1000 in bp/, OSD-4 in osd4/).
FER ±1σ (Poisson, relative 1/sqrt(FE)); effort = BP iterations / frame (pruned paths incl.) ± its standard error
when available; scored = S1 evaluations / frame; effort incl. scoring = effort + scored (ISIT D3); latency =
Σ_rounds chunk (frame average, lib iterations_used); peak = prune_stats.peak_active_paths_max.
Writes RESULTS/finetune_chunk/summary.json and RESULTS/rates_5g/summary.json, prints markdown.
  python3 sweeps/finetune_collect.py
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "RESULTS"
tot = lambda d: d["success"] + d["error"]  # noqa: E731


def load_beam(d):
    r = json.load(open(d / "result.json"))
    ps = r["oracle"]["prune_stats"]
    t = r["trials"]
    o = r["oracle"]
    sc = (tot(ps["scored_candidates_post_sum"]) + tot(ps["scored_candidates_pre_sum"])) / t
    out = dict(task=d.name, snr=r["snr"], fer=r["fer"], fe=r["errors"], trials=t,
               effort=r["average_beam_search_effort"], latency=r["average_beam_search_latency"], scored=sc,
               effort_incl=r["average_beam_search_effort"] + sc, peak=ps["peak_active_paths_max"],
               I=o.get("iters_per_round"), gate=o.get("beam_initial_iters"), wall_h=r["wall_seconds"] / 3600,
               tree_frac=tot(ps["first_prune_trials"]) / t if "first_prune_trials" in ps else None,
               outcomes=o.get("outcome_counts"), ml_err=o["outcome_counts"]["ML_ERROR"],
               ml_lb=o["outcome_counts"]["ML_ERROR"] / t)
    return out


def fmt_fer(r):
    return f"{r['fer']:.3g} ±{100 / math.sqrt(r['fe']):.0f}% ({r['fe']})"


def ratio(a, b):
    r = a["fer"] / b["fer"]
    return f"{r:.2f}±{r * math.sqrt(1 / a['fe'] + 1 / b['fe']):.2f}"


def part1():
    rows = {}
    for d in sorted((RES / "beam_cap").glob("00[01][0-9]_H_c_*")):
        r = load_beam(d)
        rows[f"5|{r['snr']}"] = r
    for d in sorted((RES / "finetune_chunk").glob("[0-9][0-9][0-9][0-9]_*")):
        if (d / "result.json").exists():
            r = load_beam(d)
            rows[f"{r['I']}|{r['snr']}"] = r
    json.dump(rows, open(RES / "finetune_chunk/summary.json", "w"), indent=1)
    print("### Part 1: iterations per chunk I (rate 1/2, headline S1 beam, gate 5 it)\n")
    print("| I | Eb/N0 | FER ±1σ (FE) | / I=5 | effort | scored | effort incl. scoring | latency | peak | "
          "K=5 budget (it) |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for I in (2, 3, 5, 8, 10):
        for snr in (3.0, 3.5, 4.0, 4.5):
            r = rows.get(f"{I}|{snr}")
            if not r:
                continue
            ref = rows.get(f"5|{snr}")
            print(f"| {I} | {snr:g} | {fmt_fer(r)} | {ratio(r, ref) if ref else '–'} | {r['effort']:.4g} | "
                  f"{r['scored']:.3g} | {r['effort_incl']:.4g} | {r['latency']:.3g} | {r['peak']} | {5 * I} |")


def part2():
    out = {}
    for d in sorted((RES / "rates_5g").glob("[0-9][0-9][0-9][0-9]_*")):
        if (d / "result.json").exists():
            r = load_beam(d)
            code = "r13" if "_r13_" in d.name else "r23"
            kind = "beam" if r["gate"] == 5 else f"beam_g{r['gate']}"
            out[f"{kind}|{code}|{r['snr']}"] = r
    for f in sorted((RES / "rates_5g/bp").glob("*.json")):
        j = json.load(open(f))
        code = j["code"].rsplit("_", 1)[1]
        for cap, c in j["caps"].items():
            out[f"bp{cap}|{code}|{j['snr']}"] = dict(fer=c["fer"], fe=c["fe"], frames=c["frames"], stop=c["stop"],
                                                     undetected=c["undetected"], und_ml=c["und_ml"])
    for f in sorted((RES / "rates_5g/osd4").glob("*/result.json")):
        j = json.load(open(f))
        code, snr = f.parent.name.split("_snr")
        out[f"osd4|{code}|{float(snr)}"] = dict(fer=j["fer"], fe=j["errors"], frames=j["trials"],
                                                ml_lb_fer=j["ml_lower_bound_fer"], ml_lb_fe=j["ml_lower_bound_errors"],
                                                complete=j.get("complete"))
    json.dump(out, open(RES / "rates_5g/summary.json", "w"), indent=1)
    for code, name in (("r23", "rate 2/3 (n_tx 99, H 55x121)"), ("r13", "rate 1/3 (n_tx 198, H 154x220)")):
        snrs = sorted({float(k.split("|")[2]) for k in out if k.split("|")[1] == code})
        print(f"\n### {name}\n")
        print("| Eb/N0 | BP-32 | BP-1000 | beam FER ±1σ (FE) | OSD-4 (FE) | ML-LB: OSD / beam (FE) | beam / OSD-4 | effort | "
              "effort incl. scoring | latency | peak |")
        print("|---|---|---|---|---|---|---|---|---|---|---|")
        for s in snrs:
            g = lambda kind: out.get(f"{kind}|{code}|{s}")  # noqa: E731
            b, o = g("beam"), g("osd4")
            f = lambda x: f"{x['fer']:.3g} ({x['fe']})" if x else "–"  # noqa: E731
            print(f"| {s:g} | {f(g('bp32'))} | {f(g('bp1000'))} | {fmt_fer(b) if b else '–'} | {f(o)} | "
                  f"{(f'{o['ml_lb_fer']:.3g} ({o['ml_lb_fe']})' if o else '–')} / {b['ml_lb']:.3g} ({b['ml_err']}) | "
                  f"{ratio(b, o) if b and o else '–'} | {b['effort']:.4g} | {b['effort_incl']:.4g} | "
                  f"{b['latency']:.3g} | {b['peak']} |" if b else f"| {s:g} | {f(g('bp32'))} | {f(g('bp1000'))} | – |")
            v = g("beam_g20")
            if v:
                print(f"| {s:g} gate 20 | | | {fmt_fer(v)} | | | {ratio(v, o) if o else '–'} | {v['effort']:.4g} | "
                      f"{v['effort_incl']:.4g} | {v['latency']:.3g} | {v['peak']} |")


if __name__ == "__main__":
    part1()
    if (RES / "rates_5g").exists():
        part2()
