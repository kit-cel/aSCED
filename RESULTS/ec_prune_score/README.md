# EC with a pruned exploration ranked by the S1 prune score

Question: does explore-then-complete (EC) improve with the S1 prune score (beam study §4.4)?

## Where EC ranks / prunes (lib code, feature/prune-score-qbeam @b673d77 = reference behaviour)

`Beam_Search_Decoder::decode_explore_complete()` / `ec_explore_round()` / `ec_complete_leaf()`:
1. Initial BP (32 it) on the root; converged -> registered; explored further only if the gate fires
   (iterations > 8), from a fresh channel root.
2. Exploration, R rounds: every path runs `iters_per_round` (5) BP, newly converged codewords are registered
   (path kept), then **every path is split** (split_policy max_unsat, k = 1). **No ranking, no pruning, no beam
   width** (`beam_width`, `prune_timing`, `prune_score*` play no role; the lib even rejects `prune_timing
   after_chunk` and `first_prune_width` in EC). 2^R = 256 leaves at R8.
3. Completion: **every** leaf is completed (settle 10 it, geometric decimation, normal_only, degree-norm alpha 0.5
   extrinsic); no ordering/selection of leaves.
4. Output: registered codeword with min channel discrepancy D (ML among the found codewords); `score_policy`
   (channel_llr) only ranks leaves' forced hard decisions if nothing was found (failure output, FER-irrelevant).
   Retries (doubling, up to 2) only when no candidate at all.
So `prune_score` was not applied anywhere in EC; the only point where a path ranking could act is "which explored
paths are kept / enter completion" -- which is exactly an exploration prune before the split (the last round's
prune decides the completion set). The output selection (min D) is already ML among found codewords.

The `max_unsat` split rule is part of the best EC: `RESULTS/ec_split` 0007-0009 `split_policy = max_unsat`,
`split_mask none` (recorded in result.json `split_options` and the lib's `ec_config_split`).

## Lib change (channel-code-lib2 `feature/ec-prune-score` @d19b0b0, local, not pushed; venv `.venv-ecps`)

Off `feature/prune-score-qbeam` @b673d77 (no merge needed: the gate `ec_initial_gate iterations` is already there;
`feature/ec-initial-gate-or` only adds gate2 + diagnostics). New `Beam_Search_config.ec_explore_width` W_e
(0 = off = unpruned): each exploration round (not retries) with > W_e paths keeps the W_e best after its BP chunk +
registration and before its split (= beam `after_chunk` timing, same nth_element compaction), ranked by
`prune_score` (S1 = linear {bethe_msg 1, pm_ch 2}, stages all) or, without it, a fresh `score_policy` score.
<= 2·W_e leaves enter completion. Oracle: consistent lineage pruned before the oracle codeword is found -> `PRUNED`.
Documented in the worktree's BEAM_OPTIONS.md §4.

**Bit identity at defaults** (`sweeps/ecps_equiv.py`, job 595434, decode_batch: codewords, converged flag, oracle
outcome, per-frame effort and latency): best EC config at 3.0 / 3.5 / 4.0 dB x 8000 frames (24k) + S1 beam
(W 64, W0 128, esD5K5) 8000 frames: `.venv-ecps` == `.venv-qb` (b673d77) ALL IDENTICAL; EC part also identical to
`.venv-bsr` (5bfd6e1, the build of the ec_split reference rows). Also checked: W_e = 128 at R8 (no round has > 128
paths) is identical to the unpruned reference (1500 frames, 3.0 dB). (Only 8 FE in the 24k frames: FER identity is
trivial; the per-frame identity is the real check.)

## FER runs (job 595437, `sweeps/ecps_array.sbatch`, manifest `sweeps/generate_ecps_manifest.py`, runner
`sweeps/ecps_task_runner.py`, table `python3 sweeps/ecps_collect.py`)

Base = best EC (ec_split 0007-0009 config). Variants: **R10_W128_S1** = R10, exploration pruned to 128 by S1
(rounds 9-10) -> 256 leaves (same completion set size as the reference, two levels deeper); **R8_W32_S1** = R8 pruned
to 32 by S1 (rounds 7-8) -> 64 leaves; **R8_W32_acu** = same pruned by `score_policy unsat_checks` (control; this
also changes the failure-output ranking, FER-irrelevant). Reference 3.5-4.5 dB = ec_split 0007-0009 (not rerun);
3.0 dB reference = row 0001 (new, same config). OSD-4 = RESULTS/osd4_5g. 301-457 FE per point, target 300, cap 1e10
never binding. ±1σ Poisson on both FE counts. Classes (oracle): wrong decimation clamp on the consistent leaf /
initial BP converged wrong and accepted / ML / consistent lineage pruned (+ other).

