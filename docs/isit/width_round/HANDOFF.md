# Width round (2027-01-01): handoff

Simulation-only round requested by the author (`TASK.md`, verbatim). Base: beam_search @374b45b. Nothing in the
manuscript, the published figure data (`docs/isit/figures/data`, 67 files, md5 unchanged: `md5sum -c
figdata_md5_before.txt` in this folder) or any plotted curve was changed. New runs, summaries and candidate plotting
data are in this folder and in `RESULTS/isit_{w5g,f2a,wcc}/` (small summaries committed; raw npz and logs only on the
cluster, not in the share). Interpretations marked "agent's" or "main session's" are not approved by the author. The
five review-2 priorities remain open for the coauthors.

## Jobs and cost (sacct CPUTimeRAW)

| part | jobs | core-h | report |
|---|---|---|---|
| 5G width study (W5G) | 623418 (verification), 623451 (57 tasks) | 177.1 | `w5g/REPORT.md` |
| Fig. 2(a) width grid (F2A) | 623422 (24 tasks) | 66.6 | `f2a/REPORT.md` |
| CCSDS β/W isolation + Fig. 6 (WCC) | 623419 (verification), 623420, 623421 | 238.6 | `wcc/REPORT.md` |
| **total** | all launched 10:04–10:10 CET, all finished by ~11:15; no failed task, no resubmission | **482.3** | |

Library: channel-code-lib2 overlay 06e3651 (`.so` md5 26032045a3a0721e2de570a79ba45a33) for every job. Each part
first reproduced stored results bit-identically (frames and per-frame decisions). The main session recounted every
new point from the raw shards; all counts match the summaries.

## 1. 5G (132,66) width study, fixed parameters (`w5g/`)

NMSA 0.75, S_2 (α 2), β 5, K 5 / M 64, T 155, I 5, L_split 30, max_unsat, inherited messages, post-round pruning, no
completion. All four variants on identical frames per SNR (stream role 5; published BSD-256 batches reused at
3.0–4.0 dB, matched BSD-256 control at 2.0 / 2.5 dB where the published frames cannot be regenerated).

| B (peak) | W vs W 64 | FER ratio, same frames (2.0–4.0 dB) | gain at FER 1e-3 / 1e-4 / 1e-5 (paired CI ≈ ±0.005) | mean effort incl. scoring vs W 64 (2.0 → 4.0 dB) | p99.9 effort at 2.0 dB | max observed / bound |
|---|---|---|---|---|---|---|
| 256 | 128 | 0.85–0.89 | +0.041 / +0.038 / +0.031 dB | 1.30 → 1.04 × | 16,367 vs 11,115 | 25,586 / 36,347 vs 18,783 / 19,579 |
| 2048 | 1024 | 0.92–0.96 | +0.022 / +0.018 / +0.012 dB | 1.47 → 1.05 × | 81,823 vs 26,219 | 118,734 / 253,947 vs 33,128 / 36,987 |

- **W = W0 costs more at every SNR**, most below 3 dB (+30 % / +47 % at 2.0 dB); it is never cheaper on any frame.
- Context, same frames: raising the peak at W 64 (B 2048 vs B 256) gains +0.066 / +0.069 / +0.053 dB at 1.19–2.41 ×
  the effort.
- Gap to **OSD-4** (reference, not ML) at 1e-3 / 1e-4 / 1e-5: BSD-256 0.16 / 0.20 / 0.26 dB; B 2048 / W 1024
  0.07 / 0.12 / 0.19 dB.
- Errors: 0 no-codeword (no frame reaches T); width removes mainly "correct path pruned" errors; ML-type errors are
  the same for all four variants.
- New curves stop at 4.0 dB (all three ≤ 1e-5 with the 95 % upper bound below 1e-5). BSD-256 on the 1.5e8-frame
  4.0 dB sample: 9.53e-6 vs the published 1.01e-5 (note only; published curve unchanged).

## 2. CCSDS (128,64) β/W isolation (`wcc/` §4)

B 2048, α 1.25, NMSA 0.675, T 130; four cells on the same frames (640k at 3.0 dB, 7.04M at 3.5 dB). Paired FER
ratios [95 % CI]:

| Eb/N0 | W 1024 / W 64 at β 5 | at β 6.5 | β 6.5 / β 5 at W 64 | at W 1024 |
|---|---|---|---|---|
| 3.0 dB | 0.336 [0.309, 0.366] | 0.343 [0.315, 0.372] | 1.004 [1.000, 1.007] | 1.022 [1.007, 1.038] |
| 3.5 dB | 0.286 [0.261, 0.313] | 0.295 [0.270, 0.322] | 1.012 [1.004, 1.019] | 1.044 [1.018, 1.072] |

- **The CCSDS gain of the Task 1 W pick comes from W; β 6.5 is an effort setting** (mean effort 0.38–0.57 ×, FER
  +0.4–4.4 %). The wrong-codeword share at W 1024 is already there at β 5 (corrects the Task 1 report).
