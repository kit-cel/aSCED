# Task 2 — BSD with completion on CCSDS (128,64)

Sec. IV-C revision, Task 2 ("simple BSD with completion", journal priority). Study date 2026-12-31. Brief:
`docs/isit/sec4c_ccsds128/TASK.md`, shared plan: `docs/isit/sec4c_ccsds128/PLAN.md` §3. Progress log: `STATUS.md`
(this folder). **The recommendations in §11 are mine; the author has not approved them.**

## 0. Answers in brief

| question | answer (TEST frames, paired with the published curves) |
|---|---|
| Variant A (completion on failure) | **Recovers nothing.** When BSD with T = 155 ends without a codeword, the transmitted codeword lies on none of the live paths in every such frame (oracle cons_in = 0 on all 670 / 482 screened B256 / B1024 failures). Completion cannot reach it. Matched budget (T 105 / 115 + completion): ≤ 3 frames fixed per point. |
| Variant B (completion after R rounds), selected | **R = 10, K = 16 uniform hard-decimation steps of one ordinary 5-it. BP round each, no settle.** At B = 1024 completion therefore starts just before the first prune, with all 2^10 = 1024 leaves. |
| Gain, B = 1024 | +0.137 / +0.158 / +0.162 dB over BSD-256 at FER 1e-2 / 1e-3 / 1e-4; +0.085 / +0.084 / +0.082 over BSD-1024; **+0.045 / +0.037 / +0.038 over BSD-2048** (all paired 95 % CIs > 0). |
| Share of the EC gain retained | **93 % / 87 % / 86 %** (CIs 81–108 / 77–98 / 77–95 %). Gap to EC 0.010 / 0.024 / 0.027 dB; EC is significantly better at 1e-3 and 1e-4 (paired CI). |
| Gain, B = 256 | Small: +0.008 / +0.013 / +0.020 dB (R 10, K 16) or +0.019 / +0.028 / +0.029 dB (best B256: R 12, K 18) over BSD-256, i.e. 6–16 % of the EC gain. Both are **below retuned BSD-256**, except R 12 at 1e-4, which ties it (−0.008 dB, n.s.). |
| No-codeword failures recovered (B1024 vs BSD-1024) | 429/1039, 262/588, 250/443, 300/504, 371/527 (41–70 %) at 2.0–4.0 dB. In exchange, 95–159 frames per point that BSD-1024 decodes are lost, because completion stops BSD before its later rounds. Net FE change −26 % to −39 %. |
| NN-MBS gap | B1024 + completion −0.125 / −0.067 dB at 1e-2 / 1e-3 (EC −0.116 / −0.043, BSD-2048 −0.171 / −0.104). It closes 27–36 % of BSD-2048's gap to NN-MBS with **half the concurrent decoders** (1024 vs 2048; same peak as EC), but it does **not reach NN-MBS**. The MBS decoder count is not in the repository, so the comparison is only against our own decoders. vs BP-MBS: −0.037 / +0.033 dB. |
| Extra effort (B1024 vs BSD-1024) | mean BP it./frame ×2.30 / 2.02 / 1.65 / 1.43 / 1.26 at 2.0 / 2.5 / 3.0 / 3.5 / 4.0 dB. That is ×1.54 / 1.35 / 1.13 / 1.02 / 0.97 of BSD-2048 and ×0.75 / 0.56 / 0.33 / 0.19 / 0.11 of EC. B256: ±1 %. |
| Worst-case latency | **125 BP it. (≤ 5(R+1) + 5(K−1) = 130)** against 155 for BSD and 242 for EC. Completion lowers the worst case, because frames still without a codeword after round 11 stop there instead of running to round 31. Mean latency changes by less than 1 it. Peak = B. |
| T = 155 matched budget | Every selected configuration has a worst case ≤ 130 ≤ 155 at T = 155, so each is its own matched-budget version and no separate run was needed. Every screened Variant B configuration designed for the budget (R ≤ 20, completion ≤ 155 − 5(R+1)) stayed ≤ 155; only the deliberately unconstrained headroom points reached 205–230. |
| Two sentences? | Yes (§2). |
| vs retuned BSD-2048 (Task 1, added after Task 1 finished) | **About equal, slightly behind.** On the common TEST frames: −0.011 / −0.026 / −0.018 dB at 1e-2 / 1e-3 / 1e-4 vs retuned BSD-2048 (W 64; CIs exclude 0 at 1e-3 / 1e-4); −0.32 / −0.26 / −0.26 dB vs the W-study pick (W 1024). Note that BSD-1024 + completion uses the 5G parameters (§8 T8). |

## 1. The algorithm, exactly

Base: Algorithm 1 of the manuscript as implemented in `Beam_Search_Decoder` beam mode (06e3651), with the 5G
parameters on CCSDS (128,64): NMSA 0.75, root = first 5-it. chunk (the NMSA-5 gate), I_round = 5, inherited BP
messages (warm start), max-unsat split with finite ±30 priors, S2 = bethe_msg + α·pm_ch with α = 2 (S1 = S2 at every
prune), after-chunk prune timing, prune to W0 at the first prune and to W = 64 afterwards (B = 2·W0), stop rule
D ≤ 5·L_c, 64 distinct codewords or 5 rounds after the first freeze, T = 155.

**Variant B (selected), added after the stop test of loop round R + 1** (round 1 = root chunk, so R splitting
rounds have happened):

1. *Trigger.* No path has converged yet (no frozen path). If a codeword has been found, nothing changes: BSD
   continues exactly as before, and every such frame decodes as ordinary BSD. In all 190 screened and validated config-points the
   frame-error indicator of every non-triggered frame equals ordinary BSD's.
2. *Which paths.* All live paths after that round's chunk and its after-chunk rescoring, **before** the deferred
   prune of the round. The S2 prune is not applied first: the option was screened (`*_p` configs) and was always
   worse, because it removes the transmitted path (B1024 R 10: ratio 1.27 / 1.26 with the prune vs 0.85 / 0.80
   without). With W0 = B/2 the first prune happens after round log2(B) + 1, so the completing set is the 2^R
   unpruned leaves while 2^R ≤ B (B1024, R 10: 1024 paths), and otherwise the 2W = 128 children of the last prune
   (B256, R 10 / 12: 128 paths). The number of completing paths never exceeds B.
3. *BP state.* Each path continues from its current state: messages, iteration counter and its R soft ±30
   split priors are kept. There is no restart from the channel. The per-path BP cap is raised by the completion
   maximum, and the pool resets it at the next acquisition.
4. *Completion of one path* (the existing `ec_complete_leaf`, unchanged). U0 = the eligible VNs not yet split
   (128 − R). There are K steps; each one
   - hard-fixes (`BP_Decoder::freeze_vn`) the ⌈U0/K⌉ unassigned VNs with the largest |LLR_total| to their current
     hard decision;
   - checks the forced hard decision (current hard decision with the fixed bits; stop with this codeword if it
     satisfies H);
   - runs one ordinary 5-it. BP chunk unless every VN is now fixed (stop if BP converged).
   The path ends with a codeword or when all bits are fixed. Split priors stay soft; decimated bits are hard.
   Paths are completed independently. Settle = 0: at trigger time every path has just run its round-(R+1) chunk
   after its last split.
5. *Output.* The minimum-discrepancy codeword (D = Σ|L_ch| over positions that disagree with the channel hard
   decision) among the codewords found by completion. Beam codewords cannot exist here, because the trigger
   requires that none has been found. If completion finds none, the output is BSD's own fallback at that moment:
   the hard decision of the live path with the best prune score. BSD stops after completion. There are no
   retries, no extra splitting rounds and no acceptance test.
