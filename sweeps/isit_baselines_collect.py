# pylint: disable=invalid-name
"""Collect the ISIT baseline runs into RESULTS/isit_baselines/{summary.json, tables.md, README.md}.

Inputs (written by the Slurm arrays, see README):
  RESULTS/isit_baselines/bp155/<code>_snr<snr>.json            sweeps/isit_bp155_run.py  (job isit_bp155, 607672)
  RESULTS/isit_baselines/gasced/<scheme>_<sched>/snr<snr>.json sweeps/isit_gasced_run.py (job isit_gasced, 607673)
  RESULTS/isit_baselines/gasced_it155/<scheme>_<sched>/snr<snr>.json  sweeps/isit_gasced155_run.py (members + gate BP
           capped at 155 it.; job isit_gasced155, 607708)
  RESULTS/isit_baselines/gasced384/asced384_fp/snr<snr>.json     sweeps/isit_gasced_run.py, aSCED-384 full parallel,
           stop at 300 gate8 FE (job isit_gasced384, 607768)
  RESULTS/isit_baselines/gasced_rerun35/<scheme>_<sched>/snr3.5.json  fresh-seed repeat of the 3.5 dB aSCED-48 points
           (job isit_gasced35, 607769); reported with the old point, pooled value and a z-test
Comparison values read from their source files (never retyped):
  [GATED]  hungry-benz-b765c0/RESULTS/soft_asced_gated/5g/{asced48_b0,asced384_b0}/snr*.json (cost only)
  [BPF]    hungry-benz-b765c0/RESULTS/soft_asced_bpfirst/<scheme>_gate32/snr*.json (BP-first FER, gate 32)
  [REF]    sweeps/plot_data/beam_results.json -> references (aSCED-48 tc6 pooled = sum FE / sum frames per SNR;
           aSCED-48 TCOM full-parallel; plain BP-32)
Any python with numpy works:  .venv-qb/bin/python sweeps/isit_baselines_collect.py
"""
import json
import math
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "RESULTS/isit_baselines"
HB = Path("/home/pj9034/aSCED/.claude/worktrees/hungry-benz-b765c0/RESULTS")
JOBS = {"isit_bp155": 607672, "isit_gasced": 607673, "isit_gasced155": 607708, "isit_gasced384": 607768,
        "isit_gasced35": 607769}
MIN_FE = 200


def load(p):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, json.JSONDecodeError):
        return None


def fmt(x, d=3):
    return "–" if x is None else f"{x:.{d}g}"


def refs():
    d = load(REPO / "sweeps/plot_data/beam_results.json") or {"references": []}
    tc6, tcom, bp32 = defaultdict(lambda: [0, 0, []]), {}, {}
    for r in d["references"]:
        lab = r["label"]
        if lab.startswith("aSCED-48 (fixed_sequential, mpg16, tc6"):
            a = tc6[r["snr"]]
            a[0] += r["errors"]; a[1] += r["trials"]; a[2].append(r["source"])
        elif lab.startswith("aSCED-48 (TCOM paper run, full_parallel"):
            tcom[r["snr"]] = dict(fer=r["fer"], fe=r["errors"], source=r["source"])
        elif lab.startswith("Plain BP: NMSA 0.75, 32 it (TCOM"):
            bp32[r["snr"]] = dict(fer=r["fer"], fe=r["errors"], effort=r["effort"], source=r["source"])
    pooled = {s: dict(fer=v[0] / v[1], fe=v[0], frames=v[1], sources=v[2]) for s, v in tc6.items()}
    return pooled, tcom, bp32


def gated_ref(scheme):
    out = {}
    for p in sorted((HB / "soft_asced_gated/5g" / f"{scheme}_b0").glob("snr*.json")):
        d = load(p)
        out[d["snr_db"]] = dict(effort_bpfail=d["mean_bp_iters"] + d["ens_effort_bpfail"] / d["frames"],
                                effort_gate8=d["gated_cost"], mean_bp_iters=d["mean_bp_iters"],
                                frames=d["frames"], gated=d["gated"], source=str(p))
    return out


def bpfirst_ref():
    out = {}
    for dd in sorted((HB / "soft_asced_bpfirst").glob("*_gate32")):
        for p in sorted(dd.glob("snr*.json")):
            d = load(p)
            if d:
                out.setdefault(dd.name, {})[d["snr_db"]] = dict(fer=d["fer"], fe=d["frame_errors"], cost=d["cost"],
                                                               frames=d["frames"], source=str(p))
    return out


