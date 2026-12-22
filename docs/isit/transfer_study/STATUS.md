# Transfer study: status log

## 2026-12-15 (phase 0: inspection and design, no cluster jobs)

- Read TASK.md, SESSION_STATE, handoff §§0/4/6.3/6.5, TABLES.md and FIGURES_zc6.md. Mapped runners, manifests and sbatch for BG2, ZC6 and CCSDS, and the α/β/T/check-update plumbing.
- Implemented NOMS (`ms_offset`) in the lib worktree `isit-ablation`, uncommitted.
  - Built out of tree (`build/noms-cp313`, no uv).
  - The unit test passes, and the result is bit-exact at offset 0 (per-frame decode_batch in 5 cases and the Simulation_Env result.json).
- Added `sweeps/isit_transfer_{common,repro_check,replay}.py`.
  - The decision reproduction is identical per frame in 5 cases across 4 codes.
  - The β/T replay is validated exactly on CCSDS128 and ZC6.
- Wrote the cost model and the staged plan: P0 ~2, P1 ~45, total ~280 core-h. See PHASE0_INSPECTION.md.
- Next: author answers to the open questions (§6), then the go-ahead for the P0 sbatch.

## 2026-12-15 (P0 and P1 built; submission blocked)

Author decisions, relayed by the main session:

- The NOMS offset is deferred to the journal extension. P0 and P1 use ms_offset = 0 throughout and sweep only ms_scale together with α, β and T. All offset candidates are dropped from the plan and from the core-h estimate.
- The lib NOMS change is committed: channel-code-lib2 `feature/isit-transfer-noms` @06e3651 (parent 38c9c66).
  - The overlay `build/noms-cp313/pkg` corresponds to 06e3651. The tracked tree is clean, `make` reports the module up to date, and the `.so` md5 is 26032045a3a0721e2de570a79ba45a33.
  - Every output records the lib commit, the .so md5, the aSCED HEAD (902b18e plus uncommitted sweeps/isit_transfer_*) and the md5 of each study script.
- No further lib commits. Per-frame counters proposed for later approval:
  - (i) first vs later prune-loss round;
  - (ii) SURVIVED_NOT_FOUND subcause (stop rule / max_iter / path loss);
  - (iii) `cum_scored` in Round_Event, so that the replay can include scoring.

Built in the beam_search worktree (uncommitted):

- `sweeps/isit_transfer_dump.py`: compact β=0/T=155 dump plus a vectorised exact β/T replay.
- `sweeps/isit_transfer_p0.py` and `isit_transfer_p0.sbatch`: the self-checking P0. It exits nonzero unless all of the following pass, and writes its verdict to `RESULTS/isit_transfer/p0/verdict.json`:
  - lib provenance;
  - (a) decision reproduction on all 4 codes;
  - (b) exact replay vs direct decodes on all 4 codes × 3 (α, scale) variants;
  - pairing.
  - A local quick-mode run passed; it was not a verdict.
- `sweeps/isit_transfer_generate_p1_manifest.py` produces `isit_transfer_p1_manifest.csv` (75 tasks).
- `isit_transfer_p1_run.py` and `isit_transfer_p1_array.sbatch` run P1; `isit_transfer_p1_collect.py` verifies pairing by batch sha1 and builds the β×T tables.
- `itc.frames` now uses a float32 BLAS product, which is exactly equal to the integer product (verified).

P1 grid (search stream; frames identical across variants at a point):

- CCSDS (128,64) at 3.0/3.5/4.0 dB and (256,128) at 2.5/3.0/3.5 dB: α {0, 1, 1.5, 2, 2.5, 3, 4} at scale 0.75, plus scale {0.6, 0.7, 0.8, 0.9, 1.0} at α 2. That is 12 variants. The α × scale interaction goes to P2.
- (78,60) at 4.875/5.125/5.375 dB: the full α × scale product, 42 variants.
- β (any ≥ 0) and T (any multiple of 5 up to 155) come from exact replay.
- Frames are sized so that transfer expects ≥ 300 FE (≥ 600 at n78).

Estimates:

| Stage | core-h | Breakdown |
|---|---|---|
| P1 | ≈ 129 | C128 45, C256 83, n78 1 |
| P0 | ≈ 6 | |

- Scale 1.0 costs 3.5–6× the transfer config per frame.
- Expected disk ≈ 0.5 GB of compact `.npz` (git-ignored).

