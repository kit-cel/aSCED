# Sec. IV-C, Task 1: retuned BSD-2048 on CCSDS (128,64)

Self-contained report of the dedicated parameter optimisation of BSD-2048 (author's TASK 1 in
`docs/isit/sec4c_ccsds128/TASK.md`, study design `PLAN.md` §1–2). Stage log: `STATUS.md` (this folder).
All paths are relative to the beam_search worktree root, the target location of this study. For where the files were
written, see §0. **The recommendations in §11 are the agent's and have not been approved by the author.**

## 0. Where the files are (read first)

The agent could not write into the beam_search worktree: the Write tool is confined to the agent's session worktree,
and a shell write there was refused by the permission classifier. Every file of this study was therefore written 1:1
into the mirror tree `/home/pj9034/aSCED/.claude/worktrees/sim-orchestrator-6e0478/sec4c_rt2048/`
(`sweeps/sec4c_rt2048_*`, `RESULTS/sec4c_rt2048/`, `docs/isit/sec4c_ccsds128/rt2048/`). The scripts read the existing
ISIT modules read-only from `/home/pj9034/aSCED/.claude/worktrees/beam_search/sweeps`, and every output path is
absolute (`ROOT` = the tree holding the script). Nothing in the beam_search worktree was modified. The figure-data md5
check passes (§10). To land the study, the main session copies the mirror into beam_search (command in
`files_to_commit.txt`).

**Landed (main session, 2026-12-31).** The main session copied the files of `files_to_commit.txt` into beam_search
and committed them; the raw outputs (`RESULTS/sec4c_rt2048/`, 565 MB) and job logs (`sweeps/logs/sec4c_rt2048/`)
were also copied there, uncommitted (gitignored). The mirror tree was left unchanged.

## 1. Answer in brief

**Fixed W (W 64; the study asked for).**
- **Selection.** Validation selects **α 1.25, NMSA scale 0.675, β 5, T 130**. On TEST it gains **+0.060 / +0.054 /
  +0.050 dB** over the transferred 5G parameters at FER 1e-2 / 1e-3 / 1e-4. The paired 95 % CIs are [0.048, 0.073] /
  [0.045, 0.064] / [0.041, 0.059].
- **Cost.** Mean effort is 0.91–0.92 × transfer, and worst-case latency drops from 155 to 130 BP iterations.
- **No gain over the BSD-256 parameters.** The BSD-256-tuned parameters (α 1, scale 0.675, β 5, T 130) are as good:
  the difference is +0.000 / +0.003 / +0.002 dB, all CIs include 0. A dedicated BSD-2048 optimisation adds nothing
  beyond them.
- **Against the other decoders.** The retuned BSD-2048 **equals the existing EC** within the paired CIs at every SNR,
  at 1/2–1/10 of its effort. It is **0.11 / 0.06 dB behind NN-MBS** at 1e-2 / 1e-3 and ≈ 0.04 dB behind at NN-MBS's
  last point (3.5 dB, 1.34e-4). Retuning closes about half of the transfer configuration's gap to NN-MBS (0.17 /
  0.12 dB).

**W study (reported separately; same peak of 2048).**
- **Beam width W is the dominant lever.** FER falls monotonically from W 32 to W 1024 at fixed W0 = 1024.
- **The pick.** The same selection rule, applied across W, picks **W 1024 (= W0), α 1.25, scale 0.675, β 6.5, T 130**
  (frozen `w_selection.json`).
- **TEST gains.** It gains **+0.31 / +0.25 / +0.24 dB over the fixed-W retuned BSD-2048** and **+0.31 / +0.23 / +0.22 dB
  over EC**, all paired CIs ≥ 0.20 dB. It is **0.20 / 0.19 dB better than NN-MBS** at 1e-2 / 1e-3, and 0.26–0.33 dB
  from ML / OSD-4.
- **Cost.** Mean effort is below transfer at 3.0–4.0 dB (0.95 / 0.63 / 0.48 ×) but above it at 2.0 / 2.5 dB
  (1.86 / 1.41 ×). Worst-case latency is 130, the same as the fixed-W retuned configuration.

## 2. Setup

| item | value |
|---|---|
| code | CCSDS (128,64), `itc.build_code("CCSDS_128_64")` |
| library | channel-code-lib2 `feature/isit-transfer-noms` @ **06e3651**, overlay build `/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation/build/noms-cp313/pkg`, `.so` md5 **26032045a3a0721e2de570a79ba45a33** (asserted by `itc.require_overlay()` in every job) |
| python | `/home/pj9034/aSCED/.claude/worktrees/beam_search/.venv-isit/bin/python` (conda `asced`, `PYTHONDONTWRITEBYTECODE=1`; never `uv run`) |
| architecture (fixed) | B = 2048 (peak), W0 = 1024, W = 64, I = 5 root and child rounds, `max_unsat` split, inherited BP messages, prune score S_α = bethe_msg + α·pm_ch, L_split = 30 (clamp), esD5K5 stop (64 distinct), no completion |
| tuned | NMSA scale, α, β (`accept_max_discrepancy`), T (round budget) |
| streams | search: role `rt2048_search` (id 9); validation: role `rt2048_valid` (id 10); test: the common TEST frames (role `test`, paired batch plan `sweeps/isit_ec128_bigB_batches.json`) plus extension TEST batches. Seeds `[20261215, 3, round(1000·Eb/N0), role id, batch]`, 20000 frames per batch |

Configurations (readback, asserted in every job; the diff is against the readback of `bb.config_wide("bsd2048")`):

| name | α | NMSA scale | β | T | readback diff vs transferred BSD-2048 |
|---|---|---|---|---|---|
| (1) transfer, `bsd2048` | 2 | 0.75 | 5 | 155 | none (bit-identical to the stored BSD-2048, §3) |
| (2) BSD-256-tuned, `bsd2048b256t` | 1 | 0.675 | 5 | 130 | alpha, nonzero_weights.pm_ch, ms_scale, T |
| (3) retuned, `bsd2048rt` | **1.25** | **0.675** | **5** | **130** | alpha, nonzero_weights.pm_ch, ms_scale, T |