def main():
    pooled, tcom, bp32 = refs()
    summ = dict(jobs=JOBS, min_fe_rule=MIN_FE, bp155={}, gasced={}, references=dict(
        asced48_tc6_pooled=pooled, asced48_tcom_fp=tcom, bp32_tcom=bp32,
        gated_asced48=gated_ref("asced48"), gated_asced384=gated_ref("asced384"), bpfirst=bpfirst_ref()))
    flags = []
    # ---- (i) plain BP 155 (+ 32 paired)
    rows_bp = []
    for p in sorted((OUT / "bp155").glob("*.json")):
        d = load(p)
        if not d:
            continue
        pt = summ["bp155"].setdefault(d["code"], {})[d["snr"]] = dict(file=str(p.relative_to(REPO)), stop=d["stop"],
                                                                     caps={})
        for c, v in d["caps"].items():
            pt["caps"][c] = {k: v[k] for k in ("frames", "fe", "fer", "detected", "undetected", "und_ml",
                                               "not_converged", "mean_iters", "mean_iters_raw", "iters_pct",
                                               "stop")}
            if v["fe"] < MIN_FE:
                flags.append(f"bp155 {d['code']} {d['snr']} cap {c}: {v['fe']} FE (< {MIN_FE}), stop={v['stop']}")
        c155, c32 = d["caps"].get("155"), d["caps"].get("32")
        rows_bp.append((d["code"], d["snr"], c155, c32, d["stop"]))
    # ---- (ii) gated aSCED-48
    g48 = summ["references"]["gated_asced48"]
    g384 = summ["references"]["gated_asced384"]
    rows_g = []
    for p in sorted(list((OUT / "gasced").glob("*/snr*.json")) + list((OUT / "gasced_it155").glob("*/snr*.json"))
                    + list((OUT / "gasced384").glob("*/snr*.json"))):
        d = load(p)
        if not d:
            continue
        key = p.parent.name + ("_it155" if p.parent.parent.name == "gasced_it155" else "_it32")
        pt = dict(file=str(p.relative_to(REPO)), stop=d["stop"], frames=d["frames"], max_iter=d.get("max_iter", 32),
                  mean_bp_iters=d["mean_bp_iters"], mean_bp_iters_corrected=d["mean_bp_iters_corrected"],
                  bp_fer=d["bp_fer"], undetected_rate=d["undetected_rate"], bp_conv_wrong=d["bp_conv_wrong"],
                  bp_conv_wrong_slow=d["bp_conv_wrong_slow"], ungated_fer_est=d["ungated_fer_est"],
                  bpfail=d["bpfail"], gate8=d["gate8"])
        summ["gasced"].setdefault(key, {})[d["snr_db"]] = pt
        for g in ("bpfail", "gate8"):
            if d[g]["frame_errors"] < MIN_FE:
                flags.append(f"gasced {key} {d['snr_db']} {g}: {d[g]['frame_errors']} FE (< {MIN_FE}), stop={d['stop']}")
        is384 = key.startswith("asced384")
        rows_g.append((key, d["snr_db"], d, (g384 if is384 else g48).get(d["snr_db"]),
                       None if is384 else pooled.get(d["snr_db"]) if "mpg16_tc6" in key else tcom.get(d["snr_db"])))
    # ---- (ii-b) 3.5 dB repeat: old (607673) vs new (607769), pooled, Poisson z-test
    rows_r = []
    for p in sorted((OUT / "gasced_rerun35").glob("*/snr*.json")):
        d = load(p)
        old = summ["gasced"].get(p.parent.name + "_it32", {}).get(d["snr_db"]) if d else None
        if not d or not old:
            continue
        ext = pooled.get(d["snr_db"]) if "mpg16_tc6" in p.parent.name else tcom.get(d["snr_db"])
        ent = dict(file_new=str(p.relative_to(REPO)), file_old=old["file"], stop_new=d["stop"], gates={})
        for g in ("bpfail", "gate8"):
            f1, n1 = old[g]["frame_errors"], old["frames"]
            f2, n2 = d[g]["frame_errors"], d["frames"]
            z = (f1 / n1 - f2 / n2) / math.sqrt(f1 / n1 ** 2 + f2 / n2 ** 2) if f1 and f2 else None
            fp, np_ = f1 + f2, n1 + n2
            ze = None
            if ext and fp:
                n_ext = ext["fe"] / ext["fer"]
                ze = (fp / np_ - ext["fer"]) / math.sqrt(fp / np_ ** 2 + ext["fe"] / n_ext ** 2)
            ent["gates"][g] = dict(old=dict(fe=f1, frames=n1, fer=f1 / n1), new=dict(fe=f2, frames=n2, fer=f2 / n2),
                                   z_old_vs_new=z,
                                   p_two_sided=(math.erfc(abs(z) / math.sqrt(2)) if z is not None else None),
                                   pooled=dict(fe=fp, frames=np_, fer=fp / np_),
                                   ungated_ref=(dict(fer=ext["fer"], fe=ext["fe"]) if ext else None),
                                   z_pooled_vs_ref=ze)
            if z is not None and abs(z) > 3:
                flags.append(f"3.5 dB repeat {p.parent.name} {g}: old vs new |z| = {abs(z):.1f} > 3 (inconsistent)")
            if f2 < MIN_FE:
                flags.append(f"3.5 dB repeat {p.parent.name} {g}: {f2} FE (< {MIN_FE}), stop={d['stop']}")
        summ.setdefault("rerun35", {})[p.parent.name] = ent
        rows_r.append((p.parent.name, ent))
    summ["flags"] = flags
    (OUT / "summary.json").write_text(json.dumps(summ, indent=1, default=str))

    L = ["# ISIT baselines — tables", "",
         f"Generated by `sweeps/isit_baselines_collect.py`. Jobs: {JOBS}. FE in brackets. Rows with < {MIN_FE} FE are "
         "flagged and must not be quoted.", "",
         "## (i) Plain BP, max 155 iterations (and max 32 on the same frames)", "",
         "Mean iterations = iterations actually run (non-converged = cap); raw = lib value (non-converged = cap+1, "
         "the [REF]/[GATED] convention).", "",
         "| code | Eb/N0 | FER T155 (FE) | undet. | mean it T155 (raw) | p99 / p99.9 it | FER T32 (FE) | mean it T32 (raw) | "
         "[REF] BP-32 FER | stop |", "|---|---|---|---|---|---|---|---|---|---|"]
    for code, snr, a, b, stop in sorted(rows_bp, key=lambda r: (r[0], r[1])):
        ref = bp32.get(snr) if code == "5g_bg2_z11" else None
        L.append(f"| {code} | {snr} | {fmt(a['fer'])} ({a['fe']}) | {a['undetected']} | {a['mean_iters']:.3f} "
                 f"({a['mean_iters_raw']:.3f}) | {a['iters_pct'].get('99')} / {a['iters_pct'].get('99.9')} | "
                 + (f"{fmt(b['fer'])} ({b['fe']}) | {b['mean_iters']:.3f} ({b['mean_iters_raw']:.3f}) | " if b else "– | – | ")
                 + (f"{fmt(ref['fer'])} ({ref['fe']}) | " if ref else "– | ") + f"{stop} |")
    L += ["", "## (ii) BP-gated aSCED-48, 5G BG2 Zc 11", "",
          "`_it32` = per-path cap 32 (members and gate BP, the [GATED] decoder); `_it155` = cap 155 for members and "
          "gate BP (job isit_gasced155; [GATED] columns then refer to the cap-32 decoder, for comparison only). "
          "bpfail = ensemble iff the gate BP did not converge; gate8 = ensemble iff BP not converged within 8 it. Effort = BP "
          "it./frame, lib counting (non-converged run = cap + 1). [GATED] = cost-only run (5024 gated frames); its BP-fail "
          "row counted the ensemble on BP-wrong frames. Ungated reference: TCOM full-parallel for `fp`, pooled tc6 "
          "[REF] for `mpg16_tc6`.", "",
          "| ensemble | Eb/N0 | FER bpfail (FE) | FER gate8 (FE) | ungated ref FER (FE) | ungated est. (same frames) | "
          "BP undet. rate | effort bpfail | [GATED] bpfail | effort gate8 | [GATED] 8-it | p99.9 effort bpfail | stop |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for key, snr, d, gr, ur in sorted(rows_g, key=lambda r: (r[0], r[1])):
        bf, g8 = d["bpfail"], d["gate8"]
        L.append(f"| {key} | {snr} | {fmt(bf['fer'])} ({bf['frame_errors']}) | {fmt(g8['fer'])} ({g8['frame_errors']}) | "
                 + (f"{fmt(ur['fer'])} ({ur['fe']}) | " if ur else "– | ")
                 + f"{fmt(d['ungated_fer_est'])} | {fmt(d['undetected_rate'])} | {bf['effort']:.3g} | "
                 + (f"{gr['effort_bpfail']:.3g} | " if gr else "– | ") + f"{g8['effort']:.3g} | "
                 + (f"{gr['effort_gate8']:.3g} | " if gr else "– | ")
                 + f"{bf['total_effort_pct'].get('99.9')} | {d['stop']} |")
    L += ["", "## (ii-b) aSCED-48 3.5 dB repeat (cap 32): old 607673 vs fresh seed 607769", "",
          "z = (FER_old - FER_new) / sqrt(FE_old/N_old^2 + FE_new/N_new^2) (Poisson); pooled = sum FE / sum frames; "
          "z_ref = pooled vs the ungated reference (TCOM fp for `fp`, pooled tc6 [REF] for `mpg16_tc6`).", "",
          "| ensemble | gate | old FER (FE) | new FER (FE) | z old-new (p) | pooled FER (FE) | ungated ref (FE) | z_ref |",
          "|---|---|---|---|---|---|---|---|"]
    for key, ent in rows_r:
        for g, v in ent["gates"].items():
            r, z = v["ungated_ref"], v["z_old_vs_new"]
            L.append(f"| {key} | {g} | {fmt(v['old']['fer'])} ({v['old']['fe']}) | {fmt(v['new']['fer'])} "
                     f"({v['new']['fe']}) | " + (f"{z:.2f} ({v['p_two_sided']:.2g})" if z is not None else "–")
                     + f" | {fmt(v['pooled']['fer'])} ({v['pooled']['fe']}) | "
                     + (f"{fmt(r['fer'])} ({r['fe']}) | " if r else "– | ")
                     + (f"{v['z_pooled_vs_ref']:.2f} |" if v["z_pooled_vs_ref"] is not None else "– |"))
    L += ["", "## (iii) aSCED-384 gated efforts (existing, not rerun)", "",
          "| Eb/N0 | [GATED] BP-fail effort | [GATED] 8-it effort | BP-first gate32 fp: FER (FE) · cost | "
          "gate32 mpg8 tc4: FER (FE) · cost |", "|---|---|---|---|---|"]
    bpf = summ["references"]["bpfirst"]
    for snr in sorted(set(g384) | set(bpf.get("asced384_b0_fp_gate32", {}))):
        g = g384.get(snr)
        f1 = bpf.get("asced384_b0_fp_gate32", {}).get(snr)
        f2 = bpf.get("asced384_b0_mpg8_tc4_gate32", {}).get(snr)
        L.append(f"| {snr} | " + (f"{g['effort_bpfail']:.4g} | {g['effort_gate8']:.4g} | " if g else "– | – | ")
                 + (f"{fmt(f1['fer'])} ({f1['fe']}) · {f1['cost']:.4g} | " if f1 else "– | ")
                 + (f"{fmt(f2['fer'])} ({f2['fe']}) · {f2['cost']:.4g} |" if f2 else "– |"))
    if flags:
        L += ["", "## Flags", ""] + [f"- {f}" for f in flags]
    (OUT / "tables.md").write_text("\n".join(L) + "\n")

    R = ["# ISIT baselines (beam-search ISIT paper, missing comparison curves)", "",
         "Prepared 2026-12-10. Tables: `tables.md`; machine-readable: `summary.json` (incl. reference values read from "
         "their source files); per-point JSON with exact per-frame iteration / effort histograms in `bp155/` and "
         "`gasced/`.", "",
         "## Runs", "",
         f"- **isit_bp155** (job {JOBS['isit_bp155']}, 18 tasks, `sweeps/isit_bp155_array.sbatch`, "
         "`sweeps/isit_bp155_manifest.csv`, runner `sweeps/isit_bp155_run.py`, `.venv-qb`): plain BP = the beam's root "
         "BP (NMSA 0.75, flooding, syndrome early stop; `bpdet_run.make_cfg`), max 155 iterations (= beam per-path "
         "budget T) and max 32 on the same noise; 5G BG2 Zc 11 (plain H 88x154, 22 punctured) 2.0–5.0 dB, CCSDS "
         "(128,64) 2.5–5.0 dB, CCSDS (256,128) 2.0–4.0 dB, 0.5 dB steps. All-zero codeword, FE = any of n positions. "
         ">= 300 FE per cap, frame cap 1e10. Iterations corrected for two lib quirks (cap+1 for non-converged; "
         "stale count when the hard decision is a codeword -> 0).",
         f"- **isit_gasced** (job {JOBS['isit_gasced']}, 12 tasks, `sweeps/isit_gasced_array.sbatch`, "
         "`sweeps/isit_gasced_manifest.csv`, runner `sweeps/isit_gasced_run.py`, hungry-benz `.venv` = lib @452b949 "
         "that produced [GATED], modules from hungry-benz @7c931f7): BP-32 first, aSCED-48 (48 paths, each NMSA 0.75 "
         "flooding max 32 it) behind two gates evaluated paired on the same frames — `bpfail` (ensemble iff BP did "
         "not converge) and `gate8` (iff BP not converged within 8 it). Ensembles: `fp` = full parallel + ML (the "
         "[GATED] decoder), `mpg16_tc6` = fixed_sequential groups of 16, stop at 6 converged (the [REF] FER-curve "
         "schedule). Random codewords, FE = any of 154 positions, >= 300 FE for both gates, 2.0–4.5 dB.",
         f"- **isit_gasced155** (job {JOBS['isit_gasced155']}, 12 tasks, `sweeps/isit_gasced155_array.sbatch`, "
         "runner `sweeps/isit_gasced155_run.py`): identical to isit_gasced except the per-path iteration cap = 155 (the "
         "beam's T) for every aSCED-48 member AND the gate BP (bpfail = BP-155 not converged; gate8 unchanged). "
         "Seed 20261212. Output `gasced_it155/`.",
         f"- **isit_gasced384** (job {JOBS['isit_gasced384']}, 6 tasks, `sweeps/isit_gasced384_array.sbatch`): "
         "aSCED-384 full parallel (= hungry-benz `asced384_b0`, 384 paths, members and gate BP max 32 it), gate8 and "
         "bpfail paired, stop at >= 300 gate8 FE, ungated check 1/20000, 2.0-4.5 dB, seed 20261213. Output "
         "`gasced384/`; rows `asced384_fp_it32` in table (ii), whose [GATED] columns are then the aSCED-384 cost-only run.",
         f"- **isit_gasced35** (job {JOBS['isit_gasced35']}, 2 tasks, `sweeps/isit_gasced35_array.sbatch`): fresh-seed "
         "(20261214) repeat of the 3.5 dB aSCED-48 points of isit_gasced (cap 32, both schedules, both gates); "
         "table (ii-b) reports old, new, pooled and a Poisson z-test. Output `gasced_rerun35/`.", "",
         "**Paper reference gate (user decision 2026-12-10): gate8** (ensemble iff BP has not converged within 8 it.), "
         "FER and effort from the same run.", "",
         "Seeds: 20261210 with sequence seeding (rules in the runners); fresh w.r.t. all earlier runs.", "",
         "## Definitions to state in the paper", "",
         "- Effort = BP iterations per frame summed over all BP runs. Gated aSCED rows use the lib counting of [GATED] "
         "/ [REF] (a non-converged run counts 33); BP-155 rows report iterations actually run (raw lib value beside).",
         "- [GATED] (hungry-benz `soft_asced_gated.py`) measured cost only on 5024 gated frames; its BP-fail effort "
         "= mean BP it + ensemble effort on frames where BP's output was wrong (genie gate). The new `bpfail` gate is "
         "the realizable one (BP not converged); the difference is the rare slow-converged-wrong frames "
         "(`bp_conv_wrong_slow`).",
         "- Gated FER includes BP's undetected errors (BP converged to a wrong codeword is accepted); "
         "`ungated_fer_est` on the same frames shows what the ungated ensemble would give.", "",
         "## Flags", ""] + ([f"- {f}" for f in flags] or ["- none (all collected points >= 200 FE)"])
    (OUT / "README.md").write_text("\n".join(R) + "\n")
    print("\n".join(L))
    print(f"\nflags: {len(flags)}; wrote {OUT}/summary.json, tables.md, README.md")


if __name__ == "__main__":
    main()
