# Z4: rate-aware post-split stop threshold β(R) (exact replay of β = 0 dumps)

Job **620162** (20 tasks, all COMPLETED). Dump runner `sweeps/jext_rate_dump_run.py`. Replay and collector:
`.venv-isit/bin/python sweeps/jext_rate_replay.py [--direct]`. Outputs: `RESULTS/jext_rate/z4_summary.json` (tables,
selections, fits), `RESULTS/jext_rate/z4_replay.json` (full grid incl. K 0–5), `RESULTS/jext_rate/z4_direct_check.json`.
No new decoding apart from the 25 small direct-decode checks in §1.

- **Decoder:** transfer config a2_s0.75 (α 2, NMSA 0.75, W0 128 / W 64 = B 256, I 5, **T 155**, TC 64 distinct).
  Reference = the BSD stop rule β 5 / K 5. The stop threshold is D ≤ β·L_c, with L_c = 4 R Eb/N0.
- **Codes.** 5G BG2 K 66: R 1/3 (n_tx 198), R 1/2 (132), R 2/3 (99), each with search and valid streams from job 620162.
  Shards are summed per point. The transfer-study P1 / val dumps of the same config add Z<sub>c</sub>6 (78,60)
  R 0.77 (= Z1), CCSDS (128,64) and CCSDS (256,128) at R 1/2. In total 48 shards. Jobs 611385/611387/617071/617072.
- **Replay rule (Z1, P0-validated):** S = min(first round with a freeze D ≤ β·L_c, first-freeze round + K, first
  round with ≥ 64 distinct words, T/I, last dump round). The output is the first min-D freeze in rounds ≤ S.
- **Effort:** BP effort only. Scoring is excluded, as in Z1.
- **Grid:** β ∈ {0, 0.25, …, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7.5, 10} × K ∈ {0, …, 5}. TC is fixed at 64.
- **Required Eb/N0 at FER 1e-3 (and 1e-4):** log-linear interpolation between the bracketing SNRs.
  - "Gain" = required Eb/N0 of the reference minus that of the variant.
  - σ is a delta-method estimate from the paired b/c counts. It ignores slope uncertainty.
- **Selection:** minimize required Eb/N0 subject to effort ratio ≤ budget, with budget 1.0 (= the β 5 effort), 1.1 or
  none. The effort constraint applies at the SNRs used for the interpolation.
  - Choose on search, report on valid. Also report the choice and gain on the pooled stream (search + valid).
  - β* = the loosest β whose gain is within 0.005 dB of the best. "Flat" = β* is at the grid maximum (10).

## 1. Verification (exact)

