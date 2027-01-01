# WP F2A report: Fig. 2(a) width grid at 3 dB (width round, 2027-01-01)

> **Landed (main session, 2027-01-01).** Written in the mirror tree named below, then copied 1:1 into beam_search (files of `files_to_commit.txt`) and committed; raw outputs and logs were copied to beam_search `RESULTS/isit_f2a/` and `sweeps/logs/width_round/` (gitignored). Paths below that point to the mirror now exist at the same relative path in beam_search.


Scope: TASK §2 "Fig. 2(a), pruning at 3 dB" and the TASK §3 measurements. The data name is `fig1a_*_snr30`. The
setup is 5G BG2 (132,66), Z_c 11, at Eb/N0 = 3.0 dB. The curves are wt(s) (sim. `unsat`), S_Ye (`qbeam`), S_2
(`S1`) and the genie, at B ∈ {32, 64, 128, 256, 512, 1024, 2048}, with W0 = B/2 and **W = min(W0, 64)**. All other
settings are those of the Table I row (T 155 incl. the root, I 5, esD5K5, max_unsat, prune after the chunk,
NMSA 0.75). S_Ye changes only the prune score. The genie is S1 ranking plus the transmitted path kept first at
every prune (= Table I v11). No new OSD-4 runs. The W = W0 study is WP W5G.
Everything is in the **mirror tree** `/home/pj9034/aSCED/.claude/worktrees/sim-orchestrator-6e0478/width_round/`,
because beam_search refused the write (PLAN rule). Published `docs/isit/figures/data` is unchanged (md5 67/67 OK).
Nothing was committed.

## Bottom line

- **The grid is complete: 28/28 points on identical frames.** The frames are 1.5e6 per point (stream role 5,
  batches [0,75) × 20000). Every point has ≥ 396 FE (minimum: genie B 32). The observed peak equals B at every
  point and the parallel BP depth is ≤ 155. One library build was used. No task failed, nothing was resubmitted,
  and no top-up was needed.
- **The code path is bit-identical to the plotted revision points.** S1 B 32/64/256 on batches [0,50) reproduce
  `RESULTS/isit_revision/beam` exactly: every JSON aggregate and npz array matches, with the same LLR digest
  `e0508f64…`. S1 B 2048 is also **identical to W5G's B2048_W64 run at 3 dB**, on the same frames and in every
  aggregate and array, over batches [0,50). On [50,75) the error sets match.
- **Score ordering at equal B (paired, same frames):**
  - S1 cuts the FER to 0.51–0.54 × wt(s) and S_Ye for B ≤ 128.
  - The advantage shrinks with width: S1 / wt(s) is 0.59 at B 256, 0.68 at 512, 0.74 at 1024 and 0.83 at 2048.
  - S_Ye is never better than wt(s). The ratio S_Ye / wt(s) is 1.02–1.08, with p < 0.05 at B 32, 64, 256, 512
    and 1024.
  - The genie is flat in B (2.6–3.1e-4) and rises slightly with B: B 2048 / B 256 = 1.04 [1.02, 1.05].
  - The S1-to-genie gap closes from 4.37 × (B 32) to 1.11 × (B 2048).
- **Effort:** S1 and the genie cost +4.3 to +6.4 BP-iteration equivalents per frame over wt(s) and S_Ye at equal B
  (Bethe scoring). Mean charged effort grows from 66 (B 32) to 214 (B 2048) for S1.
- **Actual cost:** 66.6 core-h (sacct CPUTimeRAW, job 623422, 24 tasks COMPLETED), against an estimate of 118.9.

## 1. Frames and code path

- **Frames:** `isit_transfer_common.frames`, role "revision" (id 5), MASTER_SEED 20261215, 3.0 dB, batch 20000.
  Batches [0,50) are the frames of the plotted S1 B 32/64/256 points and of the Fig. 3 headline at 3 dB (jobs
  617202/617203). Batches [50,75) extend the same stream. Every point uses exactly batches [0,75), so the paired
  estimates on the shared frames **equal the full-curve estimates**: there are no extensions beyond the common
  portion.
