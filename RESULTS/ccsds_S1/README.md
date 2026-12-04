# S1 prune score + esD5K5 on CCSDS (128,64) and (256,128)

Does the 5G prune-score result (S1 = bethe_msg + 2 pm_ch at every prune, bw64 W0 128 ~ old unsat_checks at W0 1024) carry over to CCSDS? S1 weights FIXED from 5G (no refit).

Decoder = best CCSDS beam row of RESULTS/beam_scan (acu = after_chunk + unsat_checks, max_unsat split, top-1, all VNs, MSA 0.75 flooding, 5 it/round, T = 1000, warm start, clamp 30, plain CCSDS H, no puncturing), bw 64, + esD5K5 (target_converged 64 distinct, K = 5 extra rounds, accept D <= 5 L_c, L_c = 4 R Eb/N0 = 2*10^(Eb/N0/10), R = 1/2). Configs: A S1 W0 128, B S1 W0 64, C old W0 1024, D old W0 128, E old W0 256 (= beam_scan tc1 row + esD5K5).
Lib channel-code-lib2 feature/prune-scores @2b0c7a3 (+docs 8c49aa0), .venv-psc. With tc1 options the runner is bit-identical (codewords, effort, latency; 2 x 3000 frames) to the beam_scan rows 0089 / 0102 (.venv-bsr).
Scripts: sweeps/generate_ccsdsS1_manifest.py, sweeps/ccsdsS1_task_runner.py, sweeps/ccsdsS1_array.sbatch, sweeps/ccsdsS1_earlystop_diag.py(+.sbatch), sweeps/osd/export_ccsds.py, sweeps/osd/osd_ccsds_array.sbatch, sweeps/ccsdsS1_collect.py. Target 300 FE per point, cap 1e10 (never binding).
Effort = BP iterations summed over all paths per frame (S1 feature cost NOT included, ~1 BP-it per candidate per prune); peak = max #paths that ran one chunk (avg over frames / max). +-1 sigma = Poisson on both FE counts.

## CCSDS128

### FER (FE) and effort

| config | 3.0 dB | 3.5 dB | 4.0 dB | 4.5 dB | 5.0 dB | effort 3.0 / 3.5 / 4.0 / 4.5 / 5.0 | peak avg / max (lowest SNR) |
|---|---|---|---|---|---|---|---|
| A: S1 W0 128 | 3.29e-03 (474) | 3.82e-04 (399) | 2.98e-05 (357) | 1.46e-06 (305) | 4.12e-08 (300) | 520 / 86.5 / 12.3 / 2.72 / 1.63 | 16 / 256 |
| B: S1 W0 64 | 3.43e-03 (363) | 4.66e-04 (391) | 3.21e-05 (363) | 1.62e-06 (307) | 4.67e-08 (300) | 492 / 89.5 / 11.7 / 2.67 / 1.62 | 10.1 / 128 |
| C: old W0 1024 | 3.74e-03 (409) | 4.92e-04 (430) | 3.54e-05 (358) | 1.70e-06 (305) | 4.48e-08 (301) | 813 / 159 / 21.3 / 3.37 / 1.65 | 63.3 / 2048 |
| D: old W0 128 | 7.59e-03 (413) | 1.20e-03 (414) | 1.09e-04 (447) | 7.08e-06 (315) | 2.54e-07 (300) | 598 / 109 / 15.1 / 2.95 / 1.64 | 16 / 256 |
| E: old W0 256 | 6.09e-03 (426) | 8.18e-04 (398) | 8.34e-05 (462) | 4.92e-06 (305) | 1.61e-07 (300) | 578 / 107 / 15.5 / 2.96 / 1.64 | 25.7 / 512 |
| tc1 old W0 256 [beam_scan 0089...] | 6.42e-03 (447) | 8.04e-04 (410) | 8.27e-05 (451) | 5.15e-06 (306) | - | 390 / 54.2 / 8.26 / 2.37 / - | - |
| aSCED-31 (ungated FER) | 2.34e-02 (486) | 4.45e-03 (446) | 6.61e-04 (439) | 6.02e-05 (385) | 4.05e-06 (310) | 588 / 553 / 536 / 527 / 522 | 31 |
| OSD-4 (ML-certain FE) | 1.43e-04 (301; 254) | 1.13e-05 (300; 240) | 5.79e-07 (300; 201) | 2.74e-08 (300; 193) | - | - | - |

