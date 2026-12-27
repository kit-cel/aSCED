# Review B: numerical consistency and fairness of comparisons

Scope: main text without appendix. All values below were recomputed from raw per-run or per-frame files, not taken from the existing summary reports. `R/` = `aSCED/.claude/worktrees/beam_search/RESULTS/`. Scripts: `scripts/`.

## Verdict

The arithmetic is sound: of the reported numbers I could trace to raw data, none is wrong beyond rounding. The main problem is one of fairness. **The abstract's "approximately 40% less mean decoding effort" holds only for a five-iteration gate in front of aSCED-48. With an eight-iteration gate the sign flips, and BSD-256 needs about 2.6 times as much effort at the same FER.**

## Findings

### P0-1. The abstract's effort claim depends on the baseline's gate length

At FER 1e-3 (BSD-256 at 2.80 dB, aSCED-48 at 3.34 dB):

| aSCED-48 gate | Gain of BSD-256 | aSCED-48 effort | BSD-256 effort | BSD-256 relative to aSCED-48 |
|---|---|---|---|---|
| NMSA-5 (manuscript) | 0.537 dB [0.522, 0.551] | 352 | 199 | **43.5% less** [42.0, 45.3] |
| NMSA-8, same iteration counter | 0.536 dB [0.513, 0.557] | 77 | 199 | **2.6x as much** [2.5, 2.7] |
| NMSA-32 (older counter, slightly overstates aSCED) | about 0.58 dB | 16 | 199 | about 12x as much |

- The 8-iteration result does not hinge on interpolation. aSCED-48 needs more than 3.0 dB for FER 1e-3, and its effort at 3.0 dB is already only 156, against 199 for BSD-256.
- The longer gate costs aSCED-48 no measurable FER from 2 to 4 dB (|z| <= 1.2). A penalty appears only at 4.5 dB (3.3e-6 against 2.6e-6, z = 3.0).
- The cause is structural. Each gate failure costs aSCED-48 about 1290 iterations, even if BP would have converged at iteration 6. For BSD-256 the same frame costs about 7 extra iterations. A longer root could save BSD-256 only about 2 of its 199 iterations per frame, so using the same gate length is not neutral.
- Sec. IV-A says that a longer gate "may reduce mean effort", but gives no number for aSCED. The abstract does not mention the gate length.
- Batching aSCED-48 with early stopping (16 paths per batch, 8-iteration gate) lowers its effort further, to about 46. BSD has a stopping rule; the aSCED baseline has none.

**Suggested fix.** Drop the effort clause from the abstract, or state the gate there and report the 8-iteration numbers in Sec. IV-B. A more robust statement is the one at equal SNR: from 3.0 to 4.5 dB, BSD-256 has a 2.4 to 8.6 times lower FER at lower mean effort than aSCED-48 with either a 5- or 8-iteration gate. This does not extend to the 32-iteration gate, whose effort is below that of BSD-256 at every SNR.

Sources: `R/isit_review1/eqfer/`, `R/isit_revision/gasced5/`, `R/isit_revision/gasced8/`, `R/isit_baselines/gasced/`.

### P1-1. "Roughly two orders of magnitude" for aSCED-384 has the same dependence

With the 5-iteration gate the effort ratio is 140 at 4.0 dB and 94 at 4.5 dB, as stated. With the 8-iteration gate it is 15 and 6. aSCED-384 still has the lower FER there (7.5e-6 against 1.01e-5, and 7.8e-7 against 1.11e-6). State the dependence or give both ratios.

### P1-2. Mean effort hides a worse tail and a longer latency

Near FER 1e-3, BSD-256 (2.78 dB) against aSCED-48 with the 5-iteration gate (3.32 dB):

| | BSD-256 | aSCED-48 |
|---|---|---|
| Mean effort | 208 | 360 |
| 99th percentile | 4139 | 1392 |
| Worst-case effort | 19 579 | 1541 |
| Worst-case sequential iterations | 155 | 37 |
| Peak parallel decoders | 256 | 48 |

About 3.8% of BSD-256 frames exceed the aSCED-48 worst case. Table II gives percentiles for BSD only. Add them for aSCED-48, and name the latency difference: the introduction motivates the work with time-sensitive packets.

### P2. Recommended clarifications

