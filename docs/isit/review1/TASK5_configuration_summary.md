# TASK 5 — Configuration / reproducibility summary (ISIT beam-search BP)

Read-only audit, 2026-12-23. Repo paths are relative to the `beam_search` worktree.
Sources: `docs/isit/ISIT_HANDOFF_beam_search.md` (= "handoff"), `docs/isit/figures/FIGURES.md`,
`docs/isit/tables/TABLES.md`, `docs/isit/BETHE_PRIOR_CHECK.md`, result JSON `readback`/`config` keys, runners in `sweeps/`,
lib `channel-code-lib2` @06e3651 (`src/Decoder/Ensemble/Beam_Search/Beam_Search_Decoder.cpp` = "BSD.cpp").
No manuscript .tex is in the repo; the manuscript text is taken from the handoff. Figure numbering follows the manuscript
(handoff Fig. 3a/b = Fig. 5/6, handoff Fig. 4 = Fig. 3, handoff Fig. 5 = Fig. 4).
Tags: **M** = must state in the manuscript, **R** = repository only.

## 1. Headline BSD configuration (5G (132,66), BSD-256)

Evidence: `RESULTS/isit_revision/beam/raw/snr3/B256__shard0.json` `readback`; asserted in `sweeps/isit_rev_beam_run.py` `build_config` (l. ~100–115).

| Parameter | Value (JSON key) | Tag | Reason |
|---|---|---|---|
| CN update | NMSA, scale 0.75, offset 0 (`cn_update_type` msa, `ms_scale` 0.75, `ms_offset` 0); c2v = 0.75·sign·min | M | defines the BP kernel |
| Schedule | flooding (`scheduling_type`); per iteration all CN, then all VN, then hard decision, then syndrome | M | Bethe score depends on the message state |
| Early stop | syndrome check after every iteration (`early_stopping` true) | M | sets effort and latency |
| Root | `beam_initial_iters` 0, so the root is one I = 5 chunk from λ (v2c = λ, c2v = 0) | M | otherwise readers assume a long root BP |
| I_round | 5 (`iters_per_round`) | M | core parameter |
| T (latency / per-path budget) | 155 = 31 chunks; chunk = min(5, T − used) (BSD.cpp l. 1436); `iteration_count` is inherited, so per-path count = latency | M | core parameter |
| d_max | not a parameter; implied by T: (155 − 5)/5 = 30 split rounds | M (as derived) | avoid implying a separate cap |
| W0 / W / peak B | `first_prune_width` 128 / `beam_width` 64; peak = 2·W0 = 256 | M | defines "B" |
| Split | `split_policy` max_unsat, `split_top_k` 1; ties → smallest abs(LLR_total) → index (Split_Policy.h l. 159) | M (rule), R (tie-break) | tie-break is an implementation detail |
| Assignment | prior replaced: `LLR_received[vn] = ±30` (`clamp_llr` 30; BP_Decoder.h l. 227), not added to λ | M | ±30 "soft clamp" can be overridden by BP |
| Inheritance on split | `warm_start` true: children copy v2c, c2v, LLR_total, prior (earlier clamps), codeword, iteration count (BP_Decoder.cpp l. 296–312); parent reused as the u = 0 child | M | defines "message inheritance" |
| First child half-iteration | first CN update uses the parent's v2c; the new prior enters at the first VN update | R | follows from flooding order |
| Prune score S1 | `prune_score` linear, weights `bethe_msg:1;pm_ch:2` (α = 2), `prune_score_stages` all | M | core parameter |
| Bethe term | −(Σ log Z_c + Σ log Z_v − Σ log Z_vc) on scaled min-sum messages (BSD.cpp l. 1107, 1120) | M | not SPA messages |
| Bethe VN prior | λ_j at free VNs; λ_j + (±30) at assigned VNs (BSD.cpp l. 1067, 1078) | M | matches footnote "L^BP_j + λ_j"; decision-equivalent to the L^BP-only form (BETHE_PRIOR_CHECK: 1 discordant frame in 3.26e7) |
| Scoring state | post-chunk state after complete flooding iterations: c2v from the last CN step, v2c recomputed from it | M (one clause) | "scored after I_round iterations" |
| pm_ch | Σ softplus(−(1−2u)·λ_j) over assignments (BSD.cpp l. 754); a punctured VN costs ln 2 | M | definition of the path metric |
| Prune timing | `prune_timing` after_chunk: deferred until after the children's chunk; prune only if paths > limit; limit W0 before the first prune, W after (BSD.cpp l. 1154–1260) | M | defines W0/W semantics |
| Freeze | converged paths leave the beam (frozen) and are scored by D | M | |
| Stop: accept | D ≤ β·L_c, β = 5, L_c = 4R·Eb/N0 (`accept_max_discrepancy` 19.952623 at 3 dB; 25.118864 at 4 dB) (BSD.cpp l. 888) | M | |
| Stop: K | `stop_extra_rounds` 5 rounds after the first freeze | M | |
| Stop: M | `target_converged` 64, `target_converged_distinct` true | M | |
| Root converges | the frame is output without any D test (paths empty → break, BSD.cpp l. 1571) | M | otherwise readers assume the D test always runs |
| BEST rule (output) | frozen: min D (`score_policy` unsat_checks = unsat·2^k + D, Score_Policy.h l. 100–107; BSD.cpp l. 1803). No codeword: fewest unsatisfied checks, ties by D (BSD.cpp l. 1808), **not S1** | M (codeword), R (fallback; FER-neutral) | |
| Effort | Σ per-path BP iterations (deltas); scoring cost reported separately (115.83 vs 120.88 incl. scoring at 3 dB) | M | Table II definition |
| Channel / frames | BPSK-AWGN, random codewords, punctured LLR ±1e-10 with random sign (`sweeps/isit_transfer_common.py`) | R | standard |
| Seeds / streams | MASTER_SEED 20261215, role "revision" (ROLE_ID 5) | R | |
| Lib | 06e3651 (feature/isit-transfer-noms; NOMS overlay on 38c9c66 = .venv-isit) | R | |