All other readback fields are identical: `beam_width` 64, `first_prune_width` 1024, `iters_per_round` 5,
`split_policy` max_unsat, `warm_start` true, `clamp_llr` 30, `prune_score` linear, `target_converged` 64 distinct,
`stop_extra_rounds` 5, `cn_update_type` msa, flooding. The per-job readbacks are in
`RESULTS/sec4c_rt2048/test/raw/*/snr*/shard*.json` → `configs`.

## 3. Verification (job 622884, 4.5 core-h; `RESULTS/sec4c_rt2048/verify/verdict.json`)

- (L) The library overlay and the `.so` md5 match.
- (I) **Bit identity.** The transfer configuration, re-decoded by this study's code path, reproduces the stored BSD-2048
  per-frame arrays of `RESULTS/isit_ec128_bigB` (job 620686) exactly: 3.0 dB batch 0 and the first 4.0 dB batch with a
  frame error. This covers fe, is_cw, conv, D_out, outcome, effort, latency, scored, peak, splits and tx_found. The
  stored BSD-2048 results on the paired TEST batches are therefore reused unchanged.
- (R) **Exact β/T replay at B = 2048.** A β = 0 / T = 155 compact dump replayed to β ∈ {0, 2.75, 5, 8} × T ∈ {155, 115,
  60} reproduces the real decode exactly. Checked variants: a2_s0.75 and a1_s0.675 at 3.0 and 3.5 dB; a0.5_s0.6,
  a1_s0.675_W128 and a1_s0.675_W256 at 3.0 dB. Each case has 1045–1309 split frames, on `rt2048_search` batches
  500/501. Every β/T value in §4–§5 is therefore exact, not an approximation.
- (P) Pairing: the paired batch plan and the LLR sha1 values match the stored EC / BSD-256 / BSD-2048 batches.

## 4. Search (role rt2048_search; S1 job 622933, 72.6 core-h; S2 job 623059, 49.8 core-h)

There are 20 (α, NMSA-scale) variants, each a β = 0 / T = 155 dump. They cover 160k frames at 3.0 dB and 1.4M frames
at 3.5 dB. β 0..8 (step 0.25) and T 25..155 (step 5) are then found by exact replay. A 4.0 dB search point was skipped
for cost; 4.0 dB enters at validation (deviation logged in STATUS.md). The transfer configuration has 350 / 295 FE at
3.0 / 3.5 dB. Source: `RESULTS/sec4c_rt2048/search_rank.json`.

| rank | α / scale | constrained β / T | FE 3.0 / 3.5 | effort ratio | gm vs transfer |
|---|---|---|---|---|---|
| 1 | 1.25 / 0.675 | 6 / 135 | 279 / 216 | 0.60 / 0.49 | 0.764 |
| 2 | 1.5 / 0.675 | 6 / 135 | 281 / 217 | 0.60 / 0.49 | 0.768 |
| 3 | 1 / 0.675 (BSD-256-tuned) | 6 / 115 | 275 / 229 | 0.59 / 0.49 | 0.781 |
| 4 | 1.75 / 0.675 | 6 / 135 | 293 / 221 | 0.60 / 0.49 | 0.792 |
| 5 | 1 / 0.65 | 6 / 125 | 261 / 253 | 0.60 / 0.49 | 0.800 |
| … | 1.25 / 0.65, 1.25 / 0.7, 1.5 / 0.7, 2 / 0.675, 1 / 0.625, 1 / 0.7 | | | | 0.81–0.83 |
| 18 | 2 / 0.75 (transfer) | 6 / 130 | 350 / 295 | 0.64 / 0.54 | 1.000 |
| 20 | 0.5 / 0.675 | 6 / 110 | 360 / 332 | 0.59 / 0.49 | 1.076 |

The NMSA scale is the main lever: 0.65–0.70 beats 0.75. α 1–1.75 forms a flat plateau, and α 0.5 is worse. On the
search frames, β ≈ 6 costs no FER and saves 40–50 % effort. Five variants went to validation: transfer, 1 / 0.675,
1.25 / 0.675, 1.5 / 0.675 and 1 / 0.65.

## 5. Validation and selection (role rt2048_valid; VAL job 623153, 181.4 core-h)

Frames: 200k at 3.0 dB, 1.8M at 3.5 dB and 27.16M at 4.0 dB per variant, all variants on the same frames. The transfer
configuration has FE 418 / 384 / 363 and effort 705.6 / 139.2 / 20.0 BP it./frame (excl. scoring). Rule, as in the
transfer study: minimise the geometric-mean FE ratio vs transfer, subject to mean effort ≤ transfer at **every**
validation SNR. β and T come from exact replay. Exact ties go to lower effort, then smaller T. Source:
`RESULTS/sec4c_rt2048/valid_rank.json`, `selection.json`.

| α / scale | best feasible β / T | FE 3.0 / 3.5 / 4.0 | FE ratio | effort ratio | gm [paired 95 % CI] |
|---|---|---|---|---|---|
| **1.25 / 0.675 (selected)** | **5 / 130** | **346 / 302 / 266** | 0.828 / 0.786 / 0.733 | 0.911 / 0.913 / 0.907 | **0.781 [0.731, 0.834]** |
| 1 / 0.65 | 5.25 / 155 | 332 / 297 / 288 | 0.794 / 0.773 / 0.793 | 0.848 / 0.811 / 0.776 | 0.787 [0.736, 0.840] |
| 1 / 0.675 (= config (2) α / scale) | 5 / 130 | 345 / 309 / 277 | 0.825 / 0.805 / 0.763 | 0.910 / 0.913 / 0.907 | 0.797 [0.745, 0.852] |
| 1.5 / 0.675 | 5 / 130 | 357 / 320 / 266 | 0.854 / 0.833 / 0.733 | 0.911 / 0.913 / 0.907 | 0.805 [0.754, 0.858] |
| 2 / 0.75 (transfer) | 5 / 155 | 418 / 384 / 363 | 1 | 1 | 1 |

