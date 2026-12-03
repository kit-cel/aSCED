# TODO 3: reliability metric for explore-then-complete (offline checks A and B)

**Question.** Before running any FER sweep: can a better reliability measure help the best EC decoder?
Two places use one:

- **A.** The decimation ranking: which VN to clamp next.
- **B.** The acceptance test for the initial BP codeword. Today EC accepts it without exploring when
  BP converged within 8 iterations.

**Decoder.** Best EC, `H_ec_R8_sg_gi8_normonly_a0.5_extr_maxunsat` (sweeps/ecsplit_manifest.csv rows 7-9).
Plain H 88x154, R8, gate "iterations > 8", settle 10, geometric decimation (2, 1.5), normal_only
alpha 0.5 extrinsic, split_policy max_unsat. Reference FER (RESULTS/ec_split 0007-0009):
5.18e-5 / 5.65e-6 / 6.31e-7 at 3.5 / 4.0 / 4.5 dB, at 557 / 140 / 28 BP iterations per frame.
OSD-4 (about ML, RESULTS/osd4_5g) gives 2.85e-5 / 2.96e-6 / 3.58e-7, so EC is 1.82 / 1.91 / 1.76x ML.

**Lib.** channel-code-lib2 `feature/reliability-diag` @ 75dd2c4, a local branch that is not pushed.
It is beam-tc-earlystop @ 2d1379e (which contains the decimation dump and max_unsat) plus diagnostics only:

- New decimation-dump fields:
  - sign flips of LLR_total over the last 10 and the last 5 BP iterations
  - min |LLR_total| over the last 10 iterations
  - number of unsatisfied checks under the current hard decision
  - number of incoming check messages that oppose the hard decision
  - min |c2v| and min signed c2v
- Min |LLR_total| after the initial BP, returned by `decode_batch` as `info["ec_initial_min_abs_llr"]`.

Decoding is bit-identical to beam-split-rules @ 5bfd6e1, the lib of the ec_split sweep. This was checked
on 20k frames at 2.5 dB (55 FE, many explored frames): codewords, effort, latency, oracle outcome and
gate stats all match, with the dump on and with it off. venv: `.venv-rel`.

**Data.** SLURM 593997 (8 tasks x 32 CPUs, diagnostics only), plus two local Check A runs (24 threads,
about 1.8 h each).
Scripts: `sweeps/reliability_diag.py` (collectA / collectB / replayB / equiv),
`sweeps/reliability_diag_analyze.py`, `sweeps/reliability_diag_plot.py`, `sweeps/reliability_diag.sbatch`.
Outputs: `analysis.json` (all numbers), `eventsA_*.npz`, `checkB_*.npz`, `replay_*.npz`, two plots.

## Headroom: where do the remaining EC errors come from?

Oracle outcome counts of the best config (ec_split, 300 FE per point). They are consistent with the
Check A runs (3.5 dB: 2059 FE, 4.0 dB: 825 FE).

| Eb/N0 | FE | consistent leaf: wrong decimation clamp | initial BP converged wrong, accepted | ML error (output at least as likely as the sent codeword) |
|---|---|---|---|---|
| 3.5 | 336 | 160 (48%) | 25 (7%) | 150 (45%) |
| 4.0 | 308 | 91 (30%) | 60 (19%) | 156 (51%) |
| 4.5 | 302 | 37 (12%) | 116 (38%) | 149 (49%) |

- About half of all errors are ML errors. No decoder can remove them, which matches EC being about 1.8-1.9x OSD-4.
- A better decimation ranking (Check A) can remove at most 12% of errors at 4.5 dB and 30% at 4.0 dB.
- A better acceptance test (Check B) can remove at most 38% at 4.5 dB and 19% at 4.0 dB.

## Check A: VN reliability for decimation

**Data.** On the consistent leaf, at every decimation step up to and including the first wrong clamp,
the dump records every not-yet-clamped VN with its features. Pooled from two runs per SNR:

| Eb/N0 | frames | event frames | steps | clamps (wrong) |
|---|---|---|---|---|
| 3.5 dB | 42.3 M | 3614 | 14198 | 103446 (2956 wrong) |
| 4.0 dB | 150 M | 1690 | 6108 | 39871 (1187 wrong) |

