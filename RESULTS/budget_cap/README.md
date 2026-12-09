# budget_cap: lower per-frame iteration budget T (max_iterations) for the headline beam (ISIT)

Headline beam (W 64, W0 128, B 256) with the per-trial latency budget T = max_iterations lowered from 1000
(200 chunks of 5): the beam stops when Σ chunks = T (lib: `while iterations_used < max_iterations`). Rows copy
RESULTS/beam_cap 0009–0012 (5G rate 1/2, H 88x154), 0031–0035 (CCSDS(128,64)), 0036–0039 (CCSDS(256,128))
verbatim, changing only max_iterations: 5G T ∈ {55, 105}, CCSDS T ∈ {105, 155}.
Job **601610** (array 1-26, `sbatch --array=1-26 sweeps/budgetcap_array.sbatch sweeps/budgetcap_manifest.csv budget_cap`).

## Lib / runner

- channel-code-lib2 `feature/beam-cap` @2961076, venv `.venv-cap` (NOT `uv run`); lib not modified.
- Manifests from `sweeps/generate_budgetcap_manifest.py` (copies of `sweeps/beamcap_manifest.csv` rows, only the
  named fields changed) → `sweeps/peak64_manifest.csv`, `sweeps/budgetcap_manifest.csv`.
- Runner `sweeps/budgetcap_task_runner.py` = `sweeps/beamcap_task_runner.py` (5G: prunescore/beamfpw path, CCSDS:
  ccsdsS1 path) + manifest column `max_iterations` (set on the Beam_Search_config after noir's make_config; asserted
  applied) + `result.json["latency_dist"]`: the exact per-frame latency distribution from the oracle round
  histograms (R round records → latency 5 (R+1); its mean is asserted equal to average_beam_search_latency) and the
  number of frames whose latency = T. oracle_trace.json deleted after each run.
- `sweeps/budgetcap_array.sbatch` (32 cores, 32 GB, 1 day), target 300 FE, cap 1e10 (never binding: every point
  ≥ 300 FE). Tables / summary.json: `python3 sweeps/budgetcap_collect.py`.
- Decoder = ISIT headline unless stated: S1 prune score (bethe_msg + 2 pm_ch, every prune), plain H, max_unsat
  split, after_chunk prune, I = 5 it/chunk, root gate 5 (beam_initial_iters 0 = I), esD5K5 (accept D ≤ 5·L_c,
  K = 5), target_converged 64 distinct, MSA 0.75 flooding, clamp 30, warm start.
- Reference runs used random_device seeding, so all comparisons are on independent frames; ratios ±1σ Poisson.
- Columns: effort = BP iterations / frame incl. pruned paths; effort incl. scoring = + S1 evaluations / frame
  (scored-candidate counters); latency = Σ_rounds chunk (BP iterations, all paths in parallel); peak =
  `prune_stats.peak_active_paths_max`.
- "frames at T": frames whose latency reached T (success / error). "FE caused by T" = oracle
  SURVIVED_NOT_FOUND subcause `max_iter`: the transmitted path was still alive (not pruned, not found) when the
  budget expired. The decoder trajectory up to T does not depend on T (T multiple of 5), so these are exactly the
  frame errors the smaller budget adds; all other errors (PRUNED, ML_ERROR, frozen wrong) happen identically at
  T = 1000. Reference rows (T = 1000) have 0 such frames.
- Max latency verified ≤ T in every new run (asserted by the runner; the distribution is exact).

## Tables

### 5G rate 1/2 (H 88x154)

| T | Eb/N0 | FER ±1σ (FE) | / T 1000 | effort (Δ) | effort incl. scoring | mean latency | max / p99 / p99.9 latency | frames at T (succ / err) | FE caused by T | core-h |
|---|---|---|---|---|---|---|---|---|---|---|
| 1000 (ref 0009) | 3 | 0.000444 ±5% (418) | 1 | 115.1 | 120 | 10.3 | 125 / 50 / 70 | 0 / 0 | 0 | 1.3 |
| 55 | 3 | 0.000586 ±5% (436) | 1.32±0.09 | 109.7 (-5%) | 113.6 | 10.3 | 55 / 50 / 55 | 5060 / 336 | 146 | 0.7 |
| 105 | 3 | 0.000468 ±5% (409) | 1.05±0.07 | 114.9 (-0%) | 119.9 | 10.3 | 105 / 50 / 70 | 0 / 25 | 0 | 0.9 |
| 1000 (ref 0010) | 3.5 | 6.96e-05 ±5% (436) | 1 | 29.26 | 30.08 | 6.96 | 160 / 35 / 55 | 0 / 0 | 0 | 2.0 |
| 55 | 3.5 | 8.49e-05 ±5% (474) | 1.22±0.08 | 28.43 (-3%) | 29.09 | 6.95 | 55 / 35 / 55 | 6127 / 280 | 121 | 1.2 |
| 105 | 3.5 | 7.55e-05 ±5% (457) | 1.08±0.07 | 29.1 (-1%) | 29.91 | 6.95 | 105 / 35 / 55 | 0 / 11 | 0 | 1.4 |
| 1000 (ref 0011) | 4 | 9.67e-06 ±6% (313) | 1 | 7.845 | 7.933 | 5.62 | 140 / 10 / 40 | 0 / 0 | 0 | 2.3 |
| 55 | 4 | 1.13e-05 ±6% (322) | 1.17±0.09 | 7.805 (-1%) | 7.881 | 5.62 | 55 / 10 / 40 | 3287 / 157 | 60 | 1.4 |
| 105 | 4 | 8.8e-06 ±6% (314) | 0.91±0.07 | 7.857 (+0%) | 7.945 | 5.62 | 105 / 10 / 40 | 0 / 10 | 0 | 1.7 |
| 1000 (ref 0012) | 4.5 | 1.11e-06 ±6% (300) | 1 | 3.936 | 3.942 | 5.17 | 100 / 10 / 15 | 0 / 0 | 0 | 9.0 |
| 55 | 4.5 | 1.3e-06 ±6% (301) | 1.17±0.10 | 3.935 (-0%) | 3.94 | 5.17 | 55 / 10 / 15 | 1902 / 75 | 20 | 4.5 |
| 105 | 4.5 | 1.27e-06 ±6% (301) | 1.15±0.09 | 3.94 (+0%) | 3.946 | 5.17 | 105 / 10 / 15 | 0 / 1 | 0 | 4.5 |