- **Why not the frames of every plotted point?** Only the revision points (S1 B 32/64/256) can be regenerated
  frame for frame. The wt(s), S_Ye, S1 B 128 and genie B 128 points come from T 1000 `Simulation_Env` runs
  (default seed, 32 threads, stop at ≥ 300 FE, no per-frame records). Genie B 256 and all B 256 Table I values come
  from a simulate run with seed 2026121030. **These points got matched controls on the role-5 frames.** Their
  published values stay untouched and are compared in §3.
- **Runner:** `sweeps/isit_f2a_run.py` imports the verified `isit_rev_beam_run.py` unchanged from beam_search. It
  registers the 28 variants (ablation row + W/W0). S1 goes through the revision's own `build_config`. unsat, qbeam
  and genie use the same row → config chain with score-specific readback asserts. For unsat, the lib's scored
  counter is 0 by design, so the prune-step reconstruction asserts that instead.
- **Library:** channel-code-lib2 isit-ablation @06e3651, NOMS overlay, .so md5 26032045a3a0721e2de570a79ba45a33.
  It is checked in every task (commit, clean tree, md5).
- **Scoring charge (TASK §3):** +1 BP-iteration equivalent per Bethe-scored candidate for S1 and the genie; none
  for wt(s) and S_Ye, as in Table I. For transparency, S_Ye ranks 4.2–6.0 candidates per frame on average, which
  is not charged.
- **Bit-identity files:**
  - `RESULTS/isit_f2a/bitid_smoke.json`: pre-launch, batches [0,2), 18 arrays, identical.
  - `RESULTS/isit_f2a/bitid_full.json`: full shard 0, all three twins identical, plus the W5G overlap above.

## 2. Results (common frames, 1.5e6 frames per point)

FER with a Clopper–Pearson 95 % CI. The columns are:
- no-cw = output is not a codeword (detected); wrong-cw = output is a wrong codeword.
- ML / Pr / SNF = oracle classes: ML-type; pruned; survived-not-found (stop rule or budget). found-not-selected is 0
  everywhere.
- Effort is BP iterations per frame, shown as mean / p99 / p99.9 / observed max. "charged" adds the scoring charge.
- Depth = parallel BP iteration depth (latency), shown as mean / p99 / p99.9 / observed max.
- Bound = theoretical worst case (see §4).