6. *Accounting.* Effort = BSD effort up to the trigger + the completion iterations summed over all paths (ordinary
   BP iterations; scoring is not counted, as for every decoder here). Latency = 5(R+1) + the longest completion of
   any path ≤ 5(R+1) + 5(⌈U0/⌈U0/K⌉⌉ − 1) (R 10, K 16: 55 + 70 = 125). Peak = number of completing paths ≤ B.

**Variant A** ("on failure") is the same code triggered when the iteration budget is exhausted (`iterations_used ≥ T`)
with no frozen path. It completes the live paths, which are the 2W = 128 unpruned children of the last round.

## 2. Two-sentence description

> *BSD with completion runs Algorithm 1 unchanged for R splitting rounds. If no path has produced a codeword by
> then, it does not prune: from its current BP state, each surviving path repeatedly hard-fixes its ⌈U₀/K⌉ most
> reliable undecided bits and runs one ordinary BP round, until a codeword appears or all bits are fixed. The
> decoder outputs the closest codeword found, so latency is at most 5(R+K) iterations and at most B decoders run at once.*

(With R = 10 and K = 16: worst case 125 BP iterations ≤ T = 155, peak B.)

## 3. Implementation (channel-code-lib2)

- Branch `feature/bsd-completion` (local, not pushed), worktree `/home/pj9034/channel-code-lib2/.claude/worktrees/bsd-completion`,
  **commit f6c73a986b8fbc1977aa0426d0b5ed6c4360c5ad** on base 06e3651 (`feature/isit-transfer-noms`, the EC / BSD-1024 /
  BSD-2048 library). Build `build/bsdc-cp313` (Release, flags identical to `noms-cp313`), overlay package
  `build/bsdc-cp313/pkg/channel_code_lib2`, **.so md5 51dac651f10bca673600d9307db34f89**. Every study run checks md5,
  path, HEAD and a clean tracked tree (`sweeps/sec4c_bsdc_common.check_lib("bsdc")`).
- Diff vs 06e3651: 6 files, +406 / −1.
  - `Beam_Search_Decoder.h`: `Beam_Search_config.bsd_completion` ("off" | "on_failure" | "after_rounds"),
    `bsd_completion_rounds` (R), `bsd_completion_prune` (S2 prune first; default false); per-trial counters.
  - `Beam_Search_Decoder.cpp`: validation in `init()` (beam mode only, not with EC or keep-alive); the per-path
    completion cap = settle + max steps × decim. it.; the trigger in `decode()` after the after-chunk rescoring and
    before the budget check; the harvest branch (min-D candidate, else BSD fallback); `bsd_complete_paths()` reusing
    `ec_complete_leaf()` and the `ec_*` decimation knobs (settle, schedule, chunks, decim. it., hard/soft, policy).
  - `Simulation_Env.{h,cpp}`, `bindings.cpp`: `decode_batch` returns `info["bsd_completion"]` (N × 9: triggered,
    round, paths, pruned, codewords found, completion effort, completion latency, transmitted-consistent completing
    paths (oracle), output source 0 beam / 1 completion / 2 fallback).
  - `tests/test_beam_search_decoder.cpp`: 2 new test cases `[bsd_completion]`: off is bit-identical to the old
    golden checksum with the completion knobs set; defaults; validation errors; trigger, untouched trajectory,
    accounting, min-D and fallback over modes × prune × oracle. All suites pass (beam search 4,206,952 assertions /
    69 cases; BP offset and degree-1 suites unchanged).

## 4. Bit-identity proof (default off vs 06e3651)

`sweeps/sec4c_bsdc_bitid.py`, result `RESULTS/sec4c_bsdc/bitid/bitid.json`. BSD-256 and BSD-1024 (5G parameters)
were decoded on TEST batch 0 (20,000 frames) at 2.5 / 3.0 / 3.5 dB, once with the base overlay (06e3651, md5
26032045…) and once with the bsdc overlay in mode off. Every frame and field is **bit-identical** (decoded word,
converged flag, oracle outcome, effort, latency, 5 scored-candidate counters, peak, split counts) at all 6 points,
which is 120,000 frame decodes (FE 366 / 318, 72 / 59, 9 / 6). Mode off with all completion knobs set to EC's
values is also identical, with idle completion counters. The base dump also matches the published per-frame data
(jobs 620252 / 620686) on every stored field and on the trivial-frame histograms.

## 5. Setup, reproducibility, cost

- Scripts (all new, `sweeps/`): `sec4c_bsdc_common.py` (libs, roles bsdc_screen = 11 / bsdc_valid = 12 registered
  in-process, config builder = `isit_ec128_bigB_run.config_wide` logic + completion fields, readback assertions),
  `sec4c_bsdc_configs.csv` (91 named configs), `sec4c_bsdc_run.py` (one config × SNR per task, per-frame npz of
  non-trivial frames + shard json totals), `sec4c_bsdc_make_manifests.py`, `sec4c_bsdc_array.sbatch`,
  `sec4c_bsdc_screen_report.py`, `sec4c_bsdc_test_report.py`, `sec4c_bsdc_summary.py`, `sec4c_bsdc_figure.py`,
  `sec4c_bsdc_bitid.py`. Python `.venv-isit/bin/python`, PYTHONPATH = the bsdc overlay, never `uv run`.
- Config names: `B<B>_<mode><R>_s<settle>[_<sched>][_di<it>][_soft][_p]`, e.g. `B1024_B10_s0_u16` = B 1024, Variant B,
  R 10, settle 0, uniform 16 steps, 5 it., hard, no prune. `g2x1.5` = EC's geometric schedule (2, 3, 5, 7, …), A = on failure.
  Readback of the selected config (every point): alpha 2, ms_scale 0.75, accept 5·L_c, T 155, W 64, W0 512, I 5,
  after_chunk, max_unsat, clamp 30, 64 distinct, K 5, bsd_completion after_rounds, rounds 10, prune false, settle 0,
  uniform, chunks 16, decim. it. 5, hard, max_abs_llr, degree alpha 0.
- Frames: screening role bsdc_screen (3.0 dB batches 0–5 = 120k, 3.5 dB batches 0–39 = 800k), validation role
  bsdc_valid (same ranges, independent), TEST role test, batch 20,000, the paired batches of
  `sweeps/isit_ec128_bigB_batches.json`; llr_sha1 of every TEST batch asserted equal to the reference runs.
- Jobs (Slurm, partition all, 32 cpus/task, ≤ 30 concurrent): screening 622957 (102 tasks, 87.0 core-h), 623075
  (48, 45.7), 623123 (30, 29.7); validation 623183 (20, 21.3); TEST 623203 (39, 63.6). **Total 247.3 core-h**
  (sacct CPUTimeRAW; all tasks COMPLETED), plus ≈ 0.5 core-h of local pilots / bit-identity runs.
- Reproduce: `.venv-isit/bin/python sweeps/sec4c_bsdc_make_manifests.py --stage test --configs B1024_B10_s0_u16,B256_B10_s0_u16,B256_B12_s0_u18`,
  `sbatch --array=1-39%30 sweeps/sec4c_bsdc_array.sbatch sweeps/sec4c_bsdc_test_manifest.csv RESULTS/sec4c_bsdc/test`,
  then `sec4c_bsdc_test_report.py`, `sec4c_bsdc_summary.py`, `sec4c_bsdc_figure.py` (all with `.venv-isit/bin/python`).

## 6. Screening (3.0 / 3.5 dB, role bsdc_screen)

Ratio = FE / FE of ordinary BSD of the same B on the same frames. Fixed / broken = frames BSD fails and the variant
decodes / the reverse. Full tables (91 configs): `screening_tables.md`; source `RESULTS/sec4c_bsdc/screen/screen123.json`.

