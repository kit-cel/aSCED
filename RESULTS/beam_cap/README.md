# beam_cap: scored-candidates counter (TODO T3) + concurrent-decoder cap ablation (TODO T0)

Directory name kept as `beam_cap/` (results were already being written when the author changed the plan to
`beam_counter/`). **Author decision (2026-12-07, after these jobs were submitted): there is NO hard cap**;
"beam width" B := the peak number of concurrent BP decoders. So W0 128 = B 256 (old headline), W0 64 = B 128.
Config **a** (hard cap 128 via pre-run pruning) is kept only as an ablation ("score before vs after the BP chunk").

## Lib (channel-code-lib2 `feature/beam-cap` @2961076, off `feature/ec-prune-score` @d19b0b0, pushed to origin; venv `.venv-cap`)

- `Beam_Search_config.max_concurrent_decoders` B (0 = off). If the paths after a split exceed B, they are ranked
  BEFORE their BP chunk and only the best B run (pre-run prune; counts as a prune for `first_prune_width`).
  Pre-run score = the full S1 form on the post-split state: `prune_features()` with the parent's live messages and
  the child's new clamp prior (Bethe -log Z from the messages; the v-node term uses the new ±clamp_llr prior) +
  2·pm_ch incl. the new clamp's channel term. No BP iteration is run for it.
- Scored-candidates counters (never affect decoding): result.json `oracle.prune_stats.scored_candidates_post_sum`
  (S1 evaluations at post-run prunes), `scored_candidates_pre_sum` (pre-run rankings), `post_prune_stages_sum`,
  `pre_prune_stages_sum`, `pre_prune_candidates_sum` ([success/error] sums over trials); per frame
  `decode_batch(return_info=True)` → `info["scored_candidates"]` (N×5), `info["peak_active_paths"]`.
  Documented in the lib's `BEAM_OPTIONS.md` §8.
- **Bit identity at defaults** (`sweeps/beamcap_equiv.py` / `.sbatch`, job 597566): `.venv-cap` == `.venv-ecps`
  (d19b0b0) on 70k frames (S1 W0 128 at 2.5 dB 10k + 3.0 dB 20k, S1 W0 64 3.0 dB 20k, old unsat W0 1024 10k,
  best EC config 10k): codewords, converged, oracle outcome, per-frame effort and latency ALL IDENTICAL
  (`equiv_cap.npz` vs `equiv_ecps.npz`). W0 64 + B 128 == W0 64 + B 0 incl. the counters (20k frames).

## Runs (job 597568 rows 1-30, job 597598 rows 31-39; `sweeps/beamcap_array.sbatch`)

Manifest `sweeps/generate_beamcap_manifest.py` → `sweeps/beamcap_manifest.csv`, runner
`sweeps/beamcap_task_runner.py` (5G: prunescore runner path; CCSDS: ccsdsS1 runner path; identical configs),
table `python3 sweeps/beamcap_collect.py` → `summary.json`. Decoder = headline: S1 (bethe_msg + 2 pm_ch, every
prune), plain H, W 64, esD5K5, max_unsat, after_chunk, 5 it/round, T 1000. Target 300 FE, cap 1e10 (never
binding; all points ≥ 300 FE). Time limit lowered to 15 h to fit before the 2026-12-08 maintenance.
- a = W0 128 + B 128 (pre-run pruning of the 256 children), b = W0 64 (B 128 never binds), c = W0 128 uncapped.
- "scored/frame" = S1 evaluations per frame (post-run + pre-run); "effort incl. scoring" = effort + scored
  (1 BP iteration per scored candidate, ISIT D3). "peak" = `prune_stats.peak_active_paths_max`.
- Ratios ±1σ (Poisson). CCSDS(256,128): OSD-4 is NOT an ML reference (ML-certain 1/622 FE, [CS1]).
- c reruns use fresh noise: reproduce [PS] 0005-0008 / [CS1] A within noise; b reproduces [PS] 0001-0004 / [CS1] B.

## Key numbers

Peak decoders verified from `prune_stats.peak_active_paths_max` (every SNR): **b (W0 64) = 128, c (W0 128) = 256,
a = 128**, so the labels hold: W0 64 = B 128, W0 128 = B 256.
Scored candidates per frame (S1 evaluations, all prunes; % = added to the BP-iteration effort):