Worst case: effort 16,635 = 5·(511 + 22·128), peak 256 (R).

## 2. Per-figure / per-table configurations and exceptions

| Item | Decoder | Configuration (differences from §1) | Evidence | Tag |
|---|---|---|---|---|
| Fig. 1 | #unsat / S1 / qbeam / genie vs peak B 32…2048 | W = W0 for small B (S1 B32 = 16/16, B64 = 32/32); genie = `prune_genie` 1 (transmitted path ranked first) | REVISION_RESULTS §3, §10 l. 260 | M (W = W0 at small B) |
| Fig. 1 | #unsat B128–2048, qbeam B128/256/2048, S1 B128, genie B128 | ran at T = 1000, plotted as T = 155 (no frame passed latency 155; P0 replay check, job 611384); S1 B32/B64 were rerun at T 155 because 21/18 and 6/1 error frames exceeded 155 | REVISION_RESULTS §3; `make_isit_figure_data.py` l. 412/431 (comment only, no assert) | R (state "T = 155") |
| Fig. 2 | NMSA-155 | NMSA 0.75 flooding, early stop, cap 155; all-zero codeword; counter corrected (cap+1 quirk) | lib b673d77 (.venv-qb) | M (cap), R (counter) |
| Fig. 2 | AED-11 | TCOM reference, external | — | M (cite) |
| Fig. 2 | aSCED-48 / aSCED-384 | 5-it. NMSA gate (output if converged), else ensemble from scratch on the same λ. Rows from `Codes/TCOM_aSCED/5G_zc=11/max_rank_5G_zc=11.npz` (cols 66–109 deleted); 48 = blocks 0–1 split [2,4,6,8] (Δ 2,2,2,2,3); 384 = blocks 0–3 split [5] (Δ 5,6); all 2^Δ offsets; members NMSA 0.75, ≤ 32 it., early stop, full parallel; ML (max correlation) among converged members, else among all. Effort = gate + Σ members (non-converged = 32) | `sweeps/isit_gasced5_run.py`, lib e756c3e, jobs 617182 / 617183 / 617756 | M (gate, member cap, selection), R (row file) |
| Fig. 2 | Ye et al. (as-is) | W = W0 = 128, T 155, split min_abs_sum_llr, prune qbeam after chunk, stop at first codeword (`target_converged` 1, accept −1, K 0), `clamp_llr` 1e6 (a prior BP can override: 9.2% of clamps overridden) | `RESULTS/isit_extension/raw/0001–0006` (0007/0008 at 2.0 dB) | M |
| Fig. 2 | BSD-64 / BSD-256 | BSD-64 = W/W0 32/32; BSD-256 = §1 | `isit_rev_beam_run.py` variants | M |
| Fig. 2 | OSD-4 | exact OSD-w, MRB ordering, min correlation discrepancy; 132-bit transmitted code, G_tx rank 66; all-zero codeword; "genie" initial best-D gives identical decisions | `sweeps/osd/osd.cpp`, job 594005, seeds 1003–1008 | M (order, transmitted code) |
| Fig. 2 | union (if shown) | aSCED-48 ungated iff beam BP effort > 200 | lib 6fbc291; 2.0/2.5 dB with the old counter | R |
| Table I | ablation rows v01–v12 | one change vs v00 except: v09 tc1 = accept −1, target 1, distinct 0, K 0; v10 tc8 = accept −1, target 8, K 0; v03 split_time (peak 128, text only); v04 = rank by #unsat with D tie-break | `sweeps/isit_abl_manifest.csv`; seeds 2026121030 / 2026121040 | M (tc1/tc8 change 3 parameters) |
| Table II | effort statistics | BSD-256 §1; effort with and without scoring | B256 shards above | M (definition) |
| Fig. 3 | split rounds | 2.80 dB, 1e6 frames, §1 config | `RESULTS/isit_rounds`, job 609099, seed 2026121429 | R |
| Fig. 4 | (180,60) Z_c = 6 | B 32/64/128/256/512/1024 = W/W0 16/16, 32/32, 64/64, 64/128, 128/256, 256/512; M = 64 throughout; β·L_c at the code's own R; references NMSA-32, AED (32 it., 6 shifts), aSCED Δ 1/2/3/6 ungated (external). (78,60) text only: stop-rule limited, never reaches the first prune for B ≥ 256 | `sweeps/isit_zc6_task_runner.py`, lib 38c9c66, jobs 609034/609133 | M (W for B512/1024, ungated refs) |
| Fig. 5/6 | BSD-256 (5G parameters) | §1 unchanged; accept at each code's R | `RESULTS/budget_cap/0014–0018`, `0023–0026` (lib 2961076, job 601610); `isit_extension/raw/0013/0014`; (128,64) 2.0 dB = `isit_revision/ccsds/beam/0001` (seed 2026121720, 325 FE / 4606 frames) | M |
| Fig. 5/6 | BSD-256* / BSD-128* retuned | α = 1; scale 0.675 (128,64) / 0.65 (256,128), also used for the root; β 5 / 7.5; T 130 / 125 (26 / 25 chunks); BSD-128* = W0 = W = 64. Selected on a validation stream: min geometric-mean FE ratio subject to effort ≤ transferred at every SNR | `RESULTS/isit_transfer/curves/raw/...`, `docs/isit/transfer_study/selection.json`, lib 06e3651 | M (all retuned values, validation split) |
| Fig. 5/6 | BSD-2048 | W0 1024, W 64, T 155; 2.0 dB dropped (OOM) | `isit_revision/ccsds/b2048_t155/0002–0005`, job 617177 | M (W) |
| Fig. 5/6 | EC (S1) | see §3 | `sweeps/isit_ec256_run.py`, lib 38c9c66 | M |
| Fig. 5/6 | NMSA-155, OSD-4/ML | NMSA as in Fig. 2 (all-zero codeword); OSD-4 for (256,128) built with -DOSD_W=4 | `RESULTS/isit_osd256` | M (order) |
| Fig. 6 | aSCED-31 (256,128) | ungated, external | — | M |

