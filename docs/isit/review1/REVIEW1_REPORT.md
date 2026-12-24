# ISIT first technical review: consolidated report (2026-12-23)

Status of the five review tasks. Each task has its own detailed report in this directory (findings, file:line
evidence, source paths, job IDs, lib commits); this page gives the verdicts and the manuscript changes they imply.
Helper scripts and their outputs: `scripts/`.

| Task | Status | Report |
|---|---|---|
| 1 Frame-error definition | done; no claim changes | `TASK1_frame_error_definition.md` |
| 2 Effort of Ye et al. | done; Fig. 2 updated | `TASK2_ye_effort.md` |
| 3 α = 1 row in Table I | done; row added to Table I (author decision: keep α = 2) | `TASK3_alpha1_ablation.md` |
| 4 Fig. 1(b) verification | done | `TASK4_fig1b_verification.md` |
| 5 Configuration summary | done | `TASK5_configuration_summary.md` |
| Hard vs finite split assignments (A/B/C) | done (5G); keep A, no reruns | `HARD_ASSIGN.md` |
| 6 Abstract claim at equal FER 10^-3 | done; claim holds (0.537 dB, 43.5% less effort) | `TASK6_equal_fer_claim.md` |
| R1 Public reproducibility repository | registered as a future TODO (handoff §9, item R1); not started | – |

## Task 1: frame-error definition
- **No performance claim changes.** For every code, H_I (columns of the untransmitted VNs) has full column rank:
  22/22 for 5G (132,66), 44/44 for the IR-extended H, 12/12 for the Z_c = 6 codes; CCSDS has none. So no nonzero
  codeword is supported on the untransmitted VNs, and for any codeword output "wrong on any of the n_v positions" =
  "wrong on a transmitted position". ML / OSD on the punctured code count the same events.
- **Headline BSD-256, exact:** the stored per-frame dumps of the published runs hold the sent and decoded word of
  every error frame. Every B = 256 error at T = 155 (2.0–4.5 dB) is a valid wrong codeword, so FER(all) − FER(tx) =
  0 exactly (444 FE at 3 dB, 404 FE at 4 dB). Across all stored beam runs: 15,286 FE, none confined to untransmitted
  bits.
- **References** (local replays, fresh frames): NMSA-155 has 1 state-only error in 26,977 FE (2 dB) and 1 in 12,409
  (3 dB), 0 in 7,546 (4 dB), relative ≤ 8e-5; aSCED-48 (5-it. gate) 0 of 899; Ye et al. 0 of 1,202. All our runners
  use the all-positions definition (code references in the report).
- **Optional wording:** in 5G the untransmitted VNs are systematic information bits, so the all-positions count is
  the one that upper-bounds the information-bit FER. Suggested reviewer reply: §5 of the task report.
- Not verified: code behind external curves (relevant only for AED-11, via invalid outputs); invalid outputs of the
  Z_c = 6 beam and aSCED-384 not classified.

## Task 2: effort of Ye et al. (Fig. 2)
- The effort in `fig5g_ye.dat` is correct over the full range 2.0–4.5 dB (311–466 FE per point; no frame reached
  T = 155). It uses the same per-chunk iteration counter as BSD-256 (`BP_Flooding::run_chunk`; the BP off-by-one fix
  387bed1 does not affect beam decoders). It counts all paths, including later-pruned ones, and the root exactly once.
- Scoring: the Ye reliability score is not a Bethe evaluation, so by our convention its cost is neglected. The curve
  is BP iterations only (one curve, no dashed variant); `fig5g_ye.dat` has an informational `scored` column.
- **Fig. 2 updated:** the effort panel now shows Ye et al. Ye needs 0.22–0.93× the effort of BSD-256 (incl. scoring)
  because it stops at the first codeword, at 2.6–7.3× its FER. Suggested caption addition: "Ye et al.: BP iterations
  only (cost of its reliability score neglected)."
- Differences from Ye et al.'s paper and from BSD-256, for the manuscript text: see the decoder description in
  `TASK2_ye_effort.md`. Key points:
  - 5 iterations per round and a 5-iteration root (the paper uses 30–40 initial and 20–30 per round);
  - rounds run in parallel (the paper runs children one by one and returns at the first codeword);
  - NMSA 0.75 instead of plain min-sum;
  - masking is a ±1e6 prior.

## Task 3: α = 1 (S_1) row in Table I
- Notation: the library/repo name "S1" is the paper's **S_2** (`bethe_msg + 2·pm_ch`); the new row is the paper's
  S_1 (`bethe_msg + 1·pm_ch`).
- No existing run can serve as the row. `RESULTS/bethe_cp` has α = 1 but runs on different frames, has only 244 FE
  at 3 dB, logs no scoring, and used an uncommitted lib overlay. Its paired counts still point the same way (α = 1
  slightly worse at equal effort, z 1.5 / 2.3 at 3 / 4 dB).
- **P_rank at 3 dB, from existing prune dumps:** α = 1: **0.879**; α = 2: 0.890 (reproduced exactly). Difference
  +0.011, bootstrap 95% CI [0.005, 0.018].
- **Table I row (job 619718, same seeds as the v00 row, only the α weight changed):** FER ratio S_1 / S_2
  1.03 ± 0.07 at 3 dB (427 FE) and 1.03 ± 0.08 at 4 dB (318 FE), grey (within 2σ); effort ratio 1.00 / 1.00;
  AUC 0.879. Added to `docs/isit/tables/table_rules.tex` in the prune-score group.