- **Frozen selection** (`RESULTS/sec4c_rt2048/selection.json`, frozen 2026-12-31 17:07:07 CET, before any test job,
  md5 7c107c85bff4dae98409318e35c6f413): **retuned BSD-2048 = α 1.25, NMSA scale 0.675, β 5, T 130.** It differs from
  config (2) only in α (1.25 vs 1). On validation the difference is 0 / 7 / 11 FE, which is not significant.
- **How "indistinguishable → lower effort" was applied.** The four leading candidates are statistically
  indistinguishable: their paired CIs overlap. As in the transfer study, the point-estimate minimum is taken, and
  effort breaks only exact ties. A strict "lowest effort among all indistinguishable candidates" reading would slide
  to large β (next bullet), so it was not used.
- **Effort-saving alternative (not selected, reported for the record).** The same α / scale at β 6 / T 130 gives FE
  346 / 303 / 273 (+0 / +1 / +7) at **0.59 / 0.50 / 0.45 × transfer effort** (418.9 / 69.0 / 8.9 BP it./frame).
- **Unconstrained lowest-FER point (T ≤ 155):** α 1.25 / scale 0.675 / **β 4.75** / T 130. Its gm is 0.780: just one FE
  fewer, at 4.0 dB. Its effort is 0.975 / 1.014 / 1.052 × transfer, so the **effort penalty for the unconstrained optimum
  is +1.4 % / +5.2 % at 3.5 / 4.0 dB for a negligible FER change.** The constraint costs nothing. T never binds: FE at
  T 150 equals FE at T 155 at every SNR, so no T > 155 sensitivity check is needed.
- Validation FE split for the selected point (no codeword / wrong codeword): 298 / 48, 251 / 51, 222 / 44.

## 6. Test (common TEST frames, 2.0–4.0 dB)

Jobs:
- **623242** (paired group): `bsd2048rt` and `bsd2048b256t` on all paired TEST batches (EC / BSD-256 / BSD-2048
  frames), 63.4 core-h.
- **623243** (extension group): `bsd2048`, `bsd2048b256t` and `bsd2048rt` on further TEST batches until each has
  ≥ 1000 FE combined with the paired batches, at 2.5 / 3.0 / 3.5 / 4.0 dB; 188.4 core-h.
- **The transfer `bsd2048` on the paired batches is the stored result of job 620686.** It is bit-identical to this
  study's code path (§3).

EC / BSD-256 / retuned BSD-256 are the stored results of job 620252 (`RESULTS/isit_ec128`), on the paired batches only.
Source of every number below: `RESULTS/sec4c_rt2048/test_summary.json` (written by
`sweeps/sec4c_rt2048_collect_test.py`).

Effort = mean BP iterations per frame over all decoders, excluding the scoring evaluations. "incl. scoring" adds the
score evaluations. Latency = BP iterations of the decode (rounds × I); its max equals T. Peak = maximum number of
concurrent decoders. No cw / wrong cw = frame errors with no codeword vs. with a wrong codeword; "ML-type" counts the
wrong-codeword errors that the transmitted word does not beat.