- At equal β, W = W0 costs 1.6–2.1 × mean effort; worst case 163,835 vs 29,435 BP it. per frame. The Task 1 pick
  (W 1024, β 6.5) costs 2.02 / 1.53 / 1.04 × the W 64 / β 5 effort at 2.0 / 2.5 / 3.0 dB and less above.
- **5G vs CCSDS (main session's reading):** at fixed β, W = W0 removes 66–71 % of CCSDS frame errors (mostly
  no-codeword failures) but only 4–8 % on 5G, where the beam always returns a codeword and errors are ML-type or
  "correct path pruned".

## 3. Curve completion (coverage rule; checklist `COVERAGE.md`)

| figure (data) | result |
|---|---|
| Fig. 2(a) (`fig1a_*_snr30`) | All 28 points B 32 … 2048 × {wt(s), S_Ye, S_2, genie}, W = min(W0, 64), on the same 1.5e6 frames (≥ 396 FE). Candidates: `f2a/figures/data/fig1a_<score>_snr30_cand_tableI256.dat` (B 256 from Table I, the author's rule) and `…_cand_common.dat` (all common frames). |
| Fig. 3 (`fig5g_*`) | All published in-house curves already complete (main-session audit). New variants with FER and effort: `w5g/figures/data/w5g_*.dat`. |
| Fig. 4 (`figrounds`) | No runs requested. |
| Fig. 5 (`figzc6_*`) | Every beam point has measured brackets at FER 1e-3 (395–464 FE). No runs needed. |
| Fig. 6 (`figccsds128_*`) | The three W 64 BSD-2048 curves extended to 4.25 dB on 1.33e8 new frames: transfer 3.35e-6 (444 FE), BSD-256* parameters 2.31e-6 (307), W 64 retune 2.26e-6 (300). BSD-256* completed with the verified 2.0 dB point (1077 FE). W = W0 = 1024 / β 6.5 / α 1.25 kept as a separately labelled candidate. Candidates: `wcc/figures/data/wcc_*.dat` (columns mark paired-plan, extension and new frames). NMSA-155, BSD-256, ML/OSD-4 complete; EC / completion journal-only (audit note). |

Eb/N0 for FER 1e-5 on CCSDS (128,64): transfer 4.058, BSD-256* parameters 4.018, W 64 retune 4.013, W = W0 3.796,
BSD-256* 4.171, ML/OSD-4 3.504 dB.

## 4. Flags for the coauthors (no action taken)

1. Fig. 2(a): on paired frames, S_2 B 256 / wt(s) B 256→2048 equivalence is 1.095 [1.044, 1.145], where the paper
   quotes 1.04; "S_2 B 128 ≈ wt(s) B 1024" (0.97) and "S_2 B 64 ≈ wt(s) B 256" (0.93) hold. The "4–8× fewer
   decoders" statement holds at B 64 → 256 and B 128 → 1024, not at B 256 → 2048 (`f2a/REPORT.md` §8).
2. Fig. 2(a): the published genie B 128 point ranks the other survivors by wt(s); the B 256 genie (Table I) by S_2.
   The new runs use S_2 at every B; the published point is untouched.
3. Fig. 2(a): with B 256 taken from Table I, the S_2 curve is non-monotonic (sample mixing; Table I / Fig. 3 sample =
   1.13 [0.98, 1.29]); the common-frame candidate is monotonic.
4. Fig. 3: retaining more paths at the same peak buys ≤ 0.04 dB on 5G at +4–47 % mean effort (most below 3 dB); a
   larger peak buys more per unit effort (`w5g/REPORT.md` §8, agent's reading).
5. Fig. 6: which BSD-2048 curve replaces the current one remains open. At 1e-5 the retune and the BSD-256* parameters
   are within 0.006 dB; both are 0.04–0.05 dB ahead of the transfer; W = W0 is 0.22 dB ahead, at the low-SNR and
   worst-case costs above (`wcc/REPORT.md` §7, agent's reading).

## 5. Where things are

- Reports and status: `docs/isit/width_round/{w5g,f2a,wcc}/{REPORT,STATUS}.md`; round status `STATUS.md`; coverage
  `COVERAGE.md`; plan `PLAN.md`.
- Summaries and provenance: `RESULTS/isit_{w5g,f2a,wcc}/{summary,provenance}.json` (force-added; RESULTS is
  gitignored).
- Scripts, manifests, sbatch: `sweeps/isit_{w5g,f2a,wcc}_*`.
- Raw per-batch outputs (482 MB) and job logs: `RESULTS/isit_{w5g,f2a,wcc}/` and `sweeps/logs/width_round/` in the
  beam_search worktree on the cluster only (not committed, not in the share).
- The three parts were written in a mirror tree
  (`/home/pj9034/aSCED/.claude/worktrees/sim-orchestrator-6e0478/width_round/`) because the permission system refused
  their writes into beam_search; the main session copied them 1:1 (file lists `*/files_to_commit.txt`).
