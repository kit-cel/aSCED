# split_stats: how many splits does the headline beam do? (ISIT Q1)

Decoder = headline (S1 prune score bethe_msg + 2 pm_ch, W 64, W0 128 uncapped = B 256, after_chunk, max_unsat,
5 it/chunk, T 1000, esD5K5). Lib channel-code-lib2 feature/beam-cap @2961076 (.venv-cap). Full tables: `tables.md`,
numbers: `summary.json` (`python3 sweeps/splitstats_collect.py`, any venv with numpy).

## Sources and exactness
- **[CAP] exact counters** (RESULTS/beam_cap rows 0009-0012 5G, 0005-0008 W0 64, 0031-0039 CCSDS; 2.3e4-6.8e9 frames):
  `oracle.trials_with_round0` = frames that split; `oracle.round_reached[succ]+[err]` = exact histogram of R
  (# rounds after the root chunk, one round record per round); `oracle.all_splits_by_vn_type` = total # split
  operations; latency = 5 (1 + R) frame by frame (checked: reproduces `average_beam_search_latency` of all 39 rows
  to 1e-12), so the latency distribution is exact too.
- **[SS] exact per-frame histograms** on fresh frames (`sweeps/splitstats_run.py`, job 598253 tasks 1-3, seed 20261208,
  decode_batch return_info: effort, latency, split_vn_types, peak_active_paths), 5G 1e6-2e7 / CCSDS 2e5-2e7 frames
  per point. Percentiles of the per-frame # split operations, effort and peak come only from here (sample).
- **[BAX]** RESULTS/beam_asced_cross raw (1e6-7.3e8 frames, every split frame's effort/latency): cross-check of the
  [SS] effort/latency percentiles - they agree (e.g. 4.5 dB effort p99.9 2204 vs 2209).
- Percentile = smallest v with P(X <= v) >= q. "Split frame" = the root BP-5 did not converge.
- Rounds vs splits: every unfrozen path splits every round, so every path has depth = # rounds so far; a round splits
  (# active paths) VNs. On CCSDS128 rounds > 128 split nothing (all VNs clamped) but still run a chunk.

## 5G NR BG2 Zc 11 (n 154), headline W0 128

| Eb/N0 | frac. split [CAP] | rounds/frame mean: all / split | rounds (split frames) p50/p90/p99/p99.9/max [CAP] | split ops/frame mean: all / split frame [CAP] | split ops (split frames) p50/p90/p99/p99.9/max [SS] | effort mean all [CAP] / split frames [SS] | effort (split frames) p50/p90/p99/p99.9/max [SS] | latency (split) p50/p90/p99/p99.9/max [CAP] |
|---|---|---|---|---|---|---|---|---|
| 3.0 | 0.399 | 1.06 / 2.66 | 1/7/11/14/24 | 11.2 / 28.0 | 1/93/443/639/1535 | 115 / 286 | 12/931/4428/6390/15347 | 10/40/60/75/125 |
| 3.5 | 0.216 | 0.392 / 1.82 | 1/6/8/12/31 | 2.58 / 12.0 | 1/32/224/510/1471 | 29.3 / 120 | 12/321/2245/5099/14703 | 10/35/45/65/160 |
| 4.0 | 0.092 | 0.123 / 1.34 | 1/1/7/10/27 | 0.435 / 4.7 | 1/1/96/376/1279 | 7.85 / 49.2 | 11/14/959/3760/12786 | 10/10/40/55/140 |
| 4.5 | 0.031 | 0.034 / 1.12 | 1/1/6/8/19 | 0.062 / 2.0 | 1/1/32/221/703 | 3.94 / 22.0 | 11/13/322/2204/7031 | 10/10/35/45/100 |

- Over ALL frames the median is 0 rounds (latency 5) at every SNR; p99 / p99.9 rounds = 9/13, 6/10, 1/7, 1/2.
- 5G never ended without a codeword in 2.8e7 [SS] frames (FE are all wrong codewords); max observed rounds over all
  [CAP]+[SS]+[BAX] frames = 31 (latency 160), max effort 15347 (3.0 dB), peak 256 paths (= 2 W0) on p99.9 split frames.
- W0 64 (B 128, rows 0005-0008): identical rounds/latency distributions, split ops 10.1/2.37/0.41/0.061 per frame.

## CCSDS (headline W0 128): see tables.md. Unlike 5G, frames with no codeword run to the budget
CCSDS(128,64) 3.0-5.0 dB: split fraction 0.24-0.0011, rounds/split frame 6.5/3.6/2.3/1.6/1.3, split ops per split
frame 193/77/31/12/4.4 [CAP]; p99 of split-frame effort 102075/7031/5092/3043/808 [SS]. CCSDS(256,128) 2.5-4.0 dB:
split ops per split frame 472/119/33/12. No-codeword frames [SS] (CCSDS128: 0.26% at 3 dB ... 12 in 1e7 at 4.5 dB, 0 at 5 dB;
CCSDS256: 1.5% at 2.5 dB ... 7 in 1e7 at 4 dB)
hit the hard bound exactly (latency 1000, effort 102075 / 124795, split ops 7935 / 12479).

## Hard worst case (decoder parameters; `hard_bound()` in the collector) vs observed max
Every path survives, nothing freezes, 200 chunks: chunk k runs 2^(k-1) paths up to 256 (k = 9), then 128 per chunk
(after the prune to 64 + split); splits stop once all n VNs are clamped (depth = rounds).

| code | latency | rounds | split ops | effort (BP it.) | peak | observed max (split ops / effort / latency) |
|---|---|---|---|---|---|---|
| 5G (n 154) | 1000 | 199 (154 with splits) | 9599 | 110395 | 256 | 1535 / 15347 / 160 (never reached the budget) |
| CCSDS128 | 1000 | 199 (128 with splits) | 7935 | 102075 | 256 | = bound (no-codeword frames) |
| CCSDS256 | 1000 | 199 | 12479 | 124795 | 256 | = bound (no-codeword frames) |