1. **Same decoder, two FERs in Fig. 1.** BSD-256 with S2 at 3 dB is 4.44e-4 in Fig. 1(a) and 5.00e-4 in Fig. 1(b) and Table I. wt(s) (7.0 against 7.7) and S_Ye (7.5 against 8.2) differ likewise. These are independent runs and statistically compatible (z = 1.7), but the caption should say so.
2. **BP error probabilities at 4 dB are over-precise.** They rest on 6, 11, and 14 events. I get 8.8e-8 [3.2e-8, 1.9e-7], 1.1e-5 [5.5e-6, 2.0e-5], and 1.4e-5 [7.7e-6, 2.3e-5]. The 32- and 1000-iteration values are not statistically distinguishable. Give one digit or the event counts.
3. **"Within 0.14 dB" of the ML lower bound** on (180,60) is 0.144 dB. Write "about 0.14 dB" or "within 0.15 dB".
4. **Scoring cost.** One BP iteration per Bethe evaluation is an assumption. It is not critical: at 5 times that cost the 43.5% becomes 33%, and parity is reached at about 17 times. The costs of the split rule, sorting, state copies, and the additional subcode rows in aSCED are neglected and not quantified.
5. **EC against BSD-2048 is quoted at equal SNR only.** At equal FER 1e-3, EC needs about 4.5 times the BP iterations. EC also runs up to 242 sequential iterations, against 155.
6. **External ML curve.** It has 50 errors per point, which gives the 0.74 dB gap an interval of roughly [0.69, 0.82]. The "at least 200 FEs" statement should be limited to the authors' own simulations.

### P3. Optional

1. "Down to about 1e-4" is conservative: BSD-256 is still better at 3.5 dB (6.3e-5 against 9.0e-5, z = 3.8). The curves cross near 3.76 dB, at FER 2.4e-5.
2. S1 against S2 (1.03, interval [0.90, 1.18]) is not resolved. The wording "lowest observed FER" is acceptable.
3. "Identical mean effort" for S1.9 and S2 is 121.0149 against 121.0155: "virtually identical".
4. The "max" row in Table II depends on the sample size (1e6 to 3.6e8 frames), so it should not be read as a trend.
5. In Fig. 2 the effort of Ye et al. excludes scoring, while the solid BSD curve includes it. This favors Ye et al. by at most 7%.
6. Literature gaps in Fig. 5 use the plotted BSD-256 run, while the EC and BSD-2048 gains use the paired run. The two differ by 0.007 dB.

## Verification table

Intervals are 95%, from Poisson resampling of the error counts. "Confirmed" means agreement after rounding.

