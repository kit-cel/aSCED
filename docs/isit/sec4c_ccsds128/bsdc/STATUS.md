# Task 2 (BSD + completion, CCSDS (128,64)): status log

Append-only log of the Task 2 subagent (started 2026-12-31). Task text: `../TASK.md` (TASK 2); conventions and design:
`../PLAN.md` §1 and §3. Files of this study only: `sweeps/sec4c_bsdc_*`, `RESULTS/sec4c_bsdc/`,
`docs/isit/sec4c_ccsds128/bsdc/`. No aSCED commits (the main session commits). Lib work in
`/home/pj9034/channel-code-lib2/.claude/worktrees/bsd-completion` (branch `feature/bsd-completion` from 06e3651).

## Stage 0 — inspection (2026-12-31)

- Read TASK.md, PLAN.md, EC128_REPORT.md, lib `Beam_Search_Decoder.{h,cpp}` @06e3651 (decode(), ec_complete_leaf(),
  decode_explore_complete(), init()), `Simulation_Env.cpp::decode_batch`, `bindings.cpp`, and the aSCED runners
  (`isit_transfer_common.py`, `isit_ec128_run.py`, `isit_ec128_bigB_run.py`, `isit_ec128_report.py`,
  `isit_ec128_compare.py`, `isit_rev_beam_run.py`, `isit_iround_run.py`).