| config | 3.0 dB: ratio (fixed / broken) | 3.5 dB: ratio (fixed / broken) | Δ mean effort 3.0 / 3.5 dB | worst latency | completing paths |
|---|---|---|---|---|---|
| B256_off (FE / frames) | 388 / 120,000 | 318 / 800,000 | effort 278.5 / 60.4 | 155 | – |
| B1024_off (FE / frames) | 299 / 120,000 | 234 / 800,000 | effort 478.1 / 101.4 | 155 | – |
| B512_off (FE / frames) | 356 / 120,000 | 267 / 800,000 | effort 348.1 / 74.9 | 155 | – |
| *Variant A (completion on failure, T 155 unless noted)* | | | | | |
| B256_A_s10 | 1.000 (0 / 0) | 1.000 (0 / 0) | +6 / +4 % | 200 | 128 |
| B256_A_s10_p | 1.000 (0 / 0) | 1.000 (0 / 0) | +3 / +2 % | 200 | 64 |
| B256_A_s0 | 1.000 (0 / 0) | 1.000 (0 / 0) | +5 / +3 % | 190 | 128 |
| B256_A_s10_T105 | 0.995 (3 / 1) | 0.991 (3 / 0) | -0 / -0 % | 155 | 128 |
| B256_A_s0_T115 | 0.992 (3 / 0) | 0.997 (1 / 0) | -0 / -0 % | 155 | 128 |
| B1024_A_s10 | 1.000 (0 / 0) | 1.000 (0 / 0) | +3 / +1 % | 200 | 128 |
| B1024_A_s10_T105 | 0.997 (2 / 1) | 0.996 (1 / 0) | -0 / -0 % | 155 | 128 |
| *Variant B, EC's completion parameters (settle 10, geometric 2 × 1.5, 5 it., hard), depth R* | | | | | |
| B256_B2_s10 | 9.425 (3 / 3272) | 16.418 (0 / 4903) | -85 / -77 % | 65 | 4 |
| B256_B4_s10 | 4.933 (9 / 1535) | 7.535 (9 / 2087) | -60 / -49 % | 75 | 16 |
| B256_B6_s10 | 2.626 (36 / 667) | 3.390 (29 / 789) | -27 / -18 % | 85 | 64 |
| B256_B8_s10 | 1.299 (124 / 240) | 1.491 (113 / 269) | +18 / +17 % | 95 | 256 |
| B256_B10_s10 | 1.080 (63 / 94) | 1.041 (63 / 76) | -6 / -3 % | 105 | 128 |
| B256_B12_s10 | 1.023 (36 / 45) | 0.956 (44 / 30) | -5 / -3 % | 115 | 128 |
| B256_B14_s10 | 1.005 (14 / 16) | 0.953 (26 / 11) | -4 / -2 % | 125 | 128 |
| B256_B16_s10 | 0.995 (10 / 8) | 0.984 (10 / 5) | -3 / -2 % | 135 | 128 |
| B256_B20_s10 | 0.995 (3 / 1) | 0.991 (3 / 0) | +0 / +0 % | 155 | 128 |
| B1024_B2_s10 | 12.231 (2 / 3360) | 22.312 (0 / 4987) | -91 / -86 % | 65 | 4 |
| B1024_B4_s10 | 6.401 (4 / 1619) | 10.239 (3 / 2165) | -74 / -66 % | 75 | 16 |
| B1024_B6_s10 | 3.408 (10 / 730) | 4.607 (7 / 851) | -38 / -29 % | 85 | 64 |
| B1024_B8_s10 | 1.682 (41 / 245) | 2.026 (36 / 276) | -1 / +1 % | 95 | 256 |
| B1024_B10_s10 | 0.853 (125 / 81) | 0.803 (111 / 65) | +42 / +33 % | 105 | 1024 |
| B1024_B12_s10 | 1.047 (27 / 41) | 1.009 (27 / 29) | -2 / -1 % | 115 | 128 |
| B1024_B14_s10 | 1.003 (12 / 13) | 0.966 (20 / 12) | -2 / -1 % | 125 | 128 |
| B1024_B16_s10 | 0.997 (8 / 7) | 0.979 (10 / 5) | -1 / -1 % | 135 | 128 |
| B1024_B20_s10 | 0.997 (2 / 1) | 0.996 (1 / 0) | +0 / +0 % | 155 | 128 |
| *Variant B, S2 prune to W before completion* | | | | | |
| B256_B8_s10_p | 1.557 (39 / 255) | 1.770 (44 / 289) | -16 / -10 % | 95 | 64 |
| B256_B12_s10_p | 1.080 (14 / 45) | 1.041 (17 / 30) | -10 / -6 % | 115 | 64 |
| B1024_B10_s10_p | 1.271 (14 / 95) | 1.256 (14 / 74) | -6 / -3 % | 105 | 64 |
| B1024_B12_s10_p | 1.117 (7 / 42) | 1.077 (11 / 29) | -4 / -2 % | 115 | 64 |
| *Variant B, completion strength (B1024 at R 10)* | | | | | |
| B1024_B10_s0 | 0.876 (124 / 87) | 0.821 (112 / 70) | +32 / +25 % | 95 | 1024 |
| B1024_B10_s10_u8 | 0.759 (142 / 70) | 0.679 (128 / 53) | +37 / +29 % | 100 | 1024 |
| B1024_B10_s10_u8_soft | 0.729 (151 / 70) | 0.714 (126 / 59) | +42 / +33 % | 105 | 1024 |
| B1024_B10_s10_soft | 0.779 (132 / 66) | 0.692 (122 / 50) | +47 / +36 % | 110 | 1024 |
| B1024_B10_s10_di10 | 0.789 (141 / 78) | 0.709 (120 / 52) | +83 / +63 % | 145 | 1024 |
| B1024_B10_s10_u8_di10 | 0.656 (160 / 57) | 0.564 (142 / 40) | +73 / +55 % | 135 | 1024 |
| B1024_B10_s10_u8_di10_soft | 0.649 (165 / 60) | 0.585 (140 / 43) | +83 / +63 % | 145 | 1024 |
| B1024_B10_s10_u16 | 0.622 (168 / 55) | 0.551 (145 / 40) | +73 / +55 % | 135 | 1024 |
| B1024_B10_s0_u16 | 0.652 (161 / 57) | 0.564 (140 / 38) | +62 / +48 % | 125 | 1024 |
| B1024_B10_s10_u18 | 0.666 (157 / 57) | 0.551 (142 / 37) | +83 / +63 % | 145 | 1024 |
| B1024_B10_s0_u20 | 0.635 (164 / 55) | 0.577 (139 / 40) | +88 / +67 % | 150 | 1024 |
| B1024_B10_s10_u16_di10 | 0.572 (176 / 48) | 0.513 (148 / 34) | +144 / +109 % | 205 | 1024 |
| B1024_B10_s10_u32 | 0.602 (169 / 50) | 0.543 (142 / 35) | +149 / +112 % | 210 | 1024 |
| B1024_B9_s10 | 1.241 (79 / 151) | 1.380 (58 / 147) | +20 / +16 % | 100 | 512 |
| B1024_B9_s10_u8_di10 | 0.936 (118 / 99) | 0.983 (99 / 95) | +42 / +34 % | 130 | 512 |
| B1024_B11_s10_u8 | 0.987 (50 / 46) | 1.000 (42 / 42) | -3 / -1 % | 105 | 128 |
| *Variant B, completion strength (B256)* | | | | | |
| B256_B8_s10_u8 | 1.134 (151 / 203) | 1.296 (134 / 228) | +14 / +13 % | 90 | 256 |
| B256_B8_s10_u16 | 1.013 (165 / 170) | 1.113 (148 / 184) | +46 / +38 % | 125 | 256 |
| B256_B8_s10_u8_di10 | 1.003 (162 / 163) | 1.132 (146 / 188) | +46 / +38 % | 125 | 256 |
| B256_B9_s10_u16 | 0.966 (125 / 112) | 1.006 (117 / 119) | +4 / +5 % | 130 | 128 |
| B256_B10_s10_u16 | 0.928 (100 / 72) | 0.858 (95 / 50) | +2 / +3 % | 135 | 128 |
| B256_B11_s10_u16 | 0.905 (79 / 42) | 0.865 (75 / 32) | +1 / +1 % | 140 | 128 |
| B256_B12_s10_u8 | 0.964 (53 / 39) | 0.896 (57 / 24) | -6 / -3 % | 110 | 128 |
| B256_B12_s10_soft | 0.987 (43 / 38) | 0.887 (63 / 27) | -4 / -2 % | 120 | 128 |
| B256_B12_s20 | 1.018 (34 / 41) | 0.906 (55 / 25) | -3 / -2 % | 125 | 128 |
| B256_B12_s10_u16 | 0.915 (70 / 37) | 0.852 (70 / 23) | +0 / +1 % | 145 | 128 |
| B256_B12_s0_u18 | 0.923 (62 / 32) | 0.833 (71 / 18) | +0 / +1 % | 145 | 128 |
| B256_B12_s10_u8_di10 | 0.933 (59 / 33) | 0.830 (74 / 20) | +0 / +1 % | 145 | 128 |
| B256_B12_s10_u16_di10 | 0.905 (67 / 30) | 0.830 (72 / 18) | +14 / +9 % | 215 | 128 |
| B256_B12_s10_u32 | 0.910 (64 / 29) | 0.824 (75 / 19) | +14 / +9 % | 215 | 128 |
| B256_B10_s10_u32 | 0.902 (105 / 67) | 0.805 (103 / 41) | +21 / +17 % | 210 | 128 |
| B256_B13_s10_u8 | 0.964 (37 / 23) | 0.912 (42 / 14) | -6 / -3 % | 115 | 128 |
| *Exploratory B = 512 (W0 256, W 64)* | | | | | |
| B512_B9_s10_u16 | 0.742 (190 / 98) | 0.843 (146 / 104) | +65 / +52 % | 130 | 512 |
| B512_B9_s10_u8_di10 | 0.789 (175 / 100) | 0.861 (140 / 103) | +65 / +52 % | 130 | 512 |