Submission: `sbatch` was refused by the Claude Code permission classifier in the subagent. Nothing was submitted. The commands are ready for the main session or the user (run them from the beam_search worktree root):

    P0=$(sbatch --parsable sweeps/isit_transfer_p0.sbatch)
    sbatch --dependency=afterok:$P0 --array=1-75%25 sweeps/isit_transfer_p1_array.sbatch

## 2026-12-15 (submitted runs; two more author-approved runs prepared)

- Submitted by the main session: P0 is job 611384 and P1 is array 611385 (afterok). The lib branch `feature/isit-transfer-noms` @06e3651 is pushed.
- Since then, no edits have been made to the scripts that P1 uses (`isit_transfer_common.py`, `isit_transfer_dump.py`, `isit_transfer_p1_run.py`, the P1 manifest). New scripts were added under `sweeps/isit_transfer_*`. They show up in the `study_script_md5` provenance of P1 tasks that start later; this is cosmetic only.

**(A) α = 1.9 vs 2 on the BG2 (132,66) headline** (ready, not submitted)

- Files: `isit_transfer_alpha_run.py`, `isit_transfer_alpha_manifest.csv` (4 tasks), `isit_transfer_alpha_array.sbatch`, `isit_transfer_alpha_collect.py`.
- Stream: a fresh "alpha_check" role (ROLE_ID 5). Points: 3.0 dB with 720k frames and 4.0 dB with 37.6M frames, i.e. about 360 expected FE (published FER 5.00e-4 / 9.58e-6).
- Runs are direct decodes with a prune dump at every pruning stage. The survivor-set change is recomputed from the dump.
  - Validated locally: lineage of the next stage ⊂ survivors under the run's own α in 292/292 prunes; under the other α, 209/292 prunes differ.
- Collect reports:
  - the FER ratio with a paired CI;
  - McNemar discordant counts;
  - the effort ratio, BP-only and including scoring;
  - frames whose survivors change;
  - consistency checks.
- Local smoke result (3.0 dB, 40k frames, not for quoting): FE 15 vs 16; 1 frame corrected, 0 lost; 404 of 479 pruning frames change survivors, yet effort and outputs are otherwise identical.
- Estimate: about 9 core-h, wall time 15 min or less per task.

**(B) P1b: ZC6 (78,60) to FER 1e-4** (ready, not submitted)

- Points: 5.625, 5.875, 6.125, 6.375 and 6.625 dB. A local scout puts the transfer 1e-4 crossing near 6.25 dB.
- Same 42 variants, search stream, the unchanged P1 runner and the same output layout. The manifest is `isit_transfer_p1b_manifest.csv` with tasks 101–105, and the sbatch file is `isit_transfer_p1b_array.sbatch` (16 cpus).
- Estimate: about 23 core-h; the longest task runs about 30 min.
- **P2, validation and test must include these points.** The (78,60) calibration grid is now 4.875 to 6.625 dB, covering both the 1e-3 and the 1e-4 crossings.

## 2026-12-16 — P0 passed, P1/P1b/alpha-check collected (main session)
- P0 611384: all checks passed (lib, a_reproduction, b_replay, p_pairing).
- alpha check (611386 + 613792 re-run of 4.0 dB after empty-prune-batch fix in isit_transfer_alpha_run.py):
  3.0 dB FE 1.9/2 = 306/310, ratio 0.987 [0.975, 1.0], 4 corrected / 0 lost; 4.0 dB 366/367, 0.997 [0.988, 1.007],
  2/1; effort ratio 1.0000; survivors change in ~83–86% of pruning frames without changing outcomes.
  Source RESULTS/isit_transfer/alpha_check/summary.json.
- P1 search stage (one stream, not for quoting; geo-mean FER ratio vs transfer, effort ≤ transfer at every SNR):
  CCSDS128: scale 0.7 best 0.91 (T130, β5, effort 0.92–0.94); α 1.5–2 flat, ≥2.5 worse; errors ≈ all no-codeword.
  CCSDS256: scale 0.7 best 0.81 (T125, effort 0.87–0.99); α 1–1.5 0.92–0.95; β inactive (β=0 ≡ 5); all errors no-codeword.
  ZC6: α unidentifiable (all 7 α identical at scale 0.75); scale 0.75 best; β/T give no gain within effort
  (unconstrained β0/T100 0.83× at 1.1–7.7× effort); wrong root outputs 219–434 per point (≈35–73% of FE).
  T not binding on any code (FE at T125–135 = T155) → no T>155 sensitivity needed.