### Ratios (FER ratio ±1σ; effort ratio in brackets)

| ratio | 3.0 dB | 3.5 dB | 4.0 dB | 4.5 dB | 5.0 dB |
|---|---|---|---|---|---|
| A / C (S1 W0 128 vs old W0 1024) | 0.88±0.06 [0.64] | 0.78±0.05 [0.54] | 0.84±0.06 [0.58] | 0.86±0.07 [0.81] | 0.92±0.08 [0.98] |
| A / D (score only, W0 128) | 0.43±0.03 [0.87] | 0.32±0.02 [0.79] | 0.27±0.02 [0.82] | 0.21±0.02 [0.92] | 0.16±0.01 [0.99] |
| B / C (S1 W0 64 vs old W0 1024) | 0.92±0.07 [0.61] | 0.95±0.07 [0.56] | 0.91±0.07 [0.55] | 0.95±0.08 [0.79] | 1.04±0.08 [0.98] |
| B / D | 0.45±0.03 [0.82] | 0.39±0.03 [0.82] | 0.29±0.02 [0.77] | 0.23±0.02 [0.90] | 0.18±0.02 [0.99] |
| E / tc1 (esD5K5 vs tc1, old W0 256) | 0.95±0.06 [1.48] | 1.02±0.07 [1.97] | 1.01±0.07 [1.88] | 0.95±0.08 [1.25] | - |
| A / aSCED-31 (ungated effort) | 0.14±0.01 [0.88] | 0.09±0.01 [0.16] | 0.05±0.00 [0.02] | 0.02±0.00 [0.01] | 0.01±0.00 [0.00] |
| A / OSD-4 | 23.05±1.70 | 33.91±2.59 | 51.43±4.03 | 53.34±4.34 | - |

### Error anatomy and pruning (oracle)

| config | PRUNED share of FE 3.0 / 3.5 / 4.0 / 4.5 / 5.0 | frames reaching first prune 3.0 / 3.5 / 4.0 / 4.5 / 5.0 | frac >1 distinct frozen (lowest SNR) |
|---|---|---|---|
| A | 0.99 / 0.99 / 0.98 / 0.95 / 0.87 | 3.86e-02 / 8.08e-03 / 1.07e-03 / 8.22e-05 / 3.62e-06 | 6.25e-04 |
| B | 0.98 / 0.99 / 0.97 / 0.96 / 0.91 | 4.93e-02 / 1.11e-02 / 1.55e-03 / 1.30e-04 / 6.11e-06 | 5.57e-04 |
| C | 0.98 / 0.98 / 0.99 / 0.96 / 0.91 | 1.72e-02 / 3.13e-03 / 3.26e-04 / 2.13e-05 / 7.53e-07 | 3.18e-03 |
| D | 1.00 / 1.00 / 0.99 / 0.99 / 0.98 | 3.86e-02 / 8.34e-03 / 1.05e-03 / 8.26e-05 / 3.67e-06 | 1.34e-03 |
| E | 0.99 / 1.00 / 0.99 / 0.99 / 0.98 | 3.04e-02 / 5.80e-03 / 7.33e-04 / 5.38e-05 / 2.17e-06 | 2.00e-03 |

### Early stop esD5K5 (paired replay vs tc1 on identical frames, sweeps/ccsdsS1_earlystop_diag.py)

Among tree frames in which tc1 found a codeword: share where esD5K5 stopped at the first freeze (accept fired, = tc1), accepted a later codeword, or ran the full K = 5 extra rounds; rescued / lost = frames tc1 got wrong and esD5K5 right / vice versa; effort ratio es/tc1 (all frames).

