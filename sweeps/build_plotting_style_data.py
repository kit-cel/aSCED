"""Builds the PLOTTING_STYLE.md-format consolidated data for the beam-search
results page (plain HTML + Plotly artifact, per the project's standing
plotting convention -- see docs/asced/PLOTTING_STYLE.md in the QEC worktree).

Combines:
  - sweeps/plot_data/beam_search_ir_vn_data.json  (Phase 2 waterfall: 6 beam
    configs, fresh NMSA-32, asced-48 TCOM reference, split histograms)
  - sweeps/plot_data/phase3_results.json          (Phase 3: num_ad_blocks
    sweep, beam16-vs-sequential-mpg16 comparison incl. effort/latency,
    quad-split ablation)

Output: sweeps/plot_data/plotting_style_data.json, matching PLOTTING_STYLE.md
section 2's shape: {"<setting>": {xlabel, xlog, ylabel, curves, reference,
paper}}, pts = [x, error_rate, errors, cpu_seconds_total].

Run again any time new sweep data lands: uv run python sweeps/build_plotting_style_data.py
"""
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLOT_DATA = REPO_ROOT / "sweeps" / "plot_data"

with open(PLOT_DATA / "beam_search_ir_vn_data.json") as f:
    phase2 = json.load(f)
with open(PLOT_DATA / "phase3_results.json") as f:
    phase3 = json.load(f)

groups = phase3["groups"]


def pts_from_phase2(curve_pts):
    # Phase 2 pts are already [snr, fer, errors, wall*NUM_THREADS] -- same shape.
    return curve_pts


def pts_from_phase3_entry(entry):
    return entry["pts"]  # already [snr, fer, errors, wall_seconds]


# ---- Main setting: FER + CPU waterfall -------------------------------------
curves = []

# Phase 2's 6 primary beam configs (bw in {16,32,48} x max_it in {32,1000}), visible.
for c in phase2["beam_search_ir_vn_zc11_r4n132"]["curves"]:
    if c["name"].startswith("beam_search"):
        curves.append({
            "name": c["name"].replace("beam_search ", "beam "),
            "group": "Beam search", "visible": True, "pts": pts_from_phase2(c["pts"]),
        })
    elif c["name"].startswith("NMSA"):
        curves.append({"name": c["name"], "group": "Baseline", "visible": True,
                        "pts": pts_from_phase2(c["pts"])})

# mpg_comparison: beam16 at target_converged=6 (secondary variant of the main
# family, shown -- the owner explicitly asked for BOTH tc=1 and tc=6 as a
# first-class investigation, not an ablation) + sequential-mpg16 at both tc.
mpg = groups["mpg_comparison"]
curves.append({"name": "beam bw=16 max_it=32 tc=6 (new)", "group": "Beam search",
                "visible": True, "pts": pts_from_phase3_entry(mpg["mpg_beam16_max32_tc6"])})
curves.append({"name": "beam bw=16 max_it=1000 tc=6 (new)", "group": "Beam search",
                "visible": True, "pts": pts_from_phase3_entry(mpg["mpg_beam16_max1000_tc6"])})
curves.append({"name": "sequential mpg=16 tc=1 (new)", "group": "Ensemble sequential",
                "visible": True, "pts": pts_from_phase3_entry(mpg["mpg_sequential_tc1"])})
curves.append({"name": "sequential mpg=16 tc=6 (new)", "group": "Ensemble sequential",
                "visible": True, "pts": pts_from_phase3_entry(mpg["mpg_sequential_tc6"])})

# quadsplit_ablation: additive algorithm-variant curves, hidden by default
# (ablation, per PLOTTING_STYLE.md "secondary curves start hidden").
quad = groups["quadsplit_ablation"]
for tag, entry in quad.items():
    bw, stk, tc = entry["config"]["beam_width"], entry["config"]["split_top_k"], entry["config"]["target_converged"]
    curves.append({
        "name": f"beam bw={bw} stk={stk} tc={tc} (new)", "group": "Beam search",
        "visible": False, "pts": pts_from_phase3_entry(entry),
    })

reference = None  # No ML/OSD/near-optimal reference decoder available for this setting (see lede).
paper = {"asced-48": phase2["beam_search_ir_vn_zc11_r4n132"]["reference"]["pts"]}

main_setting = {
    "xlabel": "Eb/N0 [dB]", "xlog": False, "ylabel": "FER",
    "curves": curves, "reference": reference, "paper": paper,
}

# ---- num_ad_blocks structural-parameter sweep ------------------------------
nab = groups["num_ad_blocks_sweep"]
nab_present = sorted(int(tag.split("_")[1]) for tag in nab)
nab_sweep = {"x_values": nab_present, "by_snr": {}}
snr_grid = sorted({p[0] for entry in nab.values() for p in entry["pts"]})
for snr in snr_grid:
    series = []
    for n in nab_present:
        entry = nab[f"numblocks_{n}"]
        pt = next(p for p in entry["pts"] if abs(p[0] - snr) < 1e-9)
        series.append(pt)  # [snr, fer, errors, wall_seconds]
    nab_sweep["by_snr"][f"{snr:g}"] = series
nab_sweep["missing_x_values"] = [n for n in range(1, 11) if n not in nab_present]

# ---- mpg timing/effort/latency comparison table ----------------------------
def effort_latency_table_row(tag, label):
    entry = mpg[tag]
    cfg = entry["config"]
    kind = entry["kind"]
    rows = []
    for i, pt in enumerate(entry["pts"]):
        snr, fer, errors, wall = pt
        row = {"snr": snr, "fer": fer, "errors": errors, "wall_seconds": wall}
        if "effort_pts" in entry:
            row["effort"] = entry["effort_pts"][i][1]
        if "latency_pts" in entry:
            row["latency"] = entry["latency_pts"][i][1]
        rows.append(row)
    return {"label": label, "kind": kind, "config": cfg, "rows": rows}

mpg_table = [
    effort_latency_table_row("mpg_beam16_max32_tc1", "beam bw=16 max_it=32 tc=1"),
    effort_latency_table_row("mpg_beam16_max1000_tc1", "beam bw=16 max_it=1000 tc=1"),
    effort_latency_table_row("mpg_sequential_tc1", "sequential mpg=16 tc=1"),
    effort_latency_table_row("mpg_beam16_max32_tc6", "beam bw=16 max_it=32 tc=6"),
    effort_latency_table_row("mpg_beam16_max1000_tc6", "beam bw=16 max_it=1000 tc=6"),
    effort_latency_table_row("mpg_sequential_tc6", "sequential mpg=16 tc=6"),
]

# ---- quad-split algorithm-variant ablation (ratio bar chart) ---------------
# Operating point: SNR=3.0 (all 8 quadsplit_ablation configs have solid,
# comparable statistics there -- see verification below).
OP_SNR = 3.0
quad_bars = []
for bw in (16, 32):
    for tc in (1, 6):
        e1 = quad[f"quad_bw{bw}_stk1_tc{tc}"]
        e2 = quad[f"quad_bw{bw}_stk2_tc{tc}"]
        p1 = next(p for p in e1["pts"] if abs(p[0] - OP_SNR) < 1e-9)
        p2 = next(p for p in e2["pts"] if abs(p[0] - OP_SNR) < 1e-9)
        quad_bars.append({
            "label": f"bw={bw}, tc={tc}", "bw": bw, "tc": tc,
            "fer_stk1": p1[1], "errors_stk1": p1[2],
            "fer_stk2": p2[1], "errors_stk2": p2[2],
            "ratio": p2[1] / p1[1],
        })

