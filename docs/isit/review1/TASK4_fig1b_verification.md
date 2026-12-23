# TASK4 (review1): verification of Fig. 1(b), error classes per prune score + genie bar

Scope: 5G (132,66), Eb/N0 = 3.0 dB, B = 256 (W 64, W0 128), T = 155, same-noise ablation (seed 2026121030).
Analysis only: no lib edits, no sbatch, nothing in RESULTS/ changed. One local 8-thread rerun of the genie row with
traces kept (outputs in a scratch directory, see §1.5).

Scripts (this directory):
- `scripts/task4_fig1b_check.py`: aggregate counters of the 7 ablation bars, bounds, and the per-frame traces of
  existing runs of the same decoder. Output `scripts/task4_fig1b_check.json`.
- `scripts/task4_genie_trace_run.py`: local rerun of ablation row 23 (v11_genie, 3 dB) on 8 threads that keeps
  `oracle_trace.json`. `scripts/task4_genie_trace_analyze.py` classifies that trace and writes
  `scripts/task4_genie_trace_local.json`.

Sources:
- Fig. 1(b) bars: `RESULTS/isit_ablation/raw/{0005,0007,0008,0006,0009,0001,0023}_*_snr3/result.json` (jobs 607703 and
  609032). These rows have only aggregate counters: `sweeps/budgetcap_task_runner.py` l. 99-100 deletes
  `oracle_trace.json` after every run, although the lib had saved all 444 genie error records
  (`num_error_records_saved` 444, `error_records_truncated` false).
