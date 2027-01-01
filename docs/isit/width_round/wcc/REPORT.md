# WCC: CCSDS (128,64) β/W isolation and Fig. 6 completion (width round, 2027-01-01)

> **Landed (main session, 2027-01-01).** Written in the mirror tree named below, then copied 1:1 into beam_search (files of `files_to_commit.txt`) and committed; raw outputs and logs were copied to beam_search `RESULTS/isit_wcc/` and `sweeps/logs/width_round/` (gitignored). Paths below that point to the mirror now exist at the same relative path in beam_search.


Work package WCC of the width round. Request: `../TASK.md` (CCSDS paragraph of §1, Fig. 6 bullet of §2, §3);
conventions: `../PLAN.md`; stage log: `STATUS.md` (this folder). Every number below comes from
`RESULTS/isit_wcc/summary.json` (written by `sweeps/isit_wcc_collect.py`; tables printed by
`sweeps/isit_wcc_tables.py`). **Diagnostic only: nothing was tuned on TEST frames, no plotted curve or manuscript file
was changed, and the interpretations in §7 are the agent's, not the author's.**

## 0. Where the files are

The Write tool refused writes into the beam_search worktree, so every WCC file was written 1:1 into the mirror tree
`/home/pj9034/aSCED/.claude/worktrees/sim-orchestrator-6e0478/width_round/` (`sweeps/isit_wcc_*`,
`RESULTS/isit_wcc/`, `docs/isit/width_round/wcc/`), as PLAN.md prescribes. The scripts import the Task 1 modules
read-only from `beam_search/sweeps` and read the Task 1 TEST results read-only from
`beam_search/RESULTS/sec4c_rt2048/test/raw`. Nothing in beam_search was modified; `md5sum -c figdata_md5_before.txt`
passes. To land: copy the paths of `files_to_commit.txt` from the mirror into beam_search.

## 1. Answer in brief

**Goal A: β/W isolation** (B 2048, α 1.25, NMSA 0.675, T 130; paired on 640k frames at 3.0 dB and 7.04M frames at
3.5 dB; 339–1199 FE per cell).
- **W accounts for all of the FER gain.** At fixed β, W = W0 = 1024 multiplies the FER by **0.34** (3.0 dB) and
  **0.29** (3.5 dB) relative to W 64. This holds at both β, with 2–4 discordant frames against 712–848.
- **β is an effort knob.** β 6.5 instead of 5 halves the mean effort (0.38–0.57 ×) and adds only +0.4 / +1.2 % FER at
  W 64 and +2.2 / +4.4 % at W 1024. The added errors are wrong codewords: the no-codeword counts are identical at equal
  W, and nearly all discordant frames fail only at β 6.5 (4 / 0, 8 / 0, 17 / 3, 18 / 3).
- **Wrong codewords come from W, not from β.** The wrong-codeword dominance at W 1024 (53–60 % of FE) is there at
  β 5 as well.
- **What W = W0 costs at equal β:** 1.6–2.1 × mean effort, 3.5 × the p99.9 effort at 3.0 dB and 5.6 × the worst case
  per frame. Peak, latency bound and mean latency are unchanged.

**Goal B: 4.25 dB** (132.66M new TEST frames, common to all three configurations). All three W 64 BSD-2048
configurations now reach FER ≤ 1e-5, so no 4.5 dB point is needed:

| configuration | FE | FER at 4.25 dB |
|---|---|---|
| transfer | 444 | **3.35e-6** |
| BSD-256* parameters | 307 | **2.31e-6** |
| W 64 retune | 300 | **2.26e-6** |

- **Eb/N0 at 1e-5:** 4.058 / 4.018 / 4.013 dB for the three W 64 curves, 3.796 dB for W = W0 = 1024 / β 6.5 /
  α 1.25, 4.171 dB for BSD-256* and 3.504 dB for ML/OSD-4.
- **Fig. 6 audit:** every in-house curve of Fig. 6 is complete under the coverage rule. BSD-256* is complete once the
  verified 2.0 dB point is added (same configuration and TEST stream, 1077 FE).
- **Candidate `.dat` files:** in `figures/data/`.
- **Cost:** 238.6 core-h by sacct (estimate 345; soft budget 1000).

## 2. Setup