| curve | B | W/W0 | FE | FER [95 % CI] | no-cw / wrong-cw | ML / Pr / SNF | effort BP | effort charged | peak mean / max | depth | bound BP / charged |
|---|---|---|---|---|---|---|---|---|---|---|---|
| wt(s) | 32 | 16/16 | 3263 | 2.175e-3 [2.10, 2.25] | 42 / 3221 | 209 / 2994 / 60 | 61.6 / 941 / 1752 / 4315 | = BP | 4.70 / 32 | 10.3 / 50 / 75 / 155 | 4315 |
| wt(s) | 64 | 32/32 | 2029 | 1.353e-3 [1.29, 1.41] | 0 / 2029 | 228 / 1731 / 70 | 80.2 / 1560 / 2866 / 7666 | = BP | 6.08 / 64 | 10.3 / 50 / 70 / 145 | 8315 |
| wt(s) | 128 | 64/64 | 1348 | 8.99e-4 [8.51, 9.48] | 0 / 1348 | 245 / 1016 / 87 | 104.5 / 2479 / 5098 / 9585 | = BP | 8.07 / 128 | 10.3 / 50 / 70 / 105 | 15995 |
| wt(s) | 256 | 64/128 | 1155 | 7.70e-4 [7.26, 8.16] | 0 / 1155 | 249 / 814 / 92 | 115.5 / 3038 / 5737 / 10231 | = BP | 10.29 / 256 | 10.3 / 50 / 70 / 105 | 16635 |
| wt(s) | 512 | 64/256 | 908 | 6.05e-4 [5.67, 6.46] | 0 / 908 | 252 / 550 / 106 | 137.5 / 4788 / 7644 / 10868 | = BP | 13.27 / 512 | 10.3 / 50 / 70 / 95 | 18555 |
| wt(s) | 1024 | 64/512 | 748 | 4.99e-4 [4.64, 5.36] | 0 / 748 | 255 / 375 / 118 | 169.3 / 4788 / 12085 / 14711 | = BP | 16.91 / 1024 | 10.3 / 50 / 70 / 90 | 23035 |
| wt(s) | 2048 | 64/1024 | 622 | 4.15e-4 [3.83, 4.49] | 0 / 622 | 265 / 215 / 142 | 209.3 / 4788 / 21576 / 24310 | = BP | 21.18 / 2048 | 10.3 / 50 / 70 / 90 | 32635 |
| S_Ye | 32 | 16/16 | 3324 | 2.216e-3 [2.14, 2.29] | 72 / 3252 | 200 / 3062 / 62 | 61.7 / 941 / 1753 / 4315 | = BP | 4.70 / 32 | 10.3 / 50 / 75 / 155 | 4315 |
| S_Ye | 64 | 32/32 | 2096 | 1.397e-3 [1.34, 1.46] | 0 / 2096 | 225 / 1800 / 71 | 80.2 / 1560 / 2867 / 8315 | = BP | 6.08 / 64 | 10.3 / 50 / 70 / 155 | 8315 |
| S_Ye | 128 | 64/64 | 1369 | 9.13e-4 [8.65, 9.62] | 0 / 1369 | 243 / 1040 / 86 | 104.5 / 2479 / 5099 / 10872 | = BP | 8.07 / 128 | 10.3 / 50 / 70 / 115 | 15995 |
| S_Ye | 256 | 64/128 | 1197 | 7.98e-4 [7.53, 8.45] | 0 / 1197 | 243 / 863 / 91 | 115.5 / 3038 / 5738 / 11509 | = BP | 10.29 / 256 | 10.3 / 50 / 70 / 115 | 16635 |
| S_Ye | 512 | 64/256 | 982 | 6.55e-4 [6.14, 6.97] | 0 / 982 | 248 / 632 / 102 | 137.5 / 4788 / 7645 / 10861 | = BP | 13.27 / 512 | 10.3 / 50 / 70 / 95 | 18555 |
| S_Ye | 1024 | 64/512 | 784 | 5.23e-4 [4.87, 5.61] | 0 / 784 | 253 / 412 / 119 | 169.3 / 4788 / 12087 / 15349 | = BP | 16.91 / 1024 | 10.3 / 50 / 70 / 95 | 23035 |
| S_Ye | 2048 | 64/1024 | 633 | 4.22e-4 [3.90, 4.56] | 0 / 633 | 263 / 229 / 141 | 209.3 / 4788 / 21581 / 24308 | = BP | 21.18 / 2048 | 10.3 / 50 / 70 / 90 | 32635 |
| S_2 (S1) | 32 | 16/16 | 1730 | 1.153e-3 [1.10, 1.21] | 35 / 1695 | 243 / 1400 / 87 | 61.7 / 942 / 1751 / 4315 | 66.0 / 1068 / 2037 / 5115 | 4.70 / 32 | 10.3 / 50 / 75 / 155 | 4315 / 5115 |
| S_2 (S1) | 64 | 32/32 | 1071 | 7.14e-4 [6.72, 7.58] | 0 / 1071 | 252 / 700 / 119 | 80.5 / 1561 / 2871 / 8315 | 86.0 / 1749 / 3317 / 9850 | 6.08 / 64 | 10.3 / 50 / 70 / 155 | 8315 / 9851 |
| S_2 (S1) | 128 | 64/64 | 724 | 4.83e-4 [4.48, 5.19] | 0 / 724 | 261 / 326 / 137 | 104.7 / 2481 / 5107 / 13429 | 110.8 / 2728 / 5873 / 15856 | 8.07 / 128 | 10.3 / 50 / 70 / 135 | 15995 / 18939 |
| S_2 (S1) | 256 | 64/128 | 681 | 4.54e-4 [4.21, 4.89] | 0 / 681 | 261 / 283 / 137 | 115.7 / 3039 / 5747 / 15350 | 120.8 / 3278 / 6511 / 18034 | 10.29 / 256 | 10.3 / 50 / 70 / 145 | 16635 / 19579 |
| S_2 (S1) | 512 | 64/256 | 613 | 4.09e-4 [3.77, 4.42] | 0 / 613 | 262 / 210 / 141 | 137.6 / 4788 / 7652 / 15989 | 142.4 / 4788 / 8543 / 18544 | 13.27 / 512 | 10.3 / 50 / 70 / 135 | 18555 / 21627 |
| S_2 (S1) | 1024 | 64/512 | 552 | 3.68e-4 [3.38, 4.00] | 0 / 552 | 263 / 138 / 151 | 169.3 / 4788 / 12090 / 20469 | 174.1 / 4788 / 13360 / 23408 | 16.91 / 1024 | 10.3 / 50 / 70 / 135 | 23035 / 26491 |
| S_2 (S1) | 2048 | 64/1024 | 514 | 3.43e-4 [3.14, 3.74] | 0 / 514 | 268 / 89 / 157 | 209.3 / 4788 / 21583 / 27504 | 214.3 / 4788 / 23734 / 30827 | 21.18 / 2048 | 10.3 / 50 / 70 / 115 | 32635 / 36987 |
| genie | 32 | 16/16 | 396 | 2.64e-4 [2.39, 2.91] | 0 / 396 | 243 / 0 / 153 | 60.9 / 942 / 1592 / 3989 | 65.0 / 1068 / 1847 / 4721 | 4.70 / 32 | 10.3 / 50 / 70 / 145 | 4315 / 5115 |
| genie | 64 | 32/32 | 422 | 2.81e-4 [2.55, 3.09] | 0 / 422 | 252 / 0 / 170 | 80.1 / 1561 / 2871 / 6071 | 85.5 / 1749 / 3316 / 7158 | 6.08 / 64 | 10.3 / 50 / 70 / 120 | 8315 / 9851 |
| genie | 128 | 64/64 | 444 | 2.96e-4 [2.69, 3.25] | 0 / 444 | 260 / 0 / 184 | 104.6 / 2481 / 5107 / 11511 | 110.6 / 2728 / 5872 / 13557 | 8.07 / 128 | 10.3 / 50 / 70 / 120 | 15995 / 18939 |
| genie | 256 | 64/128 | 445 | 2.97e-4 [2.70, 3.26] | 0 / 445 | 261 / 0 / 184 | 115.6 / 3039 / 5746 / 12151 | 120.7 / 3278 / 6511 / 14197 | 10.29 / 256 | 10.3 / 50 / 70 / 120 | 16635 / 19579 |
| genie | 512 | 64/256 | 452 | 3.01e-4 [2.74, 3.30] | 0 / 452 | 262 / 0 / 190 | 137.6 / 4788 / 7652 / 14071 | 142.3 / 4788 / 8543 / 16245 | 13.27 / 512 | 10.3 / 50 / 70 / 120 | 18555 / 21627 |
| genie | 1024 | 64/512 | 456 | 3.04e-4 [2.77, 3.33] | 0 / 456 | 263 / 0 / 193 | 169.3 / 4788 / 12090 / 18551 | 174.1 / 4788 / 13359 / 21109 | 16.91 / 1024 | 10.3 / 50 / 70 / 120 | 23035 / 26491 |
| genie | 2048 | 64/1024 | 462 | 3.08e-4 [2.81, 3.37] | 0 / 462 | 268 / 0 / 194 | 209.3 / 4788 / 21583 / 25575 | 214.3 / 4788 / 23734 / 28511 | 21.18 / 2048 | 10.3 / 50 / 70 / 100 | 32635 / 36987 |

