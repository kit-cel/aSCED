# EC initial-BP acceptance gate: FER sweep (TODO-3 Check B)

**Question.** The best explore-then-complete (EC) decoder accepts a converged initial BP codeword without
exploring when BP converged within 8 iterations. Offline (RESULTS/reliability_diag, Check B), the channel
discrepancy of that codeword separates wrong from correct accepted codewords almost perfectly. Does a
discrepancy-based gate lower FER in a real FER run, as predicted?

**Decoder.** Best EC = RESULTS/ec_split 0007-0009 (`H_ec_R8_sg_gi8_normonly_a0.5_extr_maxunsat`): plain H 88x154,
R8, 16 chunks, decim_iters 5, initial 32, retries 2, hard, settle 10, geometric 2 x 1.5, explore_start channel,
split_top_k 1, normal_only alpha 0.5 extrinsic, split_policy max_unsat. Only the gate changes
(`ec_explore_after_initial = gated`, strict `>`):

| tag | gate | predicted FER x / effort x (3.5 / 4.0 / 4.5 dB) |
|---|---|---|
| `nd5.5` | `ec_initial_gate = norm_discrepancy`, threshold 5.5 (no iteration test) | 0.98 / 0.94 / 0.89 at 1.14 / 1.03 / 0.84 |
| `gi8_or_nd6` | iterations > 8 **OR** norm_discrepancy > 6.0 (`ec_initial_gate2`) | 0.96 / 0.89 / 0.75 at 1.22 / 1.20 / 1.14 |

`norm_discrepancy` = D * n / sum_i |LLR_ch,i| (n = 154, punctured LLRs ~0), where D = sum of |LLR_ch| over the
positions where the codeword disagrees with the channel hard decision. It is the lib's gate statistic, the same
column (`info["ec_gate_stats"][:, 1]`) that reliability_diag used as Dnorm.

**Lib.** channel-code-lib2 `feature/ec-initial-gate-or` @ 04f3137 (local, not pushed) = `feature/reliability-diag`
@ 75dd2c4 + `Beam_Search_config.ec_initial_gate2` / `ec_initial_gate2_threshold` (OR-combined second gate;
`""`/`"none"` = off; documented in its BEAM_OPTIONS.md section 4). venv `.venv-ecg`.

**Equivalence (decode_batch, same frames, .venv-ecg vs .venv-rel @75dd2c4; 20k frames at 2.5 dB and 100k at
3.5 dB).** Codewords, convergence, oracle outcome, effort, latency, resolved stage, gate stats and candidate counts:

- default options (gate iterations > 8) and `ec_initial_gate2 = "none"`: bit-identical
- `norm_discrepancy > 5.5` (variant 1): bit-identical to the old build
- variant 2: explores exactly the frames with converged initial BP and (it > 8 or Dnorm > 6); its non-explored
  frames are identical to the default, its explored frames identical to `ec_explore_after_initial = always`
- explored fraction at 3.5 dB: default 3.29e-2, nd5.5 3.81e-2, gi8_or_nd6 4.17e-2 (offline prediction 3.29e-2 /
  3.82e-2 / 4.14e-2)

**Run.** SLURM 594152 (6 tasks x 32 CPUs), target 300 FE, max_transmissions 1e10 (safety cap only).
Files: `sweeps/generate_ecgate_manifest.py`, `sweeps/ecgate_manifest.csv`, `sweeps/ecgate_task_runner.py`,
`sweeps/ecgate_array.sbatch`.

## Results

All 6 tasks COMPLETED (wall 0.6-2.1 h), every point 300-354 FE. σ = Poisson on both FE counts.
Reference = ec_split 0007-0009 (gate iterations > 8); OSD-4 = RESULTS/osd4_5g (~ML).