| item | value |
|---|---|
| code | CCSDS (128,64), `itc.build_code("CCSDS_128_64")` |
| library | channel-code-lib2 `feature/isit-transfer-noms` @06e3651, overlay `.so` md5 26032045a3a0721e2de570a79ba45a33 (asserted in every job) |
| architecture | B = 2048 peak, W0 = 1024, K = 5, I = 5 per round incl. the root (gate), max_unsat split, L_split 30, inherited messages, prune after the children's chunk, S_α = bethe_msg + α·pm_ch at every prune, esD5K5 stop (64 distinct), no completion |
| streams | common TEST stream (role `test`, id 3), seed `[20261215, 3, round(1000·Eb/N0), 3, b]`, 20000 frames per batch. Origins: **paired** = the original paired-plan batches (`sweeps/isit_ec128_bigB_batches.json`), **ext** = Task 1 extension batches, **moreW** = Task 1 W-pick extension batches, **new** = first use of the 4.25 dB TEST stream (WCC) |
| measurement | FER with Clopper–Pearson 95 % CI; no-cw / wrong-cw, ML-type = wrong codeword with D(out) < D(tx); effort = BP iterations per frame, incl. scoring = + 1 BP-iteration equivalent per Bethe score evaluation; latency = parallel BP-iteration depth; peak = concurrent decoders; mean / p99 / p99.9 / max are observed per-frame values (exact: stored frames + trivial-frame histograms) |

Configurations (readback asserted in every job; all share the architecture row):

| name | W | β | α | NMSA | T | status |
|---|---|---|---|---|---|---|
| `bsd2048` (transfer, 5G parameters) | 64 | 5 | 2 | 0.75 | 155 | Task 1 / published; 4.25 dB new |
| `bsd2048b256t` (BSD-256* parameters) | 64 | 5 | 1 | 0.675 | 130 | Task 1; 4.25 dB new |
| `bsd2048rt` (dedicated W 64 retune) | 64 | 5 | 1.25 | 0.675 | 130 | Task 1; 4.25 dB new; 3.5 dB moreW batches new |
| `bsd2048rtW` (W = W0 selection) | 1024 | 6.5 | 1.25 | 0.675 | 130 | Task 1 only (no new runs) |
| `bsd2048rt_b6.5` (control) | 64 | 6.5 | 1.25 | 0.675 | 130 | new, 3.0 / 3.5 dB |
| `bsd2048rtW_b5` (control) | 1024 | 5 | 1.25 | 0.675 | 130 | new, 3.0 / 3.5 dB |

The two controls differ from `bsd2048rt` / `bsd2048rtW` in the readback **only** in `accept_max_discrepancy` (= β L_c),
asserted at 3.0 and 3.5 dB.

**Theoretical per-frame bounds** (round structure: root chunk, unpruned doubling to 2 W0 = 2048 children in round 11,
then 2 W children per round; prunes after rounds 11 … R − 1, R = (T − 5)/5):

| configuration | effort bound (BP it.) | + scoring bound | incl. scoring | latency bound | peak bound |
|---|---|---|---|---|---|
| W 64, T 130 | 29,435 | 3,712 | 33,147 | 130 | 2048 |
| W 64, T 155 | 32,635 | 4,352 | 36,987 | 155 | 2048 |
| W 1024, T 130 | 163,835 | 28,672 | 192,507 | 130 | 2048 |

The **observed** maxima (tables below) reach these bounds at every SNR, including 4.25 dB: some frames run the full
budget. The observed p99.9 values are far below them from 3.5 dB on.

## 3. Verification (job 623419, 1.16 core-h; `RESULTS/isit_wcc/verify/verdict.json`: PASS)

- (L) Library overlay and `.so` md5 match.
- (I) **Bit identity.** The WCC code path (`isit_wcc_common.build` + `decode_batch`, the loop body of the Task 1 TEST
  runner) reproduced every stored array (except wall-clock seconds) of four Task 1 TEST batches: ext 3.0 dB b10 and
  ext 4.0 dB b1768 with `bsd2048`, `bsd2048b256t`, `bsd2048rt` (52 arrays each; b1768 has frame errors of all three),
  pairedW 3.0 dB b0 and moreW 3.5 dB b292 with `bsd2048rtW` (20 arrays each). The stored Task 1 results are
  therefore reused unchanged and paired frame by frame with the new runs.
- (C) The new controls differ from their verified parents only by β (readback), at 3.0 and 3.5 dB.
- (S) BSD-256* 2.0 dB reuse, §6.

## 4. Goal A: β/W isolation at B 2048 (α 1.25, NMSA 0.675, T 130)

Job 623420 (tasks 1–9). The two missing controls ran on exactly the frames of the existing cells: 3.0 dB = the 32
fixed-W TEST batches (10 paired + 22 ext, 640k frames); 3.5 dB = the 302 fixed-W batches (99 paired + 203 ext) plus
the 50 Task 1 moreW batches, on which `bsd2048rt` was also decoded (task 9), so that all four cells share 7.04M frames.
All cells have ≥ 339 FE. **All numbers in this section are shared-portion estimates on these common frames.** The
Task 1 full-curve values of `bsd2048rt` / `bsd2048rtW` at 3.0 dB use the same frames; at 3.5 dB `bsd2048rt` now has
1,185 FE / 7.04M (Task 1: 1,009 / 6.04M).

### 4.1 The 2×2 table (FER, shared frames)