| config | SNR | frames | tree frac | stop at r1 | later accept | K cap | rescued / lost (FE tc1, es) | effort es/tc1 |
|---|---|---|---|---|---|---|---|---|
| A | 3.0 | 100000 | 2.42e-01 | 0.627 | 0.000 | 0.373 | 6 / 0 (346, 340) | 1.47 |
| A | 3.5 | 200000 | 1.01e-01 | 0.768 | 0.000 | 0.231 | 7 / 0 (79, 72) | 1.80 |
| A | 4.0 | 700000 | 3.12e-02 | 0.876 | 0.000 | 0.124 | 1 / 0 (23, 22) | 1.83 |
| A | 4.5 | 3000000 | 6.78e-03 | 0.947 | 0.000 | 0.052 | 1 / 0 (2, 1) | 1.21 |
| A | 5.0 | 4000000 | 1.09e-03 | 0.982 | 0.000 | 0.018 | 0 / 0 (1, 1) | 1.01 |
| E | 3.0 | 100000 | 2.38e-01 | 0.629 | 0.000 | 0.371 | 15 / 0 (633, 618) | 1.60 |
| E | 3.5 | 200000 | 1.01e-01 | 0.772 | 0.000 | 0.228 | 2 / 0 (177, 175) | 1.78 |
| E | 4.0 | 700000 | 3.13e-02 | 0.881 | 0.000 | 0.119 | 4 / 0 (65, 61) | 1.80 |
| E | 4.5 | 3000000 | 6.87e-03 | 0.947 | 0.000 | 0.053 | 0 / 0 (12, 12) | 1.26 |
| E | 5.0 | 4000000 | 1.09e-03 | 0.978 | 0.000 | 0.022 | 0 / 0 (0, 0) | 1.01 |

## CCSDS256

### FER (FE) and effort

| config | 2.5 dB | 3.0 dB | 3.5 dB | 4.0 dB | effort 2.5 / 3.0 / 3.5 / 4.0 | peak avg / max (lowest SNR) |
|---|---|---|---|---|---|---|
| A: S1 W0 128 | 1.57e-02 (356) | 1.33e-03 (362) | 5.25e-05 (379) | 8.18e-07 (302) | 2.54e+03 / 307 / 28.4 / 4.25 | 44.3 / 256 |
| B: S1 W0 64 | 1.68e-02 (356) | 1.32e-03 (375) | 5.80e-05 (396) | 9.41e-07 (301) | 2.6e+03 / 292 / 27.7 / 4.2 | 29.4 / 128 |
| C: old W0 1024 | 1.17e-02 (435) | 9.82e-04 (425) | 3.35e-05 (351) | 4.58e-07 (302) | 3.09e+03 / 431 / 38.9 / 4.74 | 166 / 2048 |
| D: old W0 128 | 2.06e-02 (365) | 1.80e-03 (366) | 8.31e-05 (495) | 1.55e-06 (303) | 3.09e+03 / 356 / 31.9 / 4.34 | 44 / 256 |
| E: old W0 256 | 1.75e-02 (371) | 1.65e-03 (410) | 7.30e-05 (446) | 1.09e-06 (304) | 2.85e+03 / 372 / 33.7 / 4.42 | 65.2 / 512 |
| tc1 old W0 256 [beam_scan 0101...] | 1.59e-02 (356) | 1.56e-03 (348) | 6.59e-05 (414) | 1.10e-06 (306) | 2.1e+03 / 221 / 13.7 / 3.01 | - |
| aSCED-31 (ungated FER) | 4.44e-02 (452) | 6.62e-03 (441) | 6.01e-04 (417) | 2.76e-05 (352) | 642 / 591 / 566 / 554 | 31 |
| aSCED-31 gated, BP-fail gate | (= ungated FER)  |  |  |  | 105 / 25.5 / 6.47 / 3.01 | 31 |
| aSCED-31 gated, 8-it gate | (= ungated + quick-wrong)  |  |  |  | 205 / 64.5 / 16.4 / 4.46 | 31 |
| OSD-3 (ML-certain FE) | 2.00e-02 (366; 0) | 3.80e-03 (316; 0) | 6.89e-04 (300; 0) | 6.48e-05 (300; 0) | - | - |
| OSD-4 (ML-certain FE) | 3.88e-03 (315; 1) | 5.25e-04 (307; 0) | - | - | - | - |