- Proposed P2: CCSDS joint α {1,1.5,2} × scale {0.65,0.675,0.7,0.725}; ZC6 scale {0.725,0.775} only. Awaiting go-ahead.

## 2026-12-16 (P2 prepared, not submitted; root-gate diagnostic)

**P2 manifest** (author go-ahead):

- Files: `sweeps/isit_transfer_generate_p2_manifest.py` produces `sweeps/isit_transfer_p2_manifest.csv` (tasks 201–274); the sbatch file is `sweeps/isit_transfer_p2_array.sbatch`.
- It uses the unchanged P1 runner and the same output tree (`RESULTS/isit_transfer/p1/raw`). `isit_transfer_p1_collect.py` merges P1, P1b and P2 per point and checks pairing by batch sha1 against `a2_s0.75`.
- Grid:
  - CCSDS (128,64) at 3.0/3.5/4.0 dB and (256,128) at 2.5/3.0/3.5 dB: α {1, 1.5, 2} × scale {0.65, 0.675, 0.7, 0.725} minus a2_s0.7. That is 11 variants, one task each, so 66 tasks (201–266) at 32 cpus.
  - ZC6 at all 8 points: scale {0.725, 0.775} at α 2, giving 8 tasks (267–274) at 16 cpus.
  - Frames per point are the same as in P1/P1b.
- Estimate from the **measured** P1 cost: ≈134 core-h (C128 62, C256 70, ZC6 2). This is above the ≈120 approved but below 150.
- Measured P1 + P1b cost was ≈253 core-h: C128 93, C256 125, ZC6 36. That is about 2× my P1 pre-estimate, because the actual per-frame cost at 32 threads was higher than the published Simulation_Env numbers.

Submit lines (beam_search worktree root):

    sbatch --array=201-266%25 sweeps/isit_transfer_p2_array.sbatch
    sbatch --cpus-per-task=16 --array=267-274 sweeps/isit_transfer_p2_array.sbatch

**Root discrepancy-gate diagnostic (ZC6, local):** see `ROOT_GATE_DIAGNOSTIC.md`.

- 57–75 % of wrong roots are ML-certain, and every root output has D/Lc < 2.
- At β_root 0.75, the FER gain is at most 4–15 % of FE, at +0.6–7 % effort.
- The library has no beam root gate; only `explore_complete` has a gated discrepancy re-exploration.

## 2026-12-17 — P1+P1b+P2 merged search picture (search seeds only; not for quoting)

Merged collect: `RESULTS/isit_transfer/p1/summary.json` (CCSDS 23 variants/point, ZC6 44 variants/point).
Score = geometric mean over SNRs of FE(variant)/FE(transfer) on paired frames; constraint = effort <= transfer at every SNR.

- CCSDS (128,64): best a1_s0.675 at T130, beta 5: gm 0.827, effort 0.90-0.93x. Next: a1.5_s0.675 (0.836), a1.5_s0.65 (0.837), a1_s0.65 (0.852).
  Attribution (beta5/T155): scale-only a2_s0.675 0.926; alpha-only a1_s0.75 1.056 (worse alone). Scale 0.6 is worse (1.062), so the optimum is interior.
- CCSDS (256,128): best a1_s0.65 at T125: gm 0.674 (FE 168 vs 301 at 3.5 dB), effort 0.89-0.99x. Next: a1_s0.675 (0.679), a1.5_s0.675 (0.708).
  Scale-only a2_s0.675 0.811, alpha-only a1_s0.75 0.945; scale 0.6 is worse (1.041).
- CCSDS: beta is inactive (all errors no-codeword, wrong_root 0). Constrained T falls to 115-135 at no FER cost.
- ZC6 (78,60): alpha has no effect (prune reach <2%). Under the strict effort constraint, transfer is selected; no smaller scale is feasible.
  Smaller scale lowers FER at slightly higher root effort: s0.7 gm 0.917 at +2.6%/+0.6% effort (4.875/6.625 dB); s0.6 gm 0.816 at +19.6%/+2.7%.
- Measured allocated cost per variant (all SNRs, search frames): 128 -> 7.1 core-h, 256 -> 8.8 core-h, ZC6 -> 0.8 core-h.

## 2026-12-17 — Validation submitted; author requests

