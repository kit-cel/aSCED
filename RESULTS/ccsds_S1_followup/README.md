# Follow-up: why S1 W0 128 does not remove the large first prune on CCSDS(256,128)

Context: RESULTS/ccsds_S1 (A = S1 W0 128 is 1.34-1.79x the old unsat_checks W0 1024 = C on CCSDS(256,128)).
Decoder = ccsds_S1 (acu max_unsat bw64 esD5K5, MSA 0.75 flooding, 5 it/round, plain CCSDS H). Lib channel-code-lib2
`feature/prune-score-qbeam` @b673d77, `.venv-qb` (bit-identical to `.venv-psc` for defaults / S1 / dump).
Scripts: sweeps/ccsdsS1fu_dump.py(+.sbatch, job 595414), sweeps/ccsdsS1fu_analyze.py(+.sbatch, 595470),
sweeps/ccsdsS1fu_refit.py(+.sbatch, 597510), sweeps/ccsdsS1fu_generate_manifest.py -> sweeps/ccsdsS1fu_manifest.csv,
sweeps/ccsdsS1fu_array.sbatch (FER, 595422, run by sweeps/ccsdsS1_task_runner.py). Numbers: offline.json, refit.json,
fer_summary.json, NNNN_*/result.json. The 8 dump_*.npz (8.4 GB) must NOT be committed.

## Offline (5G protocol, sweeps/prunescore_analyze.py definitions)

Dumps (seed 7373, same frames for all dumps of one SNR): unpruned to W0 1024 (first-prune set of every W0 <= 1024),
and real runs dumping every prune: S1 W0 64 (= ccsds_S1 B), S1 W0 128 (= A), unsat_checks W0 64. 300k frames at
3.0 dB, 3M at 3.5 dB. Dump-run FER reproduce ccsds_S1 (W0 1024 old 1.00e-3 / 3.3e-5; S1 W0 128 1.36e-3 / 5.0e-5).
Event = frame reaches the prune with the consistent path active and the sent codeword not yet found; lost = consistent
path not in the kept top 64 (expected value over exact ties). Learned scores 2-fold cross-fitted by (SNR, frame).

First prune, lost / events (within-stage AUC), 3.0 dB | 3.5 dB:

| score | F64 | F128 | F1024 |
|---|---|---|---|
| events | 1459 \| 856 | 1075 \| 556 | 411 \| 141 |
| unsat_checks | 475 (0.64) \| 271 (0.65) | 590 (0.64) \| 280 (0.67) | 342 (0.65) \| 119 (0.63) |
| qbeam | 448 (0.64) \| 217 (0.67) | 607 (0.65) \| 321 (0.66) | 377 \| 130 |
| bethe_msg | 368 (0.69) \| 201 (0.72) | 514 (0.69) \| 237 (0.73) | 326 \| 113 |
| pm_ch | 220 (0.76) \| 112 (0.77) | 341 (0.79) \| 169 (0.80) | 304 \| 100 |
| **S1** bethe_msg + 2 pm_ch | 101 (0.86) \| 54 (0.87) | 173 (0.88) \| 69 (0.90) | 185 (0.92) \| 65 (0.92) |
| S2 (5G clogit_3 weights) | 88 (0.87) \| 54 (0.88) | 163 (0.89) \| 66 (0.90) | 188 \| 64 |
| refit S1 form (robust clogit, cross-fit) | 101 \| 53 | 172 \| 68 | - |
| refit S2 form (robust clogit, cross-fit) | 89 \| 54 | 163 \| 69 | - |