### Ratios (FER ratio ±1σ; effort ratio in brackets)

| ratio | 2.5 dB | 3.0 dB | 3.5 dB | 4.0 dB |
|---|---|---|---|---|
| A / C (S1 W0 128 vs old W0 1024) | 1.34±0.10 [0.82] | 1.35±0.10 [0.71] | 1.56±0.12 [0.73] | 1.79±0.15 [0.90] |
| A / D (score only, W0 128) | 0.76±0.06 [0.82] | 0.74±0.05 [0.86] | 0.63±0.04 [0.89] | 0.53±0.04 [0.98] |
| B / C (S1 W0 64 vs old W0 1024) | 1.44±0.10 [0.84] | 1.34±0.10 [0.68] | 1.73±0.13 [0.71] | 2.05±0.17 [0.89] |
| B / D | 0.82±0.06 [0.84] | 0.73±0.05 [0.82] | 0.70±0.05 [0.87] | 0.61±0.05 [0.97] |
| E / tc1 (esD5K5 vs tc1, old W0 256) | 1.10±0.08 [1.36] | 1.06±0.08 [1.68] | 1.11±0.08 [2.47] | 0.99±0.08 [1.47] |
| A / aSCED-31 (ungated effort) | 0.35±0.03 [3.97] | 0.20±0.01 [0.52] | 0.09±0.01 [0.05] | 0.03±0.00 [0.01] |
| A effort / aSCED-31 gated effort, 8-it gate | 12.41 | 4.76 | 1.73 | 0.95 |
| A effort / aSCED-31 gated effort, BP-fail gate | 24.33 | 12.02 | 4.38 | 1.41 |
| A / OSD-3 | 0.78±0.06 | 0.35±0.03 | 0.08±0.01 | 0.01±0.00 |
| A / OSD-4 | 4.04±0.31 | 2.53±0.20 | - | - |

### Error anatomy and pruning (oracle)

| config | PRUNED share of FE 2.5 / 3.0 / 3.5 / 4.0 | frames reaching first prune 2.5 / 3.0 / 3.5 / 4.0 | frac >1 distinct frozen (lowest SNR) |
|---|---|---|---|
| A | 1.00 / 1.00 / 1.00 / 1.00 | 9.78e-02 / 1.72e-02 / 1.62e-03 / 7.69e-05 | 0.00e+00 |
| B | 1.00 / 1.00 / 1.00 / 1.00 | 1.31e-01 / 2.68e-02 / 2.94e-03 / 1.67e-04 | 0.00e+00 |
| C | 1.00 / 1.00 / 1.00 / 1.00 | 4.74e-02 / 6.47e-03 / 4.11e-04 / 1.28e-05 | 0.00e+00 |
| D | 1.00 / 1.00 / 1.00 / 1.00 | 9.82e-02 / 1.71e-02 / 1.60e-03 / 7.78e-05 | 0.00e+00 |
| E | 1.00 / 1.00 / 1.00 / 1.00 | 7.14e-02 / 1.21e-02 / 1.01e-03 / 4.13e-05 | 4.71e-05 |

### Early stop esD5K5 (paired replay vs tc1 on identical frames, sweeps/ccsdsS1_earlystop_diag.py)

Among tree frames in which tc1 found a codeword: share where esD5K5 stopped at the first freeze (accept fired, = tc1), accepted a later codeword, or ran the full K = 5 extra rounds; rescued / lost = frames tc1 got wrong and esD5K5 right / vice versa; effort ratio es/tc1 (all frames).