- **Direct decodes on the same frames.** Batch 0 of the search stream (20 000 frames, batch sha1 = the dump's) was
  decoded directly with the overlay lib (`--direct`) at five points:
  - Points: R 1/3 2.6 dB, R 1/2 2.5 and 3.5 dB, R 2/3 4.0 and 5.2 dB.
  - Settings at each point: (β, K) ∈ {(5, 5), (0, 5), (1.5, 2), (0.5, 1), (3, 5)}.
  - Result: **all 25 cases are bit-identical** to the replay, per frame, in both decision and BP effort.
  - FE per case 0–107. At R 1/2 2.5 dB: β5K5 65, β1.5K2 86, β0.5K1 107 FE, all equal.
  - (5, 5) is the BSD headline stop rule. The decoder readback confirmed stop_extra_rounds = K and
    accept_max_discrepancy = β·L_c.
- **Every one of the 48 shards** passes three checks:
  - The β5/K5 replay equals `Replayer.frame_level(5, 155)` frame by frame.
  - It reproduces the dump-run JSON aggregates (at_beta5_T155 and at_beta0_T155: FE and effort sum).
  - The β0/K5 replay equals the dump decode's own per-frame decision and effort, since β = 0 is the decoded
    configuration.
- **Statistical cross-check against independent direct simulations.** These differ in noise, lib build
  (feature/beam-cap) and T (1000), so the comparison is not exact. Replay β5K5 pooled vs direct:
  - **R 1/3:**
    - 2.0 dB: 1.95e-3 (860 FE), effort 585.6 vs 2.05e-3 (430), effort 583.7.
    - 2.6 dB: 2.26e-4 vs 2.18e-4, effort 283.5 vs 283.4 (RESULTS/rates_5g).
  - **R 1/2, 3.0 dB:** 4.89e-4 (997) vs 5.0e-4 (420), effort 115.5 vs 116 (ISIT Table I v00).
  - **R 2/3:**
    - 4.0 dB: 7.49e-4 vs 7.36e-4.
    - 4.6 dB: 8.28e-5 vs 9.11e-5 (1.6σ).
    - 5.2 dB: 8.85e-6 vs 9.79e-6 (1.5σ).
    - Effort 5.85 / 3.53 / 2.68 vs 5.77 / 3.53 / 2.68.

## 2. Per code: best (β, K) at FER 1e-3 and the gain vs β 5 / K 5

Pooled-stream choice, gain ± σ and effort ratio (max over the SNRs used). In brackets: the search-stream choice and
its gain on valid.

| code (R) | β 5 needs | budget 1.0 | budget 1.1 (K 5) | budget 1.1 (K 1–5) | unconstrained | β* (unc.) |
|---|---|---|---|---|---|---|
| BG2 (198,66) R 1/3 | 2.186 dB | β 5: 0 | 0 | 0 | 0 (any β 0–10 identical) | flat (≥ 10) |
| BG2 (132,66) R 1/2 | 2.794 dB | β 5: 0 | β 5: 0 | β 5: 0 | β 2.5: +0.002 ± 0.001 @ 1.88× [β 4.5 → valid +0.001] | 5 |
| BG2 (99,66) R 2/3 † | 3.921 dB † | β 5: 0 | β 4: **+0.042 ± 0.004** @ 1.04× [β 4 → valid +0.034 ± 0.006] | β 3.5 K 4: **+0.093 ± 0.006** @ 1.10× [β 3.5 K 3 → valid +0.072 ± 0.008] | β 1: **+0.255 ± 0.013** @ 10.3× [β 1.25 → valid +0.211 ± 0.017] | 1.75 |
| Z<sub>c</sub>6 (78,60) R 0.77 | 5.274 dB | 0 | β 1.75: +0.058 ± 0.004 @ 1.09× [valid +0.055] | β 1.25 K 2: +0.079 ± 0.004 @ 1.10× [valid +0.076] | β 0.25: +0.128 ± 0.007 @ 5.6× [valid +0.128] | 0.75 |
| CCSDS (128,64) R 1/2 | 3.281 dB | β 5: 0 | 0 | 0 | β 4.5: +0.0001 @ 1.27× | 7.5 |
| CCSDS (256,128) R 1/2 | 3.047 dB | 0 | 0 | 0 | 0 (any β 0–10 identical) | flat (≥ 10) |

- **† R 2/3:** FER at 4.0 dB is already 7.5e-4, so the 1e-3 crossing is **extrapolated** below 4.0 dB.
  - At FER 1e-4 the crossing is interpolated (4.0 to 4.6 dB). The same choices give +0.042 ± 0.003 (β 4, K 5),
    +0.086 ± 0.004 (β 3.5 K 4) and +0.271 ± 0.005 (unconstrained, β 1.25 → valid +0.268).
- **At budget 1.0, no (β, K) beats β 5 / K 5 at any rate.** The best gain is ≤ +0.0004 dB. R 2/3 with search choice
  β 5 K 2 gives −0.002 on valid.
- **β 5 already wastes effort at some rates.** The FER is unchanged while β is raised:
  - CCSDS (256,128): β 10 K 5 runs at 0.46–0.82× effort and β 10 K 1 at 0.33×.
  - R 1/3: β 10 runs at 0.94–1.00× effort.
  - The opposite holds at R 1/2: BG2 β 7.5 gives FER 1.08–1.44× and CCSDS-128 β 7.5 gives 1.01–1.03×, both at
    0.26–0.46× effort.
- **FER ratio / effort ratio vs β 5 / K 5 per SNR** (pooled; * = < 200 FE in the pooled cell, none):

| code | Eb/N0 | frames | FER β5K5 (FE) | β4 | β3 | β2 | β1.5 | β1 | β0 | β1.5 K2 | β7.5 | β10 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R 1/3 | 2.0 | 0.44M | 1.95e-3 (860) | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 | 1.39/0.23 | 1.00/1.00 | 1.00/0.99 |
| R 1/3 | 2.6 | 4.16M | 2.26e-4 (941) | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 | 1.41/0.16 | 1.00/1.00 | 1.00/0.94 |
| R 1/2 | 2.5 | 0.32M | 2.77e-3 (887) | 1.00/1.21 | 1.00/1.32 | 1.00/1.34 | 1.00/1.34 | 1.00/1.34 | 1.00/1.34 | 1.37/0.37 | 1.08/0.36 | 1.72/0.17 |
| R 1/2 | 3.0 | 2.04M | 4.89e-4 (997) | 0.99/1.47 | 0.99/1.81 | 0.99/1.90 | 0.99/1.90 | 0.99/1.90 | 0.99/1.90 | 1.51/0.40 | 1.17/0.26 | 2.11/0.16 |
| R 1/2 | 3.5 | 14.36M | 6.73e-5 (967) | 0.99/1.84 | 0.99/2.76 | 0.99/3.11 | 0.99/3.13 | 0.99/3.13 | 0.99/3.13 | 1.75/0.60 | 1.44/0.30 | 2.79/0.26 |
| R 2/3 | 4.0 | 1.24M | 7.49e-4 (929) | 0.86/1.04 | 0.54/1.45 | 0.39/4.26 | 0.38/7.27 | 0.38/10.29 | 0.38/11.19 | 0.53/1.84 | 1.03/0.99 | 1.03/0.99 |
| R 2/3 | 4.6 | 9.88M | 8.28e-5 (818) | 0.86/1.00 | 0.57/1.04 | 0.38/1.65 | 0.36/2.88 | 0.36/4.70 | 0.36/5.43 | 0.48/1.22 | 1.02/1.00 | 1.02/1.00 |
| R 2/3 | 5.2 | 91.96M | 8.85e-6 (814) | 0.91/1.00 | 0.68/1.00 | 0.47/1.07 | 0.41/1.31 | 0.40/1.87 | 0.40/2.19 | 0.54/1.03 | 1.02/1.00 | 1.02/1.00 |
| C128 | 3.0 | 0.24M | 3.20e-3 (767) | 1.00/1.27 | 1.00/1.35 | 1.00/1.36 | 1.00/1.36 | 1.00/1.36 | 1.00/1.36 | 1.01/0.63 | 1.01/0.43 | 1.02/0.41 |
| C128 | 3.5 | 1.76M | 4.04e-4 (711) | 1.00/1.50 | 1.00/1.72 | 1.00/1.75 | 1.00/1.75 | 1.00/1.75 | 1.00/1.75 | 1.02/0.64 | 1.01/0.38 | 1.03/0.36 |
| C128 | 4.0 | 23.84M | 2.98e-5 (711) | 1.00/1.73 | 1.00/2.21 | 1.00/2.29 | 1.00/2.29 | 1.00/2.29 | 1.00/2.29 | 1.02/0.77 | 1.03/0.46 | 1.08/0.46 |
| C256 | 2.5 | 0.06M | 1.47e-2 (883) | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 | 1.00/0.59 | 1.00/0.99 | 1.00/0.82 |
| C256 | 3.0 | 0.56M | 1.36e-3 (763) | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 | 1.00/0.44 | 1.00/0.96 | 1.00/0.63 |
| C256 | 3.5 | 13.02M | 5.15e-5 (670) | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 | 1.00/0.39 | 1.00/0.90 | 1.00/0.46 |

Z<sub>c</sub>6 per-SNR ratios match the Z1 table within ±0.03 and are in `z4_summary.json`.

## 3. Why β 5 is right at R 1/2 and wrong elsewhere: where the found words' D lies

D/L_c of the min-D word in the first freeze round, over the frames that reach a freeze (pooled):

| code | Eb/N0 | q10 / median / q90 | P(D/L_c > 5) |
|---|---|---|---|
| BG2 R 1/3 | 2.0 / 2.6 | 12.0 / 15.7 / 20.2 · 10.2 / 13.3 / 17.0 | 1.000 / 1.000 |
| BG2 R 1/2 | 2.5 / 3.0 / 3.5 | 3.41 / 4.86 / 6.81 · 3.05 / 4.30 / 5.92 · 2.73 / 3.84 / 5.23 | 0.46 / 0.27 / 0.14 |
| CCSDS (128,64) | 3.0 / 3.5 / 4.0 | 3.53 / 4.66 / 6.10 · 3.26 / 4.31 / 5.58 · 3.01 / 3.99 / 5.12 | 0.37 / 0.23 / 0.12 |
| CCSDS (256,128) | 2.5 / 3.0 / 3.5 | 7.37 / 9.27 / 11.5 · 6.76 / 8.40 / 10.4 · 6.17 / 7.68 / 9.40 | 1.00 / 1.00 / 0.99 |
| BG2 R 2/3 | 4.0 / 4.6 / 5.2 | 0.95 / 1.47 / 2.17 · 0.86 / 1.33 / 1.93 · 0.77 / 1.20 / 1.74 | 0 / 0 / 0 |
| Z<sub>c</sub>6 R 0.77 | 4.875 … 6.625 | 0.41 / 0.71 / 1.14 … 0.32 / 0.55 / 0.86 | 0 |

The D of the found words falls steeply with rate and also falls with SNR. As a result β = 5 does something
different at each rate:
- **BG2 R 1/2 and CCSDS-128:** β 5 sits inside the distribution, at the 54–88th percentile. This is the rate where
  it was tuned.
- **R 1/3 and CCSDS-256:** β 5 is below the whole distribution, so it never accepts early. β 5 behaves like β 0,
  hence "flat", and only a larger β can save effort.
- **R 2/3 and R 0.77:** β 5 is above the whole distribution, so it accepts the first freeze every time. Shrinking β
  then buys FER (0.36–0.41× at R 2/3 for β ≤ 1.5; 0.70–0.94× at R 0.77 for β 0).

## 4. Fit of β vs R

- **Data:** the unconstrained β* per code at FER 1e-3 (pooled, K 5). L_c and median D are taken at the SNR nearest
  the β 5 crossing.

  | code | R | β* | L_c | β*·L_c | median D/L_c | β* / median |
  |---|---|---|---|---|---|---|
  | BG2 (198,66) | 0.333 | flat (≥ 10) | 2.21 | ≥ 22 | 15.7 | – |
  | BG2 (132,66) | 0.5 | 5 | 3.81 | 19.0 | 4.30 | 1.16 |
  | BG2 (99,66) | 0.667 | 1.75 | 6.58 | 11.5 | 1.47 | 1.19 |
  | Z<sub>c</sub>6 (78,60) | 0.769 | 0.75 | 10.36 | 7.8 | 0.67 | 1.12 |
  | CCSDS (128,64) | 0.5 | 7.5 | 4.26 | 31.9 | 4.31 | 1.74 |
  | CCSDS (256,128) | 0.5 | flat (≥ 10) | 4.03 | ≥ 40 | 8.40 | – |

- **Least-squares fits** use the four non-flat codes, β* on y:
  - β* = 10.5(1−R), rms 1.66.
  - β* = 24.0(1−R)², rms 1.05.
  - β* = 16.9 − 21.6R, rms 0.99.
  - β* = 1.43·median(D/L_c), rms 0.90.
  - Constant 3.75, rms 2.68.
  - β*·L_c = 17.6 LLR (fixed D threshold), rms 9.2.
- **The same R gives different β\*.** At R = 1/2 alone the three codes give β* = 5, 7.5 and ≥ 10, so no function of
  R alone fits all of them.
- **Interval test.** For each one-parameter rule, find the c for which its β (rounded to the grid) lands in the
  near-optimal set of all six codes.
  - Every rule passes at c = 0, i.e. β = 0, with maximal effort. The table gives the largest feasible c, i.e. the
    cheapest version, and what it costs.

  | rule | feasible c (tol 0.005 / 0.01 dB) | β at c_max: R1/3, R1/2, R2/3, Zc6, C128, C256 | effort ratio at c_max (same order) |
  |---|---|---|---|
  | β = c(1−R) | ≤ 3.79 / ≤ 4.87 | 2.5, 2, 1.25, 0.75, 2, 2 | 1.00, 1.90, 8.96, 3.51, 1.75, 1.00 |
  | β = c(1−R)² | ≤ 16.4 / ≤ 20.2 | 7.5, 4, 1.75, 0.75, 4, 4 | 1.00, 1.47, 5.64, 3.51, 1.50, 1.00 |
  | β·L_c = c (fixed D, LLR) | ≤ 9.06 / ≤ 11.6 | 4, 2.5, 1.5, 0.75, 2, 2 | 1.00, 1.88, 7.27, 3.51, 1.75, 1.00 |
  | β = c | ≤ 0.875 / ≤ 1.125 | 0.75 everywhere | 1.00, 1.90, 10.98, 3.51, 1.75, 1.00 |
  | β = c·median(D/L_c) | ≤ 1.27 / ≤ 1.53 | 10, 5, 1.75, 0.75, 5, 10 | 0.99, 1.00, 5.64, 3.51, 1.00, 0.63 |

- **Rules that do not work:**
  - **β ∝ (1−R):** it fits only with c ≤ 3.8. That forces β ≈ 2 at R 1/2, which costs 1.75–1.9× effort for
    ≤ 0.002 dB.
  - **A fixed D threshold in LLR units:** it fits only with c ≤ 9 LLR. That forces β 2.5 at R 1/2 (1.88×).
  - **β ∝ (1−R)²:** it is closer, but gives β 4 at R 1/2 (1.47–1.50×).
- **β ≈ 1.2 × the median first-freeze D/L_c** reproduces every code's loosest near-optimal β:
  - It needs no extra effort at R ≤ 1/2, and saves 37 % on CCSDS-256.
  - It is in-sample: c was chosen on these 6 codes, and only 3 of them are non-flat with a finite β*.
  - It also implies that β should fall with SNR, as Z1 saw.
- **With an effort budget of 1.1:** β* = 5 (BG2 R 1/2), 4 (R 2/3, K 5), 1.75 (Z<sub>c</sub>6, K 5) and 7.5
  (CCSDS-128). No one-parameter rule lands in all the near-optimal sets, which are mostly single grid points.
- **CCSDS retuned β** from `docs/isit/transfer_study/selection.json`: 5 for (128,64) and 7.5 for (256,128). They come
  from a joint α / NMSA / β / T retune, so they are not β-only. Both are consistent with this replay:
  - (128,64): β 5–7.5 is near-optimal.
  - (256,128): β 5 behaves like β 0, and a larger β only saves effort.

## 5. Flags

- **< 200 FE, per stream, R 2/3 only.** Pooled cells all have ≥ 292 FE (minimum: β 1.25 K 5 at 4.6 dB).
  - β ≤ 2–2.5 / K 5 at all three SNRs: 141–198 FE per stream.
  - Some β ≤ 2.5 / K 2 cells at 4.6 dB on the search stream: ≥ 151 FE.
  - The full list is in `z4_summary.json` (`below_200_fe`).
  - So the "valid" gains for R 2/3 unconstrained (+0.211) rest on 141–166 FE per point.
- **R 2/3 at FER 1e-3 is extrapolated** (§2). Use the 1e-4 numbers for R 2/3.
- **R 1/3 has only two SNRs.** FER 1e-4 is extrapolated beyond 2.6 dB. This is immaterial because the curves are
  identical for all β.
- **Effort is BP effort at T 155** (transfer config), not the T 1000 headline. Scoring is not replayable.
- **Selection and grid:**
  - Pooled numbers are in-sample.
  - The search → valid numbers are the honest out-of-sample ones.
  - β* depends on the grid and on the 0.005 dB tolerance. The 0.01 dB sets are in the JSON.