| Eb/N0 | decoder | FE / frames | FER [95 % CP CI] | no cw / wrong cw (ML-type) | BP it./fr | incl. scoring | latency mean / p99.9 / max | peak max |
|---|---|---|---|---|---|---|---|---|
| 2.0 | **BSD-2048 retuned** | 818 / 20000 | 4.090e-2 [3.820e-2, 4.374e-2] | 712 / 106 (24) | 5450.8 | 5898.3 | 32.4 / 130 / 130 | 2048 |
| 2.0 | BSD-2048 (BSD-256 par.) | 805 / 20000 | 4.025e-2 [3.757e-2, 4.307e-2] | 687 / 118 (28) | 5446.5 | 5893.1 | 32.4 / 130 / 130 | 2048 |
| 2.0 | BSD-2048 (transfer) | 990 / 20000 | 4.950e-2 [4.653e-2, 5.260e-2] | 908 / 82 (17) | 5916.6 | 6428.6 | 34.4 / 155 / 155 | 2048 |
| 2.0 | EC (S1) | 776 / 20000 | 3.880e-2 [3.617e-2, 4.157e-2] | 628 / 148 (29) | 12179.1 | 12439.4 | 72.3 / 242 / 242 | 1024 |
| 2.0 | BSD-256 (transfer) | 1281 / 20000 | 6.405e-2 [6.070e-2, 6.753e-2] | 1232 / 49 (10) | 2399.8 | 2733.3 | 35.7 / 155 / 155 | 256 |
| 2.0 | BSD-256 retuned | 1077 / 20000 | 5.385e-2 [5.076e-2, 5.707e-2] | 1009 / 68 (18) | 2067.1 | 2336.8 | 33.1 / 130 / 130 | 256 |
| 2.5 | **BSD-2048 retuned** | 1083 / 100000 | 1.083e-2 [1.020e-2, 1.149e-2] | 944 / 139 (28) | 2229.0 | 2388.2 | 18.5 / 130 / 130 | 2048 |
| 2.5 | BSD-2048 (BSD-256 par.) | 1084 / 100000 | 1.084e-2 [1.021e-2, 1.150e-2] | 937 / 147 (26) | 2228.5 | 2387.6 | 18.5 / 130 / 130 | 2048 |
| 2.5 | BSD-2048 (transfer) | 1350 / 100000 | 1.350e-2 [1.279e-2, 1.423e-2] | 1210 / 140 (22) | 2415.1 | 2598.5 | 19.2 / 155 / 155 | 2048 |
| 2.5 | EC (S1) | 444 / 40000 | 1.110e-2 [1.010e-2, 1.218e-2] | 348 / 96 (14) | 5983.8 | 6137.7 | 42.0 / 242 / 242 | 1024 |
| 2.5 | BSD-256 (transfer) | 746 / 40000 | 1.865e-2 [1.735e-2, 2.002e-2] | 713 / 33 (9) | 972.6 | 1094.6 | 19.7 / 155 / 155 | 256 |
| 2.5 | BSD-256 retuned | 635 / 40000 | 1.588e-2 [1.467e-2, 1.715e-2] | 588 / 47 (12) | 853.4 | 953.2 | 18.8 / 130 / 130 | 256 |
| 3.0 | **BSD-2048 retuned** | 1073 / 640000 | 1.677e-3 [1.578e-3, 1.780e-3] | 903 / 170 (43) | 639.5 | 677.5 | 10.1 / 130 / 130 | 2048 |
| 3.0 | BSD-2048 (BSD-256 par.) | 1093 / 640000 | 1.708e-3 [1.608e-3, 1.812e-3] | 905 / 188 (44) | 639.5 | 677.6 | 10.1 / 130 / 130 | 2048 |
| 3.0 | BSD-2048 (transfer) | 1358 / 640000 | 2.122e-3 [2.011e-3, 2.238e-3] | 1208 / 150 (37) | 700.0 | 745.0 | 10.3 / 155 / 155 | 2048 |
| 3.0 | EC (S1) | 304 / 200000 | 1.520e-3 [1.354e-3, 1.701e-3] | 230 / 74 (9) | 2372.7 | 2442.7 | 20.0 / 242 / 242 | 1024 |
| 3.0 | BSD-256 (transfer) | 613 / 200000 | 3.065e-3 [2.827e-3, 3.317e-3] | 584 / 29 (7) | 277.3 | 306.7 | 10.4 / 155 / 155 | 256 |
| 3.0 | BSD-256 retuned | 490 / 200000 | 2.450e-3 [2.238e-3, 2.677e-3] | 455 / 35 (5) | 248.1 | 272.6 | 10.1 / 130 / 130 | 256 |
| 3.5 | **BSD-2048 retuned** | 1009 / 6040000 | 1.671e-4 [1.569e-4, 1.777e-4] | 846 / 163 (22) | 127.3 | 133.5 | 6.5 / 75 / 130 | 2048 |
| 3.5 | BSD-2048 (BSD-256 par.) | 1011 / 6040000 | 1.674e-4 [1.572e-4, 1.780e-4] | 839 / 172 (23) | 127.3 | 133.5 | 6.5 / 75 / 130 | 2048 |
| 3.5 | BSD-2048 (transfer) | 1335 / 6040000 | 2.210e-4 [2.093e-4, 2.332e-4] | 1188 / 147 (22) | 140.2 | 147.6 | 6.5 / 75 / 155 | 2048 |
| 3.5 | EC (S1) | 303 / 1980000 | 1.530e-4 [1.363e-4, 1.713e-4] | 217 / 86 (10) | 762.4 | 786.3 | 8.4 / 132 / 242 | 1024 |
| 3.5 | BSD-256 (transfer) | 780 / 1980000 | 3.939e-4 [3.668e-4, 4.226e-4] | 742 / 38 (6) | 59.8 | 65.1 | 6.5 / 80 / 155 | 256 |
| 3.5 | BSD-256 retuned | 640 / 1980000 | 3.232e-4 [2.987e-4, 3.493e-4] | 591 / 49 (6) | 54.4 | 58.8 | 6.5 / 75 / 130 | 256 |
| 4.0 | **BSD-2048 retuned** | 1008 / 93180000 | 1.082e-5 [1.016e-5, 1.151e-5] | 830 / 178 (27) | 18.1 | 18.8 | 5.3 / 45 / 130 | 2048 |
| 4.0 | BSD-2048 (BSD-256 par.) | 1045 / 93180000 | 1.121e-5 [1.055e-5, 1.192e-5] | 854 / 191 (27) | 18.1 | 18.8 | 5.3 / 45 / 130 | 2048 |
| 4.0 | BSD-2048 (transfer) | 1297 / 93180000 | 1.392e-5 [1.317e-5, 1.470e-5] | 1131 / 166 (21) | 19.9 | 20.7 | 5.3 / 50 / 155 | 2048 |
| 4.0 | EC (S1) | 300 / 30080000 | 9.973e-6 [8.877e-6, 1.117e-5] | 218 / 82 (9) | 179.2 | 184.9 | 3.7 / 132 / 242 | 1024 |
| 4.0 | BSD-256 (transfer) | 908 / 30080000 | 3.019e-5 [2.825e-5, 3.222e-5] | 865 / 43 (5) | 10.2 | 10.8 | 5.3 / 50 / 155 | 256 |
| 4.0 | BSD-256 retuned | 758 / 30080000 | 2.520e-5 [2.344e-5, 2.706e-5] | 701 / 57 (5) | 9.5 | 10.0 | 5.3 / 45 / 130 | 256 |

At 2.0 dB the three BSD-2048 rows have fewer than 1000 FE, because only one paired batch exists there. Every point
has ≥ 300 FE, and the three BSD-2048 configurations have ≥ 1000 FE at 2.5–4.0 dB.

**Effort and latency of the retuned configuration vs transfer.** Mean effort is 0.92 / 0.92 / 0.91 / 0.91 / 0.91 ×
transfer at 2.0 … 4.0 dB. Worst-case latency is T = 130 instead of 155 BP iterations (−16 %). The mean latency is
unchanged, and the peak stays 2048. The retuned configuration removes 26 % (2.0 dB) to 29 % (3.5 dB) of the
no-codeword failures. Wrong-codeword failures rise slightly (+12 to +24 FE), which is the expected trade-off of the
lower NMSA scale and α.

**Paired per-SNR tables** (same frames; `test_summary.json` → `paired`; exact McNemar p). `a`, `b` = number of frames
where only that decoder fails.

| Eb/N0 | retuned vs transfer: frames, a / b / both, FER ratio, p | retuned vs BSD-256 par.: a / b, ratio, p | retuned vs EC (paired batches): a / b, ratio, p |
|---|---|---|---|
| 2.0 | 20000, 188 / 360 / 630, 0.826, 2e-13 | 44 / 31, 1.016, 0.17 | 275 / 233, 1.054, 0.07 |
| 2.5 | 100000, 332 / 599 / 751, 0.802, 2e-18 | 55 / 56, 0.999, 1.0 | 163 / 166, 0.993, 0.91 |
| 3.0 | 640000, 428 / 713 / 645, 0.790, 3e-17 | 57 / 77, 0.982, 0.10 | 143 / 149, 0.980, 0.77 |
| 3.5 | 6040000, 482 / 808 / 527, 0.756, 9e-20 | 62 / 64, 0.998, 0.93 | 201 / 184, 1.056, 0.41 |
| 4.0 | 93180000, 624 / 913 / 384, 0.777, 2e-13 | 48 / 85, 0.965, 0.0017 | 215 / 211, 1.013, 0.88 |