- Facts relevant to the design (lib @06e3651, beam mode, prune_timing after_chunk):
  - Loop round c: chunk on all live paths -> freeze converged -> stop test (accept D <= beta L_c / 64 distinct /
    K = 5 rounds after first freeze) -> fresh score_policy rescoring of live paths -> budget check (T) ->
    deferred prune (of split c-1's children; W0 until the first prune, then W) -> split c.
  - At budget exhaustion the live paths are the last split's UNPRUNED children (post-chunk), up to 2 W = 128.
  - BSD ends without a codeword iff the budget T is exhausted with no frozen path (every stop rule needs a freeze).
  - A live path's BP `iteration_count` equals iterations_used (warm children inherit it), and the per-path BP cap
    (`seed->max_iterations`) is T in beam mode: completion needs the per-path cap raised on the completing paths.
  - `ec_schedule` / `decimation_policy_impl` / `vn_degree` are initialised in both modes; `ec_eligible_pos` and
    `ec_forced_scratch` only in ec_mode.

## Stage 1 — lib implementation (2026-12-31)

- Worktree `/home/pj9034/channel-code-lib2/.claude/worktrees/bsd-completion`, branch `feature/bsd-completion`
  from 06e3651, **commit f6c73a9** (`f6c73a986b8fbc1977aa0426d0b5ed6c4360c5ad`, local, not pushed).
- Build: out of tree `build/bsdc-cp313` (conda `asced` cmake/gcc 14.3, pybind11 from the uv cache read only,
  FETCHCONTENT disconnected, nlohmann_json source of the isit-ablation build, Release -O3; compile flags identical to
  `noms-cp313` except the include path of the worktree). Overlay package `build/bsdc-cp313/pkg`
  (`__init__.py`/`py.typed` copied from noms-cp313). **.so md5 51dac651f10bca673600d9307db34f89.** No uv.
- Diff vs 06e3651 (406+/1-): `Beam_Search_config` gets `bsd_completion` (off | on_failure | after_rounds),
  `bsd_completion_rounds` (R), `bsd_completion_prune` (bool); `Beam_Search_Decoder::bsd_complete_paths()`;
  trigger in `decode()` after the stop test and the after-chunk rescoring, before the budget check; harvest branch;
  latency += completion latency; per-frame counters exported by `decode_batch` as `info["bsd_completion"]`
  (int64, columns triggered, round, paths, pruned, found, effort, latency, cons_in, output_source).
  Reused unchanged: `ec_complete_leaf()` (settle + decimation + forced-HD check + registration),
  `ec_register()`, `Decimation_Schedule`, `Max_Abs_LLR_Decimation_Policy`, all `ec_*` completion knobs.
- Lib unit tests: existing suites pass unchanged (beam search 4,181,100 assertions / 67 cases before the new tests;
  4,206,952 / 69 with them; msa_offset 332,445; degree1 18). New Catch2 cases `[bsd_completion]`: golden checksum
  with "off" (+ completion knobs set) = recorded beam golden 0x27f2b72c0c4bdf1c; config validation; trigger round,
  untouched trajectory when not triggered, effort/latency accounting, min-D output, fallback word.
- Local smoke on TEST batch 0 at 3.0 dB (2000 frames, smoke only, not used for any selection): off = same FE/effort
  as expected; on_failure triggered on all 8 BSD failures, consistent path present in 0/8, no codeword found;
  after_rounds 8 (256 leaves, consistent leaf present in 24/24) fixed 3 and broke 7 frames.

## Stage 2 — bit-identity proof (2026-12-31, local, 32 threads)

- Script `sweeps/sec4c_bsdc_bitid.py` (common module `sweeps/sec4c_bsdc_common.py`). BSD-256 and BSD-1024 (5G
  parameters, mode off) on TEST batch 0 (20000 frames) at 2.5 / 3.0 / 3.5 dB, decoded once with the base overlay
  (06e3651, md5 26032045…) and once with the bsdc overlay (f6c73a9, md5 51dac651…); `check_lib` verified both builds.
- Result `RESULTS/sec4c_bsdc/bitid/bitid.json`: **bit-identical on every frame and field** (decoded word, converged,
  oracle outcome, effort, latency, 5 scored counters, peak, split counts by VN type) at all 6 (B, SNR) points
  = 120,000 frame decodes; FE 366/318, 72/59, 9/6 (B256/B1024 at 2.5/3.0/3.5 dB).
- bsdc lib with mode off but every completion knob set to EC's values: identical as well; its per-frame
  `bsd_completion` rows are idle (triggered 0, cons_in −1, source = 0 if converged else 2) on every frame.
- Cross-check of the base dump against the published per-frame data of batch 0 (RESULTS/isit_ec128 main bsd256,
  job 620252; RESULTS/isit_ec128_bigB b1024, job 620686): llr_sha1, effort, latency, peak, scored, conv, outcome
  and the wrong words of every stored frame, and the effort / latency histograms of the trivial frames, all equal.
- Earlier smoke frames (TEST batch 0, 2000 frames) were only a functional smoke; no selection uses TEST frames.

## Stage 3 — runner, local pilot, screening wave 1 submitted (2026-12-31)

- New files: `sweeps/sec4c_bsdc_run.py` (one config × one SNR per manifest task; per-frame npz of non-trivial
  frames incl. the 9 `bsd_completion` columns; totals in shard json), `sweeps/sec4c_bsdc_configs.csv` (named
  configs), `sweeps/sec4c_bsdc_make_manifests.py`, `sweeps/sec4c_bsdc_array.sbatch`.
- Local pilot (role bsdc_screen batch 0, 3.0 dB, 20000 frames, 32 threads; cost only, scratch output):
  core time B256 ≈ 9.5 ms/frame, B1024 ≈ 19 ms/frame; RSS 1.6 / 5.8 GB. Observations (one batch, not used for
  selection): variant A triggers on 62/64 B256 errors but every triggered frame has cons_in = 0 (transmitted
  codeword already pruned from all live paths) → 0 recovered; B with R = 8 (256 unpruned leaves, cons_in = 1)
  recovers 23 but breaks 46 frames that BSD solves later (no codeword from the transmitted-path completion).
- Screening wave 1: 51 configs (sweeps/sec4c_bsdc_configs.csv rows 1–51) × {3.0 dB: role bsdc_screen batches
  0–5 = 120k frames, 3.5 dB: batches 0–39 = 800k frames}; manifest `sweeps/sec4c_bsdc_screen1_manifest.csv`
  (102 tasks). Estimated ≈ 60 core-h.
  `sbatch --array=1-102%30 sweeps/sec4c_bsdc_array.sbatch sweeps/sec4c_bsdc_screen1_manifest.csv RESULTS/sec4c_bsdc/screen`
  → **job 622957**.

## Stage 4 — screening wave 1 results (job 622957: 102/102 COMPLETED, 87.0 core-h by sacct CPUTimeRAW)

Tables: `RESULTS/sec4c_bsdc/screen/screen1.{json,md}` (`sweeps/sec4c_bsdc_screen_report.py`). Frames: role
bsdc_screen, 3.0 dB 120k (BSD-256 388 FE, BSD-1024 299 FE), 3.5 dB 800k (318 / 234 FE). Ratio = FE / FE of
ordinary BSD of the same B on the same frames.
- **Variant A is useless at T = 155**: on every BSD no-codeword failure (370/388 and 300/318 for B256) the
  transmitted codeword is inconsistent with every live path (cons_in = 0) → 0 recovered at both SNRs and both B;
  +3–6 % mean effort, worst latency 200. Matched budget (T 105 + completion / T 115 + settle-0 completion): ≤ 3
  frames fixed. Pruning first (S2 to W): same.
- **Variant B**: early completion keeps the transmitted path (cons_in = 1 for R ≤ log2 B) but completes it
  correctly only in 51–75 % of the triggered frames (failure = no codeword, rarely a wrong one) and breaks frames
  that BSD would solve later (median BSD latency of broken frames 90–110); late completion (R ≥ 14) finds the
  transmitted path pruned. Best: B1024 R = 10 (all 1024 unpruned leaves): ratio 0.853 / 0.803 (s10), 0.876 /
  0.821 (s0), +42 / +32 % mean effort, worst latency 105. B256: R = 8 (all 256 leaves) 1.30 / 1.49 (worse);
  R = 12 with uniform-8 / 10-it. / settle-20 completion 0.96–1.02 / 0.90–0.92. Pruning before completion is
  always worse (removes the transmitted path). Variant B never exceeds the BSD worst latency for R ≤ 20.
- Note: wave 2 writes its task markers into the same `RESULTS/sec4c_bsdc/screen/tasks/` (task ids restart at
  1); the per-config shard jsons (with stage, task, Slurm ids) are the provenance of record.

## Stage 5 — screening wave 2 submitted

- `sec4c_bsdc_common.py`: new config column `hard` (empty / 1 = hard freeze as before; 0 = soft ±clamp_llr = ±30
  decimation prior, `ec_hard_decimation = False`). Wave-1 rows unchanged (hard = 1).
- 24 configs (configs.csv rows 52–75): completion strength at the depths where the transmitted path survives
  (B256 R 8 / 11 / 12 / 13, B1024 R 9 / 10 / 11): uniform 8 / 16 chunks, 10 it. per step, soft decimation;
  every config has worst-case latency ≤ 155 (checked from the schedule).
  `sbatch --array=1-48%30 sweeps/sec4c_bsdc_array.sbatch sweeps/sec4c_bsdc_screen2_manifest.csv RESULTS/sec4c_bsdc/screen`
  → **job 623075**.

## Stage 6 — screening wave 2 results (job 623075: 48/48 COMPLETED, 45.7 core-h)

Tables: `RESULTS/sec4c_bsdc/screen/screen12.{json,md}` (waves 1 + 2). Completion strength is the main lever:
- **B1024, R = 10 (all 1024 unpruned leaves)**: uniform 16 chunks (s10, 5 it.) ratio **0.622 / 0.551** (3.0 /
  3.5 dB) vs BSD-1024, +73 / +55 % mean effort, worst latency 135; uniform 8 × 10 it. 0.656 / 0.564 (same
  effort / latency); uniform 8 × 5 it. 0.759 / 0.679 (+37 / +29 %, latency 100); EC's geometric 0.853 / 0.803.
  Soft (±30) decimation: no better than hard at equal schedule (0.73–0.78 / 0.69–0.71; u8 di10 0.649 / 0.585).
  R = 9 (512 leaves) and R = 11 (after the first prune) are worse (0.94–1.24 / 0.98–1.38; 0.99 / 1.00).
- **B256**: best R = 12 with uniform 8 × 10 it. 0.933 / 0.830 (+0.4 / +0.7 % effort, latency 145) or uniform 16
  0.915 / 0.852; R = 8 (all 256 leaves) stays ≥ 1.0 even with stronger completion (u8 di10 1.003 / 1.132).
- Reference (TEST, EC128 study): EC / BSD-256 FE ratio 0.50 / 0.39 at 3.0 / 3.5 dB. On the screening frames,
  BSD-1024 / BSD-256 = 0.77 / 0.74 → B1024 R10 u16 ≈ 0.48 / 0.41 of BSD-256, i.e. about EC's level.

## Stage 7 — screening wave 3 submitted (job 623123)

- `sec4c_bsdc_run.py`: task markers now `<stage>_task<NNNN>.json` (no collisions between waves).
- 15 configs (configs.csv rows 76–90): B256 R 9 / 10 / 11 with u16, R 12 s0 u18; B1024 R 10 s0 u16 / s0 u20 /
  s10 u18 (all worst latency ≤ 150); unconstrained-latency headroom points (u16 × 10 it., u32: worst latency
  215–230) for B256 R 10 / 12 and B1024 R 10; exploratory B512 (W0 256, W 64): off, R 9 u16, R 9 u8 × 10 it.
  `sbatch --array=1-30%30 sweeps/sec4c_bsdc_array.sbatch sweeps/sec4c_bsdc_screen3_manifest.csv RESULTS/sec4c_bsdc/screen`

## Stage 8 — screening wave 3 results (job 623123: 30/30 COMPLETED, 29.7 core-h)

Tables: `RESULTS/sec4c_bsdc/screen/screen123.{json,md}` (all three waves; 90 configs).
- B1024 R 10: u16 s10 0.622 / 0.551 (lat 135, +73 / +55 %); **u16 s0 0.652 / 0.564 (lat 125, +62 / +48 %)**; u18 /
  u20 no better; unconstrained headroom small: u16 × 10 it. 0.572 / 0.513 (lat 205, +144 / +109 %), u32 0.602 /
  0.543 (lat 210).
- B256: R 10 u16 0.928 / 0.858, R 11 u16 0.905 / 0.865, R 12 s0 u18 0.923 / 0.833, R 12 u8 × 10 it. 0.933 / 0.830
  (all +0–3 % effort, lat ≤ 145); unconstrained (u32 / u16 × 10 it.) 0.90–0.91 / 0.80–0.83. R 9 ≈ 1, R 8 > 1.
- B512 (exploratory, W0 256): R 9 u16 0.742 / 0.843 vs BSD-512 (+65 / +52 %).
- Settle: at trigger time every leaf has just run its round-(R+1) chunk (5 it.) after its last split, so EC's settle
  run is redundant; s0 vs s10 is within noise → candidate rule without settle.

## Stage 9 — validation on independent frames submitted (job 623183)

Role bsdc_valid (12), same batch ranges (3.0 dB 120k, 3.5 dB 800k frames). Configs: B256_off, B256_B10_s0_u16
(new, = the B1024 rule), B256_B10_s10_u16, B256_B12_s0_u18, B256_B12_s10_u8_di10, B1024_off, B1024_B10_s0_u16,
B1024_B10_s10_u16, B1024_B10_s10_u16_di10 (unconstrained), B1024_B10_s10 (EC's completion parameters).
`sbatch --array=1-20%30 sweeps/sec4c_bsdc_array.sbatch sweeps/sec4c_bsdc_valid_manifest.csv RESULTS/sec4c_bsdc/valid`

## Stage 10 — validation results (job 623183: 20/20 COMPLETED, 21.3 core-h) and selection

Table `RESULTS/sec4c_bsdc/valid/valid.{json,md}` (role bsdc_valid, 3.0 dB 120k / 3.5 dB 800k frames; ratio vs ordinary
BSD of the same B on the same frames):
| config | 3.0 dB ratio | 3.5 dB ratio | Δ effort | worst latency |
|---|---|---|---|---|
| B1024_B10_s0_u16 | 0.679 | 0.660 | +63 / +41 % | 125 |
| B1024_B10_s10_u16 | 0.664 | 0.620 | +74 / +48 % | 135 |
| B1024_B10_s10_u16_di10 (unconstrained) | 0.607 | 0.625 | +146 / +94 % | 205 |
| B1024_B10_s10 (EC's completion parameters) | 0.900 | 0.845 | +43 / +28 % | 105 |
| B256_B10_s0_u16 | 0.943 | 0.938 | −0 / +1 % | 125 |
| B256_B10_s10_u16 | 0.957 | 0.941 | +2 / +2 % | 135 |
| B256_B12_s0_u18 | 0.905 | 0.868 | +1 / +0 % | 145 |
| B256_B12_s10_u8_di10 | 0.957 | 0.878 | +1 / +0 % | 145 |
Validation confirms the screening ranking (B1024 R10 u16 ≈ 0.62–0.68; settle 0 vs 10 within noise, s10 ~3–4 % fewer FE
for +10 % effort). Selection (simplest rule; every one has worst latency ≤ 155 = it is its own matched-budget version):
- **B1024_B10_s0_u16** — after R = 10 ordinary rounds (no codeword yet), every one of the 1024 unpruned leaves is
  completed: 16 steps of (hard-fix the ⌈U0/16⌉ most reliable unassigned bits; one ordinary 5-it. BP round).
- **B256_B10_s0_u16** — the same rule at B = 256 (128 leaves after the first prune).
- **B256_B12_s0_u18** — the best matched B256 configuration (R 12, 18 steps; worst latency 150).

## Stage 11 — TEST submitted (job 623203)

`sweeps/sec4c_bsdc_test_manifest.csv` (39 tasks: 3 configs × 2.0–4.0 dB; shards 1/1/1/2/8; paired batches of
sweeps/isit_ec128_bigB_batches.json, extension batches until ≥ 300 FE).
`sbatch --array=1-39%30 sweeps/sec4c_bsdc_array.sbatch sweeps/sec4c_bsdc_test_manifest.csv RESULTS/sec4c_bsdc/test`

## Stage 12 — TEST results (job 623203: 39/39 COMPLETED, 63.6 core-h) and deliverables

- `RESULTS/sec4c_bsdc/test_report.json` (`sweeps/sec4c_bsdc_test_report.py`; llr_sha1 of every paired batch asserted
  equal to the reference runs; ≥ 300 FE asserted at every point). B1024_B10_s0_u16: FE 817 / 459 / 336 / 351 / 358
  at 2.0–4.0 dB (4.0 dB: 350 on the paired frames + 8 on 43 extension batches); required Eb/N0 2.536 / 3.115 / 3.605
  dB at 1e-2 / 1e-3 / 1e-4; gains vs BSD-256 +0.137 / +0.158 / +0.162, vs BSD-2048 +0.045 / +0.037 / +0.038, vs EC
  −0.010 / −0.024 / −0.027 dB; 93 / 87 / 86 % of the EC gain; NN-MBS −0.125 / −0.067 dB. B256 R 10 / R 12: +0.008–0.020
  / +0.019–0.029 dB vs BSD-256.
- Deliverables: `REPORT.md`, `screening_tables.md`, `summary.json` (= RESULTS/sec4c_bsdc/summary.json),
  `figures/preview_ccsds128_bsdc.{pdf,png}`, `files_to_commit.txt`.
- Total measured cluster cost 247.3 core-h (5 array jobs, all tasks COMPLETED) + ≈ 0.5 core-h local.
- Published figure data unchanged: `md5sum -c docs/isit/sec4c_ccsds128/figdata_md5_before.txt` → all 67 OK.
- Task 1's `RESULTS/sec4c_rt2048/summary.json` did not exist at the end of this study → retuned BSD-2048 is
  "pending" in the figure and not compared in REPORT.md (rerun `sec4c_bsdc_figure.py` once it exists).