### CCSDS(128,64)

| T | Eb/N0 | FER ±1σ (FE) | / T 1000 | effort (Δ) | effort incl. scoring | mean latency | max / p99 / p99.9 latency | frames at T (succ / err) | FE caused by T | core-h |
|---|---|---|---|---|---|---|---|---|---|---|
| 1000 (ref 0031) | 3 | 0.00343 ±5% (398) | 1 | 532.3 | 600.2 | 12.9 | 1000 / 70 / 1000 | 0 / 316 | 0 | 0.9 |
| 105 | 3 | 0.00337 ±5% (437) | 0.98±0.07 | 261.4 (-51%) | 287.6 | 10.3 | 105 / 75 / 105 | 45 / 427 | 2 | 0.4 |
| 155 | 3 | 0.00323 ±5% (444) | 0.94±0.06 | 274.8 (-48%) | 304.2 | 10.4 | 155 / 70 / 155 | 0 / 428 | 0 | 0.6 |
| 1000 (ref 0032) | 3.5 | 0.000392 ±5% (390) | 1 | 88.1 | 97.59 | 6.82 | 1000 / 45 / 80 | 0 / 315 | 0 | 1.3 |
| 105 | 3.5 | 0.000391 ±5% (426) | 1.00±0.07 | 57.48 (-35%) | 62.26 | 6.52 | 105 / 45 / 80 | 53 / 419 | 3 | 0.7 |
| 155 | 3.5 | 0.000399 ±5% (427) | 1.02±0.07 | 60.31 (-32%) | 65.53 | 6.56 | 155 / 45 / 80 | 0 / 408 | 0 | 1.1 |
| 1000 (ref 0033) | 4 | 2.97e-05 ±5% (358) | 1 | 12.33 | 13.25 | 5.35 | 1000 / 10 / 50 | 0 / 291 | 0 | 1.9 |
| 105 | 4 | 2.96e-05 ±5% (366) | 1.00±0.07 | 9.931 (-19%) | 10.48 | 5.33 | 105 / 10 / 50 | 47 / 353 | 0 | 1.1 |
| 155 | 4 | 2.9e-05 ±5% (364) | 0.98±0.07 | 10.15 (-18%) | 10.74 | 5.33 | 155 / 10 / 50 | 0 / 348 | 0 | 1.8 |
| 1000 (ref 0034) | 4.5 | 1.42e-06 ±6% (304) | 1 | 2.717 | 2.773 | 5.05 | 1000 / 5 / 15 | 0 / 241 | 0 | 6.3 |
| 105 | 4.5 | 1.36e-06 ±6% (301) | 0.95±0.08 | 2.607 (-4%) | 2.646 | 5.05 | 105 / 5 / 15 | 25 / 280 | 0 | 5.4 |
| 155 | 4.5 | 1.5e-06 ±6% (304) | 1.06±0.09 | 2.619 (-4%) | 2.66 | 5.05 | 155 / 5 / 15 | 0 / 279 | 0 | 5.8 |
| 1000 (ref 0035) | 5 | 4.39e-08 ±6% (300) | 1 | 1.627 | 1.63 | 5.01 | 1000 / 5 / 10 | 0 / 207 | 0 | 123.8 |
| 105 | 5 | 4.19e-08 ±6% (300) | 0.95±0.08 | 1.624 (-0%) | 1.626 | 5.01 | 105 / 5 / 10 | 30 / 261 | 0 | 134.2 |
| 155 | 5 | 4.31e-08 ±6% (300) | 0.98±0.08 | 1.625 (-0%) | 1.626 | 5.01 | 155 / 5 / 10 | 2 / 262 | 0 | 128.9 |