Findings:
- **Variant A is structurally useless** at T = 155. At budget exhaustion the live paths are the last round's
  children, and in every failure the transmitted path had been pruned earlier.
- **Variant B: depth trade-off.** Completing before the first prune keeps the transmitted path (cons_in = 1) but
  replaces BSD's later rounds, so frames BSD would solve later are broken whenever completion of the
  transmitted-consistent leaf fails. Completing after the first prune means the transmitted path is usually gone
  (B256 R 12: the transmitted path is among the completing paths in only 179 of 501 triggered frames). At B1024, R = 10 (complete instead of the first prune) is clearly
  best; R = 9 and R = 11 are worse.
- **Completion strength is the main lever.** The transmitted-consistent leaf completes correctly in only 51–75 %
  of triggered frames with EC's geometric schedule; a failure is almost always "no codeword", not a wrong one. More,
  smaller steps (uniform 16) raise this: on TEST it is 53 / 60 / 68 / 76 / 83 % at 2.0–4.0 dB (screening with EC's schedule: 58 / 72 % at
  3.0 / 3.5 dB). EC's parameters at B1024 R 10: 0.85 / 0.80; uniform 16:
  0.62–0.65 / 0.55–0.56. 10 it. per step or 32 steps (worst latency 205–210) add little (0.57–0.60 / 0.51–0.54) at
  +110–150 % effort.
- **Soft ±30 decimation** (same prior as the splits) is not better than hard at an equal schedule. **Settle** is
  redundant (s0 ≈ s10).
- **B256**: completing before its first prune (R 8, 256 leaves after only 8 splits) is worse than BSD even with
  strong completion (1.00–1.13 / 1.11–1.30). After the prune the transmitted path is mostly gone. Best ≈ 0.90–0.93 / 0.83–0.86.
- B512 (exploratory, W0 256): R 9 + uniform 16 gives 0.742 / 0.843 vs BSD-512; not carried to TEST.

## 7. Validation (independent frames, role bsdc_valid) and selection

| config | dB | FE | FER | ratio | fixed | broken | p | nocw rec./BSD nocw | trig | cons_in>0 | found | eff | Δeff % | comp eff/trig | lat max | p99.9 | peak |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B1024_B10_s0_u16 | 3 | 190 | 1.58e-03 | 0.679 | 149 | 59 | 3.6e-10 | 143/257 | 573 | 573 | 481 | 777.8 | +63.4 | 71626 | 125 | 125 | 1024 |
| B1024_B10_s10 | 3 | 252 | 2.10e-03 | 0.900 | 115 | 87 | 0.057 | 110/257 | 573 | 573 | 375 | 680.1 | +42.9 | 51174 | 105 | 105 | 1024 |
| B1024_B10_s10_u16 | 3 | 186 | 1.55e-03 | 0.664 | 150 | 56 | 4.2e-11 | 141/257 | 573 | 573 | 489 | 826.6 | +73.7 | 81857 | 135 | 135 | 1024 |
| B1024_B10_s10_u16_di10 | 3 | 170 | 1.42e-03 | 0.607 | 159 | 49 | 9.4e-15 | 152/257 | 573 | 573 | 505 | 1168.5 | +145.5 | 153455 | 205 | 205 | 1024 |
| B1024_off | 3 | 280 | 2.33e-03 | 1.000 |  |  |  | /257 | 0 | 0 | 0 | 475.9 | +0.0 | 0 | 155 | 155 | 1024 |
| B256_B10_s0_u16 | 3 | 349 | 2.91e-03 | 0.943 | 91 | 70 | 0.11 | 90/352 | 670 | 482 | 353 | 277.2 | -0.2 | 8933 | 125 | 125 | 256 |
| B256_B10_s10_u16 | 3 | 354 | 2.95e-03 | 0.957 | 82 | 66 | 0.22 | 78/352 | 670 | 482 | 354 | 284.3 | +2.4 | 10209 | 135 | 135 | 256 |
| B256_B12_s0_u18 | 3 | 335 | 2.79e-03 | 0.905 | 59 | 24 | 0.00015 | 58/352 | 482 | 187 | 189 | 279.6 | +0.7 | 10220 | 145 | 145 | 256 |
| B256_B12_s10_u8_di10 | 3 | 354 | 2.95e-03 | 0.957 | 43 | 27 | 0.072 | 42/352 | 482 | 187 | 156 | 279.6 | +0.7 | 10222 | 145 | 145 | 256 |
| B256_off | 3 | 370 | 3.08e-03 | 1.000 |  |  |  | /352 | 0 | 0 | 0 | 277.7 | +0.0 | 0 | 155 | 155 | 256 |
| B1024_B10_s0_u16 | 3.5 | 132 | 1.65e-04 | 0.660 | 117 | 49 | 1.3e-07 | 111/185 | 509 | 509 | 443 | 139.1 | +41.4 | 71619 | 125 | 75 | 1024 |
| B1024_B10_s10 | 3.5 | 169 | 2.11e-04 | 0.845 | 99 | 68 | 0.02 | 94/185 | 509 | 509 | 365 | 126.1 | +28.1 | 51170 | 105 | 75 | 1024 |
| B1024_B10_s10_u16 | 3.5 | 124 | 1.55e-04 | 0.620 | 124 | 48 | 6.1e-09 | 119/185 | 509 | 509 | 447 | 145.6 | +48.0 | 81850 | 135 | 75 | 1024 |
| B1024_B10_s10_u16_di10 | 3.5 | 125 | 1.56e-04 | 0.625 | 122 | 47 | 7.2e-09 | 117/185 | 509 | 509 | 454 | 191.2 | +94.3 | 153437 | 205 | 75 | 1024 |
| B1024_off | 3.5 | 200 | 2.50e-04 | 1.000 |  |  |  | /185 | 0 | 0 | 0 | 98.4 | +0.0 | 0 | 155 | 75 | 1024 |
| B256_B10_s0_u16 | 3.5 | 270 | 3.38e-04 | 0.938 | 81 | 63 | 0.16 | 76/274 | 602 | 428 | 361 | 59.1 | +0.7 | 8928 | 125 | 80 | 256 |
| B256_B10_s10_u16 | 3.5 | 271 | 3.39e-04 | 0.941 | 84 | 67 | 0.19 | 82/274 | 602 | 428 | 359 | 60.1 | +2.3 | 10203 | 135 | 80 | 256 |
| B256_B12_s0_u18 | 3.5 | 250 | 3.13e-04 | 0.868 | 58 | 20 | 2e-05 | 58/274 | 381 | 134 | 154 | 59.0 | +0.4 | 10220 | 145 | 80 | 256 |
| B256_B12_s10_u8_di10 | 3.5 | 253 | 3.16e-04 | 0.878 | 55 | 20 | 6.5e-05 | 55/274 | 381 | 134 | 148 | 59.0 | +0.4 | 10220 | 145 | 80 | 256 |
| B256_off | 3.5 | 288 | 3.60e-04 | 1.000 |  |  |  | /274 | 0 | 0 | 0 | 58.7 | +0.0 | 0 | 155 | 80 | 256 |