| Eb/N0, frames | | β 5 | β 6.5 | β effect (β 6.5 / β 5) |
|---|---|---|---|---|
| 3.0 dB, 640k | **W 64** | 1.677e-3 (1073 FE) | 1.683e-3 (1077) | 1.004 [1.000, 1.007] |
| | **W 1024** | 5.641e-4 (361) | 5.766e-4 (369) | 1.022 [1.007, 1.038] |
| | W effect (W 1024 / W 64) | **0.336 [0.309, 0.366]** | **0.343 [0.315, 0.372]** | interaction 1.018 [1.005, 1.034] |
| 3.5 dB, 7.04M | **W 64** | 1.683e-4 (1185) | 1.703e-4 (1199) | 1.012 [1.004, 1.019] |
| | **W 1024** | 4.815e-5 (339) | 5.028e-5 (354) | 1.044 [1.018, 1.072] |
| | W effect (W 1024 / W 64) | **0.286 [0.261, 0.313]** | **0.295 [0.270, 0.322]** | interaction 1.032 [1.013, 1.052] |

Ratios are paired FER ratios on the common frames with 95 % log-Wald CIs (exact delta method for paired
proportions). The interaction is (W effect at β 6.5) / (W effect at β 5) with a batch-bootstrap CI (20000 draws).

### 4.2 Paired comparisons (discordant counts, exact McNemar)

`only a` / `only b` = frames on which only that decoder fails.

| Eb/N0 | comparison (a vs b) | only a / only b / both | FER ratio a/b [95 % CI] | McNemar p |
|---|---|---|---|---|
| 3.0 | W effect at β 5: W 1024 β 5 vs W 64 β 5 | 3 / 715 / 358 | 0.336 [0.309, 0.366] | 9e-209 |
| 3.0 | W effect at β 6.5: W 1024 β 6.5 vs W 64 β 6.5 | 4 / 712 / 365 | 0.343 [0.315, 0.372] | 6e-206 |
| 3.0 | β effect at W 64: β 6.5 vs β 5 | 4 / 0 / 1073 | 1.004 [1.000, 1.007] | 0.125 |
| 3.0 | β effect at W 1024: β 6.5 vs β 5 | 8 / 0 / 361 | 1.022 [1.007, 1.038] | 0.0078 |
| 3.0 | combined (Task 1): W 1024 β 6.5 vs W 64 β 5 | 8 / 712 / 361 | 0.344 [0.316, 0.374] | 6e-199 |
| 3.5 | W effect at β 5 | 2 / 848 / 337 | 0.286 [0.261, 0.313] | 1e-250 |
| 3.5 | W effect at β 6.5 | 3 / 848 / 351 | 0.295 [0.270, 0.322] | 1e-248 |
| 3.5 | β effect at W 64 | 17 / 3 / 1182 | 1.012 [1.004, 1.019] | 0.0026 |
| 3.5 | β effect at W 1024 | 18 / 3 / 336 | 1.044 [1.018, 1.072] | 0.0015 |
| 3.5 | combined (Task 1) | 20 / 851 / 334 | 0.299 [0.273, 0.327] | 3e-222 |

### 4.3 Error types and effort at equal SNR (shared frames)

| Eb/N0 | cell | no cw / wrong cw (ML-type) | BP it./fr mean / p99 / p99.9 / max | incl. scoring mean / p99 / p99.9 / max | latency mean / p99 / p99.9 / max | peak max / mean |
|---|---|---|---|---|---|---|
| 3.0 | W 64, β 5 | 903 / 170 (43) | 639.5 / 21,682 / 29,435 / 29,435 | 677.5 / 23,850 / 33,147 / 33,147 | 10.1 / 70 / 130 / 130 | 2048 / 60.6 |
| 3.0 | W 64, β 6.5 | 903 / 174 (43) | 312.3 / 20,162 / 29,435 / 29,435 | 334.6 / 20,162 / 33,147 / 33,147 | 8.2 / 60 / 130 / 130 | 2048 / 29.1 |
| 3.0 | W 1024, β 5 | 147 / 214 (70) | 1168.7 / 40,882 / 102,395 / 163,835 | 1282.4 / 44,970 / 118,778 / 192,507 | 10.1 / 70 / 100 / 130 | 2048 / 60.7 |
| 3.0 | W 1024, β 6.5 | 147 / 222 (70) | 664.2 / 20,162 / 102,393 / 163,835 | 740.2 / 20,162 / 118,776 / 192,507 | 8.2 / 60 / 100 / 130 | 2048 / 29.1 |
| 3.5 | W 64, β 5 | 997 / 188 (25) | 127.2 / 2,240 / 22,363 / 29,435 | 133.4 / 2,240 / 24,663 / 33,147 | 6.5 / 45 / 75 / 130 | 2048 / 12.9 |
| 3.5 | W 64, β 6.5 | 997 / 202 (22) | 48.3 / 152 / 20,963 / 29,435 | 51.1 / 152 / 22,995 / 33,147 | 5.9 / 25 / 65 / 130 | 2048 / 5.2 |
| 3.5 | W 1024, β 5 | 158 / 181 (38) | 204.3 / 2,240 / 51,163 / 163,835 | 220.8 / 2,240 / 57,302 / 192,507 | 6.5 / 45 / 75 / 130 | 2048 / 12.9 |
| 3.5 | W 1024, β 6.5 | 158 / 196 (35) | 88.1 / 152 / 30,563 / 163,835 | 96.7 / 152 / 32,595 / 192,507 | 5.9 / 25 / 65 / 130 | 2048 / 5.2 |

