# pylint: disable=invalid-name
"""Collects the ISIT leave-one-out ablation (Table I; jobs isit_abl 607703 rows 1-22 + 609032 rows 23-24 (v11 genie), sweeps/isit_abl_manifest.csv, runner
sweeps/isit_task_runner.py) from RESULTS/isit_ablation/raw/<row>_<tag>_snr<snr>/result.json into
RESULTS/isit_ablation/{summary.json, tables.md, README.md}. Also the shared helpers for sweeps/isit_ext_collect.py.

Per SNR (3.0 / 4.0 dB) and variant: FER (FE), ratio to v00 (headline) ±1σ (independent-Poisson delta method,
sqrt(1/FE_a + 1/FE_b): conservative, the variants share the per-thread frame streams = paired noise), effort (BP
it/frame), effort incl. scoring (+1 per scored candidate, D3), peak concurrent decoders, latency p99 / max,
oracle classes per error frame: correct path lost at the FIRST prune / at a LATER prune (loss cause prune; these
counts include the few pruned frames whose output is ML-type), SURVIVED_NOT_FOUND, ML_ERROR, FOUND_NOT_SELECTED
(outcome classes, exclusive), plus scored candidates / frame and the core-hours.
  .venv-isit/bin/python sweeps/isit_abl_collect.py      (python3 works too: json only)
"""
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SW = ROOT / "sweeps"
tot = lambda d: d["success"] + d["error"]  # noqa: E731
JOBS = {"isit_abl": 607703, "isit_abl_genie": 609032, "isit_ext": 607704, "isit_ext_trigunion": 607705}
LIB = ("channel-code-lib2 feature/isit-ablation (local, off feature/beam-cap @2961076; worktree "
       "/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation), venv .venv-isit")


def fmt(x, d=3):
    return "–" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{d}g}"


def ratio(a, fa, b, fb):
    """a / b with ±1σ from independent Poisson counts fa, fb."""
    if not b or not fa or not fb:
        return float("nan"), float("nan")
    r = a / b
    return r, r * math.sqrt(1 / fa + 1 / fb)


def load_task(d):
    r = json.load(open(d / "result.json"))
    o = r["oracle"]
    ps = o["prune_stats"]
    t = r["trials"]
    oc = o["outcome_counts"]
    lc = o["loss_cause_counts"]["error"]
    first = ps["prune_loss_first_stage"]["error"]
    ld = r.get("latency_dist", {})
    hist = ld.get("hist", {})
    split_frac = 1 - hist.get("5", 0) / t if hist else float("nan")
    sv = r.get("split_counts_by_vn_type") or [0, 0, 0]
    scored = (tot(ps["scored_candidates_post_sum"]) + tot(ps["scored_candidates_pre_sum"])) / t
    out = dict(task=d.name, variant=r.get("variant"), group=r.get("group"), pcm=r["pcm"], snr=float(r["snr"]),
               fer=r["fer"], fe=r["errors"], trials=t, sigma=r["fer"] / math.sqrt(max(r["errors"], 1)),
               effort=r["average_beam_search_effort"], scored=scored,
               effort_incl=r["average_beam_search_effort"] + scored, latency=r["average_beam_search_latency"],
               latency_p99=ld.get("p99"), latency_max=ld.get("max"), frames_at_budget=ld.get("frames_at_budget"),
               peak_max=ps["peak_active_paths_max"], peak_avg=tot(ps["peak_active_paths_sum"]) / t,
               split_frac=split_frac, state_split_share=sv[1] / sum(sv) if sum(sv) else float("nan"),
               core_h=r["wall_seconds"] * r["num_threads"] / 3600, wall_s=r["wall_seconds"],
               num_threads=r["num_threads"], seed=r.get("seed"), sim_seed=r.get("sim_seed"),
               T=r.get("max_iterations"), clamp_llr=r.get("clamp_llr"),
               config={k: r.get(k) for k in ("beam_width", "first_prune_width", "split_policy", "mask",
                                              "prune_timing", "score_policy", "prune_score", "prune_weights",
                                              "prune_stages", "target_converged", "target_converged_distinct",
                                              "stop_extra_rounds", "accept_max_discrepancy", "max_iterations",
                                              "beam_initial_iters")},
               oracle_recorded=dict(split_policy=o.get("split_policy"), prune_timing=o.get("prune_timing"),
                                    beam_width=o.get("beam_width"), first_prune_width=o.get("first_prune_width")),
               outcomes=oc, snf_subcauses=o.get("survived_not_found_subcause_counts"),
               err_lost_first_prune=first, err_lost_later_prune=lc["prune"] - first,
               err_loss_cause=lc, first_prune_trials=tot(ps["first_prune_trials"]) / t,
               flag="" if r["errors"] >= 300 else ("<300 FE" if r["errors"] >= 200 else "<200 FE: DO NOT QUOTE"))
    out["err_frac"] = {k: (v / r["errors"] if r["errors"] else float("nan")) for k, v in dict(
        lost_first_prune=first, lost_later_prune=lc["prune"] - first, SURVIVED_NOT_FOUND=oc["SURVIVED_NOT_FOUND"],
        ML_ERROR=oc["ML_ERROR"], FOUND_NOT_SELECTED=oc["FOUND_NOT_SELECTED"], PRUNED=oc["PRUNED"]).items()}
    return out