The ranking holds on the independent frames. B1024 R 10 uniform 16 has ratio 0.66–0.68 (settle 0) / 0.62–0.66
(settle 10, ~3–4 % fewer FE for +10 % effort and one more parameter); EC's completion parameters only reach 0.85–0.90.
**Selected for TEST**:
`B1024_B10_s0_u16` (main result), the same rule at B256 (`B256_B10_s0_u16`), and the best matched B256 configuration
`B256_B12_s0_u18` (R 12, K 18, worst latency 145). Every one is within the T = 155 budget.

## 8. TEST results (2.0–4.0 dB; ≥ 300 FE per point; paired with the published decoders on the same frames)

Sources: own curves `RESULTS/sec4c_bsdc/test_report.json` (job 623203; per-frame npz in
`RESULTS/sec4c_bsdc/test/raw/`, not committed). References per frame: BSD-256 / retuned BSD-256 / EC
`RESULTS/isit_ec128/raw/main` (job 620252), BSD-1024 / BSD-2048 `RESULTS/isit_ec128_bigB/raw/b1024|b2048` (job
620686); their numbers reproduce `RESULTS/isit_ec128{,_bigB}/summary.json`. Literature: `docs/isit/ec128/ccsds128_references.csv`;
ML/OSD-4: `docs/isit/figures/data/figccsds128_ml.dat`. Small summary: `summary.json` (this folder = `RESULTS/sec4c_bsdc/summary.json`).

### T1. FER on the TEST frames (FE / frames, FER, Clopper-Pearson 95 %)

| Eb/N0 | BSD-1024 + compl. (R 10, K 16) | BSD-256 + compl. (R 10, K 16) | BSD-256 + compl. (R 12, K 18) | BSD-256 | BSD-1024 | BSD-2048 | EC (S1) |
|---|---|---|---|---|---|---|---|
| 2 | 817/20,000 = 4.085e-02 [3.81e-02, 4.37e-02] | 1220/20,000 = 6.100e-02 [5.77e-02, 6.44e-02] | 1203/20,000 = 6.015e-02 [5.69e-02, 6.35e-02] | 1281/20,000 = 6.405e-02 | 1102/20,000 = 5.510e-02 | 990/20,000 = 4.950e-02 | 776/20,000 = 3.880e-02 |
| 2.5 | 459/40,000 = 1.148e-02 [1.05e-02, 1.26e-02] | 722/40,000 = 1.805e-02 [1.68e-02, 1.94e-02] | 707/40,000 = 1.767e-02 [1.64e-02, 1.90e-02] | 746/40,000 = 1.865e-02 | 632/40,000 = 1.580e-02 | 549/40,000 = 1.372e-02 | 444/40,000 = 1.110e-02 |
| 3 | 336/200,000 = 1.680e-03 [1.51e-03, 1.87e-03] | 599/200,000 = 2.995e-03 [2.76e-03, 3.24e-03] | 552/200,000 = 2.760e-03 [2.53e-03, 3.00e-03] | 613/200,000 = 3.065e-03 | 475/200,000 = 2.375e-03 | 391/200,000 = 1.955e-03 | 304/200,000 = 1.520e-03 |
| 3.5 | 351/1,980,000 = 1.773e-04 [1.59e-04, 1.97e-04] | 717/1,980,000 = 3.621e-04 [3.36e-04, 3.90e-04] | 686/1,980,000 = 3.465e-04 [3.21e-04, 3.73e-04] | 780/1,980,000 = 3.939e-04 | 536/1,980,000 = 2.707e-04 | 430/1,980,000 = 2.172e-04 | 303/1,980,000 = 1.530e-04 |
| 4 | 358/30,940,000 = 1.157e-05 [1.04e-05, 1.28e-05] | 808/30,080,000 = 2.686e-05 [2.50e-05, 2.88e-05] | 762/30,080,000 = 2.533e-05 [2.36e-05, 2.72e-05] | 908/30,080,000 = 3.019e-05 | 570/30,080,000 = 1.895e-05 | 432/30,080,000 = 1.436e-05 | 300/30,080,000 = 9.973e-06 |

Paired FE (paired batches only, the reference frames): BSD-1024 + compl. (R 10, K 16): 817, 459, 336, 351, 350; BSD-256 + compl. (R 10, K 16): 1220, 722, 599, 717, 808; BSD-256 + compl. (R 12, K 18): 1203, 707, 552, 686, 762 (2.0 / 2.5 / 3.0 / 3.5 / 4.0 dB). Extension batches: B1024 4.0 dB 43 batches (+8 FE); none elsewhere.

### T2. Effort, latency, peak (mean BP it./frame incl. completion; latency in BP it.)