### CCSDS(256,128)

| T | Eb/N0 | FER ±1σ (FE) | / T 1000 | effort (Δ) | effort incl. scoring | mean latency | max / p99 / p99.9 latency | frames at T (succ / err) | FE caused by T | core-h |
|---|---|---|---|---|---|---|---|---|---|---|
| 1000 (ref 0036) | 2.5 | 0.0157 ±5% (363) | 1 | 2532 | 2964 | 36.3 | 1000 / 1000 / 1000 | 0 / 363 | 0 | 2.5 |
| 105 | 2.5 | 0.0152 ±5% (467) | 0.97±0.07 | 739.8 (-71%) | 812 | 22.6 | 105 / 105 / 105 | 37 / 467 | 2 | 0.8 |
| 155 | 2.5 | 0.0153 ±5% (420) | 0.97±0.07 | 838 (-67%) | 930.4 | 23.2 | 155 / 155 / 155 | 1 / 420 | 0 | 0.9 |
| 1000 (ref 0037) | 3 | 0.00133 ±5% (392) | 1 | 305.6 | 346.2 | 12.2 | 1000 / 55 / 1000 | 0 / 392 | 0 | 3.6 |
| 105 | 3 | 0.00129 ±5% (426) | 0.97±0.07 | 152.5 (-50%) | 162.6 | 11 | 105 / 55 / 105 | 39 / 426 | 5 | 1.5 |
| 155 | 3 | 0.00128 ±5% (425) | 0.97±0.07 | 161.9 (-47%) | 173.8 | 11 | 155 / 55 / 155 | 0 / 425 | 0 | 1.3 |
| 1000 (ref 0038) | 3.5 | 5.21e-05 ±5% (368) | 1 | 28.33 | 30.3 | 6.33 | 1000 / 35 / 50 | 0 / 368 | 0 | 5.7 |
| 105 | 3.5 | 4.99e-05 ±5% (333) | 0.96±0.07 | 22.3 (-21%) | 23.07 | 6.28 | 105 / 35 / 50 | 42 / 333 | 0 | 3.7 |
| 155 | 3.5 | 5.32e-05 ±5% (352) | 1.02±0.08 | 22.7 (-20%) | 23.54 | 6.28 | 155 / 35 / 55 | 0 / 352 | 0 | 3.0 |
| 1000 (ref 0039) | 4 | 7.91e-07 ±6% (301) | 1 | 4.251 | 4.3 | 5.16 | 1000 / 10 / 35 | 0 / 301 | 0 | 20.2 |
| 105 | 4 | 9.58e-07 ±6% (301) | 1.21±0.10 | 4.165 (-2%) | 4.196 | 5.16 | 105 / 10 / 35 | 32 / 301 | 0 | 26.8 |
| 155 | 4 | 8.33e-07 ±6% (302) | 1.05±0.09 | 4.167 (-2%) | 4.199 | 5.16 | 155 / 10 / 35 | 2 / 302 | 0 | 26.9 |

## Findings

- **5G: T = 105 is free.** 0 budget-caused FE at every SNR (the transmitted path is never alive at round 21); the
  FER ratios 1.05 / 1.08 / 0.91 / 1.15 (±0.07–0.09) are noise. Effort unchanged (the 5G beam never ran past
  latency 160 even at T = 1000; at T = 105 only 25 / 11 / 10 / 1 frames, all errors, reach the budget).
  **T = 55 costs FER**: 1.32 / 1.22 / 1.17 / 1.17× (146 / 121 / 60 / 20 budget-caused FE = 33 / 26 / 19 / 7% of
  the FE) for ≤ 5% effort saving. → smallest lossless 5G budget among those tested: **T = 105** (worst-case
  latency 105 instead of 1000; mean latency unchanged).
- **CCSDS: T = 155 is lossless**, 0 budget-caused FE on both codes at every SNR; FER ratios 0.94–1.06 (all within
  1σ). Effort drops by 48 / 32 / 18 / 4 / 0% (CCSDS128 3.0–5.0 dB) and 67 / 47 / 20 / 2% (CCSDS256 2.5–4.0 dB),
  because frames that never find a codeword (mostly PRUNED outcomes) now stop at 155 instead of 1000.
  **T = 105** adds 2 / 3 / 0 / 0 / 0 (CCSDS128) and 2 / 5 / 0 / 0 (CCSDS256) budget-caused FE (≤ 1.2% of FE, only at
  the two lowest SNRs) for a further 2–9 points of effort saving; FER ratios 0.95–1.00 except CCSDS256 4 dB
  1.21±0.10, which has 0 budget-caused FE (noise, 2σ). → recommended CCSDS budget **T = 155** (strictly no loss);
  T = 105 is a ≤ 1% FE loss option.
- Core-hours: CCSDS128 5.0 dB needed 7.2e9 / 7.0e9 frames, 134 / 129 core-h (4.2 / 4.0 h wall on 32 cores) for
  T 105 / 155; every other point ≤ 27 core-h.