open_todos = [
    {
        "item": "PRIORITY (updated 2026-11-21, from the data so far): which open TODOs look worth it",
        "detail": "HIGH -- (1) Fallback (aSCED-48 + EC): measured sweep 576846 running (4.0 dB so far 378 FE, ~9.7e-6 = "
                  "~4x below aSCED-48); next the R8-no-retry fallback (prepared, sweeps/fallback_R8_array.sbatch), "
                  "replay says ~0.78x the fallback failures with lower worst case. (2) TODO 6 keep exploring (SLURM "
                  "576962): INITIAL_BP_WRONG is 70-80% of EC-alone errors at 4.5 dB and the replay halves (gated) to "
                  "quarters (always) EC failures -- matters for EC standalone (CCSDS, pure Ziv), NOT inside the "
                  "fallback (aSCED-48 covers those frames). (3) Defer state VNs in decimation (new): state VNs are "
                  "clamped wrong 9-15% of the time while the leaf is still consistent vs 1.7-3.2% for normal VNs. "
                  "MEDIUM -- TODO 3 reliability metric (wrong clamps have the same |LLR| as right ones; geometric "
                  "steps already removed most first-step errors, so the remaining share is smaller); large-ensemble "
                  "fallback check (after the fallback numbers land); CCSDS EC-alone sweep (SLURM 576963, benchmark "
                  "breadth). LOW / DEPRIORITIZED -- IR-first decimation (data contradicts the premise: IR VNs are "
                  "almost never clamped while the leaf is consistent, and forced earlier they are worse calibrated, "
                  "13% wrong at |LLR| 6-8 vs 3.4%; local check no gain); TODO 7 inside the fallback (no gain, any "
                  "LLR_fix >= 1 hurts; EC-alone part stays an open investigation); retries at R>=7 (no FER gain, "
                  "2-3x worst case); fallback warm start A (mainly a CPU saving, and the fallback already costs only "
                  "~4-10% extra CPU); randomizer (pruning is already ~random). Ceiling for any fallback-side idea: "
                  "~1/3 of the remaining fallback errors are aSCED-48 valid-wrong (ML-type) frames the fallback "
                  "never sees.",
    },
    {
        "item": "DONE 2026-11-21 (lib 9681cac Fallback_Decoder; sweep SLURM 576846 running, R8 variant prepared): TODO FOR 2026-11-22 (user): implement TODO 5 -- aSCED-48 + explore-then-complete fallback as a real decoder, sweep FER + CPU",
        "detail": "Added 2026-11-21 (user request). Run the aSCED-48 ensemble (fixed_sequential, mpg=16, tc=6); only if it "
                  "ends without a valid codeword, run the best EC (R6, k=1, settle 10 + geometric 2x1.5, lib 6477231) on "
                  "the same channel LLRs (bit mapping: cross_decoders.py, transmitted columns 22..153 shared; H_ext = "
                  "[[H,0],[C,I22]]). Sweep 3.0-4.5 dB (>=300 FE, >=200 policy) with FER and CPU per frame vs aSCED-48. "
                  "Cross-test estimate to check against: ~9.1e-6 @4.0 dB, ~6.8e-7 @4.5 dB (4.4x below aSCED-48).",
    },
    {
        "item": "TODO (fallback) A: warm-start the explore-then-complete stage from aSCED-48's final BP state",
        "detail": "Added 2026-11-21 (user request). The fallback (lib 9681cac) starts EC from the channel LLRs. Variant: "
                  "seed EC's initial path with the final BP state of aSCED-48 (e.g. the most reliable / least "
                  "unsatisfied-check member, or LLR averages over members), mapped to H_ext (IR VNs from their CN "
                  "messages), and skip or shorten EC's 32 initial iterations. Compare FER, mean CPU and per-fallback-"
                  "frame CPU against the cold start, using the cross-test replay first.",
    },
    {
        "item": "REPLAYED 2026-11-21 (sweeps/fallback_cap_replay.py): TODO (fallback) B: cap the extra work of a fallback frame (worst-case latency)",
        "detail": "Added 2026-11-21 (user request). A fallback frame runs aSCED-48 to the end and then EC with up to "
                  "64 leaves (R=6) and, with 2 retries, up to 256. Measure the FER cost of capping: no retries "
                  "(ec_max_retries 0/1), fewer exploration rounds (R=4/5), smaller decimation budget. Report FER vs "
                  "worst-case and 99th-percentile CPU per frame, not only the mean; cross-test replay first.",
    },
    {
        "item": "TODO (after the fallback lands): check whether the fallback further boosts large ensembles, e.g. the 384 ensemble and the Delta sweep",
        "detail": "Added 2026-11-21 (user request; the user knows the exact setups meant). Once the aSCED-48 + "
                  "explore-then-complete fallback exists as a decoder, attach the same fallback to the large ensembles "
                  "and check whether it still lowers FER on top of them (or whether their failures are already "
                  "dominated by ML errors), with FER + CPU per frame.",
    },
    {
        "item": "PREPARED 2026-11-21 (not submitted): fallback with EC R=8, no retries (TODO B follow-up)",
        "detail": "sweeps/fallback_R8_array.sbatch + fallback_R8_manifest.csv (22 rows: 3.0, 3.5, 4.0 dB 4x75 FE, "
                  "4.5 dB 16x19 FE; same seeds/shards as job 576846 -> paired noise), fallback_task_runner.py "
                  "--ec-override '{\"ec_explore_rounds\": 8, \"ec_max_retries\": 0}'. Replay prediction ~0.78x "
                  "the R6+2-retry fallback failures at 4.0/4.5 dB, worst-case EC 270 vs 430 ms per triggered frame. "
                  "Smoke 3.0 dB (20 FE target): FER 7.1e-4 vs 1.0e-3 (R6+2, 467 FE). Results -> RESULTS/fallback_R8.",
    },
    {
        "item": "NEW TODO (explore-then-complete / fallback): defer state VNs in decimation",
        "detail": "Added 2026-11-21 (suggested from the per-VN-type oracle counters, lib 2043d20/969fe6c; user-confirmed). "
                  "While the leaf is still consistent with the transmitted codeword, punctured state VNs (cols 0..21) "
                  "are clamped wrong 9-15% of the time vs 1.7-3.2% for normal VNs, i.e. max-|LLR| over-trusts them. "
                  "Variant of Type_First_Decimation_Policy: decimate normal (and IR) VNs first, clamp state VNs only "
                  "in the last step(s) or only above a higher |LLR| threshold (tunable), or rank them with a "
                  "penalty factor on |LLR|. Check first with the oracle trace (CONSISTENT_DECIMATION_WRONG count, "
                  "per-type wrong-clamp rate), then EC-alone FER at 4.0/4.5 dB and the fallback replay. Expected "
                  "ceiling: decimation-wrong is 6-17% of EC-alone errors at 4.5 dB, more at 3.0-4.0 dB.",
    },
    {
        "item": "DEPRIORITIZED 2026-11-21: IR-first decimation (decimation_policy=ir_first, lib 969fe6c; sweep prepared, not submitted)",
        "detail": "User question 2026-11-21: are IR VNs decimated at all? Data (oracle trace, best EC): IR VNs are "
                  "10-12% of all clamps, but max-|LLR| puts them in the last steps; only ~1% of their clamps happen "
                  "while the leaf is still consistent, so they cause almost no wrong decimation. Forced earlier (IR "
                  "first while |LLR| >= 6), they are poorly calibrated: 13% wrong at |LLR| 6-8 vs 3.4% for normal "
                  "VNs. Local check ir_first thr 6 at 4.0 dB: 1.90e-5 vs 1.79e-5 base (no gain). Premise not "
                  "supported; keep sweeps/oracle_ec_irfirst_* (15 rows) only for a higher threshold (16/24) if "
                  "ever needed. IR VNs matter in EXPLORATION instead (32% of splits, 46% on the consistent path).",
    },
    {
        "item": "DONE 2026-11-20 (lib 6477231, swept): NEAR-FUTURE TODO (explore-then-complete) 1: settle BP before decimation",
        "detail": "Added 2026-11-20 (user-confirmed). In explore_complete, a leaf's first decimation step ranks VNs on its "
                  "parent's BP state because the leaf's own last exploration clamp has not been through BP yet, so "
                  "sibling leaves commit the same first set. Add a short settling run (a few BP iterations, tunable) "
                  "on every leaf before the first decimation step; sweep its length. Motivation: oracle trace shows "
                  "72-94% of EC frame errors are the consistent leaf hard-clamping a wrong VN, mostly in step 0-2.",
    },
    {
        "item": "DONE 2026-11-20 (lib 6477231, swept): NEAR-FUTURE TODO (explore-then-complete) 2: smaller / geometric first decimation steps",
        "detail": "Added 2026-11-20 (user-confirmed). Wrong decimation clamps cluster in the first steps (median step "
                  "1-2 of 16, step 0 of 4), and chunks=16 beats chunks=4. Replace the uniform per-step count with a "
                  "schedule that clamps few VNs first and grows (e.g. doubling per step); expose the schedule as a "
                  "Decimation_Policy/config option and sweep it against uniform chunks.",
    },
    {
        "item": "RESULT 2026-11-21: fallback leaf cap (TODO B) -- R7/R8 without retries beat the current R6 + 2 retries on FER AND worst case",
        "detail": "Replay of all aSCED-48 no-codeword failure frames (344 @4.0 dB, 304 @4.5 dB; 3 IR-sign draws; EC stage "
                  "timed per frame, one thread, under 16-process load -- absolute ms approximate). Fallback failures "
                  "(floor = aSCED-48 valid-wrong frames 39/49) and EC ms per fallback frame mean/max: R6+2 retries "
                  "(current) 87/79, 85/430 ms; R6+1 retry 90/79, 78/180; R6+0 112/94, 59/65; R7+0 82/72, 121/134; "
                  "R7+1 76/70, 138/363; R8+0 68/62, 244/270; R8+1 67/62, 264/718; R9+0 54/54, 491/552; R4+0 201/181, "
                  "15/19. Retries only matter at R<=6; with R>=7 retries add worst case for ~no gain.",
    },
    {
        "item": "RESULT 2026-11-21: TODO 7 (belief-matched IR-VN prior LLR_fix) -- no gain in the fallback; small possible gain for EC alone",
        "detail": "Fallback replay (all aSCED-48 failures, 10 sign seeds): random signs 89.4 [83-97] / 75.1 [72-77] "
                  "failures at 4.0/4.5 dB; LLR_fix >= 1 clearly worse, >= 2 catastrophic; LLR_fix <= 0.25 within noise "
                  "for every t_erase; variance not reduced. t_erase <= 1 is still a coin flip (C rows touch punctured "
                  "state VNs, so the IR VN's first messages are ~1e-10). EC alone on its own stored failures: t2_f0.25 "
                  "fixes ~37 / breaks ~18 at 4.0 dB (net est. -15% FER at 4.0, -6% at 4.5 dB, harm on medium frames "
                  "only partly measured). Candidate EC-alone sweep: base vs t2_f0.25 / t2_f0.1.",
    },
    {
        "item": "RESULT 2026-11-21: TODO 4 -- R=8 gives ~0.64x FER at 3-4 dB for 2-3.5x effort; at 4.5 dB 80% of errors are INITIAL_BP_WRONG",
        "detail": "R=8 vs R=6 (same settle 10 + geometric 2x1.5 / geometric 1x2, >=304 FE per point): FER x0.68/0.60/0.64/0.87 "
                  "(settle+geo) and x0.69/0.65/0.64/0.77 (geo 1x2) at 3.0/3.5/4.0/4.5 dB; effort 318/74/16/5.4 vs "
                  "91/23/7.3/4.2 BP it/frame; latency unchanged. Best R8 FER 7.7e-4/9.4e-5/1.23e-5/2.13e-6 = 0.28x "
                  "(4.0 dB) and 0.76x (4.5 dB) of the aSCED-48 paper curve. Remaining errors at 4.5 dB: 80% "
                  "INITIAL_BP_WRONG (EC stops when the initial BP converges -> TODO 6), 14% ML, 6% decimation-wrong; "
                  "at 3.0-3.5 dB ML errors are already 20-22%.",
    },
    {
        "item": "RESULT 2026-11-20: TODO 1+2 -- geometric decimation steps (+ settle) bring EC to parity with aSCED-48 at 4.5 dB",
        "detail": "Sweep RESULTS/oracle_ec_settle_geo (R6, k=1, hard decimation, >=300 FE per point). FER vs uniform c16 "
                  "at 3.0/3.5/4.0 dB: settle 10 0.81/0.76/0.73x, settle 20 0.79/0.65/0.65x; geometric (first,growth) "
                  "(1,2) 0.71/0.61/0.63x at LOWER effort (6.4 vs 8.0 BP it/frame at 4 dB), (1,1.3) 0.70/0.59/0.57x; "
                  "settle10 + geo(2,1.5) 0.65/0.57/0.57x. 4.5 dB: c16 3.68e-6 (1.32x aSCED-48 2.79e-6), geo(1,2) "
                  "2.78e-6 (1.00x), geo(1,1.3) 2.58e-6 (0.92x), settle10+geo(2,1.5) 2.45e-6 (0.88x, EC-only Wilson CI "
                  "0.78-0.98x). Geometric steps nearly remove first-step wrong clamps (80 -> 3-14 at 4 dB) but many "
                  "move to later steps. Remaining 4.5 dB errors: 70% INITIAL_BP_WRONG (EC stops when the initial BP "
                  "converges), 17% decimation-wrong, 13% ML.",
    },
    {
        "item": "NEAR-FUTURE TODO (explore-then-complete) 3: better reliability metric for decimation",
        "detail": "Added 2026-11-20 (user-confirmed). The wrongly clamped VNs have |LLR| ~8-13 and their rank within "
                  "the step's picks is uniform, so max-|LLR| does not separate wrong from right picks. Try metrics "
                  "such as sign stability over the last iterations (no sign flip / monotone |LLR| growth), or "
                  "|LLR| combined with stability, as new Decimation_Policy implementations; compare via the oracle "
                  "trace (first-wrong-step histogram, CONSISTENT_DECIMATION_WRONG share) before FER sweeps.",
    },
    {
        "item": "DONE 2026-11-21 (SLURM 576881, RESULTS/oracle_ec_R8): NEAR-FUTURE TODO (explore-then-complete) 4: more exploration rounds (R=8)",
        "detail": "Added 2026-11-20 (user-confirmed). R=6 clearly beats R=4 at both chunk settings (3.0 dB: 1.8e-3 vs "
                  "3.2e-3 at chunks=16). Extend the sweep to R=8 (256 leaves; effort grows ~4x at low SNR) and "
                  "check whether the gain continues or saturates.",
    },
    {
        "item": "NEAR-FUTURE TODO (hybrid) 5: aSCED-48 with beam-search / guided-decimation fallback when it does not converge",
        "detail": "Added 2026-11-20 (user request). Run aSCED-48 first; only if its sequential ensemble ends without a "
                  "valid codeword, run explore-then-complete (Ziv split + BP-guided decimation, R6/c16) or the "
                  "unsat_checks beam search on the same channel LLRs and output its codeword. Variants: cold start "
                  "from the channel LLRs vs. warm start from aSCED's final BP state. Motivation (cross-test smoke "
                  "at 4.0 dB, ~60 FE per decoder, indicative only): almost all aSCED-48 failures are non-converged "
                  "(most of the rest are ML errors that no decoder can fix), and EC decodes 46/64 = 72% of aSCED-48 "
                  "failures; EC's own weak spot (initial BP converging to a wrong codeword) is covered by running "
                  "aSCED first (13/14 recovered). The fallback fires only on aSCED failures, so the mean "
                  "complexity stays ~aSCED-48's; the FER should approach the run-both combo estimate "
                  "(~1.2e-5 vs 4.0e-5 at 4.0 dB). Confirm with the full shared-sample cross-test (job 576561, "
                  ">=300 FE at 4.0 and 4.5 dB) before implementing; then sweep FER + CPU per frame vs aSCED-48.",
    },
    {
        "item": "INVESTIGATION (open; fallback part replayed 2026-11-21, no gain; EC-alone part open; lib 538f45e, branch feature/ir-prior-reinforcement): NEAR-FUTURE TODO (explore-then-complete) 7: replace the random-sign near-zero IR-VN priors by a small belief-matched LLR_fix after a few erased iterations",
        "detail": "Added 2026-11-21 (user idea; refines part (b) of the 2026-11-19 IR-VN soft-reinforcement TODO). The "
                  "22 punctured IR VNs currently get +-1e-10 with a RANDOM sign, and the fallback replay showed EC is "
                  "very sensitive to that sign: 40-50 of 344 (4.0 dB) and 26-30 of 304 (4.5 dB) triggered frames change "
                  "outcome between sign draws. Proposal: keep the IR priors erased (0 / NEAR_ZERO) for the first "
                  "t_erase iterations (1 or a few, tunable), then set each IR VN's prior to sign(accumulated LLR_total) "
                  "* LLR_fix with a small tunable LLR_fix -- a weak reinforcement instead of a coin flip. Open choices: "
                  "apply to all IR VNs or only above an |LLR_total| threshold; once or re-applied per exploration "
                  "round / leaf; where (initial BP only vs. also after each split). Cheap first test without SLURM: "
                  "replay the stored aSCED-48 failure frames (RESULTS/cross_test) through the fallback with decode_batch "
                  "for a small (t_erase, LLR_fix) grid and compare rescues against the random-sign spread (87 +- ~5 "
                  "failures at 4.0 dB, 75-80 at 4.5 dB); then FER sweep of EC alone and of the fallback. "
                  "STATUS 2026-11-21: t_erase in {0,1,2,3,5} x LLR_fix in {1e-6,0.05,0.1,0.25,0.5,1,2,4} replayed (also "
                  "re-apply per round). Open investigation: (i) later fixing, t_erase 8/16/32 (= end of the 32-iteration "
                  "initial BP, i.e. only for exploration/completion), not tested yet; (ii) EC alone: on its stored "
                  "failures base 146/166 -> t2_f0.1 126/159, t2_f0.25 127/152, t2_f1 129/136 at 4.0/4.5 dB, 0 new "
                  "failures on 2180/2114 stored successes -- consistent -5..-18%, but opposite to the fallback (where "
                  "f1 hurts): needs an EC-alone FER sweep (base vs t2_f0.25 / t2_f1 / t8_f0.25) to settle.",
    },
    {
        "item": "SUBMITTED 2026-11-21 (SLURM 576962, lib cb91710, RESULTS/oracle_ec_keepexp): NEAR-FUTURE TODO (explore-then-complete) 6: keep exploring when the initial BP converges, then ML-select",
        "detail": "Added 2026-11-21 (user request). EC currently stops as soon as its 32-iteration initial BP converges; at "
                  "4.5 dB that is 70% of the remaining errors of the best EC (settle 10 + geometric 2x1.5; "
                  "INITIAL_BP_WRONG 213/305), 40% at 4.0 dB. Register the initial codeword as a candidate (like the "
                  "existing keep-alive registration in exploration rounds) and still run exploration + completion, "
                  "then pick the most likely codeword among all candidates. Cost: full EC effort on every frame "
                  "(initial BP converges on ~98% of frames), so also try a gate, e.g. only continue if the initial "
                  "codeword's channel-LLR discrepancy / number of flipped hard decisions exceeds a threshold. Evidence "
                  "that these frames are recoverable: aSCED-48 decodes 75/78 (4.0 dB) and 125/126 (4.5 dB) of them in "
                  "the cross-test. Less important if the TODO-5 fallback is used (aSCED-48 runs first and covers them).",
    },
    {
        "item": "CONFIRMED 2026-11-21: aSCED-48 and EC are complementary -- an aSCED-48 + EC fallback would be ~4x better than aSCED-48",
        "detail": "Full shared-sample cross-test (SLURM 576561, >=300 FE per decoder and SNR, RESULTS/cross_test/decode*). "
                  "aSCED-48 measured on our simulator: 3.99e-5 @4.0 dB, 2.99e-6 @4.5 dB (paper 4.43e-5 / 2.79e-6). "
                  "aSCED-48 failures: 90/86% no codeword at 4.0/4.5 dB; the rest are mostly valid wrong codewords "
                  "(27/33 ML errors). EC R6c16 decodes 70/73% of aSCED-48 failures; the new best EC (settle 10 + "
                  "geometric 2x1.5, lib 6477231) 80/81%. aSCED-48 decodes 64/79% of EC R6c16 failures, incl. 75/78 "
                  "and 125/126 INITIAL_BP_WRONG frames. Neither decoder ever failed a sampled success frame of the "
                  "other (2100-2800 per point). Estimated FER of the TODO-5 fallback (aSCED-48 first, new best EC "
                  "only when aSCED-48 finds no codeword): ~9.1e-6 @4.0 dB, ~6.8e-7 @4.5 dB (4.4x below aSCED-48); "
                  "run-both-and-ML-select only slightly better (8.3e-6 / 6.1e-7). Floor: ~1/3 of the remaining "
                  "fallback errors are ML errors.",
    },
    {
        "item": "FINDING 2026-11-19/20: oracle trace -- beam-search errors are search failures; pruning score ~random",
        "detail": "Oracle trajectory-survival diagnostic (commit 5e84be4): 79-98% of beam-search frame errors lose the "
                  "trajectory whose clamps match the transmitted codeword at the FIRST full-beam prune; per-prune loss "
                  "hazard ~0.45-0.5 (random halving = 0.5) for channel_llr, also after iterating children "
                  "(prune_timing=after_chunk, commit 97a2dd8). total_llr is worse than random (0.6-0.65); "
                  "unsat_checks is best (0.35-0.42) and gives 2-3x lower FER at lower effort, but its errors are "
                  "almost all undetected valid wrong codewords. Ziv's explore-then-complete (commit c5dd14d) avoids "
                  "pruning entirely and is the best decoder so far (see the current-results waterfall).",
    },
    {
        "item": "TODO (motivation weakened 2026-11-19 by the oracle trace: pruning is ~random already): small randomizer to encourage splitting on more diverse VNs",
        "detail": "Added 2026-11-19, motivated directly by the split-VN collision finding below (~29.6-29.8% of "
                  "split events see a different active path independently pick the exact same VN to split on in "
                  "the same round -- a bigger effect than near-zero ties). Idea: instead of select_split_vns() "
                  "always deterministically picking the strict min-|LLR| eligible VN(s), add a small amount of "
                  "randomization that biases selection toward VNs OTHER paths in the same round haven't already "
                  "chosen, or more simply toward picking among the few lowest-|LLR| VNs (not just the single "
                  "argmin) with some randomized tie-breadth -- the goal is to reduce the ~30% collision rate "
                  "without fully abandoning the min-|LLR| heuristic's quality. Needs: (a) a concrete randomization "
                  "scheme (e.g. sample from the k' smallest-|LLR| eligible VNs with some temperature/epsilon "
                  "parameter, or explicitly track which VNs sibling/peer paths already split on this round and "
                  "penalize re-selecting them) as a new concrete Split_Policy implementation (composes with the "
                  "Split_Policy interface from the policy refactor below); (b) a sweep over whatever randomization "
                  "parameter is introduced, checking its effect on frac_trials_multiple_distinct_frozen and FER at "
                  "the usual operating point, same as the beam_width/score_policy comparisons already run.",
    },
    {
        "item": "KEY FINDING 2026-11-20: at beam_width=16 every variant plateaus at the same FER",
        "detail": "200-FE sweep (SLURM 575488, RESULTS/diversity, sweeps/plot_data/diversity_results.json; num_ad_blocks=2, "
                  "beam_width=16, SNR 2.0-4.0). FER at 3.0 / 4.0 dB: tc=1 (phase3) 0.01236 / 3.64e-4; tc=6 "
                  "channel_llr clamp30 0.01281 / 3.06e-4; tc=6 hard clamp 0.0119 / 4.07e-4; keep-alive 10 rounds "
                  "0.01121 / 3.33e-4. Target_converged, keep-alive rounds (>=10) and clamp strength barely move FER; "
                  "only a larger beam_width did (1000-trial diagnostic, bw=256: 5.7e-5 at 4.0 dB). Adding more "
                  "DISTINCT candidates does not help either: the near-hard clamp raised trials with >1 distinct "
                  "codeword ~1.8x (e.g. 9.1% -> 15.6% at 3 dB) with no FER gain (33% worse at 4 dB). So the bottleneck "
                  "looks like whether the correct codeword's clamp pattern survives pruning, not how many converged "
                  "candidates are collected. Next diagnostic: on each frame error, check whether the true codeword "
                  "was ever among the converged candidates (selection failure) or never found (search failure), and "
                  "whether the decoded word is more likely than the truth (an ML error no decoder could fix).",
    },
    {
        "item": "MEASURED 2026-11-20: clamps are soft -- BP overrides 11-14% of clamps; a 1e6 clamp does not make them hard",
        "detail": "Override diagnostic (tc=6, channel_llr, clamp 30): 29-43% of converged paths contradict at least one "
                  "of their own clamps, 11-14% of all lineage clamps (rising with SNR). With clamp_llr=1e6, still "
                  "9.2% of clamps are overridden, constant across SNR: min-sum is scale-invariant, so a larger "
                  "clamp just produces proportionally larger messages from neighbouring clamped VNs, and conflicting "
                  "clamps are then resolved at that scale. A truly hard clamp would need a decoder change (fixed "
                  "decision for clamped VNs). Not obviously worth it: the near-hard clamp gave more distinct "
                  "candidates but equal or worse FER, which suggests many overrides are BP repairing a wrong clamp "
                  "and converging to the right codeword. Original hypothesis text: "
                  "BP_Decoder::clamp_vn() sets LLR_received[vn] = +/-30 (LLR_CLAMP), and BP_Flooding has no message "
                  "clipping, so LLR_total = +/-30 + sum of check messages can flip sign against the clamp. Every "
                  "pair of beam paths differs in at least one clamped VN (each split pattern is distinct), so two "
                  "frozen paths can only share a codeword if one of them overrode a clamp. The 2026-11-13 diagnostic "
                  "showed most multi-frozen trials are duplicates (e.g. snr=3.0: 34% of trials >1 frozen, only 9.3% "
                  ">1 distinct), which implies clamp overrides are common. That is a direct mechanism for the "
                  "diversity loss: a split explores both values of a VN, BP then 'undoes' one branch and both "
                  "converge to the same codeword. Next: (a) measure it -- count frozen paths whose codeword "
                  "contradicts one of their own lineage clamps; (b) if confirmed, test a truly hard clamp (larger "
                  "LLR_CLAMP, or clamped VNs ignore incoming check messages). Cheaper and more direct than the "
                  "randomizer or beam_width increases.",
    },
    {
        "item": "CONFIRMED 2026-11-18: prune_to_beam_width() demonstrably discards diverse candidates -- cheap fix needed",
        "detail": "Resolved the 'leading untested hypothesis' from 2026-11-13 (prune_to_beam_width() ranks active "
                  "paths by discrepancy_score and keeps only the top beam_width every round; a path that would "
                  "eventually converge to a genuinely different codeword may never survive long enough to get "
                  "there). Instead of instrumenting the prune call's internals directly, ran the existing "
                  "target_converged diagnostic (branch diag/target-converged-check off beam_search@a2c7aec, still "
                  "unmerged) while sweeping beam_width at the same operating point (num_ad_blocks=2/asced-48, "
                  "iters_per_round=5, max_iterations=1000, target_converged=6, warm_start=true, 1000 trials/point):\n"
                  "snr=3.0: bw=16 -> FER=0.01285, frac>1 distinct=9.7%; bw=64 -> FER=0.006948, frac=23.9%; "
                  "bw=256 -> FER=0.003698, frac=40.6%.\n"
                  "snr=4.0: bw=16 -> FER=0.000333, frac=2.5%; bw=64 -> FER=0.0001454, frac=6.5%; "
                  "bw=256 -> FER=5.673e-05, frac=11.1%.\n"
                  "16x beam_width gave ~4.2-4.4x more diversity and 3.5-5.9x better FER at both SNR points -- "
                  "monotonic and large, confirming the mechanism directly (not just plausible). BUT effort scales "
                  "~7.7x for that same 16x beam_width increase (6531->50294 at snr=3.0), so brute-forcing a bigger "
                  "beam_width is not a practical fix by itself -- it only nails down the cause. Next: look for a "
                  "cheaper fix that recovers diversity without paying full beam_width-proportional cost, e.g. the "
                  "hybrid warm/cold split-restart idea below, or a smarter/adaptive pruning criterion (e.g. keep a "
                  "small diversity-reserved slice of the beam for low-discrepancy-but-different candidates instead "
                  "of pure top-k-by-score).",
    },
    {
        "item": "LANDED 2026-11-19: Split_Policy/Score_Policy interfaces, arbitrary-k split, cold-restart bug fix",
        "detail": "Branch feature/split-score-policy-interfaces in channel-code-lib2, off beam_search@a2c7aec, "
                  "commit df09a38, committed+unmerged. Generalized split_path()/split_path_dual()/select_split_vn()"
                  "/select_split_vn_pair()/discrepancy_score() into pluggable Split_Policy and Score_Policy "
                  "interfaces plus a single split_path_k() handling arbitrary k (split_top_k's old {1,2}-only cap "
                  "relaxed to a sanity guard of 0 or >8). New Beam_Search_config fields: split_policy (default "
                  "'min_abs_llr', only value implemented so far) and score_policy (default 'channel_llr', also "
                  "accepts 'total_llr'). Full ctest 12/12 pass; equivalence with the original k=1/k=2 behavior "
                  "verified via the pre-existing exact-value unit tests now running through the new unified path. "
                  "Also fixed the cold-restart (warm_start=false) effort-accounting underflow bug noted above -- "
                  "post-fix avg_effort at warm_start=false (7506/2041 at snr=3.0/4.0) is now the same order of "
                  "magnitude as warm_start=true (6531/1286), not an underflowed garbage value.",
    },
    {
        "item": "LANDED 2026-11-19: keep_alive_after_convergence flag (task 6 / Ziv's keep-splitting idea)",
        "detail": "Commit 508d11a on feature/split-score-policy-interfaces (on top of df09a38), unmerged. New "
                  "Beam_Search_config fields keep_alive_after_convergence (default false) and max_split_rounds "
                  "(must be >0 when the flag is on). Flag on: converged paths stay in the beam (still pruned like "
                  "any path), each new distinct codeword is registered with its score, the target_converged stop is "
                  "replaced by the max_split_rounds round budget, and the lowest-score registered codeword is "
                  "returned. split_path_k resets bp_converged on every sibling so split converged paths actually "
                  "re-run BP. Flag off is unchanged. ctest 12/12 green (re-verified by the orchestrator). Smoke "
                  "test, NOT 200-FE grade (beam_width=16, max_split_rounds=5): snr=3.0 FER 0.01555 at effort 138 "
                  "vs. flag-off tc=6 FER 0.01518 at effort 6549; snr=4.0 FER 4.70e-4 at effort 125 vs. 3.76e-4 at "
                  "effort 1273. Similar FER at 10-47x less effort -- worth a proper 200-FE sweep over "
                  "max_split_rounds. 200-FE SWEEP 2026-11-20 (max_split_rounds 3/5/10/20/40): FER saturates at 10 "
                  "rounds -- 3 dB: 0.0284/0.0145/0.0112/0.0129/0.0123; 4 dB: 1.49e-3/5.12e-4/3.33e-4/3.53e-4/3.58e-4. "
                  "10 rounds matches tc=6 FER at 14-24x less effort below 3.5 dB (e.g. 462 vs 6398 at 3 dB) and fixed "
                  "latency 50, but it also only matches tc=1 (0.01236 / 3.64e-4), which is cheaper at high SNR "
                  "(10 vs 352 at 4 dB) because keep-alive always spends all rounds even when path 0 converges at "
                  "once. Hard clamp with keep-alive: no gain (rounds 20: 4.16e-4 vs 3.53e-4 at 4 dB). Gap: the "
                  "number of registered candidates per trial is not exported yet.",
    },
    {
        "item": "RERUN 2026-11-20 (fixed): total_llr is much worse than channel_llr -- it cannot rank siblings",
        "detail": "Fixed in commit 719d4fb (score skips the whole clamp lineage via a mask). 200-FE result, tc=6, clamp "
                  "30: FER at 3.0 / 4.0 dB = 0.1185 / 0.0410 vs channel_llr 0.0128 / 3.06e-4 (9x / 130x worse); with "
                  "clamp 1e6: 0.0593 / 0.0148. Reason: scoring happens right after a split, before any BP iteration "
                  "(chunk -> split -> score -> prune). Siblings differ only in the just-clamped VN, which total_llr "
                  "now skips, so all siblings get identical scores and pruning keeps an arbitrary subset. total_llr "
                  "only makes sense with the paper's split -> iterate -> score -> prune order (deferred TODO). "
                  "Earlier context: CORRECTION from the Opus code review of df09a38:Total_LLR_Discrepancy_Score only skips the VNs "
                  "clamped by the CURRENT split event, not the path's whole clamp lineage, and at freeze time it "
                  "skips nothing. Lineage-clamped VNs have LLR_total of about +/-30 (LLR_CLAMP) plus check messages, "
                  "so every earlier clamp that goes against the channel sign adds 30+ to the score. That penalty "
                  "dominates the metric and is not what was asked for ('over the non-clamped positions'). The "
                  "numbers below are therefore NOT a valid test of the intended metric; fix (pass the full lineage "
                  "clamps to Score_Policy) and rerun before drawing conclusions. Original (invalid) result: "
                  "Using the new score_policy='total_llr' option (weight disagreement by |LLR_total| instead of "
                  "|channel_llr|, skipping clamped positions), same operating point as always (num_ad_blocks=2, "
                  "beam_width=16, target_converged=6, warm_start=true): snr=3.0 channel_llr FER=0.0125/frac>1 "
                  "distinct=9.3% vs total_llr FER=0.0201/frac=3.7% (1.6x worse FER, diversity dropped); snr=4.0 "
                  "channel_llr FER=0.0003021/frac=2.6% vs total_llr FER=0.003603/frac=1.2% (~12x worse FER). Also "
                  "slightly more effort. Confirms the conceptual concern raised during code review: scoring by the "
                  "decoder's own (circular, depth-dependent) belief instead of fixed channel fidelity hurts both "
                  "diversity and FER. channel_llr (the existing default) stays correct -- don't retest total_llr "
                  "at this operating point.",
    },
    {
        "item": "FINDING 2026-11-19 (caveat added by review): ~30% split-VN collisions; ties near 0 are rare",
        "detail": "CAVEAT from the Opus code review: the collision counter includes SIBLINGS (parent and child of "
                  "the previous split, identical warm state except one clamp). Siblings picking the same next VN "
                  "is the expected tree expansion and yields DISTINCT clamp patterns (00/01/10/11), not redundant "
                  "exploration. So the 30% figure does not by itself show lost diversity; it needs a non-sibling "
                  "breakdown before it can motivate the randomizer TODO. Original text: "
                  "Split-VN tie/collision diagnostic at the usual operating point (channel_llr, warm_start=true): "
                  "the chosen split |LLR| is NOT typically near zero (avg ~9.5-13.0, global min as low as ~1e-9 but "
                  "frac below 1e-6 is 0.0% and frac below 1e-3 is <1%) and exact/near-ties in the min-selection are "
                  "rare (<2% of split events at both SNR 3.0 and 4.0) -- so 'many ties near 0' is NOT a major "
                  "contributor to the diversity collapse. BUT within a single round, ~29.6-29.8% of split events "
                  "see a DIFFERENT active path independently choose the exact same VN to split on. That's a much "
                  "larger effect, and is consistent with warm-started sibling paths converging toward structurally "
                  "similar belief states (their shared live BP message state means the same VN often still looks "
                  "most-uncertain across multiple paths) -- directly supports investigating the hybrid warm/cold "
                  "split-restart idea below as a way to break this collision pattern, not just the pruning fix.",
    },
    {
        "item": "Investigate hybrid warm/cold split-restart: zero only the total LLR of VNs adjacent to the split VN",
        "detail": "Added 2026-11-18 as a small follow-on idea, not yet investigated. Context: warm_start=true "
                  "(share live BP message state across split children) is confirmed correct/best of the two "
                  "extremes tested so far -- cold restart (warm_start=false, full re-init from channel_llr + "
                  "clamp-lineage replay) makes both diversity and FER much worse (see REFUTED warm_start finding "
                  "below), because children then have to re-derive BP convergence from scratch within the same "
                  "iters_per_round budget. But pure warm_start may itself contribute to the same-codeword-attractor "
                  "effect the pruning hypothesis is testing (NEXT PRIORITY item above): a child's belief state is "
                  "almost identical to its parent's except for the one freshly clamped VN, so early discrepancy_score "
                  "after the split may still look very similar between the two complementary children, giving "
                  "prune_to_beam_width() little information to prefer a genuinely different attractor. Proposed "
                  "middle ground: on split, instead of either (a) keeping ALL of the parent's total LLR (pure warm) "
                  "or (b) re-initializing ALL of it from channel_llr (pure cold), zero out (reset to channel_llr only) "
                  "just the total LLR of VNs adjacent to the split VN in the Tanner graph (i.e. sharing a check node "
                  "with it) before resuming BP iterations -- everything else stays warm. This locally perturbs the "
                  "belief state right where the new clamp's influence should propagate from, without paying the full "
                  "cost of re-deriving the whole decoder's convergence from scratch. Worth checking whether this "
                  "increases frac_trials_multiple_distinct_frozen relative to pure warm_start, and at what effort/FER "
                  "cost, using the same diagnostic instrumentation (branch diag/target-converged-check).",
    },
    {
        "item": "Why is independent multi-path convergence so rare? (mechanism check + warm_start test, both done)",
        "detail": "UPDATE 2026-11-13: ran an initial check of whether target_converged is correctly executed -- "
                  "added temporary diagnostic instrumentation (num_frozen_last_trial / distinct-codeword counting, "
                  "branch diag/target-converged-check off beam_search@a2c7aec, unmerged) and ran 4000 trials at "
                  "the flagged operating point (beam_width=16, max_iterations=1000, asced-48 code). Answer: the "
                  "mechanism itself is correctly wired (confirmed by both this run and the existing "
                  "'harvest picks lowest-prune_score' unit test) -- but at this operating point, raising "
                  "target_converged=6 almost never actually reaches 6 frozen paths (average stays near 1.0-1.8, "
                  "vs. target 6) and the handful of 'extra' frozen paths it does find are overwhelmingly DUPLICATES "
                  "of the already-found codeword, not new diverse candidates (only 2.6-9.3% of trials ever freeze "
                  ">1 DISTINCT codeword, vs. 12-34% that freeze >1 path at all). So the ~35-125x extra effort and "
                  "~7-14x extra latency tc=6 pays is mostly spent waiting for additional convergences that rarely "
                  "materialize and rarely help when they do -- NOT a broken no-op, but a path-diversity bottleneck. "
                  "TESTED AND REFUTED: the warm_start=true hypothesis (shared live BP state suppressing diversity). "
                  "Rerunning the same diagnostic with warm_start=false made diversity WORSE, not better (frac >1 "
                  "distinct codeword dropped from 9.3%->0.8% at SNR=3.0 and 2.6%->0.4% at SNR=4.0), and collapsed "
                  "overall FER by 16-58x, because cold-restarted children simply converge far less often at all "
                  "within the same iters_per_round budget. warm_start=true (the existing default) is confirmed "
                  "correct and ruled out as the bottleneck -- see the pruning TODO above for the current leading "
                  "hypothesis. For context: the existing sequential/mpg=16 ensemble decoder (no beam/split/prune "
                  "at all) reaches FER=4.377e-5 at SNR=4.0, essentially matching the asced-48 reference (4.434e-5), "
                  "which is the bar beam search still needs to clear.",
    },
    {
        "item": "DONE 2026-11-24 (CCSDS(256,128) EC alone: SLURM 576963; CCSDS(128,64) EC alone: 577092; R8 + TODO 6 gate on both: 580264, RESULTS/ccsds_combo): TODO: investigate CCSDS(128,64) and CCSDS(256,128) codes as additional benchmarks",
        "detail": "RESULT 2026-11-24 (580264, all >=300 FE): R8 + gate is 1.6-3.8x below the R6 EC-alone curves. (256,128): 6.5e-3 / 5.3e-4 at 2.5 / 3.0 dB (c16 SPA, 4583 / 1113 BP it/frame), 2.0e-5 / 2.3e-7 at 3.5 / 4.0 dB (settle10+geo MSA, 136 / 13 it). (128,64): 2.2e-3 at 3.0 dB (c16 SPA + deg), 2.5e-4 / 1.6e-5 / 5.8e-7 at 3.5 / 4.0 / 4.5 dB (settle10+geo MSA, 583 / 127 / 21 it); gap to ML 17-24x (was 28-54x). Degree norm inconsistent (within +-30%; only VN degrees 3 and 5) -> not part of the CCSDS recommendation. Open: aSCED-31 baseline on (128,64). Added 2026-11-19, confirmed by user. 2026-11-21: 20 rows = {R6 settle10+geo2x1.5 SPA, same MSA 0.75, geo 1x2 SPA, c16 SPA} x 2.0-4.0 dB, >=300 FE; baselines on disk (RESULTS/fig_4_random_cw, main checkout): aSCED31 0.19/0.044/6.6e-3/5.5e-4 at 2.0-3.5 dB; EC smoke 3.5 dB 8.5e-5 (103 FE, ~6.5x below aSCED31). Evaluate the beam-search decoder (and its "
                  "planned extensions -- split/score policy interfaces, Ziv's architecture below, 5G-IR-VN ideas "
                  "below) on CCSDS-standardized LDPC codes, as a benchmark distinct from the asced-48/5G IR-VN code "
                  "family used throughout this investigation so far. Scope confirmed by user: start with "
                  "CCSDS(128,64) and CCSDS(256,128), whose parity-check matrices are already present in the repo "
                  "(locate them before building any new sweep infrastructure).",
    },
    {
        "item": "LANDED 2026-11-20 (commit c5dd14d, swept): Ziv's explore-then-complete (BP-guided-decimation list decoding) architecture",
        "detail": "Added 2026-11-19, confirmed by user, not yet started. Pipeline: (1) run an initial fixed BP "
                  "budget (e.g. 32 iterations); stop if converged. (2) If not converged, run a fixed number of "
                  "UNPRUNED min-|LLR| split rounds (exploration phase) -- this is where the keep-alive flag (see "
                  "the 'keep converged paths splitting' item above/below, design confirmed by user 2026-11-19: "
                  "paths still compete for beam_width pruning, but a registered estimate is added to the candidate/"
                  "ML list regardless of later pruning; run_chunk() keeps running on them; dedupe re-registration "
                  "of the same codeword) matters: converging mid-exploration must not stop a path from continuing "
                  "to split. (3) Each resulting path then enters a completion phase doing belief-propagation-guided "
                  "decimation over its remaining unclamped VNs, in `chunks` steps -- each step hard-clamps the "
                  "most-reliable (highest |LLR|) `(n - num_clamped_from_exploration) / chunks` still-unclamped VNs "
                  "by their current sign, then runs more BP. (4) Any path reaching a valid codeword joins the final "
                  "candidate list. (5) If none do, return to right after the exploration phase and split one more "
                  "round (doubling the path count), then repeat the completion phase. Open tunables to expose: "
                  "initial-BP budget, exploration round count (sets branching factor via split_top_k), decimation "
                  "`chunks`, and a cap on doubling retries. Depends on the split/score Policy interfaces and the "
                  "keep-alive flag (both in progress as of 2026-11-19, branch feature/split-score-policy-interfaces) "
                  "and should be built as a composable combination of those pieces, not a parallel implementation.",
    },
    {
        "item": "TODO: 5G IR-VN-specific split policy and soft-reinforcement ideas",
        "detail": "Added 2026-11-19, confirmed by user, not yet started. (a) Check whether splitting on the MOST-"
                  "reliable (max-|LLR|) IR VNs -- rather than the existing default min-|LLR| policy -- helps "
                  "specifically for IR VNs; implement as a new concrete Split_Policy (e.g. "
                  "Max_Abs_LLR_Split_Policy) and a VN-type-dependent dispatcher that applies it only to IR VNs "
                  "while other VN types keep the default min-|LLR| policy, composing with the Split_Policy "
                  "interface (branch feature/split-score-policy-interfaces). (b) Soft-reinforcement idea: after the "
                  "first CN-update round, any IR VN whose |LLR_total| exceeds a threshold gets a small additional "
                  "fixed LLR nudge (sign-matched to its current belief), as if it were extra weak side-information "
                  "-- not a hard clamp. The nudge magnitude (LLR_assign) and the threshold are both free parameters "
                  "to tune via a sweep; needs its own config fields and a sweep script once implemented.",
    },
]