| config | Eb/N0 | mean effort | / same-width BSD | / BSD-2048 | / EC | mean latency (BSD same width) | max latency | p99.9 | peak | triggered frames (rate) | completion it. / triggered frame |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BSD-1024 + compl. (R 10, K 16) | 2 | 9083.4 | 2.303 (3943.9) | 1.535 | 0.746 | 34.28 (34.92) | 125 (155) | 125 | 1024 (1024) | 1666 (8.33e-02) | 71640 |
| BSD-1024 + compl. (R 10, K 16) | 2.5 | 3324.2 | 2.016 (1648.7) | 1.350 | 0.556 | 19.42 (19.47) | 125 (155) | 125 | 1024 (1024) | 1074 (2.68e-02) | 71633 |
| BSD-1024 + compl. (R 10, K 16) | 3 | 786.7 | 1.647 (477.6) | 1.130 | 0.332 | 10.35 (10.33) | 125 (155) | 125 | 1024 (1024) | 979 (4.90e-03) | 71628 |
| BSD-1024 + compl. (R 10, K 16) | 3.5 | 143.4 | 1.432 (100.1) | 1.016 | 0.188 | 6.54 (6.54) | 125 (155) | 80 | 1024 (1024) | 1340 (6.77e-04) | 71620 |
| BSD-1024 + compl. (R 10, K 16) | 4 | 19.2 | 1.264 (15.2) | 0.968 | 0.107 | 5.33 (5.33) | 125 (155) | 50 | 1024 (1024) | 1917 (6.20e-05) | 71611 |
| BSD-256 + compl. (R 10, K 16) | 2 | 2277.3 | 0.949 (2399.8) | 0.385 | 0.187 | 34.73 (35.67) | 125 (155) | 125 | 256 (256) | 1858 (9.29e-02) | 8942 |
| BSD-256 + compl. (R 10, K 16) | 2.5 | 950.3 | 0.977 (972.6) | 0.386 | 0.159 | 19.56 (19.73) | 125 (155) | 125 | 256 (256) | 1195 (2.99e-02) | 8938 |
| BSD-256 + compl. (R 10, K 16) | 3 | 276.8 | 0.998 (277.3) | 0.398 | 0.117 | 10.39 (10.39) | 125 (155) | 125 | 256 (256) | 1131 (5.66e-03) | 8934 |
| BSD-256 + compl. (R 10, K 16) | 3.5 | 60.2 | 1.005 (59.8) | 0.426 | 0.079 | 6.55 (6.55) | 125 (155) | 80 | 256 (256) | 1566 (7.91e-04) | 8929 |
| BSD-256 + compl. (R 10, K 16) | 4 | 10.3 | 1.009 (10.2) | 0.516 | 0.057 | 5.33 (5.33) | 125 (155) | 50 | 256 (256) | 2195 (7.30e-05) | 8923 |
| BSD-256 + compl. (R 12, K 18) | 2 | 2396.7 | 0.999 (2399.8) | 0.405 | 0.197 | 35.66 (35.67) | 145 (155) | 145 | 256 (256) | 1537 (7.69e-02) | 10226 |
| BSD-256 + compl. (R 12, K 18) | 2.5 | 975.1 | 1.003 (972.6) | 0.396 | 0.163 | 19.75 (19.73) | 145 (155) | 145 | 256 (256) | 920 (2.30e-02) | 10225 |
| BSD-256 + compl. (R 12, K 18) | 3 | 279.9 | 1.009 (277.3) | 0.402 | 0.118 | 10.41 (10.39) | 145 (155) | 145 | 256 (256) | 827 (4.13e-03) | 10218 |
| BSD-256 + compl. (R 12, K 18) | 3.5 | 60.2 | 1.006 (59.8) | 0.427 | 0.079 | 6.55 (6.55) | 145 (155) | 80 | 256 (256) | 1046 (5.28e-04) | 10218 |
| BSD-256 + compl. (R 12, K 18) | 4 | 10.2 | 1.004 (10.2) | 0.513 | 0.057 | 5.33 (5.33) | 145 (155) | 50 | 256 (256) | 1296 (4.31e-05) | 10213 |

References: EC mean effort 12179, 5984, 2373, 762, 179, max latency 242, peak 1024; BSD-2048 effort 5917, 2462, 696, 141, 20 (2.0–4.0 dB).

### T3. Frames vs ordinary BSD of the same width (paired frames)

| config | Eb/N0 | BSD FE (no codeword) | BSD no-codeword failures recovered | BSD wrong-codeword failures recovered | new errors | FE | McNemar p | triggered: transmitted path among the completing paths / codeword found / output correct |
|---|---|---|---|---|---|---|---|---|
| BSD-1024 + compl. (R 10, K 16) | 2 | 1102 (1039) | 429 (41 %) | 5/63 | 149 | 817 | 2.9e-33 | 1666 / 1249 / 889 of 1666 |
| BSD-1024 + compl. (R 10, K 16) | 2.5 | 632 (588) | 262 (45 %) | 6/44 | 95 | 459 | 3.3e-20 | 1074 / 859 / 643 of 1074 |
| BSD-1024 + compl. (R 10, K 16) | 3 | 475 (443) | 250 (56 %) | 6/32 | 117 | 336 | 4.8e-13 | 979 / 834 / 663 of 979 |
| BSD-1024 + compl. (R 10, K 16) | 3.5 | 536 (504) | 300 (60 %) | 5/32 | 120 | 351 | 1.2e-19 | 1340 / 1186 / 1012 of 1340 |
| BSD-1024 + compl. (R 10, K 16) | 4 | 570 (527) | 371 (70 %) | 8/43 | 159 | 350 | 9.8e-22 | 1917 / 1741 / 1588 of 1917 |
| BSD-256 + compl. (R 10, K 16) | 2 | 1281 (1232) | 229 (19 %) | 3/49 | 171 | 1220 | 0.0028 | 1233 / 744 / 655 of 1858 |
| BSD-256 + compl. (R 10, K 16) | 2.5 | 746 (713) | 134 (19 %) | 5/33 | 115 | 722 | 0.15 | 826 / 525 / 483 of 1195 |
| BSD-256 + compl. (R 10, K 16) | 3 | 613 (584) | 149 (26 %) | 6/29 | 141 | 599 | 0.45 | 784 / 583 / 544 of 1131 |
| BSD-256 + compl. (R 10, K 16) | 3.5 | 780 (742) | 206 (28 %) | 7/38 | 150 | 717 | 0.0011 | 1128 / 920 / 865 of 1566 |
| BSD-256 + compl. (R 10, K 16) | 4 | 908 (865) | 310 (36 %) | 11/43 | 221 | 808 | 2e-05 | 1632 / 1454 / 1404 of 2195 |
| BSD-256 + compl. (R 12, K 18) | 2 | 1281 (1232) | 138 (11 %) | 3/49 | 63 | 1203 | 4.9e-08 | 567 / 460 / 357 of 1537 |
| BSD-256 + compl. (R 12, K 18) | 2.5 | 746 (713) | 97 (14 %) | 0/33 | 58 | 707 | 0.0022 | 340 / 281 / 225 of 920 |
| BSD-256 + compl. (R 12, K 18) | 3 | 613 (584) | 99 (17 %) | 3/29 | 41 | 552 | 3.5e-07 | 318 / 344 / 288 of 827 |
| BSD-256 + compl. (R 12, K 18) | 3.5 | 780 (742) | 139 (19 %) | 7/38 | 52 | 686 | 1.6e-11 | 400 / 442 / 378 of 1046 |
| BSD-256 + compl. (R 12, K 18) | 4 | 908 (865) | 209 (24 %) | 6/43 | 69 | 762 | 1.3e-18 | 530 / 627 / 556 of 1296 |

### T4. Required Eb/N0 [dB] (paired frames; log10-FER linear interpolation)

| decoder | 1e-2 | 1e-3 | 1e-4 |
|---|---|---|---|
| BSD-1024 + compl. (R 10, K 16) | 2.536 | 3.115 | 3.605 |
| BSD-256 + compl. (R 10, K 16) | 2.664 | 3.260 | 3.747 |
| BSD-256 + compl. (R 12, K 18) | 2.653 | 3.245 | 3.738 |
| BSD-256 | 2.673 | 3.273 | 3.767 |
| BSD-256 retuned | 2.624 | 3.221 | 3.730 |
| BSD-1024 | 2.621 | 3.199 | 3.687 |
| BSD-2048 | 2.581 | 3.153 | 3.643 |
| EC (S1) | 2.526 | 3.091 | 3.578 |
| NBP-D(10,4,4) (literature, unpaired) | 2.648 | 3.405 | 4.029 |
| BP-MBS (literature, unpaired) | 2.499 | 3.149 | – |
| NN-MBS (literature, unpaired) | 2.411 | 3.049 | – |
| ML/OSD-4 (docs/isit/figures/data, not simulated here) | 1.952 | 2.536 | 3.054 |