## 3. EC (explore-then-complete) configuration

| Parameter | Value | Tag |
|---|---|---|
| BP | NMSA 0.75 flooding (asserted, `isit_ec256_run.py` l. 54), I = 5 per round, clamp 30 | M |
| Initial BP | ≤ 32 it. (`ec_initial_iters`); converged in ≤ 8 it. → output directly (`ec_initial_gate` 8) | M |
| Gate semantics | converged in 9–32 it. → explore from the channel LLRs, initial word kept as a candidate; not converged → explore from the root's 32-it. state (BSD.cpp l. 2517–2737) | M |
| Exploration | 10 rounds (`ec_explore_rounds`); split max_unsat on every path; keep-alive registration of codewords; prune to 128 by S1 (α 2) if > 128 | M |
| Completion | per leaf: settle 10 it., then geometric hard decimation (first step 2, growth 1.5, 5 it./step, max_abs_llr, 16 chunks) | M |
| Retries | ≤ 2, each one more **unpruned** exploration round from the saved leaves; retries/trial 0.144 / 0.021 / 1.6e-3 / 5.3e-5 / 6.8e-7 at 2.0–4.0 dB | M |
| Output | min D among candidates; else best leaf by #unsat | M |
| Budget | no T; lineage cap 32 + 12·5 + 10 + steps·5 | M |
| Peak paths | `peak_active_paths_max` = 1024 at every SNR (`RESULTS/isit_ec256/raw/*/result.json`) | M |