Maxima are observed values; they equal the theoretical bounds of §2 (29,435 / 33,147 for W 64 and 163,835 / 192,507
for W 1024, latency 130, peak 2048).

Mean-effort ratios (excl. / incl. scoring):

| Eb/N0 | W effect at β 5 | W effect at β 6.5 | β effect at W 64 | β effect at W 1024 | combined (Task 1 pick vs W 64 β 5) |
|---|---|---|---|---|---|
| 3.0 | **1.83 / 1.89** | **2.13 / 2.21** | 0.49 / 0.49 | 0.57 / 0.58 | 1.04 / 1.09 |
| 3.5 | **1.61 / 1.66** | **1.82 / 1.89** | 0.38 / 0.38 | 0.43 / 0.44 | 0.69 / 0.72 |

### 4.4 Findings

1. **W carries the whole FER gain of the Task 1 W pick.** At fixed β, W = W0 = 1024 lowers the FER to 0.34 × (3.0 dB)
   and 0.29 × (3.5 dB) of W 64, with discordant counts of 3–4 against 712–848. The combined Task 1 change (0.344 /
   0.299) is reproduced by W alone.
2. **β changes effort, not FER.** β 6.5 instead of 5 halves the mean effort at W 64 (0.49 / 0.38 ×) and at W 1024
   (0.57 / 0.43 ×) and costs +0.4 / +1.2 % FER at W 64 (significant only at 3.5 dB) and +2.2 / +4.4 % at W 1024
   (significant at both SNRs). Nearly all discordant frames fail only at β 6.5 (4 / 0, 8 / 0, 17 / 3, 18 / 3), and the
   added errors are wrong codewords: the no-codeword counts are identical at equal W
   (903 / 903, 147 / 147, 997 / 997, 158 / 158).
3. **Small interaction.** The W gain is 2–3 % smaller at β 6.5 (ratio of ratios 1.018 [1.005, 1.034] and 1.032
   [1.013, 1.052]), because the larger threshold costs W 1024 a little more.
4. **The wrong-codeword dominance comes from W, not from β.** At W 1024 the wrong-codeword share is 59 / 53 % of FE
   at β 5 and 60 / 55 % at β 6.5 (3.0 / 3.5 dB), against 16 / 16 % and 16 / 17 % at W 64. Task 1 §8 attributed it to
   "the larger acceptance threshold β 6.5"; this control shows that W = W0 removes mostly no-codeword failures
   (903 → 147, 997 → 158) and leaves the wrong-codeword failures (ML-type 70 / 38 at β 5).
5. **What W = W0 costs at fixed β:** 1.6–2.1 × the mean effort (1.7–2.2 × incl. scoring) at 3.0 and 3.5 dB, 3.5 ×
   the p99.9 effort at 3.0 dB (1.5–2.3 × at 3.5 dB), and 5.6 × the per-frame worst case (163,835 vs 29,435 BP it.).
   Peak (2048), latency bound (130) and mean latency (equal at equal β) do not change. The Task 1 pick offsets part of
   the cost with β 6.5: against the W 64 / β 5 baseline it costs 1.04 × (1.09 × incl. scoring) at 3.0 dB and 0.69 × at
   3.5 dB, but 2.02 × (2.13 ×) at 2.0 dB and 1.53 × (1.61 ×) at 2.5 dB (Task 1 frames, table in §6.3). **Flag: W = W0
   costs more mean effort at ≤ 3.0 dB even with β 6.5, and at every tested SNR at equal β.**

## 5. Goal B: the W 64 BSD-2048 configurations at 4.25 dB

Job 623421 (tasks 101–109). `bsd2048`, `bsd2048b256t` and `bsd2048rt` ran on the same **new** 4.25 dB TEST batches:
the TEST role at 4.25 dB had never been drawn. Nine interleaved shards stopped once all three had ≥ 300 FE, after
6,633 batches (132.66M frames, batch ids < 7020). All three end clearly below 1e-5, so the coverage rule needs no
4.5 dB point.

### 5.1 The 4.25 dB points (full statistics)