| variant | Eb/N0 | FER (FE) | × ref | × OSD-4 | effort (× ref) | latency (× ref) | decim-wrong / init-BP-wrong / ML / pruned | wall h |
|---|---|---|---|---|---|---|---|---|
| ref EC R8 unpruned | 3.0 | 0.000396 (457) | 1 | 1.76±0.13 | 1668.9 | 16.85 | 251 / 6 / 196 / 0 (+4) | 0.41 |
| ref EC R8 unpruned | 3.5 | 5.18e-05 (336) | 1 | 1.81±0.14 | 557.2 | 8.39 | 160 / 25 / 150 / 0 (+1) | 0.86 |
| ref EC R8 unpruned | 4.0 | 5.65e-06 (308) | 1 | 1.91±0.15 | 140.0 | 4.90 | 91 / 60 / 156 / 0 (+1) | 1.77 |
| ref EC R8 unpruned | 4.5 | 6.31e-07 (302) | 1 | 1.76±0.14 | 28.1 | 3.64 | 37 / 116 / 149 / 0 | 1.62 |
| R10_W128_S1 | 3.0 | 0.000336 (425) | 0.85±0.06 | 1.50±0.11 | 1938.4 (1.16) | 17.86 (1.06) | 81 / 3 / 272 / 68 (+1) | 0.66 |
| R10_W128_S1 | 3.5 | 4.01e-05 (382) | 0.77±0.06 | 1.40±0.11 | 649.1 (1.16) | 8.75 (1.04) | 53 / 29 / 217 / 80 (+3) | 1.54 |
| R10_W128_S1 | 4.0 | 4.62e-06 (310) | 0.82±0.07 | 1.56±0.13 | 162.2 (1.16) | 4.99 (1.02) | 19 / 68 / 186 / 37 | 2.82 |
| R10_W128_S1 | 4.5 | 6.51e-07 (303) | 1.03±0.08 | 1.82±0.15 | 32.2 (1.15) | 3.66 (1.00) | 7 / 145 / 143 / 8 | 3.78 |
| R8_W32_S1 | 3.0 | 0.0007 (396) | 1.77±0.12 | 3.12±0.24 | 491.1 (0.29) | 16.91 (1.00) | 95 / 2 / 127 / 171 (+1) | 0.08 |
| R8_W32_S1 | 3.5 | 7.84e-05 (457) | 1.52±0.11 | 2.75±0.20 | 162.7 (0.29) | 8.38 (1.00) | 62 / 14 / 130 / 249 (+2) | 0.33 |
| R8_W32_S1 | 4.0 | 1.03e-05 (326) | 1.83±0.15 | 3.50±0.28 | 42.0 (0.30) | 4.90 (1.00) | 56 / 39 / 95 / 135 (+1) | 0.45 |
| R8_W32_S1 | 4.5 | 1.06e-06 (302) | 1.67±0.14 | 2.95±0.24 | 10.2 (0.36) | 3.64 (1.00) | 40 / 75 / 104 / 83 | 0.92 |
| R8_W32_acu | 3.0 | 0.00126 (424) | 3.19±0.21 | 5.61±0.42 | 464.6 (0.28) | 16.83 (1.00) | 37 / 1 / 63 / 323 | 0.04 |
| R8_W32_acu | 3.5 | 0.000195 (434) | 3.76±0.27 | 6.82±0.51 | 154.2 (0.28) | 8.39 (1.00) | 23 / 6 / 47 / 356 (+2) | 0.08 |
| R8_W32_acu | 4.0 | 2.33e-05 (305) | 4.12±0.33 | 7.87±0.64 | 39.6 (0.28) | 4.90 (1.00) | 22 / 17 / 31 / 235 | 0.13 |
| R8_W32_acu | 4.5 | 2.59e-06 (301) | 4.11±0.34 | 7.25±0.59 | 9.6 (0.34) | 3.64 (1.00) | 17 / 31 / 43 / 210 | 0.29 |

Non-ML error rate (FER × non-ML share):
R10_W128_S1 / ref = 0.53 / 0.60 / 0.66 / 1.08 at 3.0 / 3.5 / 4.0 / 4.5 dB (ML-error rate 1.27 / 0.99 / 0.97 / 0.99×; the 3.0 dB excess = more competing codewords found by the deeper search, classified ML). The R10 gain removes most wrong-decimation
errors (251 -> 81, 160 -> 53, 91 -> 19, 37 -> 7) at the price of some pruned-consistent-leaf errors; at 4.5 dB the
residual is dominated by accepted wrong initial-BP codewords (gate class, untouched by pruning) and ML errors.

## Conclusion

- **Deeper exploration, same leaf budget (R10 W128 S1)**: FER 0.85 / 0.77 / 0.82 / 1.03× the reference EC at
  1.15-1.16× effort, ≈ same latency; EC moves from 1.8-1.9× to 1.40-1.56× OSD-4 at 3.0-4.0 dB (no gain at 4.5 dB,
  where the remaining non-ML errors are the gate class).
- **Smaller exploration (R8 W32 S1)**: 0.29-0.36× effort but 1.5-1.8× FER: S1 does not buy EC's effort for free
  (the decimation of the leaves is the work; cutting leaves loses the correct one: "pruned" 135-249 FE).
- **S1 vs the old score (W32)**: S1 / acu FER = 0.56 / 0.40 / 0.44 / 0.41 at the same effort: S1 is a much better
  EC exploration ranking than unsat_checks (pruned-consistent-leaf errors 2.0-2.5× fewer).