The BSD-256-tuned parameters vs transfer behave almost the same: FER ratio 0.813 / 0.803 / 0.805 / 0.757 / 0.806, all
p < 1e-9. Retuned vs retuned BSD-256 has FER ratio 0.76 / 0.69 / 0.61 / 0.50 / 0.40, with p < 1e-35 at every SNR.

## 7. Horizontal gains (Eb/N0 needed for the target FER; log10 FER linear in Eb/N0 between bracketing points)

Positive gain = the retuned BSD-2048 needs less Eb/N0.
- **full** = crossing of each decoder's full curve (all its TEST frames), with an independent Poisson bootstrap 95 % CI
  (20000 draws, seed 20261231).
- **paired** = crossing on the common frames only, with a 95 % CI from a Poisson bootstrap of the paired 2×2 cells.
  These are the paired TEST batches; for retuned vs transfer and vs BSD-256 par., all 2.0–4.0 dB TEST frames.

Literature curves (author-supplied points, `docs/isit/ec128/ccsds128_references.csv`) and ML (database ≤ 3.5 dB,
OSD-4 above, `docs/isit/figures/data/figccsds128_ml.dat`) are not paired. No CI is given for them; their crossing uses
the same interpolation. Source: `test_summary.json` → `gains`, `required_ebn0`.

| retuned BSD-2048 vs | FER 1e-2: full [indep. CI] / paired [CI] | FER 1e-3: full [indep. CI] / paired [CI] | FER 1e-4: full [indep. CI] / paired [CI] |
|---|---|---|---|
| BSD-2048 (transfer) | **+0.060** [0.040, 0.079] / +0.060 [0.048, 0.073] | **+0.054** [0.040, 0.068] / +0.054 [0.045, 0.064] | **+0.050** [0.038, 0.062] / +0.050 [0.041, 0.059] |
| BSD-2048 (BSD-256 par.) | +0.000 [−0.021, 0.022] / +0.000 [−0.005, 0.005] | +0.003 [−0.012, 0.018] / +0.003 [−0.000, 0.007] | +0.002 [−0.012, 0.015] / +0.002 [−0.002, 0.005] |
| BSD-256 (transfer) | +0.151 [0.130, 0.173] / +0.148 [0.130, 0.169] | +0.161 [0.144, 0.178] / +0.183 [0.164, 0.205] | +0.173 [0.160, 0.186] / +0.180 [0.165, 0.198] |
| BSD-256 retuned | +0.102 [0.079, 0.125] / +0.099 [0.085, 0.116] | +0.109 [0.090, 0.127] / +0.131 [0.116, 0.150] | +0.136 [0.122, 0.150] / +0.143 [0.130, 0.158] |
| EC (S1) | +0.005 [−0.023, 0.031] / +0.002 [−0.017, 0.022] | −0.021 [−0.045, 0.001] / +0.001 [−0.019, 0.023] | −0.016 [−0.037, 0.003] / −0.009 [−0.028, 0.010] |
| NBP-D(10,4,4) | +0.127 | +0.293 | +0.436 |
| BP-MBS | −0.023 | +0.037 | not bracketed (ends at 3.5 dB, 2.35e-4) |
| **NN-MBS** | **−0.111** | **−0.063** | not bracketed (ends at 3.5 dB, 1.34e-4) |
| ML / OSD-4 | −0.570 | −0.576 | −0.539 |

The BSD-256-par. configuration has the same gains vs transfer: +0.059 [0.047, 0.072], +0.051 [0.042, 0.061] and the
paired value at 1e-4. Its gaps to NN-MBS are −0.111 / −0.067 dB.

Required Eb/N0 (full curves; dB):

| FER | BSD-2048 retuned | BSD-2048 BSD-256 par. | BSD-2048 transfer | EC | BSD-256 | BSD-256 retuned | NBP-D | BP-MBS | NN-MBS | ML/OSD-4 |
|---|---|---|---|---|---|---|---|---|---|---|
| 1e-2 | 2.521 | 2.522 | 2.581 | 2.526 | 2.673 | 2.624 | 2.648 | 2.499 | 2.411 | 1.952 |
| 1e-3 | 3.112 | 3.115 | 3.166 | 3.091 | 3.273 | 3.221 | 3.405 | 3.149 | 3.049 | 2.536 |
| 1e-4 | 3.594 | 3.595 | 3.643 | 3.578 | 3.767 | 3.730 | 4.029 | – | – | 3.054 |

**Primary question: how close does retuned BSD-2048 get to NN-MBS without completion?** The gap is 0.11 dB at FER
1e-2, 0.06 dB at 1e-3, and about 0.04 dB at NN-MBS's last point (3.5 dB, FER 1.34e-4). At that point the retuned
BSD-2048 FER is 1.67e-4, 1.24 × NN-MBS. Retuning closes about half of the transfer gap: transfer is 0.17 / 0.12 dB
behind NN-MBS at 1e-2 / 1e-3. The retuned BSD-2048 equals the existing EC within the paired CIs at every SNR. It
beats BP-MBS at FER ≤ 1e-3 and is 0.02 dB behind it at 1e-2. Almost all of the retuning gain comes from the NMSA scale
(0.75 → 0.675) and the smaller α. The BSD-256-tuned parameters already capture it: α 1.25 vs 1 is worth ≤ 0.003 dB,
which is not significant.

## 8. W study (separate from the fixed-W study)