| configuration | FE / frames | FER [95 % CP CI] | no cw / wrong cw (ML-type) | BP it./fr mean / p99 / p99.9 / max | incl. scoring mean / p99 / p99.9 / max | latency mean / p99 / p99.9 / max | peak max / mean |
|---|---|---|---|---|---|---|---|
| transfer (α 2, NMSA 0.75, β 5, T 155) | 444 / 132.66M | 3.347e-6 [3.043e-6, 3.673e-6] | 388 / 56 (5) | 7.4 / 11 / 323 / 32,635 | 7.6 / 11 / 323 / 36,987 | 5.1 / 10 / 35 / 155 | 2048 / 1.5 |
| BSD-256* par. (α 1, 0.675, β 5, T 130) | 307 / 132.66M | 2.314e-6 [2.063e-6, 2.588e-6] | 231 / 76 (8) | 6.8 / 11 / 323 / 29,435 | 7.0 / 11 / 323 / 33,147 | 5.1 / 10 / 35 / 130 | 2048 / 1.5 |
| W 64 retune (α 1.25, 0.675, β 5, T 130) | 300 / 132.66M | 2.261e-6 [2.013e-6, 2.532e-6] | 228 / 72 (8) | 6.8 / 11 / 323 / 29,435 | 7.0 / 11 / 323 / 33,147 | 5.1 / 10 / 35 / 130 | 2048 / 1.5 |

The observed maxima equal the bounds of §2: a few frames still run the full budget at 4.25 dB.

### 5.2 Paired comparisons at 4.25 dB (same 132.66M frames)

| comparison (a vs b) | only a / only b / both | FER ratio a/b [95 % CI] | McNemar p |
|---|---|---|---|
| retune vs transfer | 200 / 344 / 100 | 0.676 [0.596, 0.766] | 7e-10 |
| BSD-256* par. vs transfer | 207 / 344 / 100 | 0.691 [0.610, 0.783] | 6e-9 |
| retune vs BSD-256* par. | 19 / 26 / 281 | 0.977 [0.936, 1.020] | 0.37 |

At 2.0–4.0 dB the same comparisons give 0.76–0.83 (retune vs transfer) and 0.965–1.016 (retune vs BSD-256*
parameters); see `summary.json` → `paired`.

### 5.3 Required Eb/N0 and horizontal gains at FER 1e-5 (now bracketed)

Required Eb/N0, full curves: retune **4.013**, BSD-256* par. **4.018**, transfer **4.058**, W = W0 = 1024 (β 6.5,
α 1.25) **3.796**, BSD-256* 4.171, BSD-256 4.180, EC 4.000 (its last point, 9.97e-6), ML/OSD-4 3.504 dB. NMSA-155 and
the literature curves are not bracketed at 1e-5.

| decoder vs reference | gain at 1e-5 [dB]: full curves [independent 95 % CI] | shared portion [paired 95 % CI] |
|---|---|---|
| retune vs transfer | +0.045 [0.033, 0.058] | +0.045 [0.035, 0.056] |
| retune vs BSD-256* par. | +0.006 [−0.007, 0.019] | +0.006 [0.002, 0.009] |
| BSD-256* par. vs transfer | +0.040 [0.028, 0.052] | +0.040 [0.030, 0.050] |
| retune vs BSD-256* (B 256) | +0.158 [0.141, 0.174] | – |
| retune vs BSD-256 (B 256, 5G par.) | +0.167 [0.151, 0.183] | – |
| W = W0 = 1024 vs retune (W 64) | +0.217 [0.200, 0.233] | – (no 4.25 dB point for W = W0) |
| W = W0 = 1024 vs BSD-256* par. | +0.222 [0.206, 0.239] | – |
| W = W0 = 1024 vs transfer | +0.262 [0.246, 0.278] | – |
| W = W0 = 1024 vs BSD-256* | +0.375 [0.355, 0.394] | – |
| retune vs EC | −0.013 (EC only at its last point; no CI) | – |
| retune / W = W0 vs ML/OSD-4 | −0.509 / −0.292 | – |

Positive = the first decoder needs less Eb/N0. The gains at 1e-2 / 1e-3 / 1e-4 are unchanged from Task 1
(`rt2048/REPORT.md` §7–8); the 4.25 dB points do not enter those brackets.

## 6. Fig. 6 (CCSDS (128,64), axis 2.0–5.0 dB): audit, BSD-256* 2.0 dB reuse, candidate data

### 6.1 Coverage audit (rule of TASK §2: from 2.0 dB to 5.0 dB or to a measured FER ≤ 1e-5, whichever comes first)

In-house curves shown in the review-2 CCSDS (128,64) figure: NMSA-155, BSD-256, BSD-256*, BSD-2048, EC and
ML/OSD-4. Candidates proposed for Fig. 6: the three W 64 BSD-2048 configurations and the W = W0 selection.