- **Paired with the revision headline (job 619717, same frames):** only-α1 / only-α2 wrong 35 / 25 at 3 dB
  (z 1.29, ratio 1.023 [0.986, 1.058], McNemar p 0.245) and 16 / 11 at 4 dB (z 0.96, ratio 1.012 [0.985, 1.037],
  p 0.442); effort incl. scoring equal (ratio 0.9993 / 0.9999).
- **Reading:** α = 1 is statistically indistinguishable from α = 2 at equal effort; every estimate leans slightly
  toward α = 2 (pooled with the older bethe_cp runs: 54/36 at 3 dB, 41/22 at 4 dB). **Author decision (12-23): keep
  α = 2 for ISIT**; present the α = 1 row as support for the theory. α = 1 is revisited in the journal together with
  the hard-assignment experiment.

## Task 4: Fig. 1(b)
- **Counts verified** (genie, 3 dB, job 609032): 444 FE = 295 ML-type + 149 "survived, not found". The 149 split into
  113 with the consistent path alive at the stop and 36 where BP on the consistent path converged to a wrong, less
  likely codeword.
- **Manuscript correction:** "premature termination accounts for 34% of the FEs" counts the 36 wrong convergences as
  termination. Suggested: "25% stop while the consistent path is alive (almost all by the K = 5 rule), 8% are wrong
  convergences of the consistent path, 66% are ML-type." Basis: a local traced rerun, 95 of 99 by K = 5, none by T.
- **First vs later prunes:** exact counts cannot be recovered (the per-frame traces were not kept). The stored
  counters give rigorous bounds, 14–26 frames wide per bar, and every plotted value lies inside them. An exact rerun
  would cost about 2–6 core-h; it is not needed for the claims in the text.

## Task 5: configuration summary
Full table in `TASK5_configuration_summary.md` (must state in the manuscript vs repository only).

**Must state in the manuscript:**
- I_round 5, T 155;
- W0 / W = 128 / 64 (B 256);
- ±30 prior at assigned VNs, with children inheriting the parent's BP state;
- S_2 (α 2);
- stop rule β 5, K 5, M 64;
- the retuned CCSDS parameters.

**Mismatches between the docs and what ran:**
- EC runs NMSA 0.75, not MSA.
- EC peaks at 1024 paths, not 256: retries are unpruned.
- EC's "gate 8" lets initial BP run to 32 iterations.
- No-codeword output = fewest unsatisfied checks (ties by D), not best score.
- Stale aSCED counter note (33 vs 32).
- Inconsistent ratio ranges in the docs (CCSDS 9–350× vs 4.4–350×; Ye 2.6–7.6× vs 2.6–7.2×).
- Some Fig. 1 points ran at T 1000. They are exact T 155 results (no frame past latency 155), but this is not
  asserted in the plotting script.
- Table I rows tc1 / tc8 change three parameters.
- Older results record the lib branch, not the exact commit.

## Hard vs finite split assignments (5G, job 619757)
- Same frames for all configs, α = 2 not refit. Exact indicator in the score only (B): FER 1.00× / 1.03× (3 / 4 dB),
  never better on any frame. Hard ±∞ assignments in BP (C): 1.05× [0.96, 1.15] at 3 dB (n.s., 7.5 % less effort) and
  **1.40× [1.27, 1.54] at 4 dB** (z 6.8, 2.8 % less effort). Killing GF(2)-infeasible children has no FER effect.
- Mechanism: the finite ±30 prior lets BP overturn a wrong assignment; at 4 dB 27,115 of 4e7 frames are decoded
  correctly only through such an overturn. Hard assignments remove that rescue, and the consistent path is lost at
  a prune more often.
- **Recommendation: keep L_split = 30 (A) for ISIT, no reruns.** The prior is soft by design. Journal: L_split = 30
  beats ∞, so sweep smaller L_split (J3 addendum). CCSDS sweep not needed.

## Task 6: abstract claim at equal FER 10^-3 (5G)
- **The claim holds.** New runs with at least 1000 FE per point, at three Eb/N0 points per decoder bracketing FER
  10^-3 (BSD-256: job 620182; 5-it.-gated aSCED-48: job 620183; both with the Fig. 2 configurations and libraries).
- Required Eb/N0 at FER 10^-3: BSD-256 2.799 dB, aSCED-48 3.337 dB. Gain **0.537 dB (95% CI 0.522–0.551)**.
- Mean effort there: 198.9 (incl. scoring) vs 352.2 (gate + ensemble). **43.5% less (95% CI 42.0–45.2%)**.
- "0.53 dB" and "approximately 40%" can stay ("more than 40%" is also supported). Figures and equal-SNR numbers
  are unchanged.

## Manuscript corrections (summary)
1. Fig. 1(b) text: the 34% wording (Task 4).
2. Fig. 2: Ye effort curve added; caption note on its scoring cost (Task 2).
3. Table I: new α = 1 row (FER 1.03× / 1.03×, grey; effort 1.00; AUC 0.879); caption: the α = 1 score also gets one
   scoring unit (Task 3).
4. EC description: NMSA, peak 1024, its gate (Task 5).
5. Frame-error definition: no change needed; optional sentence on the rank condition and info-bit bound (Task 1).
6. Split prior: optional sentence that the ±L_split prior is deliberately soft (hard assignments: 1.40× FER at
   4 dB, paired).
7. Abstract: the equal-FER claim (0.53 dB, about 40% less effort) is confirmed; no change needed (Task 6).
