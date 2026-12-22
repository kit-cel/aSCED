# ISIT round length I_round x path budget T — status

Request: `REQUEST.md` (writing agent, pasted by the author 2026-12-18). Base: beam_search 092cee2 (= share copy).

## Decoder mapping (lib channel-code-lib2 isit-ablation @06e3651, no change needed for the primary study)
- I_round = `iters_per_round`; common root/child limit (Algorithm 1) = `beam_initial_iters = 0`; fixed root R =
  `beam_initial_iters = R` (control). T = `max_iterations`, counted from the root (latency = iterations_used).
- Last round truncated: lib loop `chunk = min(round length, T - iterations_used)` (Beam_Search_Decoder.cpp ~l.1436);
  the runner records the implemented limits per (I, root, T) (`implemented_limits`: rounds, root length, last
  round length). E.g. I 8, T 155: 19 full rounds + 3; I 7, T 55: 7 full + 6.
- Immediate acceptance at root convergence (root frozen, no split) and esD5K5 (accept D <= 5 L_c, M = 64 distinct,
  K = 5 rounds after the first freeze) unchanged; K counts ROUNDS (allowance 5 I iterations).
- Fixed 25-iteration allowance after the first codeword (author: small lib change, 12-18): new lib worktree
  `stop-extra-iters`, branch feature/isit-stop-extra-iters @c8acab8 (= 06e3651 + `stop_extra_iters` A: stop once
  iterations_used >= L1 + A, L1 = latency at the end of the first-freeze round; the round that would pass L1 + A is
  truncated to the remaining allowance; exclusive with stop_extra_rounds), local, not pushed. Overlay
  build/stopit-cp313/pkg, .so md5 367ea83d6e1fd809adfc551b048a3242. Runner variant `I<I>_root<R>_A<A>`, manifest
  column lib = stopit. Verified locally: default build bit-identical to RESULTS/isit_revision/beam B256 / B256_T105
  (revision stream, 40 000 frames, all per-frame records); I5 root5 A25 == I5 root5 K5 per frame (T 155 and 55);
  I8 root5 A25: the runner asserts latency <= L1 + 25 on every frame (passed).

## Runner `sweeps/isit_iround_run.py` (verified locally 12-18)
- One decode at T_max, shorter budgets by exact replay (re-decode only frames whose T_max latency > T'), first batch of
  every task decoded explicitly at every T' and asserted equal per frame (decision, conv, oracle class, effort,
  scored, latency, peak, splits, rounds, prunes, cause, paths at end, prune steps).
- Smoke (scratch, 3.0 dB): replay == explicit for I 8 (T 130/105/80/55, last rounds 2/1/0/7), I 7 root 5 (partial
  rounds), I 5; I5 root c == I5 root 5 (identical). Baseline reproduction on the revision stream (role 5, batches
  0-1, 40 000 frames): T 155 and T 105 bit-identical to RESULTS/isit_revision/beam B256 / B256_T105 (errors 16/16,
  effort 4 577 101, all per-frame records).
- Streams: new roles iround_search 6 / iround_valid 7 / iround_test 8 (MASTER_SEED 20261215), paired across variants.
- Per frame: termination cause (root exit / accept / M distinct / K rounds / no path left / budget), paths active at
  the budget, wrong root outputs, prunes, per-step candidates, effort BP-only and + 1 unit per S1 evaluation,
  latency, peak; error gids for paired McNemar.

## Pilot — SUBMITTED 12-18, job 617764 [1-12]
`sweeps/isit_iround_pilot_manifest.csv` (12 tasks), `sweeps/isit_iround_array.sbatch`:
I in {4,5,6,7,8,10}, root common, K 5, T {155,130,105,80,55} (incl. the 5,105 control), 3.0 dB 2e6 frames
(~880 FE baseline), 4.0 dB 8e7 frames (~800 FE). Estimate <= 70 core-h (measured baseline cost x effort factor x
1.15; local smoke suggests less).
    sbatch --array=1-12 sweeps/isit_iround_array.sbatch sweeps/isit_iround_pilot_manifest.csv

### Pilot results (12-19, job 617764 complete; search stream; ratios vs (I 5, T 155) on the same frames)
Baseline: 3.0 dB 908 FE / 2e6 (effort incl. scoring 120.96), 4.0 dB 743 FE / 8e7 (7.93). T = 155:

| I | FER 3 dB | FER 4 dB | effort 3 dB | effort 4 dB | wrong roots 3 / 4 dB |
|---|---|---|---|---|---|
| 4 | 1.112 | 1.062 | 1.053 | 1.118 | 1 / 1 |
| 5 | 1 | 1 | 1 | 1 | 1 / 5 |
| 6 | 0.965 | 0.996 | 0.974 | 0.933 | 3 / 27 |
| 7 | 0.961 | 1.026 | 0.946 | 0.882 | 12 / 69 |
| 8 | 0.992 | 1.079 | 0.921 | 0.841 | 24 / 134 |
| 10 | 0.887 (z −3.7) | 1.133 (z +3.4) | 0.895 | 0.788 | 59 / 260 |