| curve (data) | points | FE per point | reaches | status |
|---|---|---|---|---|
| NMSA-155 (`figccsds128_bp155`) | 2.0–5.0 | 300–1570 | right axis limit (5.0 dB: 1.46e-5) | ☑ complete, no runs |
| BSD-256 (`figccsds128_beam256`) | 2.0–5.0 | 300–452 (2.0 dB: 325 FE, other seed) | 4.5 dB: 1.50e-6 (5.0 dB kept) | ☑ complete, no runs |
| BSD-256* (`figccsds128_ded256`, 2.5–4.5) | **2.0**–4.5 | 349–1077 | 4.5 dB: 1.54e-6 | ☑ complete with the reused 2.0 dB point (§6.2) → `wcc_bsd256star.dat` |
| BSD-2048, 5G par. (published `figccsds128_beam2048`: paired batches, 2.0–4.0; Task 1 `bsd2048`) | 2.0–**4.25** | 444–1358 | **4.25 dB: 3.35e-6** | ☑ complete → `wcc_bsd2048.dat` (published file unchanged) |
| BSD-2048, BSD-256* par. (`bsd2048b256t`) | 2.0–**4.25** | 307–1093 | **4.25 dB: 2.31e-6** | ☑ complete → `wcc_bsd2048b256t.dat` |
| BSD-2048, W 64 retune (`bsd2048rt`) | 2.0–**4.25** | 300–1185 | **4.25 dB: 2.26e-6** (4.0 dB: 1.08e-5 did not qualify) | ☑ complete → `wcc_bsd2048rt.dat` |
| BSD-2048, **W = W0 = 1024, β 6.5, α 1.25** (`bsd2048rtW`) | 2.0–4.0 | 352–426 | 4.0 dB: 3.28e-6 | ☑ complete, separate candidate, no new runs → `wcc_bsd2048rtW_W1024_b6.5_a1.25.dat` |
| ML [database] / OSD-4 (`figccsds128_ml`) | 1.0–4.5 | database 50; OSD-4 300 | 4.0 dB OSD-4: 5.79e-7 (the 3.5 dB database point, 1.022e-5, does not qualify) | ☑ complete |
| EC (`figccsds128_ec`) | 2.0–4.0 | 300–776 | 4.0 dB: 9.97e-6 (≤ 1e-5 as measured; CP upper bound 1.12e-5) | audit note only (journal-only, no runs) |
| BSD + completion (`bsdc_b1024`, `bsdc_b256`, `bsdc_b256r12`; Task 2) | 2.0–4.0 | 336–1220 | 4.0 dB: 1.16e-5 / 2.69e-5 / 2.53e-5 (not reached) | audit note only (journal-only, TASK §2: no runs) |
| NBP-D, BP-MBS, NN-MBS | literature | – | – | ☑ left as reported |

New points have ≥ 300 FE. Every reused in-house point has ≥ 300 FE. The external ML-database points (≤ 3.5 dB, 50 FE
each per the source) stay as reported.

### 6.2 BSD-256* 2.0 dB reuse record (`verify/verdict.json` → `bsd256star_2.0`)

- **Point.** `rt2048_bsd256rt.dat` at 2.0 dB = RESULTS/isit_ec128 job 620252_1, decoder `bsd256rt`, TEST batch 0.
  It has 1077 FE in 20,000 frames, FER 5.385e-2 [5.076e-2, 5.707e-2]. No-codeword 1009, wrong-codeword 68
  (18 ML-type). Effort 2067.1 BP it./frame, 2336.8 incl. scoring.
- **Configuration.** The readback of `bsd256rt` (tag B256_a1_s0.675_b5_T130) equals the readback of every
  `figccsds128_ded256` point (job 617121, 2.5–4.5 dB), except `accept_max_discrepancy`, which equals 5·L_c at each
  SNR. Both jobs used the same `.so` (md5 2603…5a33).
- **Stream.** Both studies draw role `test` batch b from the same rule:
  - the regenerated 2.0 dB batch 0 reproduces the stored llr sha1 of job 620252;
  - the regenerated 2.5 dB batches 0 / 1 reproduce the per-batch sha1 of job 620252 and the combined sha1 of
    job 617121;
  - the 2.5 dB totals of the two jobs are identical (635 FE / 40,000 frames, effort 34,135,928).
- **Verdict.** The point has the same configuration and stream and is reused unchanged: `wcc_bsd256star.dat` row
  2.0 (source_job 620252).

### 6.3 Cost of W = W0 against W 64 by SNR (full curves; flag for TASK §3)