In the FER column, the CI bounds are in the units of the point estimate. The full-precision table and the per-step
candidate counts are in `RESULTS/isit_f2a/summary.{md,json}`.

- **Reference:** the OSD-4 line at 3 dB is 2.245e-4 (301 FE / 1,340,600; `RESULTS/osd4_5g/snr3.0`, existing
  `fig1a_osd4_snr30.dat`). **OSD-4 is not ML.** The ML-type oracle class counts 243–268 errors out of 1.5e6 at
  every B and score (1.6–1.8e-4), so it sits **below** the OSD-4 FER.
- **Error mix with width (S1):** pruned errors fall from 1400 (B 32) to 89 (B 2048). ML-type stays at 243–268
  and SNF at 87–157. At B 2048 the remaining S1 errors are 52 % ML-type, 31 % SNF and 17 % pruned.
- **No-codeword outputs** occur only at B 32 (wt(s) 42, S_Ye 72, S1 35). For B ≥ 64 every failure is a wrong
  codeword.

## 3. Audit of the plotted `fig1a_*_snr30` points

| point | source | config vs curve | published FER (FE) | common FER (FE) | pub / common [95 % CI] |
|---|---|---|---|---|---|
| wt(s) B 128 | beam_fpw 0001 (T 1000, simulate) | match (W 64, W0 64, no prune score = v04) | 9.21e-4 (435) | 8.99e-4 (1348) | 1.03 [0.92, 1.14] |
| wt(s) B 256 | beam_fpw 0005 | match | 7.02e-4 (422) | 7.70e-4 (1155) | 0.91 [0.82, 1.02] |
| wt(s) B 512 | beam_fpw 0009 | match | 6.32e-4 (445) | 6.05e-4 (908) | 1.04 [0.93, 1.17] |
| wt(s) B 1024 | beam_fpw 0013 | match | 4.84e-4 (431) | 4.99e-4 (748) | 0.97 [0.86, 1.09] |
| wt(s) B 2048 | beam_fpw 0017 | match | 4.25e-4 (422) | 4.15e-4 (622) | 1.02 [0.91, 1.16] |
| S_Ye B 128 / 256 / 2048 | prune_qbeam 0001 / 0005 / 0009 | match (= v05, prune score only) | 8.66e-4 / 7.50e-4 / 4.52e-4 | 9.13e-4 / 7.98e-4 / 4.22e-4 | 0.95 / 0.94 / 1.07 (all CIs ∋ 1) |
| S1 B 32 / 64 / 256 | isit_revision B32 / B64 / B256 (role 5) | match (16/16, 32/32, 64/128) | 1.129e-3 / 7.10e-4 / 4.44e-4 | 1.153e-3 / 7.14e-4 / 4.54e-4 | same frames: [0,50) ⊂ [0,75), bit-identical there |
| S1 B 128 | prune_scores 0001 (T 1000) | match (64/64) | 4.89e-4 (423) | 4.83e-4 (724) | 1.01 [0.90, 1.14] |
| **genie B 128** | prune_scores 0029 "GA" | **no**: the other survivors are ranked by **wt(s)** (prune_score ''), whereas the curve's genie (Table I v11) ranks them by S1 | 3.09e-4 (437) | 2.96e-4 (444), v11 genie | 1.04 [0.91, 1.19] (different config and sample) |
| genie B 256 | isit_ablation 0023 (v11) | match | 2.99e-4 (444) | 2.97e-4 (445) | 1.01 [0.88, 1.15] |
| wt(s) B 32 (not plotted) | beam_fpw 0021 (bw16 fpw16) | match | 2.18e-3 (429) | 2.175e-3 (3263) | unplotted point, confirmed |