# ---- Current results (2026-11-20): explore-then-complete vs. beam search ----
# Sources: oracle sweeps (all run with the current feature-branch build,
# oracle_trace on; cpu = wall_seconds x num_threads). Baselines: fresh NMSA-32
# (BP) and the asced-48 TCOM paper curve (user-designated baselines), plus the
# sequential/mpg=16 ensemble from Phase 3.
import math


def _load(name):
    path = PLOT_DATA / name
    return json.load(open(path)) if path.exists() else {}


oracle_ec = _load("oracle_ec_results.json")
oracle_pt = _load("oracle_prune_timing_results.json")
oracle_sg = _load("oracle_ec_settle_geo_results.json")


def _oracle_pts(rows):
    return [[r["snr"], r["fer"], r["errors"], r["wall_seconds"] * r.get("num_threads", 32)]
            for r in sorted(rows, key=lambda r: r["snr"])]


CURRENT_SPEC = [
    # (source, tag, name, group, visible)
    (oracle_sg, "ec_R6_s10_geo_f2_g1.5", "explore-complete R=6 · settle 10 + geometric 2×1.5 (new)",
     "Explore-then-complete", True),
    (oracle_sg, "ec_R6_geo_f1_g2", "explore-complete R=6 · geometric 1×2 (new)", "Explore-then-complete", True),
    (oracle_ec, "ec_R6_c16", "explore-complete R=6 · 16 equal decim. steps", "Explore-then-complete", True),
    (oracle_sg, "ec_R6_geo_f1_g1.3", "explore-complete R=6 · geometric 1×1.3 (new)", "Explore-then-complete", False),
    (oracle_sg, "ec_R6_geo_f2_g1.5", "explore-complete R=6 · geometric 2×1.5 (new)", "Explore-then-complete", False),
    (oracle_sg, "ec_R6_c16_s20", "explore-complete R=6 · 16 steps + settle 20 (new)", "Explore-then-complete", False),
    (oracle_sg, "ec_R6_c16_s10", "explore-complete R=6 · 16 steps + settle 10 (new)", "Explore-then-complete", False),
    (oracle_sg, "ec_R6_c16_s5", "explore-complete R=6 · 16 steps + settle 5 (new)", "Explore-then-complete", False),
    (oracle_ec, "ec_R4_c4", "explore-complete R=4 · 4 decim. steps", "Explore-then-complete", False),
    (oracle_ec, "ec_R6_c4", "explore-complete R=6 · 4 decim. steps (new)", "Explore-then-complete", False),
    (oracle_ec, "ec_R4_c16", "explore-complete R=4 · 16 decim. steps (new)", "Explore-then-complete", False),
    (oracle_ec, "ac_unsat_bw64", "beam bw=64 · prune after chunk · unsat_checks (new)", "Beam search", True),
    (oracle_ec, "ac_unsat_bw16", "beam bw=16 · prune after chunk · unsat_checks (new)", "Beam search", False),
    (oracle_ec, "bw16", "beam bw=16 · prune at split · channel_llr", "Beam search", True),
    (oracle_ec, "bw64", "beam bw=64 · prune at split · channel_llr", "Beam search", False),
    (oracle_pt, "ac_chllr_bw16", "beam bw=16 · prune after chunk · channel_llr (new)", "Beam search", False),
    (oracle_pt, "ac_chllr_bw64", "beam bw=64 · prune after chunk · channel_llr (new)", "Beam search", False),
    (oracle_pt, "ac_totllr_bw16", "beam bw=16 · prune after chunk · total_llr (new)", "Beam search", False),
    (oracle_pt, "ac_totllr_bw64", "beam bw=64 · prune after chunk · total_llr (new)", "Beam search", False),
]
current_curves = []
for src, tag, name, group, vis in CURRENT_SPEC:
    if tag in src:
        current_curves.append({"name": name, "group": group, "visible": vis, "pts": _oracle_pts(src[tag]),
                               "effort": [[r["snr"], r.get("average_beam_search_effort"),
                                           r.get("average_beam_search_latency")] for r in
                                          sorted(src[tag], key=lambda r: r["snr"])]})