T: 105 lossless for I ≤ 7 (I 5: T 80 +0.8 %, T 55 +32 % / +20 %); I 10 needs T ≥ 130. Explicit verification passed in
every task. Actual cost 105 core-h (4.0 dB per-frame cost was 2.6× the estimate).
**Author decision 12-19: I_round = 5 stays** (matched 5-it. gate with the aSCED references; I 6/7 FER-neutral, only
5–12 % effort saving, more wrong roots, would require rerunning every curve).

## Controls — SUBMITTED 12-19, job 617997 [1-10] (lib stopit)
`sweeps/isit_iround_controls_manifest.csv` (`python3 sweeps/isit_iround_generate_manifest.py controls`), same stream /
frames / SNRs as the pilot (paired with its baseline), T {155,130,105,80}: I7/I8/I10 with root fixed at 5 (K 5);
fixed 25-it. allowance (A 25) for I 5 (sanity: = K 5 at I 5) and I 10 root 5. Est. ~90 core-h. Local smoke of
I10_root5_A25 ok (root exits 0.60 = baseline). sbatch gained an optional lib argument:
    sbatch --array=1-10 sweeps/isit_iround_array.sbatch sweeps/isit_iround_controls_manifest.csv stopit

## 8-it-gated aSCED refresh — SUBMITTED 12-18, job 617765 [1-13] — complete 12-19, folded in (`fig5g_asced{48,384}g8f.dat`)
`sweeps/isit_gasced8_manifest.csv` (13 tasks), `sweeps/isit_gasced8_array.sbatch`: runner isit_gasced5_run.py with
--gate-it 8 (BP stops at 8, members <= 32, fixed counter), aSCED-48 300 FE, aSCED-384 200 FE, 2.0-4.5 dB, seeds
20261219xx -> RESULTS/isit_revision/gasced8/. Estimate ~5 + ~45 core-h. Local smoke 3.0 dB: p_gate 0.106 (old 8-it
run 0.112), effort 149 (old counting 162). Decisions equal the old 8-it runs frame by frame (old: BP to 32, ensemble
iff not converged within 8) -> FERs should agree within sampling error.
    sbatch --array=1-13 sweeps/isit_gasced8_array.sbatch sweeps/isit_gasced8_manifest.csv

Note: the runner was extended (A variants, lib column) right after the pilot submission; the change is backward
compatible for K variants on lib abl (re-smoked), each result records its script md5 in provenance.

## Next (after the pilot)
Refine T for promising I + baseline; controls for the strongest alternative and the baseline (fixed root 5 vs common;
K 5 vs fixed 25-it allowance); validation stream at 3.0/3.5/4.0/4.5 dB + effort at 2.0/2.5; frozen setting on
CCSDS (128,64)/(256,128) at grid points bracketing 1e-3 / 1e-4 (runner supports the CCSDS codes via the
transfer-study rows); final test-stream curves 300 FE (>= 200) only if settings change.

## Decision 12-19: study moves to the journal extension (handoff J4)
ISIT keeps I_round = 5, T = 155 (no curve changes). Controls 617997 (complete 12-19): at 3 dB, 5-it. root + child rounds 7 / 8 / 10
(T 155) = FER 0.94 / 0.90 / 0.83 (z −2.1 / −3.5 / −6.0) at effort 1.10 / 1.15 / 1.27, wrong roots 1 (= baseline);
child 10 needs T ≥ 130 (T 105: 0.93, T 80: 1.80). A 25 at I 5 = bit-identical to K 5 (3 and 4 dB); A 25 at I 10
root 5: FER 1.09 / 1.27 (3 / 4 dB) at effort 0.42 / 0.75 (stops after 2.5 rounds). Not planned for ISIT: validation stream, 2.0/2.5 dB effort, CCSDS transfer, final curves.

### Controls at 4 dB (617997 tasks 6–8, complete; recorded 12-22)
Paired with the baseline I5_rootc_K5 (same 8e7 frames, 743 FE at T 155); z = (only-variant − only-baseline errors) /
sqrt(sum); effort = BP + scoring (effort_incl), as at 3 dB.

| Child rounds (root 5, K 5) | FER 3 dB | z | Effort 3 dB | FER 4 dB | z | Effort 4 dB | Wrong roots 4 dB |
|---|---|---|---|---|---|---|---|
| 7  | 0.94 | −2.1 | 1.10 | 0.94 | −1.9 | 1.07 | 5 (= baseline) |
| 8  | 0.90 | −3.5 | 1.15 | 0.87 | −3.9 | 1.10 | 5 |
| 10 | 0.83 | −6.0 | 1.27 | 0.85 | −4.6 | 1.19 | 5 |

T dependence at 4 dB (FER ratio, T 155 / 130 / 105 / 80): child 7 0.94 / 0.94 / 0.94 / 0.98; child 8 0.87 / 0.88 /
0.88 / 0.99; child 10 0.85 / 0.86 / 0.90 / 1.35. A 25 at I 10 root 5: 1.27 / 1.28 / 1.29 / 1.61 at effort 0.75.

Reading: the gain of longer child rounds holds at 4 dB with no extra wrong roots, so the pilot's 4 dB loss at a
common I 10 came from the longer root (260 wrong roots vs 5). Child 10 needs T ≥ 130; child 7/8 hold down to T 105.
Journal candidate (J4): root 5 + child rounds 8–10 at T 155, to be checked on the validation stream and CCSDS.