The recorded picks match the top-k by the current score in every step.

**Metric.** Re-rank the allowed (normal) VNs of each step by a candidate feature. Then measure how often
the top-ranked VN is wrong, and how often the step's top-k (k = the decoder's step size) contains a
wrong VN. The logistic models are 2-fold cross-fitted by frame.

| ranking | top-1 wrong 3.5 / 4.0 dB | top-k contains wrong 3.5 / 4.0 dB | AUC (allowed VNs) 3.5 / 4.0 |
|---|---|---|---|
| **current score** \|L_ch + E/d^0.5\| | 0.66% / 1.0% | **10.3% / 10.7%** | 0.78 / 0.77 |
| \|L_total\| | 3.0% / 4.5% | 20.1% / 26.5% | 0.73 / 0.70 |
| \|L_ch\| | 0.81% / 0.74% | 12.5% / 10.7% | 0.78 / 0.79 |
| min \|L_total\| over 10 its | 3.3% / 5.4% | 16.2% / 21.5% | 0.70 / 0.67 |
| sign flips over 10 its (5 its similar) | 8.0% / 8.9% | 37% / 38% | 0.64 / 0.60 |
| # unsatisfied checks | 9.7% / 11.4% | 42% / 42% | 0.57 / 0.54 |
| # c2v against, min signed c2v, min \|c2v\| | 13-20% / 14-29% | 50-54% / 51-62% | 0.45-0.50 |
| VN degree | 12% / 15% | 51% / 52% | 0.52 |
| unsat checks, then score (lexicographic) | 0.70% / 1.0% | 10.9% / 11.1% | - |
| sign flips, then score | 0.66% / 1.0% | 10.0% / 10.6% | - |
| calibrated magnitude (logistic on L_ch, E, degree) | 0.06% / 0.05% | 6.8% / 3.3% | 0.86 / 0.90 |
| calibrated magnitude + all new features | 0.05% / 0.02% | 6.6% / 3.2% | 0.86 / 0.90 |

![Check A](checkA_ranking.png)

- **No new feature beats the current score.** Standalone, sign history, unsatisfied checks, check
  margins and degree are 1.5-5x worse.
- **The new features add nothing on top of a calibrated magnitude** (6.8 → 6.6% and 3.3 → 3.2% in the
  table above). They are redundant with |L_ch| and E.
- The calibrated magnitude itself is the decim_calibration result. It was already FER-tested, with no gain:
  - `RESULTS/calib_fer`, H at 3.5 / 4.0 / 4.5 dB, calibrated vs constant 0.2: 6.43e-5 vs 6.50e-5,
    5.82e-6 vs 6.28e-6, 7.54e-7 vs 6.46e-7.
  - A proxy that improves 1.5-3x therefore does not turn into FER.
- **Wrong clamps are "stable and wrong".** Of the wrongly clamped VNs, only 13.5% (3.5 dB) and 5.5%
  (4.0 dB) had any sign flip in the last 10 iterations. 26% and 12% sat in an unsatisfied check, against
  20% and 14% of the correctly clamped VNs.
- **Shrinking a step by dropping flagged picks hardly helps.** Dropping picks with flips > 0 or
  unsat > 0 removes 22% (3.5 dB) and 14% (4.0 dB) of the picks, but leaves 79% and 91% of the steps
  that contain a wrong clamp.
- **The top-1 VN is almost never the problem** (wrong in 0.7-1.0% of steps). Wrong clamps come from
  the large late steps: under the current score, steps 5-8 account for 1083 of 1455 bad steps at
  3.5 dB and 457 of 653 at 4.0 dB, about 75% at 3.5 dB and 70% at 4.0 dB. This repeats the
  decim_calibration finding that the schedule matters as much as the score.
- **Conclusion A: no reliability-feature sweep is worth running.** The headroom is 12% (4.5 dB) to 30%
  (4.0 dB) of errors, the best available ranking has already failed in FER, and the new features add
  nothing to it.

## Check B: accepting the initial BP codeword

**Setup.** The EC decoder with exploration off (`ec_explore_after_initial = never`, R0, no retries)
gives exactly EC's initial stage: 32 iterations of NMSA 0.75 flooding on plain H, early stopping.
Its converged frames match the ec_split runs:

- explored fraction of the current gate: 3.29e-2 / 8.57e-3 / 1.625e-3 here, against 3.30e-2 / 8.59e-3 /
  1.626e-3 in ec_split
- accepted-wrong rate: 2.98e-6 / 1.10e-6 / 2.81e-7 here, against 3.85e-6 / 1.10e-6 / 2.42e-7 in ec_split

Each converged frame is labelled correct or wrong. Wrong frames are split into two kinds:

- **ML-type:** BP's codeword is at least as likely as the sent one. Exploring cannot fix these.
- **Fixable:** the rest.

Wrong frames and a tail of correct frames (it ≤ 8, D/L_c ≥ 6 / 5 / 5) were stored and replayed through
the best EC with forced exploration. D/L_c = sum of |y| over the bits where the codeword disagrees with
the channel hard decision. Dnorm is the lib's `norm_discrepancy`, D · n / sum |L| (SNR-free).

| Eb/N0 | frames | converged wrong | ML-type | fixable | fixable with it ≤ 8 (accepted today) |
|---|---|---|---|---|---|
| 3.5 | 60 M | 2401 | 577 | 1824 | 179 |
| 4.0 | 200 M | 1921 | 326 | 1595 | 219 |
| 4.5 | 840 M | 1581 | 179 | 1402 | 236 |

**Replay.** Forced exploration fixes 1816 / 1593 / 1401 of 1824 / 1595 / 1402 fixable frames, and every
accepted quick-fixable frame except one: 178/179, 219/219 and 236/236. It fixes none of the ML-type
frames.

**Is the initial codeword kept?** Yes. `ec_register` adds it first, and the final ML selection picks
the minimum discrepancy over all candidates. So exploring can never lose a correct initial codeword to a
less likely one. It can only be replaced by a more likely codeword (a true ML error). On the stored
correct tail that happened in 1 of 20000 frames at 3.5 dB and 0 of 20000 at 4.0 and 4.5 dB, which is
negligible.

**AUC** for wrong vs correct converged frames (all wrong / fixable wrong):

| feature | 3.5 dB | 4.0 dB | 4.5 dB | within it ≤ 8 only, fixable: 3.5 / 4.0 / 4.5 |
|---|---|---|---|---|
| iterations to convergence | 0.980 / 0.985 | 0.992 / 0.994 | 0.997 / 0.998 | - |
| D/L_c | 0.976 / 0.988 | 0.989 / 0.995 | 0.994 / 0.998 | 0.976 / 0.990 / 0.996 |
| Dnorm | 0.979 / 0.990 | 0.990 / 0.996 | 0.995 / 0.999 | 0.978 / 0.991 / 0.997 |
| min \|L_total\| (transmitted VNs) | 0.72 / 0.72 | 0.72 / 0.72 | 0.72 / 0.72 | 0.67 / 0.71 / 0.70 |

- min |L_total| is useless.
- D is about as good as iterations overall and is **almost independent of it**: inside the quick
  frames, where iterations no longer separate anything, D still separates the two classes (AUC
  0.98-0.997).

**Catch / cost.**

- explore = fraction of all frames explored after a converged initial BP; ~ all are correct frames.
- FER and effort are predicted for the best EC: FER minus the newly caught fixable frames per frame;
  effort plus Δexplore times EC's conditional exploration effort (avg_explore_after_initial_extra_effort
  = 14680 / 14488 / 14182 iterations).

