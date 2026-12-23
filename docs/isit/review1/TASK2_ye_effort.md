# Task 2: Ye et al. effort curve in Fig. 2 (5G (132,66)): verification

Date 2026-12-23. Scope: `fig5g_ye.dat` (Fig. 2 = `figures/fig_5g.tex`, curve "Ye et al. [ye_qbeam]"). No new runs, no
lib changes, nothing committed.

## Verdict

The existing Ye effort column is correct and complete at all six Fig. 2 points (2.0 to 4.5 dB, 311 to 466 FE, T 155,
0 frames at the budget). It counts BP iterations over every path, including children pruned later, and counts the root
once. The counter is the beam's `run_chunk` counter, which the off-by-one fix 387bed1 did not touch. The Ye runs
predate that fix, but the fix changes only `BP_*::decode()`, which the beam never calls. Under D3 the Ye score (qbeam)
adds no scoring units, so the plotted effort is BP iterations only and there is one curve (no dashed variant). The
curve is now in the effort panel. No new runs or replays are needed.

| Eb/N0 (dB) | 2.0 | 2.5 | 3.0 | 3.5 | 4.0 | 4.5 |
|---|---|---|---|---|---|---|
| Ye FER (FE) | 3.63e-2 (396) | 9.96e-3 (422) | 2.25e-3 (422) | 4.08e-4 (466) | 6.38e-5 (403) | 8.06e-6 (311) |
| Ye effort, BP it./frame (plotted) | 296.8 | 94.55 | 26.56 | 9.198 | 4.945 | 3.684 |
| qbeam-scored cand./frame (not added) | 19.64 | 5.19 | 0.92 | 0.14 | 0.016 | 0.0014 |
| FER Ye / BSD-256 | 2.56 | 3.48 | 5.06 | 6.51 | 6.31 | 7.25 |
| effort Ye / BSD-256 (incl. scoring) | 0.303 | 0.248 | 0.220 | 0.307 | 0.621 | 0.934 |
| upper bound on final-round share of Ye effort (see 5c) | 34% | 38% | 42% | 39% | 23% | 9% |

Ye et al. needs less effort than BSD-256 at every SNR because it stops at the first codeword (tc1), while BSD keeps
exploring (esD5K5). Even so, its FER is 2.6 to 7.3 times higher.

## Trace

`data/fig5g_ye.dat` <- `make_isit_figure_data.py` `fig2()` Ye section (`ext_runs("isit_extension")`, variant
`ye_asis`; `beam_point()`: `effort = average_beam_search_effort`, `scored = scored_candidates_{post,pre}_sum / trials`)
<- `RESULTS/isit_extension/raw/0001..0006_H_ye_asis_bw128_fpw128_min_abs_sum_llr_after_chunk_qbeam_tc1_K0_all_c1000000_T155_snr*/result.json`
(job isit_ext 607704 [1-6], logs `sweeps/logs/isit_ext_607704_{1..6}.out`) <- `sweeps/isit_array.sbatch` ->
`sweeps/isit_task_runner.py` -> `budgetcap_task_runner.py` (T = 155) -> `beamrules_task_runner.py` (split rule) ->
`noir_task_runner.make_config` (NMSA 0.75 flooding, I = 5, warm start, 32 threads, per-row seed 20261211xx)
<- manifest `sweeps/isit_ext_manifest.csv` rows 1-6 (`generate_isit_manifests.py` l. 110) <- lib
channel-code-lib2 **38c9c66** (feature/isit-ablation = 2961076 + `sweeps/isit_ablation_lib.patch`; the patch is
identical to `git diff 2961076 38c9c66`). The `.venv-isit` .so was built 12-10 19:18 from the isit-ablation
worktree, before the commit at 21:40, with the same source; md5 7ec9fab9c94a6c9000303ccf72653521.
`result.json` `lib` records "feature/isit-ablation (off feature/beam-cap @2961076)".

Counters (lib @38c9c66; `BSD` = `src/Decoder/Ensemble/Beam_Search/Beam_Search_Decoder.cpp`):
- The root is created once (`BSD:1405-1411`, `init_decode`, which sets `iteration_count = 0` at `BP_Flooding.cpp:174`).
- Per-round loop `BSD:1430`. For every active path, the counter adds the iteration delta actually executed
  (`BSD:1457-1499`, accumulated at `BSD:1497` into `total_effort_this_trial`). Under qbeam/Ye the chunk runs one
  iteration at a time (`BSD:1462-1491`); this is bit-identical BP.
- The delta is accumulated before `prune_stage()` (`BSD:1602`), so children pruned after their chunk keep their
  iterations.