_by_name = {c["name"]: c for c in curves}
current_curves.append({"name": "BP: NMSA-32", "group": "Baseline", "visible": True,
                       "pts": _by_name["NMSA-32 (fresh)"]["pts"]})
current_curves.append({"name": "sequential ensemble mpg=16 · tc=6", "group": "Baseline", "visible": True,
                       "pts": _by_name["sequential mpg=16 tc=6 (new)"]["pts"]})
current_curves.append({"name": "sequential ensemble mpg=16 · tc=1", "group": "Baseline", "visible": False,
                       "pts": _by_name["sequential mpg=16 tc=1 (new)"]["pts"]})

CROSS_DIRS = {"ec_R6_c16": "decode", "best_ec": "decode_ec_s10_geo_f2_g1.5"}
cross_test = []
_fb_pts = []
for _key, _sub in CROSS_DIRS.items():
    _p = REPO_ROOT / "RESULTS" / "cross_test" / _sub / "summary.json"
    if not _p.exists():
        continue
    for _sm in json.load(open(_p)):
        if _sm["A"] != "asced48_tc6" and _key == "best_ec":
            continue
        _af = _sm["a_failures"]
        _row = {"a": _sm["A"], "b": "ec_R6_s10_geo_f2_g1.5" if _key == "best_ec" else _sm["B"], "snr": _sm["snr"],
                "a_errors": _af["n"], "a_trials": _sm["a_trials_total"],
                "a_no_codeword": _af["a_no_codeword"], "a_valid_wrong": _af["a_valid_wrong"],
                "a_ml": _af["a_ml_error"], "b_fixes": _af["b_correct"], "combo_fail": _af["combo_fail"],
                "a_success_sample": _sm["a_success_sample"]["n"],
                "b_fail_on_success_sample": _sm["a_success_sample"]["b_fail_valid_wrong"]
                                            + _sm["a_success_sample"]["b_fail_no_codeword"],
                "b_oracle_class_on_a_failures": _sm.get("b_oracle_class_on_a_failures")}
        cross_test.append(_row)
        if _key == "best_ec" and _sm["A"] == "asced48_tc6":
            # Fallback = aSCED-48, then best EC only if aSCED-48 returns no codeword. Every aSCED-48 failure was
            # replayed, so the fallback's error count over the same trials is exact (not sampled):
            _fb_err = _af["n"] - _sm["only_a_fails"]["a_no_codeword"]
            _fb_pts.append([_sm["snr"], _fb_err / _sm["a_trials_total"], _fb_err, 0.0])