**Design.**
- Beam width W ∈ {32, 128, 256, 512, 1024}, at the selected α 1.25 / scale 0.675.
- W0 = 1024 and the peak of 2048 stay unchanged. W > W0 is impossible without raising the peak.
- Each W is a β 0 / T 155 dump on the **validation** frames, the same frames as the W 64 validation, so the comparison
  is paired. β and T come from exact replay.
- The rule is the same as in §5: gm vs transfer, effort ≤ transfer at 3.0, 3.5 and 4.0 dB.
- "Meaningful" was fixed before any W result was seen: gm ratio vs the selected W 64 ≤ 0.90 with a paired 95 % CI
  upper bound < 1.

**Jobs.**
- 623244: W 32 / 128 / 256 at 3.0 / 3.5 dB, 23.4 core-h.
- 623286: W 512 at 3.0 / 3.5 dB and W 128 / 256 at 4.0 dB, 84.2 core-h.
- 623302: W 1024 at 3.0 / 3.5 dB and W 512 / 1024 at 4.0 dB, 110.1 core-h.

**Deviation from PLAN (logged).** The plan's grid {32, 128, 256} showed a monotonic gain up to its edge. It was
therefore extended to 512 and 1024 (= W0), the largest W at peak 2048, after the 3.0 / 3.5 dB results. All selection
data are validation frames, and TEST is independent. Source: `RESULTS/sec4c_rt2048/wstudy_3_3.5_4.json`, and
`wstudy_3_3.5.json` for W 32.

| W | constrained β / T | val. FE 3.0 / 3.5 / 4.0 | effort ratio vs transfer | gm vs transfer | gm ratio vs selected W 64 [95 % CI] | meaningful |
|---|---|---|---|---|---|---|
| 32 | 5.25 / 130 | 402 / 372 / – | 0.81 / 0.79 / – | 0.965 (2 SNR) | 1.196 [1.161, 1.237] (2 SNR) | no |
| 64 (selected) | 5 / 130 | 346 / 302 / 266 | 0.91 / 0.91 / 0.91 | 0.781 | 1 | – |
| 128 | 5 / 130 | 283 / 241 / 202 | 0.96 / 0.95 / 0.93 | 0.618 | 0.791 [0.764, 0.818] | yes |
| 256 | 5.25 / 130 | 215 / 187 / 148 | 0.99 / 0.91 / 0.83 | 0.467 | 0.598 [0.565, 0.630] | yes |
| 512 | 6 / 130 | 161 / 141 / 107 | 0.89 / 0.68 / 0.54 | 0.347 | 0.444 [0.410, 0.477] | yes |
| **1024 (= W0)** | **6.5 / 130** | **123 / 106 / 86** | 0.95 / 0.64 / 0.46 | **0.268** | **0.343 [0.310, 0.375]** | yes |

- At β 5 / T 130, W 1024 gives validation FE 120 / 102 / 72, but at 1.67 / 1.48 / 1.26 × transfer effort. The larger
  β is what brings it under the constraint; at 3.0 dB the constraint binds (0.95).
- **Frozen W pick:** `RESULTS/sec4c_rt2048/w_selection.json`, 2026-12-31 18:14:57 CET, md5
  e904961c178538f32af1fa5b8a404cb7. **W 1024, α 1.25, scale 0.675, β 6.5, T 130** (`bsd2048rtW`).
- Readback differs from the transfer configuration only in alpha / pm_ch, ms_scale, T, accept_max_discrepancy and
  `beam_width` 1024. `first_prune_width` stays 1024 and the asserted peak is ≤ 2048.
- W = W0 means that, after the first prune, every child round keeps the best 1024 of its 2048 children. There is no
  second narrowing.

**TEST of the W pick:**
- Job **623312** (152.8 core-h): exactly the paired and extension frames of §6.
- Job **623313** (21.1 core-h): further TEST batches at 3.5 / 4.0 dB until ≥ 350 FE. It stopped at 354 / 352 FE.
- Source: `test_summary.json`, decoder `bsd2048rtW`.

| Eb/N0 | FE / frames | FER [95 % CP CI] | no cw / wrong cw (ML-type) | BP it./fr (× transfer) | incl. scoring | latency mean / p99.9 / max | peak max / mean |
|---|---|---|---|---|---|---|---|
| 2.0 | 373 / 20000 | 1.865e-2 [1.682e-2, 2.062e-2] | 168 / 205 (71) | 11032.8 (1.86) | 12541.4 | 25.1 / 130 / 130 | 2048 / 349.8 |
| 2.5 | 426 / 100000 | 4.260e-3 [3.866e-3, 4.683e-3] | 194 / 232 (73) | 3408.9 (1.41) | 3845.1 | 14.0 / 130 / 130 | 2048 / 123.5 |
| 3.0 | 369 / 640000 | 5.766e-4 [5.192e-4, 6.385e-4] | 147 / 222 (70) | 664.2 (0.95) | 740.2 | 8.2 / 100 / 130 | 2048 / 29.1 |
| 3.5 | 354 / 7040000 | 5.028e-5 [4.518e-5, 5.580e-5] | 158 / 196 (35) | 88.1 (0.63) | 96.7 | 5.9 / 65 / 130 | 2048 / 5.2 |
| 4.0 | 352 / 107180000 | 3.284e-6 [2.950e-6, 3.646e-6] | 107 / 245 (33) | 9.5 (0.48) | 10.1 | 5.2 / 30 / 130 | 2048 / 1.4 |

**Paired comparisons (TEST).**
- W pick vs the fixed-W retuned configuration, on all fixed-W TEST frames:

  | Eb/N0 | only W pick fails / only W 64 fails / both | FER ratio | McNemar p |
  |---|---|---|---|
  | 2.0 | 6 / 451 / 367 | 0.456 | < 1e-120 |
  | 2.5 | 3 / 660 / 423 | 0.393 | < 1e-120 |
  | 3.0 | 8 / 712 / 361 | 0.344 | < 1e-120 |
  | 3.5 | 18 / 724 / 285 | 0.300 | < 1e-120 |
  | 4.0 | 42 / 742 / 266 | 0.306 | < 1e-120 |

  The W pick almost dominates frame by frame.