- Lib: channel-code-lib2 `feature/isit-ablation` @38c9c66 (result.json `lib` field: "off feature/beam-cap
  @2961076"; job dates 12-11 fall between 38c9c66 (12-10) and the next commit (12-15)). I read the worktree
  `/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation` (now @06e3651). `git diff 38c9c66 06e3651` is
  empty for `src/.../Beam_Search/` and `include/.../Beam_Search/`, so the line numbers below are those of the
  code that produced the results.
  `H` = `include/channel_coding_lib/Decoder/Ensemble/Beam_Search/Beam_Search_Decoder.h`,
  `C` = `src/Decoder/Ensemble/Beam_Search/Beam_Search_Decoder.cpp`.

---

## 1. Genie bar: counts, definitions, and whether "premature termination" is the right label

### 1.1 Counts (verified, `0023_H_v11_genie_..._snr3/result.json` → `oracle`)

| quantity | value |
|---|---|
| frames / FE / FER | 1,484,718 / **444** / 2.990e-4 |
| `outcome_counts` | ML_ERROR **295**, SURVIVED_NOT_FOUND **149**, PRUNED 0, FOUND_NOT_SELECTED 0 |
| `survived_not_found_subcause_counts` | alive_at_convergence_stop **113**, frozen_wrong **36**, max_iter **0**, other 0 |
| `loss_cause_counts.error` | none 232, max_iter_or_termination 162 (= 113 SNF + 49 ML), frozen_wrong 50 (= 36 SNF + 14 ML), prune 0 |
| `consistent_prunes_faced` / `_lost` | 3336 / 0 (the genie never loses the consistent path) |
| latency (`latency_dist`) | max **110** < T = 155; `frames_at_budget` error 0, success 0 |

All counts in the task statement are confirmed. **34 % = 149/444 = 33.6 %**, i.e. alive-at-stop **plus** frozen-wrong.
It is not 113/444 (25.5 %). The handoff (§6.1 "stop rule 149 FE (1.0e-4)") and FIGURES.md (Fig. 1b, "not found
(stop)" = SURVIVED_NOT_FOUND) put both sub-causes into the stop-rule bar.

### 1.2 Exact definitions (lib code)

**Consistent path** (`C` 1973-1983, `oracle_is_consistent`): an active path all of whose split clamps (lineage
decisions) equal the transmitted codeword on the clamped VNs. It says nothing about the unclamped positions, where
BP may still converge to other values. Each split creates exactly one consistent child of a consistent parent, so at
most one consistent path exists (`max_consistent_paths_seen` = 1 in the genie row).

**Genie** (`C` 1219-1222 in `prune_stage`): with `prune_genie`, every consistent path gets score `-inf` before the
prune, so it is always kept. The remaining W-1 slots are ranked by S1.

**Outcome of an error frame**, `oracle_finish_trial` (`C` 2015-2066), evaluated in this order:
1. `ML_ERROR` (`C` 2051-2052; enum `H` 992): the output satisfies H x = 0 **and** corr(output) >= corr(transmitted),
   with corr = Σ_i (1-2x_i)·L_ch,i over all n = 154 positions (punctured LLR = 0) (`C` 2033-2045). This is the
   same as D(output) <= D(transmitted). So yes: the decoded codeword is **at least as likely** as the transmitted
   one (ties count as ML_ERROR), and an ML decoder would also fail on this frame. This test runs **before** any
   loss cause is checked: a frame whose consistent path was pruned, froze wrong, or was alive at the stop is still
   ML_ERROR if the output beats the transmitted word. In the genie row these are 232 (no loss) + 49 (alive at
   stop) + 14 (frozen wrong) = 295.
2. `FOUND_NOT_SELECTED`: the transmitted codeword froze on some path but was not output. 0 everywhere.
3. `PRUNED` (`C` 2055): loss cause = prune (`C` 1282-1294: the prune stage cut the last consistent path before
   the transmitted codeword was found). 0 for the genie.
4. Otherwise `SURVIVED_NOT_FOUND` (SNF; `C` 2057-2066), with a sub-cause taken from the loss cause:
   - **`frozen_wrong`** (loss cause set at `C` 1508-1512, enum `H` 1057): right after a chunk, `freeze_converged()`
     froze the consistent path because its BP had converged (syndrome satisfied), and the codeword it converged to
     is **not** the transmitted one. The frame is not ML_ERROR, so that codeword is also **less likely** than the
     transmitted one: the output is the min-D frozen codeword, and if the wrong word had been more likely the
     frame would be ML_ERROR. Frozen paths are never split again (`C` 1506, "never revisited"), so after this event
     only an *inconsistent* path can still produce the transmitted word.
   - **`alive_at_convergence_stop`** (`C` 2024-2031, enum `H` 1063): when decode() ended, the transmitted word had
     not been found, the consistent path had been neither pruned nor frozen (`cons_alive_at_end` > 0), and the loop
     had stopped because `convergence_stop` was set. That flag is set at `C` 1524-1529 by **any** of three
     esD5K5 conditions, which the counter does not tell apart:
     (a) `converged_count() >= target_converged` (64 *distinct* frozen codewords, `H` 1323);
     (b) `accept_hit`: some path froze to a codeword with channel discrepancy D <= 5·L_c = 19.95 (`C` 886-888);
     (c) `stop_extra_rounds`: K = 5 rounds after the first freeze of the trial.
   - **`max_iter`**: the consistent path was alive when the budget T ran out (`C` 1430, 1590-1591). This branch
     applies only if `convergence_stop` is false; if both hold, the frame counts as alive_at_convergence_stop.
     **0** in the genie row, and no frame of the row reached T at all (max latency 110).
   - `other`: 0.

### 1.3 Is "premature termination" correct for the 113? For the 36?

- **113 alive_at_convergence_stop.** The label is correct in the narrow sense: the stop rule ended the search while
  the consistent path was still running. None of them is budget exhaustion (max_iter = 0, max latency 110 < 155),
  and the M = 64-distinct condition never fires (§1.4). Two caveats:
  (i) "premature" suggests that continuing would have found the transmitted word, but nothing guarantees that: the
  consistent path could still have frozen to a wrong codeword or run into T. The 113 frames are therefore an
  **upper bound** on what a laxer stop rule can recover.
  (ii) The same-noise ablation shows that the bound is nearly reached (S1, not the genie): v10_stop_tc8 (no K, no
  accept; stop at 8 distinct codewords or T) on the same seed removes the alive-at-stop class completely
  (41 → 0 FE). Its other classes stay at the same rate per frame: ML 2.00e-4 → 2.03e-4, PRUNED 2.30e-4 → 2.29e-4,
  frozen_wrong 2.1e-5 → 2.1e-5. FER drops 5.00e-4 → 4.53e-4, i.e. by 0.47e-4 ≈ the alive-at-stop share
  (0.49e-4), at 26× the effort. Almost every alive-at-stop error is thus recoverable by more search, so
  "premature termination" is a fair name for this class.
- **36 frozen_wrong.** This is **not** a termination effect. On the consistent branch, BP converged to a wrong,
  less likely codeword, and frozen paths are never split again. Under the tc8 rule above this class does not shrink
  (18 → 19 FE for S1, same rate per frame). Suggested names: "consistent path converged to a wrong codeword" or
  "BP on the correct branch converged to a wrong (non-ML) codeword", i.e. a BP failure inside the correct branch.
  It can be grouped with neither ML-type (the output is less likely than the transmitted word) nor stop-rule. In
  the traces the consistent path's wrong freeze is almost always the trial's **first** freeze (38/43 genie B128,
  28/28 S1 B256), and it is that freeze which then starts the K = 5 countdown.

### 1.4 Stop-cause breakdown of the alive-at-stop frames (per-frame traces)

The aggregate counters cannot separate (a)/(b)/(c). The per-frame record can: freeze events carry
`round` = loop round − 1, and the stop breaks before the split, so `num_rounds` = final loop round − 1. Hence K
fired iff `num_rounds` = first-freeze round + 5. A stop before that with < 64 freezes can only be accept. Checked on
every record: `iterations_used` = 5·(num_rounds+1). Where a frame stopped at first-freeze + 5 and also had a new
freeze in that round, accept may have fired at the same time, but K alone would have stopped it.

| run (same decoder, T-equivalent to 155: no frame past latency 155) | alive-at-stop FE | K = 5 rounds after 1st freeze | of which also a new freeze in the stop round | accept D <= 5 L_c (before K) | 64 distinct | budget T |
|---|---|---|---|---|---|---|
| **genie B 256, local rerun** (§1.5) | 99 | 95 (96 %) | 37 | 4 (4 %) | 0 | 0 |
| genie (all prunes) B 128, [PS] 0029, 437 FE | 143 | 139 (97 %) | 91 | 4 (3 %) | 0 | 0 |
| S1 B 256, [PS] 0005, 432 FE | 43 | 35 (81 %) | 16 | 8 (19 %) | 0 | 0 |
| #unsat B 256, [FPW] 0005, 422 FE | 10 | 8 | 3 | 2 | 0 | 0 |
| qbeam B 256, [QB] 0005, 441 FE | 16 | 14 | 10 | 2 | 0 | 0 |

So the "premature termination" under the genie is almost entirely the **K = 5 extra-rounds rule**. The accept
threshold plays a minor role (it fires before K in 3 % of the genie B 128 frames). The 64-distinct target and
the budget T = 155 play no role at all.

### 1.5 Local genie B 256 rerun with traces (same row, 8 threads)

`scripts/task4_genie_trace_run.py` ran ablation row 23 (same lib/venv/runner/seed, T 155, target 300 FE) on 8
threads and kept the trace. Threads 0-7 draw the same frame streams as threads 0-7 of job 609032, so these frames
are a prefix-subset of the original run's frames, not the same 444 FE.

Result (`runs/task4_genie/0023_.../result.json` + `oracle_trace.json` in the session scratchpad, not in RESULTS/;
classification in `scripts/task4_genie_trace_local.json`): **317 FE / 1,081,169 frames, FER 2.93e-4** (original
2.99e-4, 444 FE: consistent). Max latency 110, 0 frames at the budget. Wall 295 s × 8 threads = 0.66 core-h
(2.19 core-ms/frame; the login node is about 1.6× faster per core than the cluster job's 3.58).

| class | local rerun (317 FE) | original job 609032 (444 FE) |
|---|---|---|
| ML-type (output at least as likely as the transmitted word) | 197 (62 %) | 295 (66 %) |
| consistent path alive at the stop | 99 (31 %) | 113 (25 %) |
| — stopped by the K = 5 rule (37 also had a new freeze in the stop round) | 95 | n/a (no trace) |
| — stopped by accept D ≤ 5 L_c before K | 4 | n/a |
| — 64 distinct / budget T | 0 / 0 | – / 0 |
| consistent path converged (froze) to a wrong, less likely codeword | 21 (7 %) | 36 (8 %) |
| — that freeze was the trial's first freeze | 17 of 21 | n/a |
| — transmitted word later found by an inconsistent path | 0 of 21 | n/a |

Every output in every class is a codeword. Among the ML-type frames, 31 also had the consistent path alive at
the stop (25 K-rule, 6 accept). Those count as ML-type, correctly. The alive-at-stop share (31 % vs 25 %) differs
by about 1.7σ between the two frame sets: Poisson noise.

For the paper, the original job's counts (113 / 36 / 295 of 444) remain the plotted numbers. The rerun
establishes the **mechanism**: about 96 % of the genie's alive-at-stop errors are cut off by the K = 5 rule, about
4 % by the accept threshold, and none by T or the 64-codeword target.

### 1.6 What the 4.0 dB genie sentence should say

The handoff's "At 4.0 dB the genie's errors are mostly stop-rule (189 of 311)" uses the same lumping
(`0024_..._snr4`: SNF 189 = alive_at_convergence_stop **108** + frozen_wrong **81**; ML 122; max latency 100,
max_iter 0). Correct split: 35 % (108/311) alive at the stop, 26 % (81/311) consistent path frozen wrong, 39 %
ML-type.

---

## 2. First-vs-later prune split for the non-genie bars

### 2.1 What the figure plots

`make_isit_figure_data.py` fig1(), `decomp()` aggregate fallback: first = PRUNED × F1/L, later = PRUNED × (1 − F1/L),
with L = `loss_cause_counts.error.prune` (error frames whose consistent path was lost at a prune) and F1 =
`prune_stats.prune_loss_first_stage.error` (the subset lost at the trial's first prune that actually pruned, flag
`loss_at_first_prune`, `C` 1294). Column `exact` = 0 for every bar. The approximation is needed because ML_ERROR
takes precedence over PRUNED: L − PRUNED = M_p error frames lost the consistent path at a prune but are
classified ML-type, and the counters do not say whether those losses were first or later.

### 2.2 Can exact counts be recovered from existing results? Not for the plotted (same-noise) bars.

- The ablation rows have no per-frame data: `oracle_trace.json` was deleted (`budgetcap_task_runner.py` l. 99-100).
  No dump or npz exists for them. `loss_round_hist`, `rank_at_prune_loss` and `prune_loss_by_vn_type` are not
  broken down by outcome, so they cannot tell the M_p frames apart either.
- **Exact counts exist for the same decoder on independent noise** for 3 of the 6 scores: `RESULTS/prune_scores/0005`
  (S1), `beam_fpw/0005` (#unsat) and `prune_qbeam/0005` (qbeam), all W 64 / W0 128 / esD5K5 at 3.0 dB, T 1000 with
  max latency 145/105/105 (≤ 155, so equivalent to T 155). The figure script's own exact rule (first prune =
  first round with num_candidates > W0) reproduces the lib's `prune_loss_first_stage` exactly in all four traced
  runs I checked (130/130, 212/212, 249/249, 0/0).

| trace run (FE) | PRUNED first | PRUNED later | later / PRUNED | ML with prune loss (first / later) |
|---|---|---|---|---|
| S1 B 256, [PS] 0005 (432) | 122 | 58 | 0.32 | 21 (8 / 13) |
| #unsat B 256, [FPW] 0005 (422) | 204 | 66 | 0.24 | 15 (8 / 7) |
| qbeam B 256, [QB] 0005 (441) | 239 | 86 | 0.26 | 14 (10 / 4) |

  The ablation's later-share intervals (below) contain these values: S1 [0.23, 0.34], #unsat [0.17, 0.24], qbeam
  [0.22, 0.28]. There are no traces for channel LLR, SCL PM or Bethe at B 256.

### 2.3 Rigorous bounds from the aggregate counters (exact, no model)

Let P = PRUNED, L = prune losses among error frames, F1 = first-stage prune losses among error frames,
M_p = L − P >= 0 (these frames are all ML_ERROR, since FOUND_NOT_SELECTED = 0 and SNF cannot carry a prune loss).
Then PRUNED-first = F1 − (number of M_p frames lost at the first prune), so

  **first ∈ [max(0, F1 − M_p), min(F1, P)]**, **later = P − first ∈ [P − min(F1, P), P − max(0, F1 − M_p)]**.

Both ends are reachable for every bar (all M_p frames lost at the first prune, or all lost later), so these bounds
are tight given the counters. The ML, SNF (alive / frozen-wrong) and PRUNED totals are exact.

| bar | FE | ML | SNF alive / frozen-wrong | PRUNED | L | F1 | M_p | first: bounds (plotted) | later: bounds (plotted) | first ×1e-4 | later ×1e-4 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| #unsat | 435 | 99 | 15 / 13 | 308 | 331 | 257 | 23 | [234, 257] (239.1) | [51, 74] (68.9) | [4.17, 4.58] | [0.91, 1.32] |
| channel LLR | 427 | 66 | 13 / 8 | 340 | 354 | 290 | 14 | [276, 290] (278.5) | [50, 64] (61.5) | [6.30, 6.62] | [1.14, 1.46] |
| SCL PM | 437 | 68 | 10 / 8 | 351 | 369 | 327 | 18 | [309, 327] (311.0) | [24, 42] (40.0) | [7.08, 7.49] | [0.55, 0.96] |
| qbeam | 449 | 94 | 13 / 14 | 328 | 347 | 256 | 19 | [237, 256] (242.0) | [72, 91] (86.0) | [4.34, 4.68] | [1.32, 1.67] |
| Bethe | 427 | 143 | 22 / 14 | 248 | 274 | 218 | 26 | [192, 218] (197.3) | [30, 56] (50.7) | [2.71, 3.08] | [0.42, 0.79] |
| S1 | 420 | 168 | 41 / 18 | 193 | 213 | 148 | 20 | [128, 148] (134.1) | [45, 65] (58.9) | [1.52, 1.76] | [0.54, 0.77] |
| genie | 444 | 295 | 113 / 36 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

(×1e-4 = FER contribution = count × FER/FE.) The uncertainty is at most 26 frames per bar (≤ 0.37e-4 in FER).
Every claim in the text survives at either end of the bounds. Example: "S1 cuts pruning losses 2–3× vs every
other score": total PRUNED is exact (S1 2.30e-4 vs 3.50–8.04e-4). For the plotted split, the traces (2.2) suggest
the M_p frames lean towards *later* prunes for S1 (13 of 21), so the S1 first-prune segment is probably closer to
the upper end (≈ 140) than the plotted 134. The plotted values are within the bounds in every case.

Side note: the channel-LLR row has 150 error frames that ran to the budget T = 155 (`frames_at_budget.error` 150;
SCL PM 7, all others 0). All of them are PRUNED (max_iter sub-cause 0): the correct path had already been cut and
no codeword froze. Their class is therefore unaffected.

**An exact alternative partition from the existing counters** (no rerun needed): give prune loss precedence over
ML-type. Then first = F1, later = L − F1, ML-type = ML − M_p, SNF unchanged; this sums to FE. For S1: 148 / 65 /
148 / 59. The cost is that the ML-type segment becomes "ML-type without a prune loss", which is smaller (S1 1.76e-4
instead of 2.00e-4) and no longer directly the "≈ OSD-4" quantity.

### 2.4 Cost of an exact rerun (if wanted)

Rerun the six non-genie rows (and optionally the genie) with the same seed and 32 threads, with
`oracle_trace.json` kept (a wrapper as in `scripts/task4_genie_trace_run.py`; the lib and runner are unchanged).
The per-thread frame streams are identical, so the frames match the plotted runs up to the run-length tail. Measured
cost per frame from the ablation provenance (wall_seconds × 32 / trials):

| bar | core-ms/frame | frames for 200 FE | core-h @200 FE | core-h at the plotted size (orig.) |
|---|---|---|---|---|
| #unsat | 4.07 | 2.6e5 | 0.29 | 0.64 |
| channel LLR | 4.35 | 2.1e5 | 0.25 | 0.53 |
| SCL PM | 5.55 | 2.0e5 | 0.31 | 0.67 |
| qbeam | 4.30 | 2.4e5 | 0.29 | 0.65 |
| Bethe | 5.11 | 3.3e5 | 0.47 | 1.01 |
| S1 | 4.03 | 4.0e5 | 0.45 | 0.94 |
| genie | 3.58 | 6.7e5 | 0.66 | 1.48 |
| **sum, six scores** | | | **2.1** | **4.4** (+1.5 genie = 5.9) |

That is about 6 core-h (cluster speed), or about 3 min wall per row as a 32-core array task. The login node was
about 1.6× faster per core in §1.5. On it, the three untraced scores (LLR, SCL PM, Bethe) at plotted size would
take about 1.4 core-h ≈ 10–11 min on 8 threads, and all six about 2.7 core-h ≈ 21 min. In my judgement
this is not needed: the bounds already support every statement, and the traced runs confirm the plotted split.

---

## 3. Recommended manuscript wording

1. Replace "Even with the genie, premature termination accounts for 34 % of the FEs" with, e.g.:
   "Even with the genie, 25 % of the FEs occur because the stopping rule ends the search while the path
   consistent with the transmitted codeword is still active, almost always through the K = 5 extra-round rule
   (≈ 96 % of them); in another 8 %, BP on the consistent path converges to a wrong, less likely
   codeword. The remaining 66 % are ML-type." (113 / 36 / 295 of 444.)
   If one number is wanted: "a third (34 %) of the genie's errors are not ML-type: 25 % are stopped early, 8 % are
   wrong BP convergences on the consistent path."
2. Fig. 1(b) legend/caption: split the "not found (stop)" segment into "stopped while the consistent path was
   alive" and "consistent path converged to a wrong codeword", or rename the segment "consistent path survived, not
   found" and state in the caption that it includes wrong convergences of the consistent path (genie 36 of 149,
   S1 18 of 59). The data (`n_snf`) would need the sub-cause columns; `survived_not_found_subcause_counts` is in
   every result.json.
3. Caption, ML-type: "the decoded codeword is at least as likely as the transmitted one (so an ML decoder also
   errs)". This is already essentially the wording; "at least as" matches the `>=` in the code.
4. Caption or footnote on the first/later split: "The split between the first and later prunes is estimated from
   aggregate counters; for S1, 128–148 of the 193 pruned frames were lost at the first prune." (The intervals
   are 14–26 frames wide per bar and contain the plotted values.) Alternatively switch to the exact prune-first
   precedence of §2.3.
5. Caption: "A consistent path agrees with the transmitted codeword on all decided (split) bits" (not "the
   transmitted path"). The genie "keeps the consistent path at each prune".
6. Handoff/FIGURES text: "Genie: stop rule 149 FE (1.0e-4)" → "SNF 149 = alive at stop 113 (0.76e-4) +
   frozen wrong 36 (0.24e-4)"; and at 4.0 dB "189 of 311" → "108 alive at stop + 81 frozen wrong". "Meeting point:
   genie errors = ML-type + stop-rule" → "ML-type + stop-rule + wrong convergence of the consistent path".