| Eb/N0 | W 64 retune: BP it./fr (incl.) | W = W0 = 1024, β 6.5: BP it./fr (incl.) | ratio excl. / incl. | p99.9 W 64 / W = W0 | W = W0 costs more? |
|---|---|---|---|---|---|
| 2.0 | 5450.8 (5898.3) | 11032.8 (12541.4) | **2.02 / 2.13** | 29,435 / 163,835 | **yes** |
| 2.5 | 2229.0 (2388.2) | 3408.9 (3845.1) | **1.53 / 1.61** | 29,435 / 163,835 | **yes** |
| 3.0 | 639.5 (677.5) | 664.2 (740.2) | **1.04 / 1.09** | 29,435 / 102,393 | **yes (slightly)** |
| 3.5 | 127.2 (133.4) | 88.1 (96.7) | 0.69 / 0.72 | 22,363 / 30,563 | mean no, p99.9 yes |
| 4.0 | 18.1 (18.8) | 9.5 (10.1) | 0.52 / 0.54 | 2,245 / 312 | no |

The worst case per frame is 163,835 (192,507 incl. scoring) against 29,435 (33,147) at every SNR, the same ratio as
the theoretical bounds. At equal β (Goal A) W = W0 costs more at 3.0 and 3.5 dB as well: 1.6–2.1 ×.

### 6.4 Candidate figure data (`figures/data/`, not plotted, nothing replaced)

| file | curve | points |
|---|---|---|
| `wcc_bsd2048.dat` | BSD-2048 transfer control: W 64, W0 1024, α 2, NMSA 0.75, β 5, T 155 | 2.0–4.25 |
| `wcc_bsd2048b256t.dat` | BSD-2048 with the BSD-256* parameters: W 64, α 1, NMSA 0.675, β 5, T 130 | 2.0–4.25 |
| `wcc_bsd2048rt.dat` | BSD-2048 dedicated W 64 retune: W 64, α 1.25, NMSA 0.675, β 5, T 130 | 2.0–4.25 |
| `wcc_bsd2048rtW_W1024_b6.5_a1.25.dat` | **separate candidate**: W = W0 = 1024, α 1.25, NMSA 0.675, β 6.5, T 130 | 2.0–4.0 |
| `wcc_bsd256star.dat` | BSD-256*: published `figccsds128_ded256` values plus the verified 2.0 dB point | 2.0–4.5 |
| `wcc_bsd256star_effort.dat` | BSD-256* effort and error statistics on the per-frame sample of job 620252 (same configuration and stream) | 2.0–4.0 |

- **Columns of the BSD-2048 files:** `ebn0 fer fe frames fer_lo fer_hi frames_paired frames_ext frames_more
  frames_new no_cw wrong_cw wrong_cw_ml effort effort_p99 effort_p999 effort_max effort_incl effort_incl_p99
  effort_incl_p999 effort_incl_max latency_mean latency_p99 latency_p999 latency_max peak_max peak_mean`.
- **Streams.** The `frames_*` columns keep the original paired-plan frames and the extension frames identifiable:
  - paired = original;
  - ext and moreW = Task 1 extensions;
  - new = WCC 4.25 dB.

## 7. Interpretation (agent's view, not approved)

1. **Reading of the CCSDS W result.** The Task 1 W pick changed W and β together. The gain comes from W: keeping
   W0 = 1024 paths instead of narrowing to 64 removes 66–71 % of the frame errors at fixed β, mostly no-codeword
   failures. β 6.5 only trades a few percent of FER for about half the effort. A statement like "at the same peak,
   keeping W = W0 paths gains ≈ 0.2–0.3 dB" is therefore a statement about W. The β 6.5 in the legend is an effort
   setting.
2. **Cost framing.**
   - At equal β, W = W0 costs 1.6–2.1 × the mean effort and 5.6 × the worst case.
   - With β 6.5 the mean effort falls below the W 64 / β 5 baseline from 3.5 dB on, but stays above it at 2.0–3.0 dB
     (2.02 / 1.53 / 1.04 ×).
   - For a paper centred on low average effort, the low-SNR cost and the worst case need stating next to the gain.
3. **β 6.5 also works at W 64.** It halves the mean effort at +0.4–1.2 % FER on these test frames. This is a TEST-frame
   observation, not a selection: Task 1 validation found the same for β 6 (§5 there). It is a journal item and does
   not change the ISIT configuration.
4. **For the 5G W study (W5G):** on CCSDS the W effect changes by only 2–3 % between β 5 and β 6.5. A fixed β = 5
   comparison should therefore measure the W effect without material confounding by β.
5. **Fig. 6.** The three W 64 BSD-2048 curves and BSD-256* now satisfy the coverage rule. Which BSD-2048 curve
   replaces the current one remains the author's decision. At 1e-5:
   - the retune and the BSD-256* parameters are within 0.006 dB of each other;
   - both are 0.04–0.05 dB ahead of the transfer;
   - W = W0 is 0.22 dB ahead of both.

   The five review-2 priorities are untouched and remain open.