Every W = min(W0, 64) check passes, and all settings except the genie B 128 ranking match their curve. **All
published values agree with the common-frame controls** (every 95 % CI contains 1). The published genie B 128
point is left untouched and its difference is documented here and in the candidate headers. The candidate genie
curve uses v11 at every B.

## 4. Effort: observed vs theoretical bounds

Bound per frame with T = 155 (root + 30 rounds of I = 5):
- Children per round are 2^r up to the first prune at r* = log2 B, then 2W.
- **BP bound** = 5 · (1 + Σ_{r ≤ r*} 2^r + (30 − r*) · 2W).
- **Scored bound** = B + (29 − r*) · 2W (no prune after the last round).
- **Peak bound** = B; **depth bound** = 155.

This reproduces the handoff's 16,635 / 19,579 at B 256.

| B | bound BP / charged | max observed: wt(s) / S_Ye / S1 (BP) | S1 charged max |
|---|---|---|---|
| 32 | 4315 / 5115 | 4315 / 4315 / 4315 (bound reached) | 5115 (bound reached) |
| 64 | 8315 / 9851 | 7666 / 8315 / 8315 | 9850 |
| 128 | 15995 / 18939 | 9585 / 10872 / 13429 | 15856 |
| 256 | 16635 / 19579 | 10231 / 11509 / 15350 | 18034 |
| 512 | 18555 / 21627 | 10868 / 10861 / 15989 | 18544 |
| 1024 | 23035 / 26491 | 14711 / 15349 / 20469 | 23408 |
| 2048 | 32635 / 36987 | 24310 / 24308 / 27504 | 30827 |