- Trial total: `BSD:1842` (`cumulative_beam_search_effort`). Per-frame average: `BSD:2935` -> `average_beam_search_effort`.
- `BP_Flooding::run_chunk` (`BP_Flooding.cpp:204-245`) increments once per executed iteration (`:228`), counting
  from 0, so there is no off-by-one. The 387bed1 off-by-one was in `decode()` (`:117`/`:144`), which the beam does
  not use. 387bed1 is not an ancestor of 38c9c66 and changes no `run_chunk`.
- The beam libraries used for BSD-256 (06e3651) also lack the fix, with the same `run_chunk` counter. The revision
  verified that 06e3651 + 387bed1 gives a bit-identical beam (REVISION_RESULTS §2). So Ye and BSD are counted
  identically.
- Warm start: children copy the parent's `iteration_count` (`BP_Decoder.cpp:303`, `warm_seed_from` via
  `BSD:649`). The parent's past iterations are therefore not re-counted in a child's delta.

## Items 1-5

1. **Counter.** The runs predate 387bed1, but the counter is unaffected because only `run_chunk` is used. Lib
   38c9c66, as above.
2. **All paths, including later-pruned ones.** Yes, by construction (accumulated before the prune) and confirmed by a
   lib-independent bracket. The bracket uses a different counter, `round_reached`/`latency_dist` (both agree
   exactly), plus the NMSA-155 histogram (bp155 job 607679) for the root's iterations:
   `root + 5·Σ_r N_r·min(2^{r+1},256) − 4·N_split ≤ effort ≤ root + 5·Σ_r N_r·min(2^{r+1},256)`.
   The lower bound allows the final-round converging path to stop after 1 iteration.

   | Eb/N0 | 2.0 | 2.5 | 3.0 | 3.5 | 4.0 | 4.5 |
   |---|---|---|---|---|---|---|
   | lib effort | 296.79 | 94.55 | 26.56 | 9.198 | 4.945 | 3.684 |
   | bracket | [295.6, 298.7] | [93.7, 96.2] | [26.1, 27.7] | [9.01, 9.88] | [4.89, 5.26] | [3.67, 3.79] |
   | if pruned children were dropped | ~217 | ~74 | ~23 | n/a | n/a | n/a |

   At 3.5 dB and above, too few frames reach the 256-candidate rounds for the "dropped" row to discriminate.

3. **Root counted once.** Yes. A second root count would add the mean root length (4.9 / 4.8 / 4.5 / 4.2 / 3.8 /
   3.4 it.), which is larger than the bracket width at every SNR. The root lasts 5 it.
   (`beam_initial_iters = 0` -> `iters_per_round = 5`; the oracle records 5). P(root converges) matches BP-5 on
   independent noise: 0.2151 vs 0.2208 at 2.0 dB, and 0.96945 vs 0.96948 at 4.5 dB.
4. **Scoring.** Convention (D3; REQUEST item 6; Table I note): +1 unit per S0/S2 evaluation (simulation names
   Bethe-only and S1). Every other score's evaluation cost is neglected. Ye et al. prune with
   S_Ye = −(1/I_r) Σ_{unmasked j} |Σ_{t in round} λ_j^tot(t)| (`BSD:1139-1150`, feature 26, lower = better). This is
   minus the sum over unmasked VNs of |round-mean of λ^tot|, the same as Ye et al.'s Alg. 3 l. 27. Its cost is one
   running sum of the posteriors per VN and iteration plus one pass over n at the prune, which is less than a BP
   iteration. Its cost is therefore **neglected**: the plotted effort is BP iterations only, the same convention as
   the Table I qbeam row. For transparency, the `scored` column of `fig5g_ye.dat` holds the qbeam-scored candidates
   per frame. Adding them, as if they were S2 units, would give 316.4 / 99.7 / 27.5 / 9.34 / 4.96 / 3.685. That
   would change no conclusion.