def load_dir(raw, manifest):
    rows = list(csv.DictReader(open(manifest)))
    res, missing = [], []
    for i, row in enumerate(rows, 1):
        d = next(iter(sorted(raw.glob(f"{i:04d}_*"))), None) if raw.exists() else None
        if d is None or not (d / "result.json").exists():
            missing.append(dict(row=i, variant=row["variant"], pcm=row["pcm"], snr=float(row["snr"])))
            continue
        x = load_task(d)
        x["row"] = i
        res.append(x)
    return res, missing


def task_table(rs, ref=None, ref_name="ref"):
    L = [f"| variant | FER (FE) | / {ref_name} ±1σ | effort (incl. scoring) | effort / {ref_name} | peak | "
         "latency p99 / max | split frames | lost 1st prune / later / SNF / ML / FNS (frac. of FE) | core-h | flag |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for x in rs:
        r, s = ratio(x["fer"], x["fe"], ref["fer"], ref["fe"]) if ref else (float("nan"),) * 2
        er = x["effort_incl"] / ref["effort_incl"] if ref else float("nan")
        f = x["err_frac"]
        L.append(f"| {x['variant']} | {fmt(x['fer'])} ({x['fe']}) | {fmt(r)} ± {fmt(s, 2)} | {fmt(x['effort'])} "
                 f"({fmt(x['effort_incl'])}) | {fmt(er)} | {x['peak_max']} | {x['latency_p99']} / {x['latency_max']} "
                 f"| {fmt(x['split_frac'])} | {f['lost_first_prune']:.2f} / {f['lost_later_prune']:.2f} / "
                 f"{f['SURVIVED_NOT_FOUND']:.2f} / {f['ML_ERROR']:.2f} / {f['FOUND_NOT_SELECTED']:.2f} | "
                 f"{x['core_h']:.1f} | {x['flag']} |")
    return L


README_ABL = """# ISIT Table I: leave-one-out ablation of the headline beam (5G BG2 Zc 11, R 1/2)

Every variant = the headline decoder with exactly ONE change; all variants of one Eb/N0 run on the same seed
(paired noise: thread t of each run draws its frames from mt19937(seed_seq{{seed, t}}), 32 threads everywhere, so the
runs share their per-thread frame streams up to the shorter run). Target 300 FE, frame cap 1e10 (safety only).

**Headline (v00)**: plain H 88x154 (22 punctured state VNs, n_tx 132), NMSA 0.75 flooding, I = 5 it/chunk, root
gate 5, split max_unsat (all VNs incl. punctured), prune after the BP chunk, S1 = bethe_msg + 2 pm_ch at every
prune, W = 64, W0 = 128 (peak B = 256), esD5K5 (tc64 distinct, K 5, accept D <= 5 L_c, L_c = 2*10^(EbN0/10)),
budget T = 155, clamp 30, FER over all n = 154 positions.

| variant | the one change (lib option) |
|---|---|
| v01_split_minabs | split_policy min_abs_llr (QEC-style min abs(LLR_total)) instead of max_unsat |
| v02_no_state_split | split_allowed = (vn_type == 0): the 22 punctured state VNs are never split |
| v03_prune_split_time | prune_timing split_time: S1 evaluated on the post-split, PRE-RUN state (parent messages + child clamp prior; pm_ch incl. the new clamp) right after the split, i.e. the 256 children are cut to 64 BEFORE running (new lib option, same evaluation as the beam-cap pre-run prune). Consequence: peak running decoders 128 (not 256) |
| v04_score_unsat | prune_score unset: old score_policy unsat_checks (#unsat + channel_llr tie-break), = [FPW]/[PS] "unsat_checks" |
| v05_score_qbeam | prune_score qbeam (Ye-Wecker-Delfosse Alg. 3 l. 27, [QB] implementation) |
| v06_score_channel_llr | prune_score disc (channel discrepancy of the post-chunk hard decision = channel_llr score); score_policy unchanged |
| v07_score_pm_tot | prune_score pm_tot (plain SCL path metric, posterior LLR at split time) |
| v08_score_bethe_msg | prune_score bethe_msg (S1 without the 2 pm_ch term) |
| v09_stop_tc1 | stop at the first frozen codeword (target_converged 1, no K / accept rule) |
| v10_stop_tc8 | stop at 8 distinct frozen codewords (tc 8 distinct, no K / accept rule), else budget T |
| v12_split_ye | split_policy min_abs_sum_llr (Ye-Wecker-Delfosse rule, arXiv:2512.07057 Alg. 3: min abs(sum_t LLR_total(t)) over the path's last chunk) instead of max_unsat (rows 25-26, follow-up job 610093) |
| v11_genie | prune_genie at every prune ([PS] "GA", oracle bound): every path consistent with the transmitted codeword is kept first, S1 ranks the rest (rows 23-24, follow-up job {job_genie}). Its FE can only be ML_ERROR / SURVIVED_NOT_FOUND / FOUND_NOT_SELECTED (no PRUNED) |

Seeds: 2026121030 (3.0 dB), 2026121040 (4.0 dB) (fresh; earlier runs: 0 = random_device, 20261204, 20261207).
Lib: {lib}. Bit-identical to feature/beam-cap @2961076 for S1 / qbeam / unsat_checks (3 configs x 3000 frames,
decode_batch codewords / converged / oracle / effort / latency / scored counters). Jobs: isit_abl {job} (rows 1-22), isit_abl {job_genie} (rows 23-24, v11).
Scripts: sweeps/generate_isit_manifests.py, sweeps/isit_abl_manifest.csv, sweeps/isit_task_runner.py,
sweeps/isit_array.sbatch, sweeps/isit_abl_collect.py.

Columns: ratio ±1σ = independent-Poisson delta method (conservative for paired runs). Effort = BP iterations per
frame summed over all paths (lib counting); in brackets + 1 per scored prune candidate (D3; for v03 the split-time
scoring is counted in the same counter). Oracle classes as fractions of the variant's FE: correct path lost at the
first / a later prune (loss cause prune; may include a few ML-type outputs), SURVIVED_NOT_FOUND, ML_ERROR,
FOUND_NOT_SELECTED (outcome classes). Raw per task: raw/<row>_<tag>_snr<snr>/result.json (oracle.* has everything).
"""


def main():
    out_dir = ROOT / "RESULTS" / "isit_ablation"
    res, missing = load_dir(out_dir / "raw", SW / "isit_abl_manifest.csv")
    L = ["## Leave-one-out ablation (ratios vs v00 headline, same seed)", ""]
    summary = dict(lib=LIB, job=JOBS["isit_abl"], job_genie=JOBS["isit_abl_genie"], tasks=res, missing=missing, ratios={})
    for snr in sorted({x["snr"] for x in res}):
        rs = sorted((x for x in res if x["snr"] == snr), key=lambda x: x["variant"])
        ref = next((x for x in rs if x["variant"] == "v00_headline"), None)
        L += [f"### {snr:g} dB", ""] + task_table(rs, ref, "v00") + [""]
        g = next((x for x in rs if x["variant"] == "v11_genie"), None)
        if g and ref:
            L += [f"Genie (v11) vs headline (v00), {snr:g} dB, error classes (counts; ML_ERROR = output more likely "
                  "than the transmitted word):", "",
                  "| variant | FE | ML_ERROR | SURVIVED_NOT_FOUND (alive at stop / frozen wrong / budget) | "
                  "FOUND_NOT_SELECTED | PRUNED (1st / later loss) |", "|---|---|---|---|---|---|"]
            for x in (ref, g):
                oc, sn = x["outcomes"], x["snf_subcauses"] or {}
                L.append(f"| {x['variant']} | {x['fe']} | {oc['ML_ERROR']} | {oc['SURVIVED_NOT_FOUND']} "
                         f"({sn.get('alive_at_convergence_stop')} / {sn.get('frozen_wrong')} / {sn.get('max_iter')}) | "
                         f"{oc['FOUND_NOT_SELECTED']} | {oc['PRUNED']} ({x['err_lost_first_prune']} / "
                         f"{x['err_lost_later_prune']}) |")
            L.append("")
        if ref:
            summary["ratios"][f"{snr:g}"] = {x["variant"]: dict(zip(("fer_ratio", "sigma"), ratio(
                x["fer"], x["fe"], ref["fer"], ref["fe"])), effort_incl_ratio=x["effort_incl"] / ref["effort_incl"])
                for x in rs}
    if missing:
        L += ["Missing tasks: " + ", ".join(f"{m['row']} {m['variant']} {m['snr']:g} dB" for m in missing), ""]
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "tables.md").write_text("\n".join(L) + "\n")
    json.dump(summary, open(out_dir / "summary.json", "w"), indent=1)
    (out_dir / "README.md").write_text(README_ABL.format(lib=LIB, job=JOBS["isit_abl"], job_genie=JOBS["isit_abl_genie"]) + "\n## Results\n"
                                       "(generated by sweeps/isit_abl_collect.py; also tables.md, summary.json)\n\n"
                                       + "\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
