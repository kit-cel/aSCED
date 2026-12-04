# pylint: disable=invalid-name
"""Collects RESULTS/beam_tc/*/result.json (sweeps/beamtc_task_runner.py) + the tc=1 references in
RESULTS/beam_scan into RESULTS/beam_tc/README.md tables (FER, FE, frames, effort, ratios vs tc=1 and aSCED-48,
oracle outcomes / subcauses).  python sweeps/beamtc_collect.py [--print]
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "RESULTS"
# aSCED-48 (fixed_sequential mpg16 tc6, own simulator, ungated): pooled reference of
# sweeps/HANDOFF_beam_search_isit.md §3 (phase3 0078-0080 + fallback 0023-0025 + cross_test 0003-0011, pooled by FE/frames)
ASCED48 = {3.0: (3.74e-3, 875.2), 3.5: (4.67e-4, 859.1), 4.0: (4.33e-5, 852.6), 4.5: (2.99e-6, 848.9)}
OUTS = ("SUCCESS", "ML_ERROR", "PRUNED", "SURVIVED_NOT_FOUND")


def load(d):
    p = d / "result.json"
    return json.loads(p.read_text()) if p.exists() else None


def key(r):
    return (r["pcm"], int(r["beam_width"]), int(r.get("first_prune_width") or 0) or int(r["beam_width"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--print", action="store_true")
    a = ap.parse_args()
    refs = {}
    for d in sorted((ROOT / "beam_scan").iterdir()):
        r = load(d)
        if r and r["pcm"] in ("H", "H_ext") and r["prune_timing"] == "after_chunk":
            refs[key(r) + (1, r["snr"])] = r
    rows = {}
    for d in sorted((ROOT / "beam_tc").iterdir()):
        if not d.is_dir():
            continue
        r = load(d)
        if r is None:
            continue
        so = r["stop_options"]
        tag = r["tag"].split("fpw")[1].split("_", 1)[1] if "_" in r["tag"].split("fpw")[1] else ""
        rows[key(r) + (tag, r["snr"])] = r
    lines = ["# target_converged sweep (acu_maxunsat beam)", "",
             "Lib feature/beam-tc-earlystop (default options bit-identical to 5bfd6e1); job 593702 (tasks 0001-0048, "
             "tcNd) and job 593760 (tasks 0049-0064, early-stop rules esD5K5 / esD6K5 = stop as soon as a frozen codeword has "
             "channel discrepancy D/L_c <= 5 / 6, or K = 5 rounds after the first freeze; output the min-D frozen "
             "codeword). All 64 tasks complete. "
             "Selection among frozen codewords = min channel discrepancy (ML among them). "
             "tcNd = target_converged N counting DISTINCT codewords. tc1 rows = RESULTS/beam_scan. "
             "effort = average BP iterations per frame summed over all paths (average_beam_search_effort). "
             "aSCED-48 ref (ungated, tc6, own simulator; pooled values of sweeps/HANDOFF_beam_search_isit.md §3): "
             "FER 3.74e-3 / 4.67e-4 / 4.33e-5 / 2.99e-6, ungated effort ~850-875 (not an effort reference; see the "
             "handoff for gated aSCED-48 effort).", "",
             "Notes: (1) the lib already selected by ML: the output is the frozen path with the lowest fresh "
             "unsat_checks score, and every frozen path has 0 unsat checks, so the score is the channel discrepancy "
             "(pristine channel LLRs, punctured +-1e-10 contribute nothing). No selection change was needed. "
             "(2) Fewer than tc found: the beam keeps running to the latency budget (max_iterations 1000 = 200 rounds) "
             "and outputs the best frozen codeword; this is what makes tc>1 expensive. (3) By default duplicates "
             "counted separately; the new target_converged_distinct=1 (used here) counts distinct codewords only. "
             "Offline replay (RESULTS/beam_earlystop) shows the same FER for non-distinct counting at ~0.3-0.7x the "
             "effort. (4) Outcome columns: oracle outcome counts over frame errors; SNF = SURVIVED_NOT_FOUND "
             "(subcauses alive_at_convergence_stop / frozen_wrong / max_iter). Larger tc converts SNF into PRUNED "
             "(the transmitted path gets pruned while the beam keeps going) and ML_ERROR. (5) Much cheaper: the "
             "early-stop rules at the end of this file and in RESULTS/beam_earlystop.", ""]
    for pcm in ("H", "H_ext"):
        for bw, fpw in ((16, 64), (64, 256)):
            lines += [f"## {pcm} bw{bw} fpw{fpw}", "",
                      "| tc | SNR | FER | FE / frames | FER/tc1 | FER/aSCED48 | effort | effort/tc1 | latency | "
                      "ML_ERR | PRUNED | SNF (alive@stop/frozen_wrong/max_iter) |",
                      "|---|---|---|---|---|---|---|---|---|---|---|---|"]
            for tc in ("tc1", "tc2d", "tc4d", "tc8d"):
                for snr in (3.0, 3.5, 4.0, 4.5):
                    r = refs.get((pcm, bw, fpw, 1, snr)) if tc == "tc1" else rows.get((pcm, bw, fpw, tc, snr))
                    ref = refs.get((pcm, bw, fpw, 1, snr))
                    if r is None:
                        lines.append(f"| {tc} | {snr} | (running) | | | | | | | | | |")
                        continue
                    o = r["oracle"]["outcome_counts"]
                    sc = r["oracle"]["survived_not_found_subcause_counts"]
                    ea = r["average_beam_search_effort"]
                    flag = "" if r["errors"] >= 200 else " (<200 FE!)"
                    lines.append(
                        f"| {tc} | {snr} | {r['fer']:.3g} | {r['errors']} / {r['trials']:,}{flag} | "
                        f"{r['fer'] / ref['fer']:.2f} | {r['fer'] / ASCED48[snr][0]:.2f} | {ea:.1f} | "
                        f"{ea / ref['average_beam_search_effort']:.1f} | {r['average_beam_search_latency']:.1f} | "
                        f"{o['ML_ERROR']} | {o['PRUNED']} | {o['SURVIVED_NOT_FOUND']} "
                        f"({sc['alive_at_convergence_stop']}/{sc['frozen_wrong']}/{sc['max_iter']}) |")
            lines.append("")
    extra = sorted(k for k in rows if not k[3].startswith("tc") or k[3] not in ("tc2d", "tc4d", "tc8d"))
    if extra:
        lines += ["## Part B confirmation rows (early-stop rules, job 593760)", "",
                  "| config | rule | SNR | FER | FE / frames | FER/tc1 | FER/aSCED48 | effort | effort/tc1 | "
                  "ML_ERR | PRUNED | SNF |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for k in extra:
            r = rows[k]
            ref = refs.get(k[:3] + (1, k[4]))
            o = r["oracle"]["outcome_counts"]
            ea = r["average_beam_search_effort"]
            lines.append(f"| {k[0]} bw{k[1]} fpw{k[2]} | {k[3]} | {k[4]} | {r['fer']:.3g} | {r['errors']} / "
                         f"{r['trials']:,} | {r['fer'] / ref['fer']:.2f} | {r['fer'] / ASCED48[k[4]][0]:.2f} | "
                         f"{ea:.1f} | {ea / ref['average_beam_search_effort']:.1f} | {o['ML_ERROR']} | "
                         f"{o['PRUNED']} | {o['SURVIVED_NOT_FOUND']} |")
    txt = "\n".join(lines) + "\n"
    (ROOT / "beam_tc" / "README.md").write_text(txt)
    if a.print:
        print(txt)


if __name__ == "__main__":
    main()