- W pick vs EC, on the paired batches: FER ratio 0.48 / 0.40 / 0.36 / 0.30 / 0.32, p ≤ 1e-30.

| W pick (`bsd2048rtW`) vs | FER 1e-2: full [indep. CI] / paired [CI] | FER 1e-3 | FER 1e-4 |
|---|---|---|---|
| BSD-2048 retuned (W 64) | +0.310 [0.283, 0.340] / +0.310 [0.288, 0.335] | +0.250 [0.227, 0.272] / +0.250 [0.233, 0.267] | +0.235 [0.216, 0.254] / +0.235 [0.219, 0.251] |
| BSD-2048 (BSD-256 par.) | +0.311 [0.283, 0.340] / +0.311 [0.288, 0.336] | +0.253 [0.231, 0.275] / +0.253 [0.236, 0.270] | +0.236 [0.217, 0.255] / +0.237 [0.221, 0.252] |
| BSD-2048 (transfer) | +0.370 [0.344, 0.398] / +0.370 [0.347, 0.395] | +0.304 [0.282, 0.325] / +0.304 [0.286, 0.323] | +0.284 [0.266, 0.303] / +0.285 [0.267, 0.302] |
| EC (S1) | +0.315 [0.282, 0.347] / +0.310 [0.280, 0.340] | +0.229 [0.199, 0.257] / +0.235 [0.203, 0.266] | +0.219 [0.194, 0.242] / +0.233 [0.202, 0.265] |
| BSD-256 | +0.462 / +0.456 [0.427, 0.486] | +0.411 / +0.416 [0.383, 0.450] | +0.408 / +0.422 [0.392, 0.454] |
| BSD-256 retuned | +0.413 / +0.407 [0.379, 0.437] | +0.359 / +0.365 [0.333, 0.397] | +0.371 / +0.385 [0.356, 0.416] |
| NBP-D(10,4,4) | +0.437 | +0.542 | +0.670 |
| BP-MBS | +0.288 | +0.286 | not bracketed (0.32 dB better at its 3.5 dB point) |
| **NN-MBS** | **+0.200** | **+0.186** | not bracketed (0.20 dB better at its 3.5 dB point) |
| ML / OSD-4 | −0.259 | −0.327 | −0.305 |

Required Eb/N0 for the W pick: 2.211 / 2.862 / 3.359 dB at 1e-2 / 1e-3 / 1e-4.

**W-study verdict: yes, meaningful, and much larger than the parameter retuning.**
- **Gain.** At the same peak of 2048 concurrent decoders, the same T 130 worst-case latency and the same split,
  inheritance and score rule, keeping the beam at W0 instead of narrowing it to 64 gains 0.24–0.31 dB on TEST. That is
  about 5 × the α / scale / β / T retuning gain. It turns a 0.06 dB deficit to NN-MBS at 1e-3 into a 0.19 dB lead.
- **Cost (§10).**
  - Below 3 dB the mean effort is 1.4–1.9 × transfer: the effort constraint only covered 3.0–4.0 dB.
  - Wrong-codeword failures now dominate: 56–70 % of FE, mostly non-ML type, because of the larger acceptance
    threshold β 6.5.
  - α / scale were not re-optimised at W 1024.

## 9. Cost (sacct CPUTimeRAW; `summary.json` → `jobs`)

| job | purpose | core-h |
|---|---|---|
| 622884 | verification | 4.45 |
| 622885, 622909 | failed S1 attempts (fixed; no results used) | 1.87 |
| 622933 | S1 search dumps | 72.60 |
| 623059 | S2 search dumps | 49.79 |
| 623153 | validation dumps | 181.40 |
| 623242 | TEST paired group | 63.44 |
| 623243 | TEST extension group | 188.36 |
| 623244, 623286, 623302 | W study dumps | 217.75 |
| 623312, 623313 | TEST of the W pick | 173.98 |
| **total** | | **953.6** (soft budget 1500) |

Local pilots, smoke tests and collection (login / interactive node) are not included; they are a few core-h.


## 10. Caveats and deviations

- **Location.** See §0. All files are in the mirror tree and must be copied to beam_search by the main session.
- **4.0 dB search point skipped** for cost. 4.0 dB enters at validation (27.16M frames per variant).
- **Selection operationalisation.** The point-estimate minimum was taken, and lower effort breaks only exact ties (§5).
  The top four validation candidates are statistically indistinguishable. Config (2) and config (3) are
  indistinguishable on TEST as well, except at 4.0 dB: 1008 vs 1045 FE, paired p = 0.0017, gain at 1e-4 +0.002 dB.
- **Paired vs full gains.** EC / BSD-256 / BSD-256 retuned exist only on the paired batches. The "paired" column is
  therefore measured on fewer frames than the "full" column. At 3.0 dB the paired batches happen to be easier for all
  decoders: retuned 298 / 200k = 1.49e-3 on the paired batches vs 1.68e-3 on all frames. This is why "full" and
  "paired" can differ by up to 0.02 dB vs BSD-256 at 1e-3.
- **Literature curves are unpaired** author-supplied points with unknown statistics, so no CI is given. NN-MBS and
  BP-MBS end at 3.5 dB, so 1e-4 is not bracketed. The "≈ 0.04 dB at 1.34e-4" uses the retuned curve's 3.5–4.0 dB
  interpolation.
- **At 2.0 dB** there is one paired batch (20000 frames), so the three BSD-2048 rows have 805–990 FE there, not ≥ 1000.
- **Effort excludes scoring;** the "incl. scoring" column adds it. The constraint used the excl.-scoring effort, as in
  the transfer study.
- **Failed jobs.** 622885 and 622909 failed (≈ 1.9 core-h): a relative manifest path after the import-time chdir, and
  `set -u` in the conda hooks. Both were fixed before rerunning, and no result comes from them.