- The observed peak reaches B at every point. The observed depth stays at or below the bound of 155; it reaches
  155 only at B 32 and B 64.
- Percentiles are exact, taken from the merged per-frame histograms. p99 saturates at 4788 BP iterations for
  B ≥ 512: it is then set by the frames that reach the full-width rounds, and identical across scores.
- The mean charged effort for S1 over wt(s) at equal B is +4.4 (B 32) … +6.4 (B 128) … +5.0 (B 2048).

## 5. Paired comparisons at equal B (same 1.5e6 frames)

"Ratio" is FER_A / FER_B with an exact conditional 95 % CI given the discordant pairs. p is the exact McNemar
p-value. Discordant counts are given as only-A / only-B / both.

| B | S1 vs wt(s) | S1 vs S_Ye | S_Ye vs wt(s) | S1 vs genie |
|---|---|---|---|---|
| 32 | 0.530 [0.517, 0.544]; 232 / 1765 / 1498 | 0.520 [0.507, 0.535]; 271 / 1865 / 1459 | 1.019 (p 0.048); 493 / 432 / 2831 | 4.37 [4.32, 4.37]; 1334 / 0 / 396 |
| 64 | 0.528 [0.513, 0.545]; 118 / 1076 / 953 | 0.511 [0.496, 0.528]; 143 / 1168 / 928 | 1.033 (p 0.004); 297 / 230 / 1799 | 2.54 [2.51, 2.54]; 649 / 0 / 422 |
| 128 | 0.537 [0.523, 0.555]; 51 / 675 / 673 | 0.529 [0.514, 0.547]; 59 / 704 / 665 | 1.016 (p 0.22); 143 / 122 / 1226 | 1.63 [1.61, 1.63]; 280 / 0 / 444 |
| 256 | 0.590 [0.578, 0.606]; 25 / 499 / 656 | 0.569 [0.556, 0.586]; 32 / 548 / 649 | 1.036 (p 0.0015); 105 / 63 / 1092 | 1.53 [1.51, 1.53]; 236 / 0 / 445 |
| 512 | 0.675 [0.662, 0.694]; 18 / 313 / 595 | 0.624 [0.612, 0.641]; 18 / 387 / 595 | 1.081 (p 4e-13); 92 / 18 / 890 | 1.36 [1.34, 1.36]; 161 / 0 / 452 |
| 1024 | 0.738 [0.725, 0.757]; 11 / 207 / 541 | 0.704 [0.693, 0.722]; 10 / 242 / 542 | 1.048 (p 2e-6); 47 / 11 / 737 | 1.21 [1.19, 1.21]; 96 / 0 / 456 |
| 2048 | 0.826 [0.819, 0.843]; 3 / 111 / 511 | 0.812 [0.802, 0.830]; 5 / 124 / 509 | 1.018 (p 0.052); 19 / 8 / 614 | 1.11 [1.10, 1.11]; 52 / 0 / 462 |