5. **Configuration as run vs as documented.** The as-run configuration matches the FIGURES.md row: plain H, split
   `min_abs_sum_llr` (|Σ_t λ^tot| over the path's last round; root: its 5 it.; all 154 VNs including the 22
   punctured state VNs eligible), prune qbeam after the chunk at every prune, W = W0 = 128 (peak 256, first prune at
   256 candidates), tc1 (stop at the first converged path), clamp ±1e6, NMSA 0.75 flooding, I = 5 it./round,
   T = 155 (≤ 30 split rounds; observed max latency 75 to 115, i.e. ≤ 22 rounds), warm start, ≥ 311 FE.
   Discrepancies, none affecting the plotted numbers:
   a. Handoff §2(i) quotes "2.6–7.6×" with ratios 2.6/3.5/5.1/5.6/6.8/7.6. These are pre-revision BSD-256 points.
      Current data: **2.56/3.48/5.06/6.51/6.31/7.25**. FIGURES.md has 2.6/3.5/5.1/6.5/6.3/7.2 and handoff §7 has
      2.6–7.2; 7.25 rounds to 7.3, which is a rounding detail.
   b. "As-is" means Ye's algorithm, not their parameters. The paper uses initial iters 30–40, iters/round 20–30,
      max rounds 10–20 and widths 8–64 for qLDPC. We use 5 / 5, T = 155 and W = 128, which is our budget at the same
      peak 256. FIGURES.md does not state I = 5 or the root length for the Ye row.
   c. Round scheduling. Ye's Alg. 3 (l. 14–18) runs the children one after another in score order and returns at the
      first valid word. Our implementation runs the whole round in parallel and tests the stop rule after the round,
      the same as BSD, so all ≤ 256 children of the final round are counted. A sequential implementation would save
      at most the final round's work. The table above gives an upper bound on that share (34–42% at 2.0–3.5 dB, 9%
      at 4.5 dB). A sequential implementation therefore needs at least 195 / 59 / 15 / 5.6 / 3.8 / 3.3 it./frame.
      The FER is unchanged except for the tie case in d.
   d. If several children converge in the same final round, our implementation outputs the first in path order
      (the unsat-score tie gives `BSD:1795-1803`). Ye outputs the first in score order. Frames with several distinct
      codewords: 1.7% / 0.5% / 0.1% / 0.02% / 0 / 0, so the effect is negligible.
   e. Masking is a hard clamp (prior ±1e6) instead of removing the VN with a syndrome flip (Alg. 2). For min-sum
      these are equivalent except for checks whose only unmasked neighbour is the target. The BP is NMSA 0.75 (ours)
      instead of their min-sum. With no codeword by T we output the best active path, a detected error (same FER as
      Ye's "Failure").
   f. Provenance. `lib` in `result.json` names the branch, not the commit: the code is 38c9c66, built before the
      commit; see Trace.

## Figure change

`fig_5g.tex` effort panel: added `\isitplotf{isit ye}{x=ebn0, y=effort}{fig5g_ye}`, in the Ye FER style (brown,
dotted, stars), as the other reference curves do. There is no dashed variant, because BP-only equals "incl. scoring"
for Ye. The note box now reads "beams: solid = BP it. + scored cand. / dashed = BP it. only; Ye et al.: BP it.". A
third box line hid the aSCED-384 curve, so the note stays at two lines. `make_isit_figure_data.py` (Ye section only):
added a comment, a second note line and an informational `scored` column. The regenerated data changed only
`fig5g_ye.dat` and the `manifest.json` note. The preview `preview_5g.png` was checked: all six Ye effort points lie
below both beams and above NMSA-155, and no curve is hidden. Other preview PDFs were reverted (rebuild only).
Suggested caption addition: "Ye et al.: BP iterations only (cost of its reliability score neglected)."

## Description for the manuscript (Ye et al. as implemented vs BSD-256)

Our implementation of Ye et al.'s quantum beam search [ye_qbeam, Alg. 3] for the classical code uses the same NMSA BP
(scale 0.75, flooding), the same 5-iteration root, I = 5 iterations per round, the same per-path budget T = 155 and
the same warm start (children inherit the parent's messages) as BSD-256. Each round, every path branches on the
unmasked VN with the smallest |Σ_t λ^tot_j(t)| over that path's last round. This replaces our largest-number-of-
unsatisfied-checks rule. The branched bit is fixed by a hard ±10^6 prior, which emulates Ye et al.'s masking. After
the children's chunk the decoder keeps the W = 128 children with the largest reliability
Σ_{unmasked j} |Σ_t λ^tot_j(t)| / I_r. This replaces our S2 score (Bethe free energy plus clamp path metric). Ye et
al. keep W = W0 = 128 at every round, so the peak is 2W = 256 concurrent decoders, the same as BSD-256 (W0 = 128,
W = 64). The decoder stops at the first codeword found (BSD-256: esD5K5). Its effort counts BP iterations over all
paths, including pruned ones, with no unit for its score. The other differences: all paths of a round run in parallel
(the paper runs them in sequence and returns at the first valid word), and the parameters are ours, not the paper's
qLDPC settings.

## Runs needed

None. The effort exists, is correct and is complete for 2.0–4.5 dB. The original six runs took 216 s wall time on
32 threads in total, which is about 2 core-h (4.5 dB alone: 155 s). Any re-run is therefore cheap: about 15 min on 8
login-node threads would even fit within the local limit. An exact replay is also possible, because `.venv-isit`
still holds the same .so and the rows have explicit seeds, but it would need the original 32 threads to reproduce the
same frame streams. Optional, not recommended for ISIT: a sequential (score-ordered) round variant that quotes Ye et
al.'s sequential work exactly (item 5c). It needs a lib change, which is outside this task's read-only lib rule; its
run cost would also be about 2 core-h.