| gate | Eb/N0 | FER | FE | frames | effort (BP it/frame) | explored after initial | FER x ref (pred) | effort x ref (pred) | FER x OSD-4 |
|---|---|---|---|---|---|---|---|---|---|
| ref gi8 | 3.5 | 5.18e-5 | 336 | 6.49e6 | 557.2 | 3.30e-2 | 1 | 1 | 1.81 ± 0.14 |
| ref gi8 | 4.0 | 5.65e-6 | 308 | 5.45e7 | 140.0 | 8.59e-3 | 1 | 1 | 1.91 ± 0.15 |
| ref gi8 | 4.5 | 6.31e-7 | 302 | 4.79e8 | 28.1 | 1.63e-3 | 1 | 1 | 1.76 ± 0.14 |
| nd5.5 | 3.5 | 5.51e-5 | 354 | 6.43e6 | 632.7 | 3.83e-2 | 1.06 ± 0.08 (0.98) | 1.14 (1.14) | 1.93 ± 0.15 |
| nd5.5 | 4.0 | 5.54e-6 | 304 | 5.49e7 | 143.2 | 8.84e-3 | 0.98 ± 0.08 (0.94) | 1.02 (1.03) | 1.87 ± 0.15 |
| nd5.5 | 4.5 | 6.36e-7 | 301 | 4.73e8 | 23.7 | 1.32e-3 | 1.01 ± 0.08 (0.89) | 0.84 (0.84) | 1.78 ± 0.14 |
| gi8_or_nd6 | 3.5 | 4.87e-5 | 316 | 6.50e6 | 679.3 | 4.14e-2 | 0.94 ± 0.07 (0.96) | 1.22 (1.22) | 1.70 ± 0.14 |
| gi8_or_nd6 | 4.0 | 4.99e-6 | 304 | 6.09e7 | 168.0 | 1.05e-2 | 0.88 ± 0.07 (0.89) | 1.20 (1.20) | 1.69 ± 0.14 |
| gi8_or_nd6 | 4.5 | 6.32e-7 | 300 | 4.75e8 | 32.0 | 1.90e-3 | 1.00 ± 0.08 (0.75) | 1.14 (1.14) | 1.77 ± 0.14 |

**Oracle error classes** (counts; wrong decimation clamp / initial BP converged wrong and accepted / ML error):

| Eb/N0 | ref gi8 | nd5.5 | gi8_or_nd6 |
|---|---|---|---|
| 3.5 | 160 / 25 / 150 (+1 other) | 163 / 9 / 177 (+5) | 141 / 9 / 162 (+4) |
| 4.0 | 91 / 60 / 156 (+1) | 103 / 47 / 149 (+5) | 112 / 20 / 169 (+3) |
| 4.5 | 37 / 116 / 149 | 43 / 104 / 153 (+1) | 39 / 68 / 192 (+1) |

Decoder-caused (non-ML) error rate vs ref, and FER with the ML-error rate pooled over the three runs of each
SNR (ML errors are a property of the channel, not of the gate):

| Eb/N0 | nd5.5: non-ML x / FER x (pooled ML) | gi8_or_nd6: non-ML x / FER x (pooled ML) |
|---|---|---|
| 3.5 | 0.96 ± 0.10 / 0.98 | 0.83 ± 0.09 / 0.91 |
| 4.0 | 1.01 ± 0.12 / 1.01 | 0.80 ± 0.09 / 0.90 |
| 4.5 | 0.98 ± 0.11 / 0.99 | 0.71 ± 0.09 / 0.86 |

- **Effort and explored fraction match the offline prediction exactly** (1.14 / 1.02 / 0.84 and 1.22 / 1.20 / 1.14).
- **gi8_or_nd6 removes the targeted errors as predicted.** Accepted wrong initial codewords drop 116 → 68 at
  4.5 dB (prediction from Check B: 59 per 4.75e8 frames) and 60 → 20 at 4.0 dB. Non-ML errors fall to
  0.71-0.83x. At 3.5 / 4.0 dB the measured FER (0.94 / 0.88x) matches the prediction (0.96 / 0.89x).
- **At 4.5 dB the measured FER stays 1.00x instead of 0.75x because of an ML-error excess**: 192 ML errors vs 149
  (ref) and 153 (nd5.5); the pooled rate predicts ~164. Of the 192, 125 are ML-type wrong initial codewords
  (ref 94, nd5.5 102, Check-B rate 101), which the gate cannot influence (identical initial BP); that part is
  channel noise (~+2.4 sigma). Only "initial codeword correct, exploration found a more likely one" depends on the
  gate: 30 vs 18 (ref) / 13 (nd5.5), at most a few extra genuine ML errors. With the pooled ML rate the 4.5 dB
  point is about 0.86x. A longer 4.5 dB run (~1000 FE) would be needed to resolve 0.75-0.9x at better than 1 sigma.
- **nd5.5 alone is FER-neutral (0.98-1.06x, all within 1 sigma) at 1.14 / 1.02 / 0.84x effort**, i.e. the cheap
  gate at high SNR (16% fewer BP iterations at 4.5 dB) with no FER loss; it does not deliver the predicted
  0.89x at 4.5 dB (accepted wrong 104 vs 116, prediction 101 vs Check-B baseline 135: the ref run happened to have
  few such errors).
- Against OSD-4 (~ML), gi8_or_nd6 is 1.70 / 1.69 / 1.77x vs 1.81 / 1.91 / 1.76x for the reference.
