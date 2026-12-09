# peak64: headline beam with a fixed peak of 64 decoders (W 32, W0 32), 5G rate 1/2 (ISIT)

Code: 5G NR BG2 Zc 11, rate 1/2, plain H 88x154 (k 66, n_tx 132, columns 0..21 punctured), 3.0–4.5 dB.
Decoder = headline (beam_cap rows 0009–0012) with beam_width W = 32 and first_prune_width W0 = 32 (instead of
64 / 128), T = 1000: every round runs 2·32 = 64 children, so the peak is 64 from the first split on.
Job **601609** (array 1-4, `sbatch --array=1-4 sweeps/budgetcap_array.sbatch sweeps/peak64_manifest.csv peak64`).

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

## Table

References: headline B 256 = RESULTS/beam_cap 0009–0012 (W 64, W0 128, peak 256); fixed peak 32 =
RESULTS/prune_scores 0009–0012 (W 16, W0 16, peak 32). Ratio = FER(peak 64) / FER(ref).

| Eb/N0 | FER ±1σ (FE) | effort | effort incl. scoring | latency | peak | / headline B 256 | / peak 32 | headline FER (effort) | peak-32 FER (effort) |
|---|---|---|---|---|---|---|---|---|---|
| 3 | 0.0007 ±5% (419) | 80.38 | 85.87 | 10.3 | 64 | 1.58±0.11 | 0.62±0.04 | 0.000444 (115.1) | 0.00114 (61.61) |
| 3.5 | 0.000114 ±5% (389) | 22.65 | 23.69 | 6.96 | 64 | 1.64±0.11 | 0.68±0.05 | 6.96e-05 (29.26) | 0.000168 (18.97) |
| 4 | 1.37e-05 ±6% (309) | 7.071 | 7.201 | 5.62 | 64 | 1.42±0.11 | 0.61±0.05 | 9.67e-06 (7.845) | 2.25e-05 (6.573) |
| 4.5 | 1.52e-06 ±6% (302) | 3.877 | 3.887 | 5.17 | 64 | 1.37±0.11 | 0.71±0.06 | 1.11e-06 (3.936) | 2.14e-06 (3.837) |

## Findings

- Peak verified = 64 at every SNR (`peak_active_paths_max`).
- Peak 64 sits between the two references: FER 1.37–1.64× the headline (B 256) and 0.61–0.71× the fixed-peak-32
  beam, at 0.70 / 0.77 / 0.90 / 0.99× the headline's effort (80.4 / 22.7 / 7.07 / 3.88 vs 115 / 29.3 / 7.85 / 3.94).
  Latency is unchanged (10.3 / 6.96 / 5.62 / 5.17).
- Peak 32 → 64 buys 1.41–1.64× in FER; 64 → 256 buys another 1.37–1.64× (larger gains at 3–3.5 dB).
- Error mix vs headline at 3 dB: PRUNED 267 vs 163 (the extra loss is pruning of the transmitted path), ML_ERROR
  115 vs 171 (similar rate per frame).
