# pylint: disable=invalid-name
"""W5G: REPORT-ready markdown tables from RESULTS/isit_w5g/summary.json (sweeps/isit_w5g_collect.py) ->
RESULTS/isit_w5g/report_tables.md. Pure formatting, no new numbers.
  python3 sweeps/isit_w5g_tables.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
S = json.load(open(ROOT / "RESULTS/isit_w5g/summary.json"))
P, PR, G = S["points"], S["pairs"], S["gains"]
VARIANTS = ("B256", "B256_W128", "B2048_W64", "B2048_W1024")
NAME = {"B256": "B256 W64", "B256_W128": "B256 W128", "B2048_W64": "B2048 W64", "B2048_W1024": "B2048 W1024"}
snrs = sorted({p["snr"] for p in P.values()})
L = []


def e(x):
    return f"{x:.3e}"


L += ["### Points (stream role 5; B256 = stored published batches + W5G extension / matched control)", "",
      "| Eb/N0 | decoder | FE / frames | FER [95 % CP CI] | no cw / wrong cw (ML-type) | BP it./fr mean / p99 / "
      "p99.9 / max | incl. scoring mean / p99 / p99.9 / max | peak mean / max (frames at bound) | "
      "latency mean / p99.9 / max |", "|---|---|---|---|---|---|---|---|---|"]
for s in snrs:
    for v in VARIANTS:
        p = P.get(f"{v}@{s:g}")
        if not p:
            continue
        ef, ei, pk, la = p["effort"], p["effort_incl"], p["peak"], p["latency"]
        L.append(f"| {s:g} | {NAME[v]} | {p['fe']} / {p['frames']:,} | {e(p['fer'])} [{e(p['fer_ci95'][0])}, "
                 f"{e(p['fer_ci95'][1])}] | {p['no_codeword']} / {p['wrong_codeword']} ({p['ml_type']}) | "
                 f"{ef['mean']:.2f} / {ef['p99']} / {ef['p99.9']} / {ef['max']} | {ei['mean']:.2f} / {ei['p99']} / "
                 f"{ei['p99.9']} / {ei['max']} | {pk['mean']:.2f} / {pk['max']} ({pk['frames_at_bound']}) | "
                 f"{la['mean']:.2f} / {la['p99.9']} / {la['max']} |")
L += ["", "### Paired comparisons (common frames; A vs B)", "",
      "| Eb/N0 | A vs B | frames | FE A / B | only A / only B / both | FER ratio A/B [exact 95 % CI] | McNemar p | "
      "effort ratio BP / incl. scoring | A costs more |", "|---|---|---|---|---|---|---|---|---|"]
order = [("B256_W128", "B256"), ("B2048_W1024", "B2048_W64"), ("B2048_W64", "B256"), ("B2048_W1024", "B256"),
         ("B2048_W1024", "B256_W128")]
for A, B in order:
    for s in snrs:
        p = PR.get(f"{A}_vs_{B}@{s:g}")
        if not p:
            continue
        L.append(f"| {s:g} | {NAME[A]} vs {NAME[B]} | {p['frames']:,} | {p['fe_A']} / {p['fe_B']} | "
                 f"{p['only_A_wrong']} / {p['only_B_wrong']} / {p['both_wrong']} | {p['ratio']:.3f} "
                 f"[{p['ci95'][0]:.3f}, {p['ci95'][1]:.3f}] | {p['mcnemar_p']:.2g} | {p['effort_ratio']:.3f} / "
                 f"{p['effort_incl_ratio']:.3f} | {'**yes**' if p['A_costs_more'] else 'no'} |")
L += ["", "### Paired effort on the common frames (incl. scoring; mean / p99 / p99.9 / max)", "",
      "| Eb/N0 | A vs B | A | B | split frames: A costlier / B costlier |", "|---|---|---|---|---|"]
for A, B in order[:2]:
    for s in snrs:
        p = PR.get(f"{A}_vs_{B}@{s:g}")
        if not p:
            continue
        a, b = p["effort_incl_A"], p["effort_incl_B"]
        L.append(f"| {s:g} | {NAME[A]} vs {NAME[B]} | {a['mean']:.2f} / {a['p99']} / {a['p99.9']} / {a['max']} | "
                 f"{b['mean']:.2f} / {b['p99']} / {b['p99.9']} / {b['max']} | {p['split_frames_A_costlier']:,} / "
                 f"{p['split_frames_B_costlier']:,} of {p['split_frames']:,} |")
L += ["", "### Horizontal gains (dB; positive = first decoder needs less Eb/N0)", "",
      "| comparison | kind | FER 1e-3 | FER 1e-4 | FER 1e-5 |", "|---|---|---|---|---|"]


def g(d):
    if not d["bracketed"]:
        return "not bracketed"
    ci = d.get("ci95")
    return f"{d['gain_dB']:+.3f}" + (f" [{ci[0]:+.3f}, {ci[1]:+.3f}]" if ci else "")


for k, v in G.items():
    t = v["targets"]
    L.append(f"| {k} | {v['kind']} | {g(t['0.001'])} | {g(t['0.0001'])} | {g(t['1e-05'])} |")
L += ["", "### Required Eb/N0 (dB; full role-5 curves; OSD-4 = fig5g_osd4)", "", "| FER | "
      + " | ".join(NAME[v] for v in VARIANTS) + " | OSD-4 |", "|---|---|---|---|---|---|"]
for t in ("0.001", "0.0001", "1e-05"):
    cells = []
    for v in VARIANTS:
        d = G.get(f"{v}_vs_OSD4", {}).get("targets", {}).get(t)
        cells.append(f"{d['req_A']:.3f}" if d and d.get("req_A") is not None else "–")
    d = G.get("B256_vs_OSD4", {}).get("targets", {}).get(t)
    cells.append(f"{d['req_B']:.3f}" if d and d.get("req_B") is not None else "–")
    L.append(f"| {t} | " + " | ".join(cells) + " |")
L += ["", "### Observed maxima vs theoretical per-frame bounds (all SNRs)", "",
      "| decoder | max BP it. observed (SNR) | bound | max incl. scoring observed | bound | peak max / bound | "
      "latency max / T |", "|---|---|---|---|---|---|---|"]
for v in VARIANTS:
    pts = [p for p in P.values() if p["variant"] == v]
    if not pts:
        continue
    m = max(pts, key=lambda p: p["effort"]["max"])
    mi = max(p["effort_incl"]["max"] for p in pts)
    wc = S["theoretical_worst_case"][v]
    L.append(f"| {NAME[v]} | {m['effort']['max']:,} ({m['snr']:g} dB) | {wc['effort']:,} | {mi:,} | "
             f"{wc['effort_incl']:,} | {max(p['peak']['max'] for p in pts)} / {wc['peak']} | "
             f"{max(p['latency']['max'] for p in pts)} / {wc['latency']} |")
L += ["", "### BSD-256 samples (published vs role-5)", "",
      "| Eb/N0 | published FER (FE) | published sample | role-5 FER (FE / frames) | ratio | equal-rate p |",
      "|---|---|---|---|---|---|"]
for b in S["b256_samples"]:
    r5 = (f"{e(b['role5_fer'])} ({b['role5_fe']} / {b['role5_frames']:,})" if "role5_fer" in b else "–")
    L.append(f"| {b['snr']:g} | {e(b['published_fer'])} ({b['published_fe']}) | {b['published_sample']} | {r5} | "
             f"{b.get('ratio_role5_over_published', float('nan')):.3f} | "
             f"{('%.2g' % b['equal_rate_p']) if 'equal_rate_p' in b else 'nested'} |")
(ROOT / "RESULTS/isit_w5g/report_tables.md").write_text("\n".join(L) + "\n")
print("\n".join(L))
