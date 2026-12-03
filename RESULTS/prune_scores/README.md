# Beam search: a better prune score so that a small first_prune_width (fpw) matches fpw 1024

Goal (ISIT): avoid the large first pruning width. Code 5G BG2 Zc=11, plain H 88x154 (k=66, n=132),
acu_maxunsat beam decoder (after_chunk + split_policy max_unsat, 5 it/round, esD5K5 early stop), exactly as
RESULTS/beam_fpw. Lib channel-code-lib2 `feature/prune-scores` (2b0c7a3 code + 8c49aa0 docs, local branch off
feature/beam-prune-stats @d691277; venv `.venv-psc`). Defaults bit-identical to d691277 (decode_batch outputs,
4 esD5K5 configs x 4000 frames, with and without the new dump). New options: `prune_score`
(feature name or `linear` + `prune_score_weights`), `prune_score_stages` (first/all), `prune_genie`,
`prune_dump_max_records` / `prune_dump_all_stages` (see the lib's BEAM_OPTIONS.md section 7).

Jobs: 594148 (offline dumps, 4 tasks), 594159 (offline analysis), 594161 (FER, 38 tasks, all >= 300 FE,
max_transmissions 1e10, none capped). Scripts: sweeps/prunescore_{common,equiv,dump,analyze,quick,task_runner,
collect}.py, sweeps/generate_prunescore_manifest.py, sweeps/prunescore_{dump,analyze,array}.sbatch,
sweeps/prunescore_manifest.csv. Numbers: prune_scores.json (offline + FER), offline_pooled.json, tables.md.
Plots: recall_vs_fpw.png (offline first-prune loss vs F per score), fer_vs_fpw.png, fer_vs_ebn0.png.

## Method

* Offline dump: with fpw = 1024 nothing is pruned before the first prune, so the trajectory up to the stage
  with > F candidates is exactly that of a run with fpw = F: one unpruned run gives the first-prune candidate
  set for every F <= 1024. Per candidate the decoder dumps 26 features (post-chunk BP state) + the oracle
  label "consistent" (all lineage clamps agree with the transmitted codeword). 600k / 2M / 6M frames at
  3.0 / 3.5 / 4.0 dB; plus a real bw64 fpw64 run at 3.0 dB dumping every prune (later prunes).
* Event = the frame reaches the first prune of fpw F while the consistent path is active and the
  transmitted codeword was not yet found. Loss = consistent path not in the kept top-bw. Loss/events and
  loss per frame (= the fpw scan's "P(elim) first" column; baseline matches it within noise) and the
  within-stage AUC.
* Learned scores are 2-fold cross-fitted by frame on all dumps pooled (fit on half the frames of every
  SNR, evaluated on the other half): conditional logit (softmax over each stage's candidates) on 2 / 3 /
  24 features, and as non-linear baselines a gradient-boosted tree and a 32-16 MLP (features + within-stage
  relative features). The deployed linear weights are the full-data fits.

## Candidate scores (lower = better)

* `unsat_checks` (baseline: #unsat, tie-break channel discrepancy D), `channel_llr` (D), `total_llr`.
* `pm_tot` / `pm_ch`: SCL path metric sum_j ln(1+exp(-(1-2u_j) L_j)) over the lineage clamps, L_j = LLR_total
  resp. channel LLR of the split VN at split time. `pm_ext`: same with the clamp's current extrinsic LLR.
* soft syndromes: `ss_minabs` (sum over unsat checks of min |LLR_total|), `soft_syn` (sum_c P(c unsat) from
  the posteriors), `ss_v2c` (-sum_c log Z_c, Z_c = (1+prod tanh(m_vc/2))/2 from the v2c messages).
* Bethe: `bethe` (belief-form Bethe free energy), `bethe_msg` = -log Z_Bethe from the messages
  (sum_c log Z_c + sum_v log Z_v - sum_edges log Z_vc, priors = channel (+ clamp) LLRs).
* unsat trend: `unsat_min` over the chunk, unsat - unsat right after the split, slope it5 - it3.
* **S1 = `bethe_msg + 2 pm_ch`**: the clamp prior (|LLR| 30) absorbs the clamped bits' channel likelihood
  in the normalized Bethe factors, so -log P(y, x_J = u) ~ bethe_msg + pm_ch; the free conditional-logit fit
  on (pm_ch, bethe_msg) gives the ratio 1.9 (MSA messages), we use 2. One scalar, no training otherwise.
* S2 = clogit_3 (pm_ch 0.641, bethe_msg 0.292, unsat_min 0.097), S3 = clogit on 24 features.
* Diversity (skip candidates whose hard decision equals an already kept one): a no-op - candidates differ in
  their clamped bits, so identical hard decisions never occur (lost_dedup == lost everywhere).
* Look-ahead (one extra chunk before the first prune) was not run: it costs the 2F-children round, i.e. the
  same peak/effort as doubling fpw, which is what we want to avoid.

## Offline: consistent path lost at the first prune, lost/events (3.0 dB, 600k frames; AUC in tables.md)

| score | F16 bw16 | F64 bw16 | F64 bw64 | F128 bw64 | F256 bw64 | F1024 bw64 | AUC F64 |
|---|---|---|---|---|---|---|---|
| unsat_checks (baseline) | 677/2946 | 633/1046 | 227/1046 | 266/616 | 228/353 | 98/117 | 0.72 |
| channel_llr | 1451 | 867 | 497 | 419 | 292 | 110 | 0.54 |
| pm_tot (SCL PM) | 1646 | 932 | 559 | 469 | 308 | 112 | 0.48 |
| pm_ch | 894 | 708 | 264 | 273 | 208 | 91 | 0.69 |
| ss_v2c (soft syndrome) | 504 | 486 | 159 | 208 | 181 | 83 | 0.79 |
| bethe_msg | 473 | 435 | 146 | 173 | 146 | 65 | 0.81 |
| **S1 bethe_msg + 2 pm_ch** | 283 | 299 | 59 | 106 | 85 | 45 | 0.88 |
| S2 clogit_3 | 261 | 273 | 42 | 65 | 69 | 37 | 0.90 |
| S3 clogit (24 feat.) | 190 | 219 | 27 | 51 | 60 | 41 | 0.92 |
| GBT | 151 | 170 | 23 | 52 | 53 | 35 | 0.93 |
| MLP | 152 | 204 | 25 | 50 | 45 | 35 | 0.93 |
| genie | 0 | 0 | 0 | 0 | 0 | 0 | 1 |

Same ordering at 3.5 / 4.0 dB (tables.md). Later prunes (real bw64 fpw64 run, 3.0 dB, 300k frames),
lost/events first | later: baseline 106/506 | 104/304, S1 26 | 11, S2 16 | 11, S3 12 | 11, GBT 7 | 5,
MLP 7 | 7. The new scores help the later prunes as much as the first one, so they are applied at every prune.
Weak: total_llr, pm_tot (the split VNs are the least reliable ones, L_j ~ 0 after 5 iterations, so the SCL
PM is ~ ln2 per clamp), channel_llr, unsat trend.

## FER (Simulation_Env, >= 300 FE every point; baseline = RESULTS/beam_fpw job 593950)

"= fpw" = baseline bw64 fpw reaching the same FER (log-log interpolation). Effort = BP iterations summed
over paths per frame; peak = max #paths running one chunk.

| config | 3.0 dB | 3.5 dB | 4.0 dB | 4.5 dB | = baseline fpw (3.0/3.5/4.0/4.5) | peak | effort 3.0 dB |
|---|---|---|---|---|---|---|---|
| baseline bw64 fpw64 | 9.21e-4 | 1.37e-4 | 1.78e-5 | 1.93e-6 | 64 | 128 | 104 |
| baseline bw64 fpw256 | 6.32e-4 | 8.70e-5 | 1.12e-5 | 1.35e-6 | 256 | 512 | 136 |
| baseline bw64 fpw1024 | 4.25e-4 | 5.84e-5 | 8.22e-6 | 1.02e-6 | 1024 | 2048 | 205 |
| **S1 bw64 fpw64** | 4.89e-4 | 7.70e-5 | 1.12e-5 | 1.12e-6 | 498/463/259/433 | 128 | 104 |
| **S1 bw64 fpw128** | 4.44e-4 | 7.28e-5 | 9.43e-6 | 1.06e-6 | 807/565/398/540 | 256 | 114 |
| S2 clogit_3 bw64 fpw64 | 5.07e-4 | 6.34e-5 | 8.95e-6 | 1.20e-6 | 454/823/455/357 | 128 | 105 |
| S1 bw16 fpw16 | 1.14e-3 | 1.68e-4 | 2.25e-5 | 2.14e-6 | (bw16 fpw16 base: 2.18e-3/3.75e-4/5.18e-5/5.77e-6) | 32 | 62 |
| S3 clogit-24 bw16 fpw16 | 1.06e-3 | 1.66e-4 | 2.08e-5 | 1.98e-6 | | 32 | 61 |
| S1 bw16 fpw64 | 9.34e-4 | 1.14e-4 | 1.50e-5 | 1.73e-6 | <=64/130/105/87 | 128 | 83 |
| S1 bw64 fpw64, first prune only | 7.01e-4 | 9.44e-5 | - | - | 129/209 | 128 | 105 |
| genie first prune, bw64 fpw64 | 7.58e-4 | 9.80e-5 | 1.40e-5 | 1.54e-6 | 105/191/127/123 | 128 | 104 |
| genie first prune, bw64 fpw128 | 6.81e-4 | 8.52e-5 | 1.12e-5 | 1.33e-6 | 156/283/253/266 | 256 | 116 |
| genie every prune, bw64 fpw64 | 3.09e-4 | 4.87e-5 | 7.78e-6 | 1.09e-6 | >=1024 (4.5: 466) | 128 | 104 |
| OSD-4 (~ML) | 2.25e-4 | 2.86e-5 | 2.96e-6 | 3.58e-7 | | | |

(300 FE: +-11 % at 95 %.) Full table incl. FE counts / P(elim) first/later: tables.md.

## Findings

* The ranking metric, not the width, is the bottleneck: at the first prune of bw64 fpw64 the baseline
  `unsat_checks` loses the consistent path in 22 % of the events (3.0 dB; AUC 0.72), and the later prunes
  lose as many again. Perfect pruning at fpw 64 (genie every prune) is BELOW the fpw-1024 baseline at
  3.0-4.0 dB (3.09e-4 vs 4.25e-4 at 3.0 dB) and equal at 4.5 dB.
* S1 = Bethe log-partition from the BP messages + channel log-likelihood of the clamped bits (one scalar
  ratio) cuts first-prune losses 4x (227 -> 59) and later-prune losses 9x (104 -> 11), AUC 0.72 -> 0.88.
  FER at bw64 fpw64 drops 1.6-1.9x, to the baseline at fpw ~260-500; with fpw 128 it is within 4-25 % of
  fpw 1024 (1.06e-6 vs 1.02e-6 at 4.5 dB, 9.43e-6 vs 8.22e-6 at 4.0 dB) at 1/8 of the peak width (256 vs
  2048 paths) and 0.55x the 3.0 dB effort (114 vs 205).
* S2 (3-feature conditional logit: S1 + 0.1 unsat_min) at bw64 fpw64 is within the confidence interval of
  fpw 1024 at 3.5-4.5 dB (6.34e-5 vs 5.84e-5, 8.95e-6 vs 8.22e-6, 1.20e-6 vs 1.02e-6) and 1.2x at 3.0 dB,
  with peak 128 instead of 2048 and half the effort at 3.0 dB.
* The bw16 fpw16 decoder (peak 32) halves its FER with S1 (1.9-2.7x) and beats baseline bw16 fpw64.
* Genie at the FIRST prune only buys less than S1 at every prune (7.6e-4 vs 4.9e-4 at 3.0 dB, fpw64): at
  small fpw the later prunes matter as much; S1 applied only at the first prune gives 7.0e-4 (~ genie-first).
* Learned scores: the 24-feature linear clogit and GBT/MLP cut the offline losses further (F64 bw64 at
  3.0 dB: 27 / 23 / 25 vs 59 for S1, 42 for S2), but in FER the 24-feature clogit (S3) improves bw16 fpw16
  by only 1-8 % over S1 (within the +-11 % noise). The NN/GBT baselines beat the principled score offline by ~2x in
  losses but the residual FER gap to the genie is small (S2 is already near fpw 1024); GBT/MLP were not
  implemented in C++.
* Cost: computing the features (Bethe terms over all edges) for every candidate at every prune costs about
  one BP iteration per candidate per prune; wall time +~20 % at 3.0 dB (quick check, bw16 fpw64), not
  counted in "effort". No extra BP iterations, no extra memory.
