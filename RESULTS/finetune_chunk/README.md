# finetune_chunk: iterations per chunk I of the headline S1 beam (ISIT T1, rate-1/2 5G code)

Decoder = ISIT headline (docs/isit/ISIT_HANDOFF_beam_search.md D1): S1 prune score (bethe_msg + 2 pm_ch, every
prune), plain H (5G NR BG2 Zc 11, 88x154, 22 punctured state VNs, k 66, n_tx 132), W 64, W0 128 (B = 256, peak
verified), esD5K5 (accept D <= 5 L_c, else stop K = 5 rounds after the first freeze), max_unsat split, after_chunk
prune, T 1000. Only `iters_per_round` I (BP iterations per chunk) changes: I in {2, 3, 8, 10} (rows 0001-0016);
I = 5 = RESULTS/beam_cap rows 0009-0012 (identical decoder, same lib; not rerun).

- **Root BP gate is a separate option** (`beam_initial_iters`; 0 means "= I"). It is set to 5 in every row, so the
  gate stays 5 NMSA iterations and only the later chunks change (verified: result.json oracle.beam_initial_iters = 5,
  oracle.iters_per_round = I).
- **Stop-rule budget changes with I**: K = 5 counts rounds, so the extra budget after the first frozen codeword is
  5·I iterations (10 / 15 / 25 / 40 / 50); K kept at 5.
- Lib channel-code-lib2 `feature/beam-cap` @2961076 (.venv-cap); job 598214 (rows 1-16). Target 300 FE, frame cap
  1e10 never binding (all points >= 300 FE). oracle_trace.json deleted after each run (summary is in result.json).
- Columns: FER ±1σ (Poisson); "/ I=5" ratio ±1σ; effort = BP iterations / frame incl. pruned paths; scored = S1
  evaluations / frame (oracle.prune_stats.scored_candidates_post_sum + _pre_sum); effort incl. scoring = effort +
  scored (D3: 1 BP iteration per scored candidate); latency = Σ_rounds chunk (lib iterations_used, full chunk
  counted); peak = prune_stats.peak_active_paths_max. Effort ±1σ is not available (lib stores sums only).

Scripts: sweeps/generate_finetune_manifest.py → sweeps/finetune_manifest.csv; sweeps/finetune_task_runner.py
(= beamcap_task_runner + iters_per_round); sweeps/finetune_array.sbatch; table `python3 sweeps/finetune_collect.py`
(→ summary.json).

| I | Eb/N0 | FER ±1σ (FE) | / I=5 | effort | scored | effort incl. scoring | latency | peak | K=5 budget (it) |
|---|---|---|---|---|---|---|---|---|---|
| 2 | 3 | 0.000772 ±5% (425) | 1.74±0.12 | 97.27 | 17 | 114.3 | 7.59 | 256 | 10 |
| 2 | 3.5 | 0.000146 ±5% (400) | 2.10±0.15 | 26.14 | 3.31 | 29.44 | 5.94 | 256 | 10 |
| 2 | 4 | 1.93e-05 ±5% (355) | 2.00±0.15 | 7.44 | 0.418 | 7.859 | 5.29 | 256 | 10 |
| 2 | 4.5 | 2.18e-06 ±6% (307) | 1.96±0.16 | 3.866 | 0.0337 | 3.899 | 5.08 | 256 | 10 |
| 3 | 3 | 0.000635 ±5% (432) | 1.43±0.10 | 102.8 | 9.62 | 112.4 | 8.47 | 256 | 15 |
| 3 | 3.5 | 8.86e-05 ±5% (463) | 1.27±0.08 | 26.97 | 1.74 | 28.71 | 6.27 | 256 | 15 |
| 3 | 4 | 1.13e-05 ±6% (322) | 1.17±0.09 | 7.504 | 0.208 | 7.712 | 5.39 | 256 | 15 |
| 3 | 4.5 | 1.54e-06 ±6% (302) | 1.39±0.11 | 3.872 | 0.0156 | 3.888 | 5.11 | 256 | 15 |
| 5 | 3 | 0.000444 ±5% (418) | 1.00±0.07 | 115.1 | 4.97 | 120 | 10.3 | 256 | 25 |
| 5 | 3.5 | 6.96e-05 ±5% (436) | 1.00±0.07 | 29.26 | 0.819 | 30.08 | 6.96 | 256 | 25 |
| 5 | 4 | 9.67e-06 ±6% (313) | 1.00±0.08 | 7.845 | 0.0878 | 7.933 | 5.62 | 256 | 25 |
| 5 | 4.5 | 1.11e-06 ±6% (300) | 1.00±0.08 | 3.936 | 0.00595 | 3.942 | 5.17 | 256 | 25 |
| 8 | 3 | 0.000394 ±5% (456) | 0.89±0.06 | 135.5 | 2.99 | 138.5 | 13.1 | 256 | 40 |
| 8 | 3.5 | 5.87e-05 ±5% (370) | 0.84±0.06 | 34.01 | 0.446 | 34.45 | 8.02 | 256 | 40 |
| 8 | 4 | 7.91e-06 ±6% (306) | 0.82±0.07 | 8.749 | 0.0445 | 8.793 | 5.96 | 256 | 40 |
| 8 | 4.5 | 9.65e-07 ±6% (302) | 0.87±0.07 | 4.075 | 0.0028 | 4.078 | 5.27 | 256 | 40 |
| 10 | 3 | 0.000423 ±5% (432) | 0.95±0.07 | 151.5 | 2.44 | 154 | 15 | 256 | 50 |
| 10 | 3.5 | 6.06e-05 ±5% (386) | 0.87±0.06 | 37.51 | 0.348 | 37.86 | 8.74 | 256 | 50 |
| 10 | 4 | 7.73e-06 ±6% (321) | 0.80±0.06 | 9.436 | 0.0339 | 9.47 | 6.2 | 256 | 50 |
| 10 | 4.5 | 9.93e-07 ±6% (302) | 0.89±0.07 | 4.178 | 0.00207 | 4.18 | 5.33 | 256 | 50 |

## Findings

- I ≤ 3 is worse: FER 1.7–2.1× (I = 2) and 1.2–1.4× (I = 3) the I = 5 value. The BP-iteration effort drops only
  3–16%, and more frequent prunes raise the scoring cost (I = 2: 17 scored/frame at 3 dB vs 5), so effort incl.
  scoring is only 1–5% below I = 5. Oracle: more PRUNED losses (291 vs 163 at 3 dB) and more "alive at convergence stop"
  (the K = 5 budget is only 10 iterations).
- I = 8: FER 0.82–0.89× (each ~2σ, consistent over SNR) for +18% effort at 3 dB, +16% at 3.5, +11% at 4, +4%
  at 4.5 dB; latency +1.1 to +2.8 iterations on average. Fewer prune losses (116 vs 163 at 3 dB), more
  "frozen wrong" (BP converges to a wrong codeword that is accepted).
- I = 10: same FER as I = 8 (0.80–0.95×), more effort (+32% at 3 dB) → dominated by I = 8.
- Recommendation: keep I = 5 as headline (all existing data). I = 8 is the only alternative worth stating
  (~15% lower FER for 4–18% more effort). I ≤ 3 and I = 10 are dominated.