## 8. Cost (sacct CPUTimeRAW)

| job | purpose | wall | core-h |
|---|---|---|---|
| 623419 | verification (bit identity, controls, BSD-256* reuse) | 2:10 | 1.16 |
| 623420_1–9 | Goal A controls (3.0 dB: tasks 1–2; 3.5 dB: tasks 3–9) | 9:24–12:53 | 51.04 |
| 623421_101–109 | Goal B, 4.25 dB, 9 shards | 38:48–38:51 | 186.36 |
| **total** | | 10:04–10:45 CET | **238.6** (estimate 345; soft budget 1000) |

No task failed and none was resubmitted. No Goal A or Goal B extension was needed: every Goal A cell has ≥ 339 FE and
every 4.25 dB point is ≤ 3.35e-6. Local work on the login node (smoke tests of 100 frames, `--skip-decode`
verification, collection about 1 min each) is not included.

## 9. Caveats and deviations

- **Location.** Mirror tree (§0); the main session copies `files_to_commit.txt` into beam_search.
- **moreW batches at 3.5 dB (deviation, accepted by the main session).** Goal A also decoded `bsd2048rt` and both
  controls on the 50 Task 1 moreW batches, so that the W 1024 / β 5 cell reaches ≥ 300 FE (it has 290 FE on the 302
  common fixed-W batches alone) and all four cells share 7.04M frames. As a side effect, the `bsd2048rt` 3.5 dB point
  of the candidate curve now has 1,185 FE / 7.04M frames (Task 1: 1,009 / 6.04M); the `frames_more` column of
  `wcc_bsd2048rt.dat` identifies the added frames. `bsd2048` and `bsd2048b256t` keep 6.04M frames at 3.5 dB.
- **Goal A is diagnostic.** Two SNRs, one α / NMSA / T (the W 64 selection); nothing was re-selected on TEST. The
  ratios are shared-portion (common-frame) estimates; the 3.0 dB frames are the Task 1 TEST frames of both existing
  cells, so the full-curve and shared-portion estimates coincide there.
- **Paired ratio CIs** use the log-Wald (delta) interval; with discordances like 4 / 0 the interval is approximate,
  and the exact McNemar p is the better test there.
- **4.25 dB stream.** The TEST role at 4.25 dB was drawn for the first time (no `snr4.25` results existed). The stop
  rule waits for the lowest-FER configuration, so the three configurations have the same frames but different FE
  counts; interleaved shards overshoot the stop by up to one in-flight batch per shard, and the decoded set is
  6,633 of the batch ids 0–7019 (shards progressed at slightly different rates; frames are i.i.d. across batches).
- **1e-5 crossings** interpolate log-linearly between 4.0 and 4.25 dB (W 64 curves) and between 3.5 and 4.0 dB
  (W = W0 curve). The W = W0 curve has no 4.25 dB point, so its 1e-5 gain against the W 64 curves has only a
  full-curve CI (independent bootstrap), no shared-portion CI. The ML/OSD-4 crossing lies between the database point
  (3.5 dB, 1.022e-5, 50 FE) and our OSD-4 (4.0 dB); EC reaches 1e-5 only at its last point (9.97e-6, 300 FE), so its
  crossing is not bracketed in ≥ 95 % of the bootstrap draws and has no CI.
- **BSD-256* effort quantiles** come from the job-620252 sample (same configuration and stream; the published
  points of job 617121 stored totals only), and 4.5 dB has mean effort only.
- **EC and BSD + completion** are journal-only: audit note, no runs (TASK §2).

## 10. Reproduction

Run from the mirror root (or the beam_search root once copied); sbatch from a clean shell
(`env -i HOME=$HOME PATH=/usr/bin:/bin:/usr/local/bin bash -lc '…'`); Python `.venv-isit` with the overlay on
`PYTHONPATH` (as in the sbatch files); never `uv run`.

```
PY=/home/pj9034/aSCED/.claude/worktrees/beam_search/.venv-isit/bin/python
$PY sweeps/isit_wcc_verify.py --skip-decode                   # local: (L), (C), (S) -> verdict_nodecode.json
$PY sweeps/isit_wcc_generate_manifest.py                      # -> sweeps/isit_wcc_manifest.csv
V=$(sbatch --parsable sweeps/isit_wcc_verify.sbatch)          # 623419 -> verdict.json
sbatch --dependency=afterok:$V --array=1-9 --job-name=isit_wcc_A sweeps/isit_wcc_array.sbatch       # 623420
sbatch --dependency=afterok:$V --array=101-109 --job-name=isit_wcc_B sweeps/isit_wcc_array.sbatch   # 623421
$PY sweeps/isit_wcc_collect.py                                # summary.json, provenance.json, figures/data/wcc_*.dat
python3 sweeps/isit_wcc_tables.py                             # markdown tables of this report
```