The "S_Ye vs wt(s)" ratio is the inverse of the collected "unsat vs qbeam" ratio; its CIs are in summary.md. The
only-B count for S1 vs genie is 0 at every B (the genie never fails where S1 succeeds), so the upper CI bound equals
the point estimate. Charged effort at equal B is nearly identical for S1 and the genie (1.0 apart at B 32, 0.5 at
B 64, ≤ 0.2 from B 128 on), and for wt(s) and S_Ye (± 0.1).

**Cross-B pairs on the same frames.** The first three rows are the paper's "same FER with fewer decoders" claims
(handoff §6.1).

| pair | ratio [95 % CI] | discordant | p | charged effort A / B |
|---|---|---|---|---|
| S1 B 64 vs wt(s) B 256 | 0.927 [0.886, 0.971] | 286 / 370 / 785 | 0.0012 | 86.0 / 115.5 |
| S1 B 128 vs wt(s) B 1024 | 0.968 [0.922, 1.017] | 151 / 175 / 573 | 0.20 | 110.8 / 169.3 |
| **S1 B 256 vs wt(s) B 2048** | **1.095 [1.044, 1.145]** | 148 / 89 / 533 | 1.5e-4 | 120.8 / 209.3 |
| S1 B 2048 vs S1 B 256 | 0.755 [0.737, 0.780] | 18 / 185 / 496 | 4e-36 | 214.3 / 120.8 |
| wt(s) B 2048 vs B 256 | 0.539 [0.531, 0.550] | 11 / 544 / 611 | 6e-145 | 209.3 / 115.5 |
| S_Ye B 2048 vs B 256 | 0.529 [0.523, 0.539] | 8 / 572 / 625 | 2e-157 | 209.3 / 115.5 |
| genie B 2048 vs B 256 | 1.038 [1.017, 1.049] | 20 / 3 / 442 | 5e-4 | 214.3 / 120.7 |

## 6. B 256: Table I sample vs Fig. 3 sample (record)

As the author asked, the candidate Fig. 2(a) (`*_cand_tableI256.dat`) uses the **Table I ablation values at B 256**
for both panels. Those values are lib simulate runs, seed 2026121030, 32 threads, stopped at ≥ 300 FE, build
`feature/isit-ablation`, T 155:

| curve | Table I (ablation row) | FE / frames | FER | effort BP / charged | ML / pruned / SNF | common role-5 FER (FE) | Table I / common [95 % CI] |
|---|---|---|---|---|---|---|---|
| S1 | v00 (0001) | 420 / 840,386 | 5.00e-4 | 115.53 / 120.57 | 168 / 193 / 59 | 4.54e-4 (681) | 1.10 [0.98, 1.24] |
| wt(s) | v04 (0005) | 435 / 561,737 | 7.74e-4 | 115.22 / — | 99 / 308 / 28 | 7.70e-4 (1155) | 1.01 [0.90, 1.12] |
| S_Ye | v05 (0006) | 449 / 546,468 | 8.22e-4 | 115.20 / — | 94 / 328 / 27 | 7.98e-4 (1197) | 1.03 [0.92, 1.15] |
| genie | v11 (0023) | 444 / 1,484,718 | 2.99e-4 | 115.39 / 120.39 | 295 / 0 / 149 | 2.97e-4 (445) | 1.01 [0.88, 1.15] |

**The Fig. 3 sample at 3 dB is a different sample.** It is S1 B 256 on role 5, batches [0,50) (revision jobs
617202/617203): 4.44e-4 (444 FE / 1e6 frames), effort 115.83 / 120.88. It is **bit-identical to F2A S1_B256
shard 0**. The configuration is the same as Table I v00, and Table I / Fig. 3 = 1.13 [0.98, 1.29], i.e. sampling
noise. The F2A common-frame value (1.5e6 frames incl. the Fig. 3 frames) is 4.54e-4.

## 7. Candidate data (not plotted; published files untouched)

`docs/isit/width_round/f2a/figures/data/` (mirror) + `manifest.json`. Columns: `B fer fe effort frames fer_lo
fer_hi effort_charged W W0`. The first four columns match the published `fig1a_*` format (effort = BP only).