| code | c: W0 128 (B 256) | b: W0 64 (B 128) | FER b / c | FER a / c | FER a / b | peak |
|---|---|---|---|---|---|---|
| H (3 / 3.5 / 4 / 4.5 dB) | 4.97 (+4.3%) / 0.819 (+2.8%) / 0.0878 (+1.1%) / 0.00595 (+0.2%) | 6.01 (+5.8%) / 1.03 (+3.8%) / 0.117 (+1.5%) / 0.00853 (+0.2%) | 1.09 / 1.05 / 0.92 / 1.06 | 1.24 / 1.07 / 1.14 / 1.02 | 1.14 / 1.02 / 1.24 / 0.97 | a [128], b [128], c [256] |
| CCSDS128 (3 / 3.5 / 4 / 4.5 / 5 dB) | 67.9 (+12.8%) / 9.48 (+10.8%) / 0.919 (+7.5%) / 0.056 (+2.1%) / 0.00206 (+0.1%) | 71.5 (+13.9%) / 9.95 (+12.1%) / 1.02 (+8.7%) / 0.0648 (+2.4%) / 0.00256 (+0.2%) | 1.03 / 1.03 / 1.08 / 1.12 / 1.30 | 1.02 / 1.10 / 1.14 / 1.09 / 1.18 | 0.98 / 1.06 / 1.06 / 0.97 / 0.91 | a [128], b [128], c [256] |
| CCSDS256 (2.5 / 3 / 3.5 / 4 dB) | 433 (+17.1%) / 40.7 (+13.3%) / 1.97 (+7.0%) / 0.0488 (+1.1%) | 411 (+17.6%) / 43.4 (+14.5%) / 2.19 (+8.0%) / 0.0616 (+1.5%) | 0.94 / 1.05 / 1.06 / 1.13 | 0.94 / 1.05 / 1.11 / 1.12 | 1.01 / 1.00 / 1.05 / 0.99 | a [128], b [128], c [256] |
- Scoring adds ≤ 6% to the 5G effort (4.3 / 2.8 / 1.1 / 0.2% for c) but 7–17% on CCSDS at FER ≥ 1e-5 (many
  later prunes): the solid (effort + scoring) curves are visibly above the dashed ones there.
- The old first-prune-only lower bound (HO §9: 2.875 / 0.508 / 0.059 / 0.0043 for 5G c) is 1.4–1.7× below the
  exact count (4.97 / 0.82 / 0.088 / 0.006).
- c reruns reproduce [PS] 0005-0008 / [CS1] A (ratio 0.96–1.07); b reproduces [PS] 0001-0004 / [CS1] B (0.80–1.22,
  within ~2σ).
- W0 128 (c) vs W0 64 (b): mostly ties on 5G (b/c 1.09 / 1.05 / 0.92 / 1.06); c is 3–30% better on CCSDS(128,64)
  and ≤ 13% better on CCSDS(256,128) at high SNR; c's effort is 2–10% higher at low SNR.
- Ablation a (ranking before vs after the BP chunk, both with ≤ 128 decoders): never better than b (a/b 0.91–1.24,
  5G 1.14 / 1.02 / 1.24 / 0.97) and 2–24% worse than c, at the same effort incl. scoring. Ranking the 256 children
  on their post-split state does not replace one BP chunk; it is not worth a separate decoder.

## Full tables (`python3 sweeps/beamcap_collect.py`)

### H

| config | Eb/N0 | FER (FE) | effort | scored/frame (post+pre) | effort incl. scoring | latency | peak | / old W0 128 | / old W0 64 | / OSD-4 |
|---|---|---|---|---|---|---|---|---|---|---|
| a: W0 128, B 128 (pre-run) | 3 | 0.000553 (425) | 105 | 8.55 (3.7+4.85) | 113.6 | 10.3 | 128 | 1.24±0.09 | 1.13±0.08 | 2.46±0.19 |
| a: W0 128, B 128 (pre-run) | 3.5 | 7.46e-05 (436) | 27.16 | 1.49 (0.567+0.921) | 28.65 | 6.96 | 128 | 1.02±0.07 | 0.97±0.06 | 2.61±0.20 |
| a: W0 128, B 128 (pre-run) | 4 | 1.1e-05 (320) | 7.624 | 0.177 (0.0617+0.115) | 7.8 | 5.62 | 128 | 1.17±0.09 | 0.99±0.08 | 3.72±0.30 |
| a: W0 128, B 128 (pre-run) | 4.5 | 1.14e-06 (302) | 3.918 | 0.0128 (0.00413+0.00862) | 3.93 | 5.17 | 128 | 1.08±0.09 | 1.01±0.08 | 3.17±0.26 |
| b: W0 64, B 128 | 3 | 0.000483 (407) | 104.4 | 6.01 (6.01+0) | 110.5 | 10.3 | 128 | 1.09±0.08 | 0.99±0.07 | 2.15±0.16 |
| b: W0 64, B 128 | 3.5 | 7.29e-05 (458) | 27.13 | 1.03 (1.03+0) | 28.16 | 6.96 | 128 | 1.00±0.07 | 0.95±0.06 | 2.55±0.19 |
| b: W0 64, B 128 | 4 | 8.91e-06 (314) | 7.598 | 0.117 (0.117+0) | 7.716 | 5.62 | 128 | 0.94±0.08 | 0.80±0.06 | 3.01±0.24 |
| b: W0 64, B 128 | 4.5 | 1.17e-06 (301) | 3.92 | 0.00853 (0.00853+0) | 3.929 | 5.17 | 128 | 1.11±0.09 | 1.05±0.09 | 3.28±0.27 |
| c: W0 128, uncapped | 3 | 0.000444 (418) | 115.1 | 4.97 (4.97+0) | 120 | 10.3 | 256 | 1.00±0.07 | 0.91±0.06 | 1.98±0.15 |
| c: W0 128, uncapped | 3.5 | 6.96e-05 (436) | 29.26 | 0.819 (0.819+0) | 30.08 | 6.96 | 256 | 0.96±0.06 | 0.90±0.06 | 2.44±0.18 |
| c: W0 128, uncapped | 4 | 9.67e-06 (313) | 7.845 | 0.0878 (0.0878+0) | 7.933 | 5.62 | 256 | 1.03±0.08 | 0.87±0.07 | 3.27±0.26 |
| c: W0 128, uncapped | 4.5 | 1.11e-06 (300) | 3.936 | 0.00595 (0.00595+0) | 3.942 | 5.17 | 256 | 1.05±0.09 | 0.99±0.08 | 3.10±0.25 |