### T5. Horizontal gains [dB] = Eb/N0(reference) − Eb/N0(decoder) (> 0: decoder better); 95 % CI paired multinomial / independent Poisson (20000 draws each)

| decoder | reference | 1e-2 | 1e-3 | 1e-4 |
|---|---|---|---|---|
| BSD-1024 + compl. (R 10, K 16) | BSD-256 | **+0.137** [+0.119, +0.157] / [+0.111, +0.165] | **+0.158** [+0.140, +0.177] / [+0.135, +0.182] | **+0.162** [+0.147, +0.178] / [+0.144, +0.181] |
| BSD-1024 + compl. (R 10, K 16) | BSD-256 retuned | **+0.088** [+0.069, +0.108] / [+0.060, +0.117] | **+0.106** [+0.088, +0.126] / [+0.082, +0.130] | **+0.125** [+0.110, +0.141] / [+0.107, +0.144] |
| BSD-1024 + compl. (R 10, K 16) | BSD-1024 | **+0.085** [+0.069, +0.103] / [+0.058, +0.114] | **+0.084** [+0.067, +0.101] / [+0.060, +0.109] | **+0.082** [+0.068, +0.097] / [+0.063, +0.102] |
| BSD-1024 + compl. (R 10, K 16) | BSD-2048 | **+0.045** [+0.030, +0.062] / [+0.017, +0.075] | **+0.037** [+0.021, +0.054] / [+0.012, +0.064] | **+0.038** [+0.024, +0.052] / [+0.017, +0.059] |
| BSD-1024 + compl. (R 10, K 16) | EC (S1) | **-0.010** [-0.030, +0.012] / [-0.041, +0.022] | **-0.024** [-0.046, -0.003] / [-0.053, +0.004] | **-0.027** [-0.046, -0.008] / [-0.052, -0.004] |
| BSD-256 + compl. (R 10, K 16) | BSD-256 | **+0.008** [-0.001, +0.018] / [-0.013, +0.030] | **+0.013** [+0.005, +0.022] / [-0.005, +0.032] | **+0.020** [+0.012, +0.027] / [+0.006, +0.033] |
| BSD-256 + compl. (R 10, K 16) | BSD-256 retuned | **-0.041** [-0.056, -0.026] / [-0.064, -0.018] | **-0.038** [-0.053, -0.024] / [-0.058, -0.019] | **-0.017** [-0.029, -0.006] / [-0.032, -0.003] |
| BSD-256 + compl. (R 10, K 16) | BSD-1024 | **-0.044** [-0.056, -0.031] / [-0.067, -0.021] | **-0.060** [-0.073, -0.048] / [-0.080, -0.041] | **-0.060** [-0.071, -0.050] / [-0.075, -0.045] |
| BSD-256 + compl. (R 10, K 16) | BSD-2048 | **-0.083** [-0.098, -0.070] / [-0.107, -0.059] | **-0.107** [-0.122, -0.093] / [-0.129, -0.086] | **-0.105** [-0.117, -0.093] / [-0.122, -0.088] |
| BSD-256 + compl. (R 10, K 16) | EC (S1) | **-0.138** [-0.159, -0.120] / [-0.167, -0.112] | **-0.168** [-0.189, -0.150] / [-0.193, -0.145] | **-0.169** [-0.188, -0.153] / [-0.190, -0.150] |
| BSD-256 + compl. (R 12, K 18) | BSD-256 | **+0.019** [+0.012, +0.027] / [-0.002, +0.041] | **+0.028** [+0.022, +0.035] / [+0.010, +0.047] | **+0.029** [+0.024, +0.035] / [+0.016, +0.043] |
| BSD-256 + compl. (R 12, K 18) | BSD-256 retuned | **-0.030** [-0.044, -0.016] / [-0.053, -0.007] | **-0.023** [-0.038, -0.009] / [-0.044, -0.003] | **-0.008** [-0.019, +0.003] / [-0.022, +0.007] |
| BSD-256 + compl. (R 12, K 18) | BSD-1024 | **-0.033** [-0.043, -0.022] / [-0.056, -0.010] | **-0.045** [-0.057, -0.035] / [-0.065, -0.025] | **-0.050** [-0.060, -0.041] / [-0.066, -0.035] |
| BSD-256 + compl. (R 12, K 18) | BSD-2048 | **-0.072** [-0.086, -0.059] / [-0.097, -0.049] | **-0.092** [-0.107, -0.079] / [-0.115, -0.071] | **-0.095** [-0.107, -0.083] / [-0.112, -0.078] |
| BSD-256 + compl. (R 12, K 18) | EC (S1) | **-0.127** [-0.147, -0.109] / [-0.155, -0.101] | **-0.153** [-0.174, -0.135] / [-0.179, -0.130] | **-0.160** [-0.178, -0.143] / [-0.181, -0.140] |

### T6. Literature / ML gains [dB] (unpaired, other frames, no CI; – = not bracketed by both curves)

| decoder | NBP-D(10,4,4) 1e-2 / 1e-3 / 1e-4 | BP-MBS 1e-2 / 1e-3 | NN-MBS 1e-2 / 1e-3 | ML/OSD-4 1e-2 / 1e-3 / 1e-4 |
|---|---|---|---|---|
| BSD-1024 + compl. (R 10, K 16) | +0.113 / +0.289 / +0.424 | -0.037 / +0.033 | -0.125 / -0.067 | -0.584 / -0.580 / -0.551 |
| BSD-256 + compl. (R 10, K 16) | -0.016 / +0.145 / +0.282 | -0.166 / -0.111 | -0.254 / -0.211 | -0.713 / -0.724 / -0.693 |
| BSD-256 + compl. (R 12, K 18) | -0.005 / +0.160 / +0.292 | -0.155 / -0.096 | -0.243 / -0.196 | -0.702 / -0.709 / -0.683 |
| EC (S1) (reference) | +0.122 / +0.313 / +0.451 | -0.028 / +0.057 | -0.116 / -0.043 | -0.575 / -0.556 / -0.524 |
| BSD-2048 (reference) | +0.067 / +0.252 / +0.387 | -0.083 / -0.004 | -0.171 / -0.104 | -0.630 / -0.617 / -0.588 |
| BSD-1024 (reference) | +0.028 / +0.205 / +0.342 | -0.122 / -0.050 | -0.210 / -0.151 | -0.669 / -0.664 / -0.633 |
| BSD-256 (reference) | -0.024 / +0.132 / +0.262 | -0.174 / -0.124 | -0.262 / -0.224 | -0.721 / -0.737 / -0.712 |

### T7. Share of the EC gain retained = gain(decoder vs BSD-256) / gain(EC vs BSD-256); joint paired bootstrap (8 cells of decoder / EC / BSD-256 per point, 20000 draws)

| decoder | 1e-2 | 1e-3 | 1e-4 | gap to EC [dB] 1e-2 / 1e-3 / 1e-4 |
|---|---|---|---|---|
| BSD-1024 + compl. (R 10, K 16) | 93 % [81, 108] (gain +0.137 of +0.146) | 87 % [77, 98] (gain +0.158 of +0.182) | 86 % [77, 95] (gain +0.162 of +0.189) | +0.010 [-0.011, +0.030] / +0.024 [+0.003, +0.046] / +0.027 [+0.008, +0.046] |
| BSD-256 + compl. (R 10, K 16) | 6 % [-1, 12] (gain +0.008 of +0.146) | 7 % [2, 12] (gain +0.013 of +0.182) | 10 % [7, 14] (gain +0.020 of +0.189) | +0.138 [+0.120, +0.159] / +0.168 [+0.150, +0.189] / +0.169 [+0.153, +0.188] |
| BSD-256 + compl. (R 12, K 18) | 13 % [8, 18] (gain +0.019 of +0.146) | 16 % [12, 19] (gain +0.028 of +0.182) | 16 % [13, 18] (gain +0.029 of +0.189) | +0.127 [+0.109, +0.147] / +0.153 [+0.135, +0.174] / +0.160 [+0.143, +0.178] |