| Manuscript location | Reported value | Independently calculated value | Source | Verdict |
|---|---|---|---|---|
| Abstract, I, IV-B | 0.53 dB over aSCED-48 at 1e-3 | 0.535 [0.509, 0.562] from Fig. 2 points; 0.537 [0.522, 0.551] from dense runs | `isit_revision/beam`, `gasced5`, `isit_review1/eqfer` | Confirmed (0.54 is equally valid) |
| Abstract | about 40% less mean effort | 43.5% [42.0, 45.3]; 46% without scoring | `isit_review1/eqfer` | Confirmed for the 5-iteration gate only; **reverses with 8 iterations (P0-1)** |
| Abstract, IV-B, V | mean effort approaches BP | ratio to NMSA-155: 32 at 2 dB, 1.13 at 4.5 dB | `isit_revision/beam`, `isit_baselines/bp155` | Confirmed |
| I | most 5G BP errors detected; all for CCSDS (128,64) | 5G: 94.7 to 99.4%; CCSDS: no undetected error in any run | `bp_detected`, `isit_baselines/bp155` | Confirmed |
| IV | at least 200 FEs per point | minimum 200 (aSCED-384 at 3.5 and 4 dB) | all own runs | Confirmed for own runs; external curves differ |
| IV-A | 8.6e-8, 1.1e-5, 1.4e-5 | 8.8e-8, 1.1e-5, 1.4e-5 | `isit_revision`, `bp_detected` | Confirmed within error; few events (P2-2) |
| IV-A | coefficient ratio 1.9 | 1.94 (bootstrap sd 0.12); 1.82 to 1.94 over list sizes | `prune_scores/dump_fpw1024_*` | Confirmed |
| IV-A | S1.9 and S2 comparable, identical effort | 306 and 310 FE; 366 and 367 FE; effort equal to within 3e-5 | `isit_transfer/alpha_check` | Confirmed (P3-3) |
| Table I, split rule | 3.20/2.39, 2.63/1.92, 1.17/1.17; effort 1.26/1.08, 1.18/1.06, 1.05/1.02 | 3.20/2.39, 2.63/1.92, 1.17/1.17; 1.26/1.08, 1.18/1.06, 1.05/1.02 | `isit_ablation/raw` | Confirmed |
| Table I, scores, FER | 1.55/1.55, 1.64/1.64, 1.95/1.62, 2.00/1.82, 1.21/1.24, 1.03/1.03 | identical | `isit_ablation/raw`, `isit_abl_alpha1_tableI` | Confirmed |
| Table I, scores, effort | 0.96 to 1.00 | identical | same | Confirmed |
| Table I, stopping | 2.94/4.59, 0.91/0.68; effort 0.14/0.59, 26.4/81.8 | identical | same | Confirmed; 0.91 at 3 dB is not significant [0.79, 1.04] |
| Table I, P_rank | 0.890, 0.718, 0.716, 0.559, 0.487, 0.810, 0.879 | 0.890, 0.718, 0.716, 0.559, 0.487, 0.811, 0.879 (617 lists) | `prune_scores`, `prune_qbeam` dumps | Confirmed; S2 is evaluated on lists used to fit alpha |
| IV-A | state VNs 44.8 to 53.5% of splits; 14.3% of VNs | 44.8%, 53.5%; 22/154 = 14.3% | `isit_ablation/raw` | Confirmed |
| IV-A | excluding state VNs raises FER at both SNRs | 1.17 [1.02, 1.33], 1.17 [1.00, 1.37]; paired at 4 dB: 231 against 176 discordant, z = 2.7 | `isit_ablation`, `isit_revision/beam` | Confirmed |
| Fig. 1(b), IV-A | genie: 25% still active, 8% wrong codeword | 113/444 = 25.5%, 36/444 = 8.1% | `isit_ablation/raw/0023` | Confirmed |
| Fig. 1(a), IV-A | wt(s) needs 4 to 8 times the width of S2 | 256 matches 64; 1024 matches 128; 2048 matches 256 | `beam_fpw`, `prune_scores`, `isit_revision` | Confirmed |
| Fig. 1(a) against 1(b) | one BSD-256 FER implied | 4.44e-4 against 5.00e-4 | `isit_revision`, `isit_ablation` | Inconsistent display (P2-1) |
| IV-B | 0.46 and 0.27 dB over aSCED-48 at 1e-4, 1e-5 | 0.456 [0.43, 0.48], 0.266 [0.24, 0.29] | Fig. 2 raw runs | Confirmed; cubic interpolation gives 0.47, 0.28 |
| IV-B | 0.50 and 0.45 dB over Ye et al. | 0.498, 0.446 | `isit_extension`, `isit_revision` | Confirmed |
| IV-B | 0.18 and 0.27 dB to OSD-4 | 0.185, 0.271 | `osd4_5g` | Confirmed |
| V | within 0.3 dB of OSD-4, 1e-3 to 1e-5 | 0.148, 0.185, 0.271 | `osd4_5g` | Confirmed |
| IV-B | lower FER than aSCED-384 down to about 1e-4 | crossing at 2.4e-5 | `gasced5` | Confirmed, conservative |
| IV-B | aSCED-384 needs about two orders of magnitude more effort | 140 and 94 (5-it. gate); 15 and 6 (8-it. gate) | `gasced5`, `gasced8` | Gate-dependent (P1-1) |
| Table II, BSD-256 | split %, mean, p99, p99.9, max, peak p99 | all 28 entries reproduced from frame records or run counters | `isit_revision/beam/raw`, `isit_extension` | Confirmed |
| Table II, bounds | 19 579 and 1541 | 5 + 2550 + 14 080 + 2944 = 19 579; 5 + 48 x 32 = 1541 | derived | Confirmed |
| Table II, NMSA-155 and aSCED-48 | 30.5 to 3.48; 78.0 to 3.1%; 1056 to 42.4 | identical | `bp155`, `gasced5/asced48_fp` | Confirmed |
| IV-B | 13% above BP at 4.5 dB; p99 of 11 | 13.2%; 11 | same | Confirmed |
| Fig. 3, IV-B | 52%, 30%, 3.6%, 84%; FER about 1e-3 | 51.9%, 29.7%, 3.59%, 84.0%; 1.015e-3 | `isit_rounds` | Confirmed |
| Fig. 4, IV-C | BSD-32 gains 0.14 dB over 128-path aSCED | 2.672 against 2.8125: 0.141 | `isit_zc6`; external | BSD side confirmed; reference external |
| Fig. 4, IV-C | BSD-1024 within 0.14 dB of ML lower bound | 2.340 against 2.196: 0.144 | `isit_zc6/raw` | Marginally exceeded (P2-3) |
| IV-C | (78,60): about 0.24 dB worse, all B | 0.241 to 0.246 | `isit_zc6`; external | BSD side confirmed; reference external |
| IV-C | root miscorrections a substantial fraction | 37 to 46% of FEs | `isit_zc6/raw` | Confirmed; the number could be stated |
| Fig. 5, IV-C | retuning gains about 0.05 dB, no more iterations | 0.052 dB; 248 against 277 iterations at 3 dB | `isit_ec128`, `isit_transfer/curves` | Confirmed |
| IV-C | 0.12 dB over NBP-D | 0.124 (plotted run), 0.132 (paired run) | own run; `ccsds128_references.csv` | Arithmetic confirmed; reference unverified |
| IV-C | trails ML by 0.74 dB | 0.745 or 0.737 | own run; ML database | Confirmed; 50 FE per ML point |
| IV-C | BP-MBS and NN-MBS gain 0.13, 0.23 dB | 0.132 [0.10, 0.18], 0.232 [0.20, 0.28] | own run; `ccsds128_references.csv` | Arithmetic confirmed; reference unverified |
| IV-C | MBS width 2048; 50 iterations per restarted BP call | L = 2048; 50 sum-product iterations, fresh messages | arXiv:2610.32807, App. D.3 | Confirmed |
| IV-C | no codeword in 95 to 96% of FEs | 95.1 to 96.2% | `isit_ec128/raw` | Confirmed |
| IV-C | BSD-2048 and EC gain 0.12, 0.18 dB, same frames | 0.120, 0.182; equal frame counts per SNR | `isit_ec128`, `isit_ec128_bigB` | Confirmed |
| IV-C | EC needs 2 to 9 times the iterations of BSD-2048 | 2.06, 2.43, 3.41, 5.40, 9.01 (2 to 4 dB) | same | Confirmed at equal SNR (P2-5) |