Real runs, first | later prunes, lost / events (AUC) under each score (candidate sets of that run's trajectory):

| trajectory, SNR | events first \| later | unsat_checks | qbeam | bethe_msg | pm_ch | S1 | S2 5G | refit S1 / S2 (cf) |
|---|---|---|---|---|---|---|---|---|
| S1 W0 64, 3.0 | 1459 \| 2690 | 475 \| 897 | 448 \| 751 | 368 \| 653 | 220 \| 823 | 101 \| 361 (0.86 \| 0.80) | 88 \| 342 | 101 / 89 \| 372 / 350 |
| S1 W0 128, 3.0 | 1075 \| 1669 | 590 \| 557 | 607 \| 466 | 514 \| 400 | 341 \| 571 | 173 \| 249 (0.88 \| 0.79) | 163 \| 252 | 172 / 163 \| 256 / 254 |
| old W0 64, 3.0 | 1459 \| 1000 | 475 \| 342 | 448 \| 327 | 368 \| 254 | 220 \| 107 | 101 \| 54 (0.86 \| 0.88) | 88 \| 42 | - |
| S1 W0 64, 3.5 | 856 \| 1233 | 271 \| 374 | 217 \| 301 | 201 \| 216 | 112 \| 361 | 54 \| 130 (0.87 \| 0.83) | 54 \| 123 | 53 / 54 \| 135 / 122 |
| S1 W0 128, 3.5 | 556 \| 698 | 280 \| 204 | 321 \| 169 | 237 \| 111 | 169 \| 231 | 69 \| 90 (0.90 \| 0.81) | 66 \| 82 | 68 / 69 \| 93 / 84 |
| old W0 64, 3.5 | 856 \| 483 | 271 \| 145 | 217 \| 156 | 201 \| 104 | 112 \| 44 | 54 \| 19 (0.87 \| 0.90) | 54 \| 17 | - |

Where the errors come from (real runs; every frame error attributed by exact replay of the run's own ranking):

| run | FE | lost at first prune | lost at a later prune | consistent path absent at first prune | other |
|---|---|---|---|---|---|
| S1 W0 64, 3.0 / 3.5 dB | 440 / 171 | 95 / 48 | 345 / 123 | 0 / 0 | 0 / 0 |
| S1 W0 128, 3.0 / 3.5 dB | 407 / 150 | 164 / 65 | 243 / 85 | 0 / 0 | 0 / 0 |
| old W0 64, 3.0 / 3.5 dB | 658 / 282 | 367 / 175 | 291 / 107 | 0 / 0 | 0 / 0 |

- Not among candidates: 0 at every first prune (all F, both SNRs, every frame reaching a prune without the codeword
  found has >= 1 consistent candidate); at later prunes every absence (83k / 77k / 32k / 28k groups) follows a prune loss
  in the same frame. 100 % of all FE are oracle PRUNED (dumps and FER runs).
- First prune: S1 at F128 loses 173 per 300k frames (5.8e-4), the old score at F1024 342 (1.1e-3): A's first prune is
  already BETTER than C's. W0 1024 works by letting frames find the codeword before any prune (frames facing the
  prune with the codeword not found: 3.6e-3 at F128 vs 1.4e-3 at F1024, 3.0 dB).
- The gap is in the later prunes: they cause 60 % (W0 128) / 78 % (W0 64) of S1's errors at 3.0 dB (57 / 72 % at 3.5 dB).
  On S1's own trajectory the later-prune AUC drops to 0.79-0.83 (first prune 0.86-0.90; later prunes of the old-score
  trajectory 0.88-0.90, so the 5G-style later-prune check on the baseline trajectory overstates S1 here).

### Weights: refit vs 5G