Notes on T3. "BSD no-codeword failures recovered" means frames where the same-width BSD outputs no codeword and
BSD + completion is correct; "new errors" means frames that BSD decodes and BSD + completion does not. The last column
covers the frames that entered completion: in how many the transmitted path was among the completing paths
(oracle), in how many completion produced a codeword, and in how many the output was correct.

### T8. vs retuned BSD-2048 (Task 1) — added by the main session after Task 1 finished

Paired on every TEST batch decoded by both studies (same `test` stream and batch index, llr_sha1 asserted equal; `sweeps/sec4c_bsdc_vs_rt2048.py` → `RESULTS/sec4c_bsdc/vs_rt2048.json`). Retuned BSD-2048 = Task 1 selection (α 1.25, NMSA 0.675, β 5, T 130, W 64); W pick = Task 1 W study (W 1024 = W0, β 6.5, same α / scale / T). Both are reported in `docs/isit/sec4c_ccsds128/rt2048/REPORT.md`. Gain > 0: BSD-1024 + completion is better.

| Eb/N0 | frames | FE BSD-1024 + compl. | FE retuned BSD-2048 (W 64) | only compl. / only W 64 fails | McNemar p | FE W pick (W 1024) | only compl. / only W 1024 fails | McNemar p |
|---|---|---|---|---|---|---|---|---|
| 2 | 20000 | 817 | 818 | 284 / 285 | 1 | 373 | 518 / 74 | 5.3e-83 |
| 2.5 | 40000 | 459 | 441 | 192 / 174 | 0.37 | 177 | 318 / 36 | 1.5e-57 |
| 3 | 200000 | 336 | 298 | 190 / 152 | 0.045 | 110 | 269 / 43 | 4.0e-41 |
| 3.5 | 1980000 | 351 | 320 | 206 / 175 | 0.12 | 92 | 298 / 39 | 1.5e-50 |
| 4 | 30940000 | 358 | 317 | 262 / 221 | 0.069 | 98 | 325 / 65 | 1.1e-42 |

| BSD-1024 + compl. vs | 1e-2 | 1e-3 | 1e-4 |
|---|---|---|---|
| retuned BSD-2048 (W 64) | **-0.011** [-0.032, +0.009] | **-0.026** [-0.047, -0.005] | **-0.018** [-0.035, -0.000] |
| BSD-2048, W pick (W 1024) | **-0.319** [-0.349, -0.289] | **-0.259** [-0.292, -0.226] | **-0.260** [-0.292, -0.230] |

Full-curve required Eb/N0 of retuned BSD-2048 (all its TEST frames): 2.521 / 3.112 / 3.594 dB, i.e. 0.015 / 0.003 / 0.011 dB less than BSD-1024 + completion (2.536 / 3.115 / 3.605 dB, T4). Reading: with the same 5G parameters, completion at B = 1024 matches what CCSDS retuning gives BSD-2048 at W 64 (within 0.03 dB) with half the concurrent decoders; it does not match the W-study pick, which is 0.26–0.32 dB better. Completion was not combined with the retuned parameters or with W = W0 here.

## 9. Figure preview

`figures/preview_ccsds128_bsdc.{pdf,png}` (`figures/fig_ccsds128_bsdc.tex`, data in `figures/data/`; generated by
`sweeps/sec4c_bsdc_figure.py`). It shows BSD-256, retuned BSD-256, BSD-1024, BSD-2048, retuned BSD-2048 (W 64, Task 1; added after Task 1 finished),
BSD-256 + completion (R 10 and R 12), BSD-1024 + completion, EC, BP-MBS, NN-MBS and ML/OSD-4. The reference
`.dat` files are copies of `docs/isit/figures/data` (unchanged); the style file is read from `docs/isit/figures`.
It is a preview, not a manuscript figure. The published figure data is unchanged: all 67 entries of
`docs/isit/sec4c_ccsds128/figdata_md5_before.txt` match.

## 10. Caveats

- **Selection bias:** the configuration was chosen among 91 on the screening frames. It was confirmed on independent
  validation frames and then evaluated once on TEST; the TEST curves were not used for selection.
- **Gap to EC:** EC remains significantly better at 1e-3 / 1e-4 (0.024 / 0.027 dB, CI excludes 0). At 1e-2 the
  difference is not significant.
- **Effort accounting** counts BP iterations only, as for every decoder in the EC128 study. Completion has no prune
  scoring, but its 1024 paths each run up to 70 iterations, so the low-SNR effort is 2.3× BSD-1024 (1.5× BSD-2048).
  Hardware cost per iteration (hard-fixed VNs are cheaper) is not modelled.
- **No-codeword recoveries come with losses:** 95–159 frames per point that BSD-1024 decodes are lost
  (completion stops the BSD rounds that would have found them). The net effect is still strongly positive
  (McNemar p ≤ 3e-13).
- **Oracle counters** (cons_in) are diagnostics only; the decoder never uses the transmitted codeword.
- **Literature comparisons** are unpaired, from other frames and other papers, and have no CI. NN-MBS / BP-MBS have
  no 1e-4 point, and their decoder counts are not in the repository.
- **B256** results are significant but small (0.01–0.03 dB), and below retuned BSD-256, whose parameters were not
  combined with completion here.
- **Ordering:** the completing paths are processed sequentially in the simulation; latency is modelled as the
  maximum over paths (parallel decoders), effort as their sum.

## 11. Recommendations (mine, **not approved by the author**)

**ISIT (Sec. IV-C).** Do not put completion into the ISIT version. Task 1 asks how close BSD-2048 gets without
completion, and completion adds a second mechanism, a second parameter set and a new figure entry. If one
sentence of outlook is wanted: "A minimal extension (complete the 2^R leaves instead of the first prune) brings
BSD-1024 within 0.01–0.03 dB of EC and 0.04 dB beyond BSD-2048 at worst-case latency 125 ≤ T; see the journal
version." The existing EC can then move to the journal as planned.

**Journal.** Replace the existing EC by **BSD + completion (Variant B, R = 10, K = 16, I = 5, hard, B = 1024)**
as the completion decoder:
- it keeps 86–93 % of EC's gain, is 0.04 dB better than BSD-2048 with half the decoders, and lowers the worst-case
  latency (125 vs 155 for BSD and 242 for EC);
- its mean effort is 0.11–0.75× EC's and ≈ BSD-2048's at FER ≤ 1e-3;
- it is explained in two sentences on top of Algorithm 1, with no separate gate, retries or acceptance run.

Report Variant A as a negative result: the transmitted path is already pruned by the time BSD runs out of budget,
which motivates completing before the first prune. Open journal items:
- the R/K trade-off across widths (B512 looked promising in screening);
- the unconstrained-latency headroom (≈ 0.01–0.02 dB);
- combining completion with retuned parameters (Task 1);
- the same rule on the 5G and (256,128) codes;
- why completion fails on about 20–30 % of transmitted-consistent leaves (decimation-error analysis with the
  existing oracle counters).

**Note added by the main session after Task 1 finished (also not approved by the author).** Task 1 found that keeping the beam at W = W0 = 1024 at the same peak 2048 gains 0.24–0.31 dB over W 64 and is 0.26–0.32 dB better than BSD-1024 + completion on the same frames (T8). Before EC is replaced by completion in the journal, completion should therefore be judged against a W = W0 baseline at equal peak, and combined with the CCSDS parameters; see `docs/isit/sec4c_ccsds128/RECOMMENDATIONS.md`.