| config | SNR | frames | tree frac | stop at r1 | later accept | K cap | rescued / lost (FE tc1, es) | effort es/tc1 |
|---|---|---|---|---|---|---|---|---|
| A | 2.5 | 100000 | 5.39e-01 | 0.192 | 0.021 | 0.787 | 0 / 0 (1480, 1480) | 1.23 |
| A | 3.0 | 100000 | 2.56e-01 | 0.353 | 0.031 | 0.616 | 0 / 0 (108, 108) | 1.73 |
| A | 3.5 | 300000 | 7.58e-02 | 0.530 | 0.043 | 0.428 | 0 / 0 (18, 18) | 2.29 |
| A | 4.0 | 1500000 | 1.34e-02 | 0.698 | 0.045 | 0.257 | 0 / 0 (1, 1) | 1.45 |
| E | 2.5 | 100000 | 5.40e-01 | 0.192 | 0.020 | 0.788 | 0 / 0 (1762, 1762) | 1.24 |
| E | 3.0 | 100000 | 2.55e-01 | 0.354 | 0.030 | 0.616 | 0 / 0 (141, 141) | 1.68 |
| E | 3.5 | 300000 | 7.56e-02 | 0.537 | 0.042 | 0.421 | 0 / 0 (18, 18) | 2.49 |

## Notes

- aSCED-31: CCSDS128 = constructed ensemble, ungated (RESULTS/ccsds128_asced31; no gated cost exists for this code). CCSDS256 = TCOM ensemble, FER from hungry-benz RESULTS/soft_asced_ccsds/asced31_b0, gated cost from hungry-benz RESULTS/soft_asced_gated/ccsds/asced31_b0 (BP-fail gate: mean_bp_iters + ens_effort_bpfail/frames; 8-it gate: gated_cost; gated FER = ungated FER (+ quick-wrong rate for the 8-it gate, 0 on these points)).
- OSD: sweeps/osd/osd.cpp genie mode (exact OSD-w error indicator), all-zero codeword, Eb/N0 with R = 1/2. ML-certain FE = OSD found a codeword with smaller discrepancy than the transmitted one (ML errs too), so ML FER >= ML-certain FER; OSD-w FER >= ML FER. High-SNR points pooled over independent-seed parts.
- OSD order: CCSDS128 OSD-4 (ML-certain 64-84% of FE -> near-ML). CCSDS128 5.0 dB OSD-4 was CANCELLED: 9 FE in 5.05e9 frames (FER ~1.8e-9) after 4 x 32 cores x 25 min; 300 FE needs ~1.7e11 frames ~ 1800 core-h (~14 h on 4 nodes); partial counters kept in osd/cancelled_ccsds128_osd4_snr5.0/ (not a data point). CCSDS256: OSD-4 on the full grid est. ~900 core-h (82 / 50 / 26 / 9 ms per frame at 2.5 / 3.0 / 3.5 / 4.0 dB) -> OSD-3 on the grid (~1 core-h) + OSD-4 at 2.5 / 3.0 dB only (~20 core-h). Both are far from ML on this code: ML-certain share 0/1282 (OSD-3) and 1/622 (OSD-4); OSD-3 is WORSE than beam A from 3.0 dB, so for (256,128) no ML reference exists (OSD FER is only an upper bound on ML FER).
- The 5G study's E-type tc1 comparison used tc1 rows from a different lib (feature/beam-split-rules); decoding is bit-identical (checked), only the simulation seeds differ.

## Interpretation

1. The S1 score carries over without refitting. On both codes, at the same W0 = 128, it cuts FER by 2.3-6x on (128,64) and 1.3-1.9x on (256,128) compared with the old unsat_checks ranking (A/D), and nearly all errors are still PRUNED.
2. (128,64): S1 at W0 128 is 0.78-0.92x the old W0 1024 (W0 64: 0.91-1.04x) at 1/8 (1/16) of its peak and 0.54-0.98x its effort, which reproduces the 5G result. (256,128): S1 W0 128 stays 1.34-1.79x ABOVE the old W0 1024, so a large first prune still buys something on the longer code. This is the partial non-transfer.
3. esD5K5 neither helps nor hurts on CCSDS. FER vs tc1 is 0.95-1.11x (within 1.5 sigma), and the paired replay shows 0 lost frames and 0-2.4% of tc1 errors rescued. It costs 1.2-2.5x tc1 effort below FER 1e-5, because the D <= 5 L_c accept misses 5-81% of first codewords (mostly on (256,128), where D grows with n) and those frames then run the full K = 5 rounds. CCSDS errors are pruning errors, not stop errors.