- Plain conditional logit (as on 5G) is unstable on CCSDS256: fold 0 sends the bethe_msg weight to ~0 (ratio 5160),
  fold 1 gives 2.05. Cause: bethe_msg outliers (within-stage excess up to 1.2e5, consistent candidate up to 3.7e4;
  99th pct of the consistent candidate's excess 22-44). Those plain fits ("refit_S1form/S2form" in offline.json) are
  worse than S1 and are NOT the refit result.
- Robust refit (within-stage-centred, winsorized 0.1/99.9 %): S1 form pm_ch / bethe_msg = **2.06** (folds 1.94 / 2.17)
  vs **1.89** on 5G; S2 form 0.478 pm_ch + 0.188 bethe_msg + 0.081 unsat_min (ratio 2.54; 5G 2.20).
- Ratio scan bethe_msg + r pm_ch: flat for r = 1.5-3 at the first prune (in-sample best 1.75-3, <= 6 % below S1);
  later prunes best r = 1.25-1.75, <= 8 % below S1; cross-fitted r (1.5 / 1.75) changes losses by -5..+7 %.
  No refit is >= 15 % below S1 -> the refit-score FER runs (check 3) were NOT run.

## FER (S1 at larger W0), CCSDS(256,128), bw64 esD5K5, FER (FE) / effort

| config | 2.5 dB | 3.0 dB | 3.5 dB | 4.0 dB | peak max |
|---|---|---|---|---|---|
| A: S1 W0 128 [ccsds_S1] | 1.57e-2 (356) / 2540 | 1.33e-3 (362) / 307 | 5.25e-5 (379) / 28.4 | 8.18e-7 (302) / 4.25 | 256 |
| F: S1 W0 256 | 1.45e-2 (349) / 2560 | 1.17e-3 (399) / 318 | 4.07e-5 (387) / 29.8 | 6.24e-7 (302) / 4.37 | 512 |
| G: S1 W0 1024 | 1.02e-2 (399) / 2960 | 8.52e-4 (412) / 422 | 2.56e-5 (337) / 38.6 | 3.59e-7 (300) / 4.73 | 2048 |
| C: old W0 1024 [ccsds_S1] | 1.17e-2 (435) / 3090 | 9.82e-4 (425) / 431 | 3.35e-5 (351) / 38.9 | 4.58e-7 (302) / 4.74 | 2048 |

| ratio (FER +-1 sigma [effort]) | 2.5 | 3.0 | 3.5 | 4.0 dB |
|---|---|---|---|---|
| F / C | 1.24+-0.09 [0.83] | 1.19+-0.08 [0.74] | 1.21+-0.09 [0.77] | 1.36+-0.11 [0.92] |
| G / C | 0.87+-0.06 [0.96] | 0.87+-0.06 [0.98] | 0.76+-0.06 [0.99] | 0.78+-0.06 [1.00] |
| F / A | 0.92+-0.07 | 0.88+-0.06 | 0.78+-0.06 | 0.76+-0.06 |
| G / A | 0.65+-0.05 | 0.64+-0.05 | 0.49+-0.04 | 0.44+-0.04 |

All points 300-412 FE, none capped (cap 1e10). Effort excludes the S1 feature cost.

Genie at every prune (consistent path kept first, rest by S1), W0 128 (rows H, an upper bound, not a decoder):
4.0 dB: 0 FE in 1.0e10 frames (cap reached; FER < 3.0e-10 at 95 %). 2.5 / 3.0 / 3.5 dB were cancelled after 2.6 days
without finishing (no counters saved): with no prune losses CCSDS256 has essentially no other error type, so these
points cannot reach 200 FE. Not data points; they only confirm that every error is a ranking (prune) loss.

## Conclusion

1. Not a weights problem: the robust CCSDS256 refit gives pm_ch / bethe_msg = 2.06 (5G 1.89); no ratio or S2-form refit
   cuts offline losses by more than ~8 %.
2. Not a candidate-generation problem in the sense of the correct path missing: it is among the candidates at every
   first prune, later absences all follow a prune loss, and 100 % of FE are PRUNED (genie: 0 FE in 1e10 at 4.0 dB).
3. It is a score (ranking-power) problem at the LATER prunes: S1's first prune at W0 128 already beats C's first prune,
   but on CCSDS256 frames go through many more prunes and S1 loses 57-78 % of its errors there (AUC 0.79-0.83);
   W0 1024 hides this by finishing more frames before any prune, and S1 at W0 1024 is again 0.76-0.87x C.