- **(a) `fig1a_<score>_snr30_cand_tableI256.dat`** (author's rule): the common-frame points, with the B 256 row
  replaced by the Table I value. The header records the source and the sample.
- **(b) `fig1a_<score>_snr30_cand_common.dat`**: all seven B from the common role-5 frames. This is a fully paired
  curve with no sample mixing.
- `<score>` ∈ {unsat, qbeam, S1, genie}. The OSD-4 line stays in the existing `fig1a_osd4_snr30.dat` (no new run).

## 8. Flags for the coauthors (no action taken; the five review priorities stay open)

1. **"B 256 matches the old B 2048 beam" does not hold on paired frames.** S1 B 256 / wt(s) B 2048 = **1.095
   [1.044, 1.145]** (p 1.5e-4), where the paper's number was 1.04 (unpaired). "S1 B 128 ≈ wt(s) B 1024" holds
   (0.97 [0.92, 1.02]). "S1 B 64 ≈ wt(s) B 256" holds with S1 slightly better (0.93 [0.89, 0.97]).
2. **Variant (a) makes the S1 curve non-monotonic at B 256:** 4.83e-4 (B 128) → **5.00e-4** (Table I) → 4.09e-4
   (B 512). This comes from mixing samples (Table I / common = 1.10 [0.98, 1.24]). Variant (b) is monotonic
   (4.54e-4 at B 256).
3. **The S1 advantage over wt(s) and S_Ye is width-dependent.** It is about 0.53 up to B 128 and 0.83 at B 2048.
   The handoff's "4–8× fewer concurrent decoders" holds at B 64 → 256 (4×) and B 128 → 1024 (8×), but not at
   B 256 → 2048 (item 1).
4. **Genie:** its FER rises slightly with B (+4 % from B 256 to 2048, p 5e-4) because the wider beam finds more
   competitors, so SNF and ML-type grow. Its errors are ML-type (58–61 %) plus survived-not-found (39–42 %), with
   no pruned errors. The published genie B 128 point is a different configuration (wt(s)-ranked genie), see §3.
5. **S_Ye is never better than wt(s)** (1.02–1.08 ×, p < 0.05 at 5 of 7 widths) at equal effort.

## 9. Jobs and cost

| job | tasks | content | state | core-h (sacct CPUTimeRAW) |
|---|---|---|---|---|
| 623422 | 1–12 | shard 0 = batches [0,50), 4 scores × {B 32–256}, {512, 1024}, {2048} | 12 COMPLETED | — |
| 623422 | 13–24 | shard 1 = batches [50,75), same grouping | 12 COMPLETED | — |
| total | 24 | 28 points × 1.5e6 frames | 24 COMPLETED, 0 resubmitted, 0 top-ups | **66.6** (estimate 118.9) |

- The longest task was qbeam B 512 + 1024, shard 0, at 14.4 min. S_Ye costs more wall time at wide beams, because
  it tracks the per-VN LLR sums every iteration.
- The local pre-launch smoke ran on the login node: ≈ 0.1 core-h.

## 10. Files (mirror tree; committable list in `files_to_commit.txt`)

Scripts:
- `sweeps/isit_f2a_run.py`: the runner.
- `sweeps/isit_f2a_bitid.py`: the smoke and full checks and the W5G overlap.
- `sweeps/isit_f2a_generate_manifest.py` and `sweeps/isit_f2a_manifest.csv`.
- `sweeps/isit_f2a_array.sbatch`.
- `sweeps/isit_f2a_collect.py`.

Results:
- `RESULTS/isit_f2a/{summary.json, summary.md, provenance.json, cost_estimate.json, bitid_smoke.json,
  bitid_full.json}`.
- The candidate data in `docs/isit/width_round/f2a/figures/data/`.
- Raw per-shard outputs: `RESULTS/isit_f2a/raw/snr3/*.{json,npz}` (99 MB). **Do not commit or share these.**

Rerun the collection:
`<beam_search>/.venv-isit/bin/python sweeps/isit_f2a_collect.py` from the mirror root.