- **W study.**
  - The grid was extended to 512 / 1024 after the planned {32, 128, 256} showed a monotonic gain; this is logged.
  - W 1024 sits at the edge of what W0 1024 / peak 2048 allows. Its α / scale were inherited from the W 64
    selection; β / T were re-chosen by the rule.
  - The effort constraint covers 3.0–4.0 dB only, as in the transfer study. At 2.0 / 2.5 dB the W pick costs
    1.86 / 1.41 × transfer effort (1.95 / 1.48 × including scoring).
  - The mean per-frame peak is *lower* than at W 64 (350 vs 483 at 2.0 dB) because β 6.5 accepts earlier, but the
    hardware must still provide 2048 decoders.
  - The W pick has ≥ 350 FE only at 3.5 / 4.0 dB. Elsewhere it has 369–426 FE (≥ 300 everywhere).
- **The W pick's failures are mostly wrong codewords** (56–70 %, mostly not ML-type). A W-specific re-optimisation
  of β and of α / scale could trade some effort for further FER gains. This was not done here.

## 11. Recommendations (agent's view, NOT approved by the author)

**ISIT (Sec. IV-C).**
1. **Fixed W.** Within the author's fixed architecture (W 64), BSD-2048 should use **one CCSDS parameter set for both
   B: α 1, scale 0.675, β 5, T 130** (the BSD-256-tuned set) rather than a separate BSD-2048 set.
   - A dedicated BSD-2048 optimisation adds at most 0.003 dB, which is not significant. The simpler message is "the
     parameters tuned for BSD-256 transfer to BSD-2048 without loss".
   - The numbers then are: +0.06 / +0.05 / +0.05 dB vs the 5G-transferred BSD-2048, effort −9 %, worst-case latency
     130 instead of 155. It is on par with EC at every SNR, and 0.11 / 0.07 dB behind NN-MBS at 1e-2 / 1e-3.
   - If the selected set (α 1.25) is preferred for formal consistency with the selection rule, the numbers are the
     same to within 0.003 dB.
2. **The W finding.** It is the strongest answer to the primary question. BSD-2048 *without completion* beats NN-MBS
   by ≈ 0.19 dB at 1e-3 when the beam keeps W0 = 1024 survivors per round, with the same peak and latency and lower
   mean effort at ≥ 3 dB. It does deviate from the W 64 used everywhere else in the paper, and it costs 1.4–1.9 ×
   effort at 2.0–2.5 dB.
   - If the author accepts a CCSDS-specific W, this could replace the retuned W 64 curve, with W stated explicitly.
   - Otherwise, a one-sentence remark is suggested: "keeping W = W0 at the same peak gains a further ≈ 0.25 dB and
     surpasses NN-MBS".
   - Either way, this needs the author's decision: it changes the architecture parameter the task asked to keep fixed.

**Journal.**
1. A full width study: (W0, W) jointly at fixed peak, with α / scale / β re-optimised per W, on 5G and CCSDS. It
   should report the effort–FER frontier including low SNR, and the wrong-codeword share as a function of β.
2. Re-examine EC and completion (Task 2) against a W = W0 baseline. The W pick already beats the existing EC by
   0.23 dB at 1e-3, paired CI [0.20, 0.27]. Completion should be judged by what it adds on top of the wider beam.
3. Keep the retuned W 64 result (or the BSD-256-par. equivalent) as the "same architecture" reference point.

## 12. Reproduction

Run from the tree root that holds `sweeps/sec4c_rt2048_*`. Use a clean shell for sbatch (`env -i HOME=$HOME
PATH=/usr/bin:/bin:/usr/local/bin bash -lc '…'`); the Python interpreter is `.venv-isit` with the overlay on
`PYTHONPATH`, as in the sbatch files.

```
sbatch sweeps/sec4c_rt2048_verify.sbatch                                   # 622884
python3 sweeps/sec4c_rt2048_generate_manifest.py --stage S1|S2|VAL|WS|WS_40 ...  # -> sweeps/sec4c_rt2048_manifest.csv
sbatch --array=<rows> sweeps/sec4c_rt2048_dump_array.sbatch                # 622933 (S1), 623059 (S2), 623153 (VAL), 623244/623286/623302 (W study)
$PY sweeps/sec4c_rt2048_collect_dumps.py collect --stages S1,S2 --name search --role rt2048_search --snrs 3.0,3.5
$PY sweeps/sec4c_rt2048_collect_dumps.py collect --stages VAL --name valid --role rt2048_valid --snrs 3.0,3.5,4.0
$PY sweeps/sec4c_rt2048_collect_dumps.py select  --stages VAL --name valid --role rt2048_valid --snrs 3.0,3.5,4.0   # freezes selection.json
python3 sweeps/sec4c_rt2048_generate_test_manifest.py                      # -> sweeps/sec4c_rt2048_test_manifest.csv
sbatch --array=1-13 sweeps/sec4c_rt2048_test_array.sbatch                  # 623242 (paired)
sbatch --dependency=afterany:623242 --array=101-131%24 sweeps/sec4c_rt2048_test_array.sbatch   # 623243 (extension)
$PY sweeps/sec4c_rt2048_wstudy.py --snrs 3.0,3.5 --widths 32,64,128,256,512                 # wstudy_3_3.5.json
$PY sweeps/sec4c_rt2048_wstudy.py --snrs 3.0,3.5,4.0 --widths 32,64,128,256,512,1024 --freeze  # wstudy_3_3.5_4.json, w_selection.json
python3 sweeps/sec4c_rt2048_generate_testw_manifest.py --more "3.5:2,4.0:8" --target-fe 350   # -> sweeps/sec4c_rt2048_testw_manifest.csv
sbatch --array=401-413,451-472%30 sweeps/sec4c_rt2048_testw_array.sbatch  # 623312 (W pick, pairedW + extW)
sbatch --dependency=afterany:623312 --array=481-490 sweeps/sec4c_rt2048_testw_array.sbatch     # 623313 (moreW)
$PY sweeps/sec4c_rt2048_collect_test.py                                    # test_summary.json + figures/data/*.dat
python3 sweeps/sec4c_rt2048_summary.py                                     # summary.json
cd docs/isit/sec4c_ccsds128/rt2048/figures && pdflatex preview_ccsds128_rt2048.tex && pdftoppm -r 200 -png -singlefile preview_ccsds128_rt2048.pdf preview_ccsds128_rt2048
```