## Method checks

- **Interpolation.** Log-linear in FER on a 0.5 dB grid (0.125 dB for Fig. 4). Every quoted target is bracketed by both curves. Monotone and cubic interpolation change the 5G gains by at most 0.015 dB and the CCSDS gains by at most 0.005 dB at 1e-3.
- **Frame-error definition.** Errors are counted over all 154 positions. In every stored BSD-256 and BSD-64 error at 3 to 4.5 dB a transmitted bit is also wrong, so including state VNs does not change these FERs.
- **Common frames.** The CCSDS EC and BSD-2048 comparisons and the alpha check are paired: the stored noise hashes match (first 3 dB batch for CCSDS, all batches for alpha). Table I shares the seed, but each run stops at its own error count, so its ratios are only partly paired. The Fig. 2 curves are independent runs.
- **Budgets.** Some Fig. 1(a) points come from runs with T = 1000. None used more than 28 split rounds, below the limit of 30 for T = 155, so the results are the same.

## Claims that cannot be independently verified from the available data

1. **NBP-D, BP-MBS, NN-MBS points (Fig. 5).** The CSV has no source annotation, and I did not find these values tabulated in arXiv:2610.32807. The MBS values are consistent with about 100 errors per point.
2. **aSCED and AED points of Fig. 4 [5].** Only required SNRs are stored, without error counts. The stored BP points were checked by the authors: FER 0.98e-3 and 0.99e-3 at the quoted SNRs.
3. **OSD-4 line for (180,60) in Fig. 4.** The value 2.735 dB is typed into the figure source. A figure note quotes FER 1.02e-3 at 2.73 dB with 300 errors, but I found no raw run.
4. **AED-11 curve in Fig. 2 [4].** Taken from the authors' figure source, no error counts.
5. **ML curve up to 3.5 dB [27].** External database, 50 errors per point.

## Materials and independence

- **Used:** the manuscript; raw files under `RESULTS/`; the figure-data script, to map curves to runs; the author's TikZ sources; the abstract pages and PDFs of arXiv:2610.32807 and arXiv:2512.07057. No simulation was run, and no manuscript, code, or result file was changed.
- **Outside influence:** before reading `GENERAL.md`, I had opened one project-memory note. It contained earlier results, including a previous check of the abstract claim (0.537 dB, 43.5%) and the CCSDS gains. I recomputed all of these from raw data, but I was not blind to them. It mentioned that 8-iteration-gate runs exist, but not that they reverse the claim (P0-1).
- While searching for provenance I saw a few lines of `EC128_REPORT.md`. I did not open the `review/` or `review1/` report folders or the other reviewers' folders beyond listing them.
