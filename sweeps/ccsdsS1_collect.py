# pylint: disable=invalid-name
"""Collect RESULTS/ccsds_S1 (job: sweeps/ccsdsS1_array.sbatch; OSD: sweeps/osd/osd_ccsds_array.sbatch; early-stop
diag: sweeps/ccsdsS1_earlystop_diag.sbatch) into RESULTS/ccsds_S1/README.md + summary.json.

  .venv-psc/bin/python sweeps/ccsdsS1_collect.py
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "RESULTS/ccsds_S1"
HB = Path("/home/pj9034/aSCED/.claude/worktrees/hungry-benz-b765c0/RESULTS")
BS_TC1 = {"CCSDS128": "CCSDS128_bw64_acu_maxunsat_fpw256", "CCSDS256": "CCSDS256_bw64_acu_maxunsat_fpw256"}
CFG = {"A": "S1 W0 128", "B": "S1 W0 64", "C": "old W0 1024", "D": "old W0 128", "E": "old W0 256"}
OSD = {"CCSDS128": [("ccsds128_osd4", "OSD-4")], "CCSDS256": [("ccsds256_osd3", "OSD-3"), ("ccsds256_osd4", "OSD-4")]}
INTERPRETATION = Path(__file__).with_name("ccsdsS1_interpretation.md")


def tot(d):
    return d["success"] + d["error"]


def ratio(a, b):
    """(r, 1-sigma) for FER ratio a/b, Poisson on both FE counts."""
    if not a or not b or not a["fe"] or not b["fe"]:
        return None
    r = a["fer"] / b["fer"]
    return r, r * math.sqrt(1 / a["fe"] + 1 / b["fe"])


def fmt_r(x):
    return "-" if x is None else f"{x[0]:.2f}±{x[1]:.2f}"


def e(x, nd=2):
    return "-" if x is None else f"{x:.{nd}e}"


def load_beam():
    out = {}
    for f in sorted(RES.glob("[0-9][0-9][0-9][0-9]_*/result.json")):
        d = json.loads(f.read_text())
        ps = d["oracle"]["prune_stats"]
        t = d["trials"]
        oc = d["oracle"]["outcome_counts"]
        out[(d["pcm"], d["config"], d["snr"])] = dict(
            fer=d["fer"], fe=d["errors"], trials=t, effort=d["average_beam_search_effort"],
            latency=d["average_beam_search_latency"], peak_max=ps["peak_active_paths_max"],
            peak_avg=tot(ps["peak_active_paths_sum"]) / t, first_prune=tot(ps["first_prune_trials"]) / t,
            pruned_share=oc["PRUNED"] / max(d["errors"], 1), ml_share=oc["ML_ERROR"] / max(d["errors"], 1),
            snf_share=oc["SURVIVED_NOT_FOUND"] / max(d["errors"], 1),
            multi_frozen=d.get("frac_trials_multiple_distinct_frozen"), wall=d["wall_seconds"],
            threads=d["num_threads"])
    return out


def load_tc1():
    out = {}
    for pcm, tag in BS_TC1.items():
        for f in (ROOT / "RESULTS/beam_scan").glob(f"*_{tag}_snr*/result.json"):
            d = json.loads(f.read_text())
            out[(pcm, d["snr"])] = dict(fer=d["fer"], fe=d["errors"], effort=d["average_beam_search_effort"],
                                        task=f.parent.name[:4])
    return out


def load_asced():
    out = {}
    for f in (ROOT / "RESULTS/ccsds128_asced31").glob("snr*/run_meta.json"):
        d = json.loads(f.read_text())
        out[("CCSDS128", d["snr_db"])] = dict(fer=d["fer"][str(d["snr_db"])] if isinstance(d["fer"], dict) else d["fer"],
                                             fe=d["errors"], effort=d["average_ensemble_effort"])
    for f in (HB / "soft_asced_ccsds/asced31_b0").glob("snr*/stats.json"):
        s = json.loads(f.read_text())
        snr = float(f.parent.name[3:])
        k = next(iter(s["trials"]))
        ds = json.loads((f.parent / "decoder_stats.json").read_text())
        rec = dict(fer=s["frame_errors"][k] / s["trials"][k], fe=s["frame_errors"][k],
                   effort=ds["average_ensemble_effort"][k])
        g = HB / f"soft_asced_gated/ccsds/asced31_b0/snr{snr:.1f}.json"
        if g.exists():
            gd = json.loads(g.read_text())
            rec.update(gated8=gd["gated_cost"], gated_bpfail=gd["mean_bp_iters"] + gd["ens_effort_bpfail"] / gd["frames"],
                       quick_wrong=gd["quick_wrong_rate"], gate_frames=gd["frames"])
        out[("CCSDS256", snr)] = rec
    return out


def load_osd():
    out = {}
    for pcm, lst in OSD.items():
        for sub, lab in lst:
            pts = {}
            for f in (RES / "osd" / sub).glob("snr*_part*/result.json"):
                d = json.loads(f.read_text())
                p = pts.setdefault(d["snr"], dict(trials=0, fe=0, ml=0, core_s=0.0, complete=True, parts=0))
                p["trials"] += d["trials"]
                p["fe"] += d["errors"]
                p["ml"] += d["ml_lower_bound_errors"]
                p["core_s"] += d["wall_seconds"] * d["threads"]
                p["complete"] &= d["complete"]
                p["parts"] += 1
            for snr, p in pts.items():
                p.update(fer=p["fe"] / p["trials"] if p["trials"] else 0.0, label=lab)
                out[(pcm, lab, round(snr, 2))] = p
    return out


def load_es():
    out = {}
    for f in (RES / "earlystop").glob("*.json"):
        d = json.loads(f.read_text())
        pcm, cfg = d["tag"].split("_")[:2]
        out[(pcm, cfg, d["snr"])] = d
    return out


def main():
    beam, tc1, asc, osd, es = load_beam(), load_tc1(), load_asced(), load_osd(), load_es()
    L = ["# S1 prune score + esD5K5 on CCSDS (128,64) and (256,128)", "",
         "Does the 5G prune-score result (S1 = bethe_msg + 2 pm_ch at every prune, bw64 W0 128 ~ old unsat_checks "
         "at W0 1024) carry over to CCSDS? S1 weights FIXED from 5G (no refit).", "",
         "Decoder = best CCSDS beam row of RESULTS/beam_scan (acu = after_chunk + unsat_checks, max_unsat split, top-1, "
         "all VNs, MSA 0.75 flooding, 5 it/round, T = 1000, warm start, clamp 30, plain CCSDS H, no puncturing), bw 64, "
         "+ esD5K5 (target_converged 64 distinct, K = 5 extra rounds, accept D <= 5 L_c, L_c = 4 R Eb/N0 = "
         "2*10^(Eb/N0/10), R = 1/2). Configs: A S1 W0 128, B S1 W0 64, C old W0 1024, D old W0 128, "
         "E old W0 256 (= beam_scan tc1 row + esD5K5).",
         "Lib channel-code-lib2 feature/prune-scores @2b0c7a3 (+docs 8c49aa0), .venv-psc. With tc1 options the runner is "
         "bit-identical (codewords, effort, latency; 2 x 3000 frames) to the beam_scan rows 0089 / 0102 (.venv-bsr).",
         "Scripts: sweeps/generate_ccsdsS1_manifest.py, sweeps/ccsdsS1_task_runner.py, sweeps/ccsdsS1_array.sbatch, "
         "sweeps/ccsdsS1_earlystop_diag.py(+.sbatch), sweeps/osd/export_ccsds.py, sweeps/osd/osd_ccsds_array.sbatch, "
         "sweeps/ccsdsS1_collect.py. Target 300 FE per point, cap 1e10 (never binding).",
         "Effort = BP iterations summed over all paths per frame (S1 feature cost NOT included, ~1 BP-it per candidate "
         "per prune); peak = max #paths that ran one chunk (avg over frames / max). +-1 sigma = Poisson on both FE "
         "counts.", ""]
    snrs = {"CCSDS128": (3.0, 3.5, 4.0, 4.5, 5.0), "CCSDS256": (2.5, 3.0, 3.5, 4.0)}
    summary = {}
    for pcm, ss in snrs.items():
        L += [f"## {pcm}", "", "### FER (FE) and effort", "",
              "| config | " + " | ".join(f"{s} dB" for s in ss) + " | effort " + " / ".join(map(str, ss)) +
              " | peak avg / max (lowest SNR) |",
              "|---|" + "---|" * len(ss) + "---|---|"]
        for c in "ABCDE":
            rs = [beam.get((pcm, c, s)) for s in ss]
            cells = [f"{x['fer']:.2e} ({x['fe']})" if x else "running" for x in rs]
            eff = " / ".join(f"{x['effort']:.3g}" if x else "-" for x in rs)
            pk = f"{rs[0]['peak_avg']:.3g} / {rs[0]['peak_max']}" if rs[0] else "-"
            L.append(f"| {c}: {CFG[c]} | " + " | ".join(cells) + f" | {eff} | {pk} |")
            summary[f"{pcm}_{c}"] = {s: x for s, x in zip(ss, rs)}
        rs = [tc1.get((pcm, s)) for s in ss]
        L.append("| tc1 old W0 256 [beam_scan " + (rs[0]["task"] if rs[0] else "") + "...] | " +
                 " | ".join(f"{x['fer']:.2e} ({x['fe']})" if x else "-" for x in rs) + " | " +
                 " / ".join(f"{x['effort']:.3g}" if x else "-" for x in rs) + " | - |")
        rs = [asc.get((pcm, s)) for s in ss]
        L.append("| aSCED-31 (ungated FER) | " + " | ".join(f"{x['fer']:.2e} ({x['fe']})" if x else "-" for x in rs) +
                 " | " + " / ".join(f"{x['effort']:.3g}" if x else "-" for x in rs) + " | 31 |")
        if pcm == "CCSDS256":
            L.append("| aSCED-31 gated, BP-fail gate | (= ungated FER) " + " | " * (len(ss) - 1) + " | " +
                     " / ".join(f"{x['gated_bpfail']:.3g}" if x and "gated_bpfail" in x else "-" for x in rs) + " | 31 |")
            L.append("| aSCED-31 gated, 8-it gate | (= ungated + quick-wrong) " + " | " * (len(ss) - 1) + " | " +
                     " / ".join(f"{x['gated8']:.3g}" if x and "gated8" in x else "-" for x in rs) + " | 31 |")
        for _, lab in OSD[pcm]:
            rs = [osd.get((pcm, lab, s)) for s in ss]
            L.append(f"| {lab} (ML-certain FE) | " + " | ".join(
                (f"{x['fer']:.2e} ({x['fe']}; {x['ml']})" + ("" if x["complete"] else " running")) if x else "-"
                for x in rs) + " | - | - |")
        L += ["", "### Ratios (FER ratio ±1σ; effort ratio in brackets)", "",
              "| ratio | " + " | ".join(f"{s} dB" for s in ss) + " |", "|---|" + "---|" * len(ss)]

        def rrow(name, num, den, eff=True):
            cells = []
            for s in ss:
                a, b = num(s), den(s)
                r = ratio(a, b)
                cell = fmt_r(r)
                if eff and r and a.get("effort") and b.get("effort"):
                    cell += f" [{a['effort'] / b['effort']:.2f}]"
                cells.append(cell)
            L.append(f"| {name} | " + " | ".join(cells) + " |")

        bm = lambda c: (lambda s: beam.get((pcm, c, s)))  # noqa: E731
        rrow("A / C (S1 W0 128 vs old W0 1024)", bm("A"), bm("C"))
        rrow("A / D (score only, W0 128)", bm("A"), bm("D"))
        rrow("B / C (S1 W0 64 vs old W0 1024)", bm("B"), bm("C"))
        rrow("B / D", bm("B"), bm("D"))
        rrow("E / tc1 (esD5K5 vs tc1, old W0 256)", bm("E"), lambda s: tc1.get((pcm, s)))
        rrow("A / aSCED-31 (ungated effort)", bm("A"), lambda s: asc.get((pcm, s)))
        if pcm == "CCSDS256":
            cells8, cellsf = [], []
            for s in ss:
                a, b = beam.get((pcm, "A", s)), asc.get((pcm, s))
                cells8.append(f"{a['effort'] / b['gated8']:.2f}" if a and b and "gated8" in b else "-")
                cellsf.append(f"{a['effort'] / b['gated_bpfail']:.2f}" if a and b and "gated_bpfail" in b else "-")
            L.append("| A effort / aSCED-31 gated effort, 8-it gate | " + " | ".join(cells8) + " |")
            L.append("| A effort / aSCED-31 gated effort, BP-fail gate | " + " | ".join(cellsf) + " |")
        for _, lab in OSD[pcm]:
            rrow(f"A / {lab}", bm("A"), lambda s, lab=lab: osd.get((pcm, lab, s)), eff=False)
        L += ["", "### Error anatomy and pruning (oracle)", "",
              "| config | PRUNED share of FE " + " / ".join(map(str, ss)) + " | frames reaching first prune " +
              " / ".join(map(str, ss)) + " | frac >1 distinct frozen (lowest SNR) |", "|---|---|---|---|"]
        for c in "ABCDE":
            rs = [beam.get((pcm, c, s)) for s in ss]
            L.append(f"| {c} | " + " / ".join(f"{x['pruned_share']:.2f}" if x else "-" for x in rs) + " | " +
                     " / ".join(f"{x['first_prune']:.2e}" if x else "-" for x in rs) + " | " +
                     (f"{rs[0]['multi_frozen']:.2e}" if rs[0] and rs[0]['multi_frozen'] is not None else "-") + " |")
        L += ["", "### Early stop esD5K5 (paired replay vs tc1 on identical frames, sweeps/ccsdsS1_earlystop_diag.py)",
              "", "Among tree frames in which tc1 found a codeword: share where esD5K5 stopped at the first freeze "
              "(accept fired, = tc1), accepted a later codeword, or ran the full K = 5 extra rounds; rescued / lost = "
              "frames tc1 got wrong and esD5K5 right / vice versa; effort ratio es/tc1 (all frames).", "",
              "| config | SNR | frames | tree frac | stop at r1 | later accept | K cap | rescued / lost (FE tc1, es) | effort es/tc1 |",
              "|---|---|---|---|---|---|---|---|---|"]
        for c in "AE":
            for s in ss:
                d = es.get((pcm, c, s))
                if not d:
                    continue
                L.append(f"| {c} | {s} | {d['frames']} | {d['frac_tree']:.2e} | {d['frac_stop_at_r1']:.3f} | "
                         f"{d['frac_later_accept']:.3f} | {d['frac_k_cap']:.3f} | {d['rescued']} / {d['lost']} "
                         f"({d['fe_tc1']}, {d['fe_es']}) | {d['effort_ratio_es_over_tc1']:.2f} |")
        L.append("")
    L += ["## Notes", "",
          "- aSCED-31: CCSDS128 = constructed ensemble, ungated (RESULTS/ccsds128_asced31; no gated cost exists for "
          "this code). CCSDS256 = TCOM ensemble, FER from hungry-benz RESULTS/soft_asced_ccsds/asced31_b0, gated cost "
          "from hungry-benz RESULTS/soft_asced_gated/ccsds/asced31_b0 (BP-fail gate: mean_bp_iters + "
          "ens_effort_bpfail/frames; 8-it gate: gated_cost; gated FER = ungated FER (+ quick-wrong rate for the "
          "8-it gate, 0 on these points)).",
          "- OSD: sweeps/osd/osd.cpp genie mode (exact OSD-w error indicator), all-zero codeword, Eb/N0 with R = 1/2. "
          "ML-certain FE = OSD found a codeword with smaller discrepancy than the transmitted one (ML errs too), so "
          "ML FER >= ML-certain FER; OSD-w FER >= ML FER. High-SNR points pooled over independent-seed parts.",
          "- OSD order: CCSDS128 OSD-4 (ML-certain 64-84% of FE -> near-ML). CCSDS128 5.0 dB OSD-4 was CANCELLED: "
          "9 FE in 5.05e9 frames (FER ~1.8e-9) after 4 x 32 cores x 25 min; 300 FE needs ~1.7e11 frames ~ 1800 core-h "
          "(~14 h on 4 nodes); partial counters kept in osd/cancelled_ccsds128_osd4_snr5.0/ (not a data point). "
          "CCSDS256: OSD-4 on the full grid est. ~900 core-h (82 / 50 / 26 / 9 ms per frame at 2.5 / 3.0 / 3.5 / 4.0 dB) "
          "-> OSD-3 on the grid (~1 core-h) + OSD-4 at 2.5 / 3.0 dB only (~20 core-h). Both are far from ML on this "
          "code: ML-certain share 0/1282 (OSD-3) and 1/622 (OSD-4); OSD-3 is WORSE than beam A from 3.0 dB, so for "
          "(256,128) no ML reference exists (OSD FER is only an upper bound on ML FER).",
          "- The 5G study's E-type tc1 comparison used tc1 rows from a different lib (feature/beam-split-rules); "
          "decoding is bit-identical (checked), only the simulation seeds differ.", ""]
    if INTERPRETATION.exists():
        L += ["## Interpretation", "", INTERPRETATION.read_text().strip(), ""]
    (RES / "README.md").write_text("\n".join(L) + "\n")
    (RES / "summary.json").write_text(json.dumps(dict(
        beam={"|".join(map(str, k)): v for k, v in beam.items()}, tc1={"|".join(map(str, k)): v for k, v in tc1.items()},
        asced31={"|".join(map(str, k)): v for k, v in asc.items()}, osd={"|".join(map(str, k)): v for k, v in osd.items()},
        earlystop={"|".join(map(str, k)): v for k, v in es.items()}), indent=1))
    print("\n".join(L))


if __name__ == "__main__":
    main()