references:
  old_W0_128: 0.000444 (432) / 7.28e-05 (447) / 9.43e-06 (319) / 1.06e-06 (300)
  old_W0_64: 0.000489 (423) / 7.7e-05 (459) / 1.12e-05 (321) / 1.12e-06 (301)
  OSD-4: 0.000225 (301) / 2.85e-05 (300) / 2.96e-06 (300) / 3.58e-07 (300)

### CCSDS128

| config | Eb/N0 | FER (FE) | effort | scored/frame (post+pre) | effort incl. scoring | latency | peak | / old W0 128 | / old W0 64 | / OSD-4 |
|---|---|---|---|---|---|---|---|---|---|---|
| a: W0 128, B 128 (pre-run) | 3 | 0.0035 (382) | 502.3 | 75.7 (63.3+12.4) | 578.1 | 12.9 | 128 | 1.06±0.07 | 1.02±0.07 | 24.49±1.89 |
| a: W0 128, B 128 (pre-run) | 3.5 | 0.00043 (391) | 85 | 11.7 (9.05+2.67) | 96.72 | 6.86 | 128 | 1.13±0.08 | 0.92±0.07 | 38.21±2.93 |
| a: W0 128, B 128 (pre-run) | 4 | 3.39e-05 (367) | 11.87 | 1.23 (0.854+0.373) | 13.1 | 5.36 | 128 | 1.14±0.08 | 1.06±0.08 | 58.58±4.56 |
| a: W0 128, B 128 (pre-run) | 4.5 | 1.55e-06 (304) | 2.659 | 0.0797 (0.049+0.0307) | 2.739 | 5.06 | 128 | 1.06±0.09 | 0.96±0.08 | 56.70±4.61 |
| a: W0 128, B 128 (pre-run) | 5 | 5.18e-08 (300) | 1.625 | 0.00319 (0.00176+0.00144) | 1.628 | 5.01 | 128 | 1.26±0.10 | 1.11±0.09 | – |
| b: W0 64, B 128 | 3 | 0.00355 (403) | 514.9 | 71.5 (71.5+0) | 586.4 | 13 | 128 | 1.08±0.07 | 1.04±0.07 | 24.86±1.89 |
| b: W0 64, B 128 | 3.5 | 0.000405 (412) | 82.12 | 9.95 (9.95+0) | 92.07 | 6.82 | 128 | 1.06±0.07 | 0.87±0.06 | 35.98±2.73 |
| b: W0 64, B 128 | 4 | 3.19e-05 (360) | 11.71 | 1.02 (1.02+0) | 12.73 | 5.35 | 128 | 1.07±0.08 | 1.00±0.07 | 55.16±4.31 |
| b: W0 64, B 128 | 4.5 | 1.59e-06 (306) | 2.664 | 0.0648 (0.0648+0) | 2.729 | 5.06 | 128 | 1.09±0.09 | 0.98±0.08 | 58.20±4.73 |
| b: W0 64, B 128 | 5 | 5.69e-08 (300) | 1.626 | 0.00256 (0.00256+0) | 1.628 | 5.01 | 128 | 1.38±0.11 | 1.22±0.10 | – |
| c: W0 128, uncapped | 3 | 0.00343 (398) | 532.3 | 67.9 (67.9+0) | 600.2 | 12.9 | 256 | 1.04±0.07 | 1.00±0.07 | 24.05±1.84 |
| c: W0 128, uncapped | 3.5 | 0.000392 (390) | 88.1 | 9.48 (9.48+0) | 97.59 | 6.82 | 256 | 1.03±0.07 | 0.84±0.06 | 34.83±2.67 |
| c: W0 128, uncapped | 4 | 2.97e-05 (358) | 12.33 | 0.919 (0.919+0) | 13.25 | 5.35 | 256 | 1.00±0.07 | 0.93±0.07 | 51.25±4.01 |
| c: W0 128, uncapped | 4.5 | 1.42e-06 (304) | 2.717 | 0.056 (0.056+0) | 2.773 | 5.05 | 256 | 0.97±0.08 | 0.88±0.07 | 52.00±4.23 |
| c: W0 128, uncapped | 5 | 4.39e-08 (300) | 1.627 | 0.00206 (0.00206+0) | 1.63 | 5.01 | 256 | 1.07±0.09 | 0.94±0.08 | – |