if _fb_pts:
    current_curves.insert(0, {"name": "fallback: aSCED-48 → best explore-complete (shared-sample estimate)",
                              "group": "Fallback estimate", "visible": True, "pts": sorted(_fb_pts)})

ASCED48 = phase2["beam_search_ir_vn_zc11_r4n132"]["reference"]["pts"]


def _wilson(k, n):
    p, z = k / n, 1.96
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def _asced_at(snr):
    for x, y in ASCED48:
        if abs(x - snr) < 1e-9:
            return y
    return None


current_table = []
for c in current_curves:
    if not c["visible"]:
        continue
    eff = {e[0]: e for e in c.get("effort", [])}
    for snr, fer, err, cpu in c["pts"]:
        if snr < 3.5:
            continue
        frames = err / fer if fer > 0 else 0
        lo, hi = _wilson(err, frames) if frames else (0, 0)
        ref = _asced_at(snr)
        current_table.append({
            "name": c["name"], "snr": snr, "fer": fer, "errors": err,
            "fer_lo": lo, "fer_hi": hi,
            "ratio_asced48": fer / ref if ref else None,
            "ratio_lo": lo / ref if ref else None, "ratio_hi": hi / ref if ref else None,
            "cpu_ms": 1000 * cpu * fer / err if err and cpu > 0 else None,
            "effort": eff.get(snr, [None, None, None])[1], "latency": eff.get(snr, [None, None, None])[2],
        })