## 4. Mismatches (manuscript text per handoff vs what ran)

| # | Manuscript / doc says | What ran | Evidence | Severity |
|---|---|---|---|---|
| 1 | EC uses "MSA" (handoff l. 300, l. 408; FIGURES l. 300; runner header l. 7 "ec_R8_sg_msa_gi8") | NMSA scale 0.75 | `sweeps/isit_ec256_run.py` l. 54 assert; `RESULTS/isit_ec256/README.md` | fix text |
| 2 | EC "≤ 256 leaves" / "peak 256 decoders" (handoff l. 300; EC README) | retries are unpruned, so the peak is 1024 at all SNRs | `peak_active_paths_max` = 1024 in `RESULTS/isit_ec256/raw/*/result.json` | fix text, or state "peak 256 except retries (≤ 0.15 / trial)" |
| 3 | EC "gate 8" (reads like the 5-it. aSCED gate) | initial BP runs to 32 it.; convergence in ≤ 8 it. → direct output; 9–32 it. → explored with the initial word kept as a candidate (fraction explored after convergence 0.25 / 0.17 / 0.066 / 0.013 / 0.0013 at 2.0–4.0 dB) | BSD.cpp l. 2517–2737; manifest `ec_initial_iters` 32, `ec_initial_gate` 8 | clarify |
| 4 | BEST = best path "by S" (if the manuscript says so) | no-codeword fallback = fewest unsatisfied checks, D tie-break; codewords = min D | BSD.cpp l. 1586, 1803, 1808 | FER-neutral; wording only |
| 5 | aSCED "counts a non-converged member as 33" (handoff l. 138) | the fixed counter counts 32 | lib e756c3e; `isit_gasced5_run.py` | stale doc; check the manuscript caption |
| 6 | Ye et al. "hard clamp" (handoff l. 85) | a ±1e6 prior that BP can override (9.2% of clamps overridden) | `isit_extension/raw/0003` `clamp_llr` 1e6; handoff J3 | wording |
| 7 | CCSDS factor ranges differ between docs: handoff l. 276 "9–350×" vs FIGURES l. 340 "4.4–350×"; Ye/B256 handoff l. 85 "2.6–7.6×" vs FIGURES l. 232 "2.6–7.2×" | — | the two docs | reconcile against the final .dat |
| 8 | Fig. 1 points labelled T = 155 | several ran at T = 1000 (equivalent: no frame used > 155, checked by replay) | REVISION_RESULTS §3, §10 l. 260; result.json has no latency field | add a footnote or keep in repo |
| 9 | Table I "one change per row" (if claimed) | tc1 and tc8 each change 3 parameters | `sweeps/isit_abl_manifest.csv` v09/v10 | state in caption |
| 10 | Retuned BSD-128* listed | repo `fig_ccsds*.tex` plots only ded256; `figccsds*_ded128.dat` exists; retuned efforts are BP-only; the 5G-parameter curve uses different frames than the paired retuned runs | `docs/isit/figures/`, `RESULTS/isit_transfer/curves/raw/` | check the figure matches the text |
| 11 | Bethe prior footnote "L^BP_j + λ_j" | consistent: λ_j ± 30 at assigned VNs | BSD.cpp l. 1067/1078 | no mismatch |

## 5. Provenance (repository only)

| Data | Lib commit | Note |
|---|---|---|
| BSD headline, Table II, transfer/retuned | 06e3651 | exact, recorded in result JSON |
| Fig. 1a #unsat; S1 / genie B128 | d691277 | beam_fpw / prune_scores |
| Fig. 1a qbeam; NMSA-155 | b673d77 (.venv-qb) | NMSA counter corrected in the runner |
| Ablation, extension, revision CCSDS beam, B2048 | "feature/isit-ablation off @2961076, .venv-isit" | **no exact commit recorded**; isit_zc6 README says .venv-isit = 38c9c66 |
| aSCED gated | e756c3e | |
| Union | 6fbc291 | 2.0/2.5 dB with the old counter |
| CCSDS ccsds_S1 | 2b0c7a3 | |
| EC, Z_c 6 | 38c9c66 | |