| rule | 3.5 dB: fixable left / explore / FER x / effort x | 4.0 dB | 4.5 dB |
|---|---|---|---|
| **iters > 8 (current)** | 179 / 3.29e-2 / 1.00 / 1.00 | 219 / 8.57e-3 / 1.00 / 1.00 | 236 / 1.63e-3 / 1.00 / 1.00 |
| iters > 7 | 84 / 5.58e-2 / 0.97 / 1.60 | 104 / 1.62e-2 / 0.90 / 1.79 | 131 / 3.43e-3 / 0.80 / 1.91 |
| iters > 6 | 30 / 1.04e-1 / 0.95 / 2.88 | 34 / 3.58e-2 / 0.84 / 3.81 | 53 / 9.08e-3 / 0.65 / 4.76 |
| D/L_c ≥ 5.0 alone | 202 / 2.81e-2 / 1.01 / 0.87 | 238 / 5.15e-3 / 1.02 / 0.65 | 262 / 5.65e-4 / 1.05 / 0.47 |
| Dnorm ≥ 5.5 alone (existing lib gate) | 127 / 3.82e-2 / 0.98 / 1.14 | 148 / 8.85e-3 / 0.94 / 1.03 | 180 / 1.31e-3 / 0.89 / 0.84 |
| Dnorm ≥ 6.0 alone (existing lib gate) | 231 / 1.97e-2 / 1.02 / 0.65 | 264 / 3.84e-3 / 1.04 / 0.51 | 269 / 4.66e-4 / 1.06 / 0.42 |
| iters > 8 OR D/L_c ≥ 5.5 | 85 / 3.78e-2 / 0.97 / 1.13 | 123 / 9.38e-3 / 0.91 / 1.08 | 141 / 1.70e-3 / 0.82 / 1.04 |
| iters > 8 OR D/L_c ≥ 5.0 | 55 / 4.79e-2 / 0.96 / 1.40 | 77 / 1.16e-2 / 0.87 / 1.32 | 98 / 2.00e-3 / 0.74 / 1.19 |
| **iters > 8 OR Dnorm ≥ 6.0** | 68 / 4.14e-2 / 0.96 / 1.22 | 92 / 1.05e-2 / 0.89 / 1.20 | 104 / 1.90e-3 / **0.75 / 1.14** |
| iters > 8 OR Dnorm ≥ 5.5 | 44 / 5.43e-2 / 0.96 / 1.56 | 56 / 1.42e-2 / 0.86 / 1.59 | 75 / 2.56e-3 / 0.70 / 1.47 |

![Check B](checkB_gate_tradeoff.png)

More thresholds and the Pareto front over "iters > 8 OR (iters > a AND D ≥ t)" are in `analysis.json`.
The extra condition iters > a adds little.

- **Adding a D test to the iteration gate gives the expected gain at almost no cost.** With
  "iters > 8 OR Dnorm ≥ 6.0", 55-62% of the accepted fixable wrong codewords go to exploration
  (counted in the table above) at +14-22% effort:
  - 4.5 dB: FER about 0.75x (6.3e-7 → 4.7e-7), 1.32x ML instead of 1.76x
  - 4.0 dB: about 0.89x
  - 3.5 dB: about 0.96x
- On the same explore budget, lowering the iteration threshold is worse: iters > 7 costs 1.6-1.9x
  effort for 0.80-0.97x FER.
- **D alone as a cheaper gate.** "Dnorm ≥ 6.0" alone or "D/L_c ≥ 5" alone keeps FER within 1-6% of
  today at 0.42-0.87x total effort.
- Cross-check with the soft-hamming aSCED-48 gate (quick_wrong 0 / 1 / 3 events in 133k / 533k /
  2.86M frames at 3.5 / 4.0 / 4.5 dB). Our quick-wrong rates (ML-type included) are 5.5e-6 / 1.7e-6 /
  3.7e-7, so 0.7 / 0.9 / 1.1 events were expected. That is consistent; 3 at 4.5 dB has p ≈ 0.09.

## Recommendation

- **Check A: do not sweep.**
- **Check B: one FER sweep, 6 tasks**, H, 3.5 / 4.0 / 4.5 dB, ≥ 300 FE, ecsplit row config, with two
  variants:
  1. `ec_initial_gate = norm_discrepancy`, threshold 5.5. The lib supports this today. It is
     predicted 0.98 / 0.94 / 0.89x FER at 1.14 / 1.03 / 0.84x effort.
  2. "iterations > 8 OR norm_discrepancy ≥ 6.0". This needs a small lib change: a combined gate with a
     second threshold. It is not implemented. It is predicted 0.96 / 0.89 / 0.75x FER at 1.22 / 1.20 /
     1.14x effort.

  The expected effects at 4.0 dB and below are about one sigma at 300 FE (about 8% per point). Only
  the 4.5 dB point of variant 2 is a clear test.