current_setting = {
    "xlabel": "Eb/N0 [dB]", "xlog": False, "ylabel": "FER",
    "curves": current_curves, "reference": None,
    "special_baseline": {"name": "aSCED-48 (TCOM paper)", "pts": ASCED48},
    "operating_points": [4.0, 4.5],
}

out = {
    "main_setting_key": "beam_search_ir_vn_zc11_r4n132",
    "open_todos": open_todos,
    "main_setting": main_setting,
    "current_setting": current_setting,
    "current_table": current_table,
    "cross_test": cross_test,
    "num_ad_blocks_sweep": nab_sweep,
    "mpg_timing_table": mpg_table,
    "quadsplit_bars": {"operating_point_snr": OP_SNR, "bars": quad_bars},
    "known_issues": {
        "num_ad_blocks_7_8_9": "RESOLVED 2026-11-13: two separate bugs caused this. (1) "
            "GF2::Vector_::slice() heap-buffer-overflow on certain unaligned bit ranges, hit via "
            "PCM_based_Encoder::preprocess()'s T_inv = H_ALT.slice(...).inverse(); fixed and merged "
            "(channel-code-lib2 MR !3). (2) a thread_local TrialContext stale-sizing hazard in "
            "Simulation_Env::simulate_errors() -- construct-once-per-OS-thread semantics let a later, "
            "differently-sized Simulation_Env silently reuse a stale buffer from an earlier one on the "
            "same OpenMP worker thread, producing a second, non-deterministic crash signature even "
            "after fix (1); fixed and merged (MR !4). Both independently re-verified end-to-end (full "
            "ctest suite + 5/5 clean vs. 3/3 crash negative-control reruns) before merging into "
            "beam_search. num_ad_blocks 1-10 are now all present in the sweep below.",
        "mpg_sequential_snr4_rerun": "RESOLVED 2026-11-11: original SNR=4.0dB points for both "
            "target_num_converged values fell short of the 200-FE policy (193, 122) due to the "
            "sequential script's own transmission cap (max_transmissions=2e6). Reran both with "
            "ASCED_MAX_TRANSMISSIONS=6e6 (SLURM jobs 562854/562855); tc=1 now has 326 FE, tc=6 "
            "now has 280 FE (both >=200). Updated FER: tc=1 6.055e-5 (was 6.03e-5, ~unchanged), "
            "tc=6 4.377e-5 (was 3.79e-5) -- tc=6 now lands within ~1.3x of the asced-48 TCOM "
            "reference (4.434e-5) at this SNR.",
    },
}

out_path = PLOT_DATA / "plotting_style_data.json"
with open(out_path, "w") as f:
    json.dump(out, f, indent=2)
print(f"Wrote {out_path}")
print(f"Main setting: {len(curves)} curves ({sum(1 for c in curves if c['visible'])} visible)")
print(f"num_ad_blocks present: {nab_present}, missing: {nab_sweep['missing_x_values']}")
print("quad-split bars:", json.dumps(quad_bars, indent=2))