references:
  old_W0_128: 0.00329 (474) / 0.000382 (399) / 2.98e-05 (357) / 1.46e-06 (305) / 4.12e-08 (300)
  old_W0_64: 0.00343 (363) / 0.000466 (391) / 3.21e-05 (363) / 1.62e-06 (307) / 4.67e-08 (300)
  OSD-4: 0.000143 (301) / 1.13e-05 (300) / 5.79e-07 (300) / 2.74e-08 (300) / –

### CCSDS256

| config | Eb/N0 | FER (FE) | effort | scored/frame (post+pre) | effort incl. scoring | latency | peak | / old W0 128 | / old W0 64 | / OSD-4 |
|---|---|---|---|---|---|---|---|---|---|---|
| a: W0 128, B 128 (pre-run) | 2.5 | 0.0149 (353) | 2349 | 428 (398+30.3) | 2777 | 35.6 | 128 | 0.95±0.07 | 0.88±0.07 | 3.83±0.30 |
| a: W0 128, B 128 (pre-run) | 3 | 0.00139 (362) | 299.2 | 46.3 (40.2+6.13) | 345.5 | 12.2 | 128 | 1.05±0.08 | 1.06±0.08 | 2.65±0.21 |
| a: W0 128, B 128 (pre-run) | 3.5 | 5.8e-05 (387) | 27.63 | 2.58 (1.93+0.654) | 30.22 | 6.33 | 128 | 1.10±0.08 | 1.00±0.07 | – |
| a: W0 128, B 128 (pre-run) | 4 | 8.9e-07 (307) | 4.188 | 0.0789 (0.0427+0.0362) | 4.266 | 5.16 | 128 | 1.09±0.09 | 0.95±0.08 | – |
| b: W0 64, B 128 | 2.5 | 0.0148 (358) | 2339 | 411 (411+0) | 2750 | 35.7 | 128 | 0.94±0.07 | 0.88±0.07 | 3.80±0.29 |
| b: W0 64, B 128 | 3 | 0.0014 (370) | 300.3 | 43.4 (43.4+0) | 343.8 | 12.3 | 128 | 1.05±0.08 | 1.06±0.08 | 2.66±0.21 |
| b: W0 64, B 128 | 3.5 | 5.5e-05 (383) | 27.33 | 2.19 (2.19+0) | 29.51 | 6.33 | 128 | 1.05±0.08 | 0.95±0.07 | – |
| b: W0 64, B 128 | 4 | 8.98e-07 (305) | 4.193 | 0.0616 (0.0616+0) | 4.254 | 5.16 | 128 | 1.10±0.09 | 0.95±0.08 | – |
| c: W0 128, uncapped | 2.5 | 0.0157 (363) | 2532 | 433 (433+0) | 2964 | 36.3 | 256 | 1.00±0.07 | 0.94±0.07 | 4.05±0.31 |
| c: W0 128, uncapped | 3 | 0.00133 (392) | 305.6 | 40.7 (40.7+0) | 346.2 | 12.2 | 256 | 1.00±0.07 | 1.01±0.07 | 2.53±0.19 |
| c: W0 128, uncapped | 3.5 | 5.21e-05 (368) | 28.33 | 1.97 (1.97+0) | 30.3 | 6.33 | 256 | 0.99±0.07 | 0.90±0.06 | – |
| c: W0 128, uncapped | 4 | 7.91e-07 (301) | 4.251 | 0.0488 (0.0488+0) | 4.3 | 5.16 | 256 | 0.97±0.08 | 0.84±0.07 | – |

references:
  old_W0_128: 0.0157 (356) / 0.00133 (362) / 5.25e-05 (379) / 8.18e-07 (302)
  old_W0_64: 0.0168 (356) / 0.00132 (375) / 5.8e-05 (396) / 9.41e-07 (301)
  OSD-4: 0.00388 (315) / 0.000525 (307) / – / –
