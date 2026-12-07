# pylint: disable=invalid-name
"""Table of RESULTS/beam_cap (sweeps/beamcap_array.sbatch): per code / config / SNR the FER (FE), effort (BP
iterations per frame), scored candidates per frame (S1 evaluations, post-run + pre-run prunes), effort incl.
scoring (1 BP iteration per scored candidate, ISIT D3), latency, peak decoders; ratios vs the old uncapped headline
(5G [PS] 0005-0008, CCSDS [CS1] A rows), vs the existing W0 64 rows ([PS] 0001-0004, [CS1] B rows) and vs OSD-4.
Writes RESULTS/beam_cap/summary.json and prints markdown tables.  python3 sweeps/beamcap_collect.py
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "RESULTS"
tot = lambda d: d["success"] + d["error"]  # noqa: E731


def load(d):
    r = json.load(open(d / "result.json"))
    ps = r["oracle"]["prune_stats"]
    t = r["trials"]
    out = dict(fer=r["fer"], fe=r["errors"], trials=t, effort=r["average_beam_search_effort"],
               latency=r["average_beam_search_latency"], peak_max=ps["peak_active_paths_max"],
               peak_avg=tot(ps["peak_active_paths_sum"]) / t, wall=r.get("wall_seconds"))
    if "scored_candidates_post_sum" in ps:
        out["scored_post"] = tot(ps["scored_candidates_post_sum"]) / t
        out["scored_pre"] = tot(ps["scored_candidates_pre_sum"]) / t
        out["scored"] = out["scored_post"] + out["scored_pre"]
        out["effort_incl"] = out["effort"] + out["scored"]
        out["pre_stages"] = tot(ps["pre_prune_stages_sum"]) / t
        out["post_stages"] = tot(ps["post_prune_stages_sum"]) / t
    else:  # old runs: first prune only (lower bound)
        out["scored_first_lb"] = tot(ps["first_prune_candidates_sum"]) / t
    return out


def ref_rows():
    ref = {}
    for i, snr in enumerate((3.0, 3.5, 4.0, 4.5)):
        for cfg, row in (("old_W0_128", 5 + i), ("old_W0_64", 1 + i)):
            d = next((RES / "prune_scores").glob(f"{row:04d}_*"))
            ref[f"H|{cfg}|{snr}"] = load(d)
        o = json.load(open(RES / f"osd4_5g/snr{snr:.1f}/result.json"))
        ref[f"H|OSD-4|{snr}"] = dict(fer=o["fer"], fe=o["errors"])
    cs = json.load(open(RES / "ccsds_S1/summary.json"))
    for k, v in cs["beam"].items():
        code, cfg, snr = k.split("|")
        if cfg in ("A", "B"):
            ref[f"{code}|{'old_W0_128' if cfg == 'A' else 'old_W0_64'}|{float(snr)}"] = v
    for k, v in cs["osd"].items():
        code, lab, snr = k.split("|")
        ref[f"{code}|{lab}|{float(snr)}"] = v
    return ref


def ratio(a, b):
    if not a or not b:
        return "–"
    r = a["fer"] / b["fer"]
    s = r * math.sqrt(1 / a["fe"] + 1 / b["fe"])
    return f"{r:.2f}±{s:.2f}"


def main():
    rows = {}
    for d in sorted((RES / "beam_cap").glob("[0-9][0-9][0-9][0-9]_*")):
        if not (d / "result.json").exists():
            continue
        tag, snr = d.name[5:].rsplit("_snr", 1)
        code, cfg = tag.split("_")[:2]
        rows[f"{code}|{cfg}|{float(snr)}"] = dict(load(d), task=d.name)
    ref = ref_rows()
    json.dump(dict(beam_cap=rows, refs=ref), open(RES / "beam_cap/summary.json", "w"), indent=1)
    names = {"a": "a: W0 128, B 128 (pre-run)", "b": "b: W0 64, B 128", "c": "c: W0 128, uncapped"}
    for code in ("H", "CCSDS128", "CCSDS256"):
        snrs = sorted({float(k.split("|")[2]) for k in rows if k.startswith(code + "|")})
        if not snrs:
            continue
        osd = "OSD-4"
        print(f"\n### {code}\n")
        print("| config | Eb/N0 | FER (FE) | effort | scored/frame (post+pre) | effort incl. scoring | latency | peak "
              "| / old W0 128 | / old W0 64 | / OSD-4 |")
        print("|---|---|---|---|---|---|---|---|---|---|---|")
        for cfg in "abc":
            for snr in snrs:
                r = rows.get(f"{code}|{cfg}|{snr}")
                if r is None:
                    continue
                print(f"| {names[cfg]} | {snr:g} | {r['fer']:.3g} ({r['fe']}) | {r['effort']:.4g} | "
                      f"{r['scored']:.3g} ({r['scored_post']:.3g}+{r['scored_pre']:.3g}) | {r['effort_incl']:.4g} | "
                      f"{r['latency']:.3g} | {r['peak_max']} | {ratio(r, ref.get(f'{code}|old_W0_128|{snr}'))} | "
                      f"{ratio(r, ref.get(f'{code}|old_W0_64|{snr}'))} | {ratio(r, ref.get(f'{code}|{osd}|{snr}'))} |")
        print("\nreferences:")
        for cfg in ("old_W0_128", "old_W0_64", osd):
            print(f"  {cfg}: " + " / ".join(
                f"{ref[k]['fer']:.3g} ({ref[k]['fe']})" if (k := f"{code}|{cfg}|{s}") in ref else "–" for s in snrs))


if __name__ == "__main__":
    main()
