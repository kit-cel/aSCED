# ISIT first technical review: consolidated report (2026-12-23)

Status of the five review tasks. Each task has its own detailed report in this directory (findings, file:line
evidence, source paths, job IDs, lib commits); this page gives the verdicts and the manuscript changes they imply.
Helper scripts and their outputs: `scripts/`.

| Task | Status | Report |
|---|---|---|
| 1 Frame-error definition | **in progress** (report will follow) | `TASK1_frame_error_definition.md` (pending) |
| 2 Effort of Ye et al. | done; Fig. 2 updated | `TASK2_ye_effort.md` |
| 3 α = 1 row in Table I | P_rank done; runs submitted 12-23 (jobs 619717, 619718) | `TASK3_alpha1_ablation.md` |
| 4 Fig. 1(b) verification | done | `TASK4_fig1b_verification.md` |
| 5 Configuration summary | done | `TASK5_configuration_summary.md` |
| R1 Public reproducibility repository | registered as a future TODO (handoff §9, item R1); not started | – |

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
- **Runs submitted 12-23 (author approval):**
  - job **619717**: paired with the revision headline BSD-256, same frames, gives exact discordant counts, z and a CI
    on the FER ratio;
  - job **619718**: Table I convention, same seeds as the v00 headline row, only the α weight changed.
  - About 7.5 core-h in total. Collect with `.venv-isit/bin/python sweeps/isit_abl_alpha1_collect.py`.
  - Expected: FER ratio S_1 / S_2 ≈ 1.03–1.05 at equal effort.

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

## Manuscript corrections (summary)
1. Fig. 1(b) text: the 34% wording (Task 4).
2. Fig. 2: Ye effort curve added; caption note on its scoring cost (Task 2).
3. Table I: α = 1 row pending jobs 619717 / 619718; P_rank 0.879 already available (Task 3).
4. EC description: NMSA, peak 1024, its gate (Task 5).
5. Frame-error definition: pending Task 1.