- Validation (author go-ahead): jobs 617071 (CCSDS, tasks 301-342, 32 cpus) and 617072 (ZC6, tasks 343-350, 16 cpus);
  manifest `sweeps/isit_transfer_val_manifest.csv` (est. 147 core-h), output `RESULTS/isit_transfer/val`, role "valid".
- Author: keep the transfer CCSDS plot; add a second CCSDS plot with BSD-B, B in {64, 128, 256} (choose later which to keep).
- Author: ZC6 keeps strict (transfer) parameters; allow branching after a converged root only with a good criterion.
  Offline check on the root_gate_diag frames: the root's convergence iteration is a strong feature (it 5 holds
  67-71% of the fixable wrong roots but 0.4-5% of correct roots), yet combined with D it is only marginally
  better than D alone at equal effort. Ceiling stays the fixable share (8-30% of FE); realistic gates
  (it >= 5 & D > 0.5-0.75 Lc) give <= 3-16% FER at +0.2-15% effort (~0.02-0.07 dB). A converged root has no unsat
  checks, so the gate also needs a new split rule (lib change).

## 2026-12-17 — Author decisions; BSD-B curves prepared

- Author: BSD-B curves use the VALIDATED settings, full range ((128,64) 2.5-4.5 dB, (256,128) 2.0-3.5 dB); submit after
  validation (approved at ~250 core-h). ZC6 root gate: skipped for ISIT (journal item).
- Prepared (not submitted): `sweeps/isit_transfer_curve_run.py` (TEST stream, fixed beta/T, B 256/128/64 via
  W0/W = 128/64, 64/64, 32/32; peaks verified 256/128/64 in a local smoke), `isit_transfer_generate_curve_manifest.py`
  (needs `docs/isit/transfer_study/selection.json` from the validation collect), `isit_transfer_curve_array.sbatch`.
  Dry run with the search leaders: 36 tasks, ~256 core-h ((128,64) 210 of which 4.5 dB 181; (256,128) 46).
  Transfer B256 runs on the same test frames at all points except (128,64) 4.5 dB -> paired frozen test.

## 2026-12-17 — Validation result, selection, BSD-B curves submitted

Validation (jobs 617071/617072, 137 core-h; `RESULTS/isit_transfer/val/summary.json`) reproduces the search ranking.
Selection (rule: min gm FE ratio s.t. effort <= transfer at every SNR) -> `docs/isit/transfer_study/selection.json`:
- CCSDS (128,64): a1_s0.675, beta 5, T 130: FE ratio 0.84 / 0.76 / 0.89 (3.0/3.5/4.0 dB), effort 0.90-0.94x.
- CCSDS (256,128): a1_s0.65, beta 7.5, T 125: FE ratio 0.76 / 0.67 / 0.67 (2.5/3.0/3.5 dB), effort 0.88-0.96x
  (beta 5 gives identical FE but 1.16x effort at 3.5 dB; the larger beta keeps the effort within budget).
- ZC6: transfer kept (s0.7: 0.915 at +0.6-2.2% effort; s0.6: 0.818 at +2.7-20%).
- Note for the author: on (128,64) beta trades effort for almost no FER: transfer at 3.5 dB, beta 5 -> 7:
  effort 59.7 -> 23.8 (-60%) at FE 407 -> 412. The rule above ignores effort savings below budget.
BSD-B curves = frozen test: manifest regenerated from the validated ratios (36 tasks, est. 235 core-h),
submitted as 617121 (32 cpus) and 617122 (8 cpus) -> `RESULTS/isit_transfer/curves`.

## 2026-12-22 — BSD-B curves folded in (Fig. 3')
Jobs 617121/617122 complete (36 tasks). New figure `docs/isit/figures/fig_ccsds{128,256}_ded.tex`, data
`figccsds{128,256}_{ded256,ded128,ded64,xfer256test}.dat` (`make_isit_figure_data.py` `fig3_dedicated()`), handoff §6.3'.
Own vs 5G parameters at B 256 (test frames, paired): (128,64) FER 0.80–0.85× at 0.88–0.93× effort, +0.04–0.05 dB;
(256,128) FER 0.59–0.82× at 0.82–0.95× effort, +0.05–0.07 dB. Own B 128 beats 5G B 256; own B 64 is 0.03–0.12 dB worse
at 0.46–0.77× effort. Effort = BP only (scoring not logged by the curve runner).
Author storyline (12-22): reusing parameters works quite well; retuning still gains, as expected.

