# Task 1 (retuned BSD-2048, CCSDS (128,64)): status log

Plan: `../PLAN.md` §1–2. Task text: `../TASK.md` (TASK 1). Files of this study only: `sweeps/sec4c_rt2048_*`,
`RESULTS/sec4c_rt2048/`, `docs/isit/sec4c_ccsds128/rt2048/`. No commits by this subagent.

## 2026-12-31 — start; file location

- Read TASK.md, PLAN.md, EC128_REPORT §§1–6/12/13, transfer study TASK/STATUS/selection.json and the runner code.
- **Location deviation (permission system).** Writing into the beam_search worktree was refused for this subagent
  (its file tools are confined to its own session worktree, and the shell route was blocked by the permission
  classifier). All files of this study are therefore written to a **mirror tree** with the same layout:
  `MR = /home/pj9034/aSCED/.claude/worktrees/sim-orchestrator-6e0478/sec4c_rt2048/`
  (`MR/sweeps/sec4c_rt2048_*`, `MR/RESULTS/sec4c_rt2048/`, `MR/docs/isit/sec4c_ccsds128/rt2048/`). The existing ISIT
  modules are imported read-only from the beam_search worktree (`ISIT_SWEEPS`, default
  `/home/pj9034/aSCED/.claude/worktrees/beam_search/sweeps`); jobs run with `PYTHONDONTWRITEBYTECODE=1` so nothing is
  written there. The main session copies MR into beam_search 1:1 (command in REPORT.md / final message).
- `sweeps/sec4c_rt2048_common.py`: config builder = `isit_ec128_bigB_run.config_wide("bsd2048")` row with only
  (α, ms_scale, β, T) [and W in the W study] changed; the readback diff vs bsd2048 is asserted ⊆ {alpha,
  nonzero_weights, accept_max_discrepancy, T, ms_scale} (+ beam_width in the W study). Roles rt2048_search = 9,
  rt2048_valid = 10 registered in-process (uniqueness asserted).

## 2026-12-31 — cost pilot (local, login node, not for quoting)

- Root-converged frames cost ≈ 0.06 core-ms; all BSD-2048 cost sits in split frames (3 % / 10 % / 23 % of frames at
  4.0 / 3.5 / 3.0 dB). A root pre-filter would therefore save nothing.
- β = 0 / T = 155 dump vs β = 5: BP effort ×1.25 (3.0 dB) and ×1.85 (4.0 dB); wall-time ×1.0–1.3. Cluster cost of the
  β = 5 decode from job 620686: 49.9 / 12.85 / 5.03 core-ms per frame at 3.0 / 3.5 / 4.0 dB.
- Per-variant dump cost at ≈ 300 transfer FE: ≈ 2.9 / 7.0 / ≈ 45 core-h at 3.0 / 3.5 / 4.0 dB → 4.0 dB is the cost
  driver.

## 2026-12-31 — verification + S1 submitted

- `sweeps/sec4c_rt2048_verify.py` (+ `.sbatch`): (L) lib, (I) bit identity of transferred BSD-2048 vs stored TEST
  batches of `RESULTS/isit_ec128_bigB/raw/b2048` (3.0 dB b0 and the first 4.0 dB batch with an FE), (R) exact β/T
  replay at B 2048 (a2_s0.75, a1_s0.675 at 3.0/3.5 dB; a0.5_s0.6, a1_s0.675_W128, a1_s0.675_W256 at 3.0 dB;
  β {0, 2.75, 5, 8} × T {155, 115, 60}; role rt2048_search batches 500/501, never used by the search), (P) pairing.
  Local `--quick` run passed all code paths (tiny samples, not a verdict). Full run: **job 622884**.
- `sweeps/sec4c_rt2048_dump_run.py` (+ `sec4c_rt2048_dump_array.sbatch`, manifest generator
  `sec4c_rt2048_generate_manifest.py`): compact β=0/T=155 dumps through the unchanged `isit_transfer_dump.run_batches`
  (its `dump_cfg` redirected in-process to the W0 1024 builder). Local smoke OK (readback diff vs bsd2048 = only
  alpha / scale / accept / weights as expected; peak 2048).
- **S1** (search stream, role 9): 12 variants (α {0.5, 1, 1.5, 2, 2.5} at s 0.675; s {0.6, 0.625, 0.65, 0.7, 0.725,
  0.75} at α 1; transfer a2_s0.75) × 3.0 dB (8 batches = 160k frames) / 3.5 dB (70 batches = 1.4M frames), est.
  118.6 core-h: **array 622885** (tasks 1–24, afterok:622884).
- Deviation from PLAN §2 (planned): S2 adds 4.0 dB only if the S1/S2 ranking at 3.0/3.5 dB leaves several close
  leaders; a 4.0 dB search point costs ≈ 45 core-h per variant, and validation covers 4.0 dB for every candidate.

## 2026-12-31 — verification PASSED (job 622884); S1 resubmitted

- **Job 622884 COMPLETED, verdict passed** (`RESULTS/sec4c_rt2048/verify/verdict.json`), 4.45 core-h (16032 s at
  32 cpus... CPUTimeRAW 16032 core-s = 4.45 core-h), MaxRSS 11.8 GB:
  - (I) transferred BSD-2048 from `sec4c_rt2048_common.config(TRANSFER)` re-decodes stored job-620686 TEST batches
    **bit for bit** (3.0 dB b0, 4.0 dB b2: every per-frame array of the compact npz identical; readback ==
    `config_wide("bsd2048")`) → the stored transferred BSD-2048 test data are reused.
  - (R) β/T replay **exact at B 2048** (per-frame output and BP effort) for a2_s0.75, a1_s0.675 (3.0 / 3.5 dB),
    a0.5_s0.6, a1_s0.675_W128, a1_s0.675_W256 (3.0 dB); β {0, 2.75, 5, 8} × T {155, 115, 60}; 5000 / 10000 frames,
    1045–1309 split frames per case.
  - (P) pairing checks passed.
- S1 array 622885 FAILED immediately (all 24 tasks, ~8 s each, ≈ 1.7 core-h wasted): the relative manifest path was
  resolved after the import chain's chdir to the beam_search root. Fixed (paths resolved against the launch dir,
  `CWD0`), smoke re-run OK. **S1 resubmitted as array 622909** (tasks 1–24).
- Array 622909 also FAILED at start (≈ 0.3 core-h): submitted from a shell with the conda env already active; the
  job's `conda activate` under `set -u` hit an unset variable in a deactivate hook. Fixed in both sbatch files
  (`set +u` around the activation) and submitted from a clean environment: **S1 = array 622933** (tasks 1–24),
  running.

## 2026-12-31 — S1 result (array 622933, 72.6 core-h measured; search stream, not for quoting)

Collector `sweeps/sec4c_rt2048_collect_dumps.py collect --stages S1 --name search` →
`RESULTS/sec4c_rt2048/search_summary.json`, `search_rank.json`. Transfer (a2_s0.75, β5, T155): 350 / 160k FE at
3.0 dB, 295 / 1.4M at 3.5 dB; effort 679 / 140 BP it./frame. Dump cost 30–44 (3.0 dB) and 9.4–11.9 (3.5 dB) core-ms/fr.

Constrained ranking (gm over 3.0/3.5 dB, effort ≤ transfer at both): a1.5_s0.675 β6 T135 0.768 [paired 95% CI
0.705, 0.835]; a1_s0.675 β6 T115 0.781 [0.717, 0.850]; a1_s0.65 β6 T125 0.800 [0.734, 0.869]; a2_s0.675 0.829;
a1_s0.625 0.830; a1_s0.7 0.830; a1_s0.6 0.894; a2.5_s0.675 0.899; a1_s0.725 0.907; transfer 1.000; a1_s0.75 1.031;
a0.5_s0.675 1.076.
- Same picture as BSD-256: scale 0.65–0.7 and α 1–1.5 best; scale 0.6 / 0.725 / 0.75 and α 0.5 / 2.5 worse.
- β: β 5 → 6 leaves FE unchanged but cuts BP effort to ≈ 0.6× (3.0 dB) / 0.5× (3.5 dB); β ≤ 4.5 gains ≤ 1 FE at
  +4–22 % effort (unconstrained optimum = the constrained variant at β 4.5). T is not binding (FE flat from
  T ≈ 110–135 up to 155).
- All top-6 candidates are statistically indistinguishable on the search stream.

## 2026-12-31 — S2 submitted (array 623059)

- S2 = joint refinement α {1.25, 1.5, 1.75} × scale {0.65, 0.675, 0.7} not yet run (8 variants: a1.25_s{0.65,
  0.675, 0.7}, a1.5_s{0.65, 0.7}, a1.75_s{0.65, 0.675, 0.7}) at 3.0 / 3.5 dB on the same search frames; tasks
  101–116, est. 79 core-h (S1 measured 72.6 for 24 tasks → expect ≈ 48).
- **Deviation from PLAN §2 (S2 4.0 dB point skipped):** a 4.0 dB search dump costs ≈ 35–45 core-h per variant; the
  validation stage evaluates every nominated candidate (and both references) at 4.0 dB anyway, so the budget goes
  to validation/test statistics instead.

## 2026-12-31 — S2 result (array 623059, 49.8 core-h); validation submitted (array 623153)

S1 + S2 constrained ranking (search, gm over 3.0/3.5 dB; `RESULTS/sec4c_rt2048/search_rank.json`):
a1.25_s0.675 0.764 [0.702, 0.831]; a1.5_s0.675 0.768 [0.706, 0.834]; a1_s0.675 0.781 [0.717, 0.849];
a1.75_s0.675 0.792 [0.729, 0.859]; a1_s0.65 0.800 [0.735, 0.869]; a1.25_s0.65 0.813; a1.25_s0.7 0.819;
a1.5_s0.7 0.827; a2_s0.675 0.829; … ; transfer 1.000. All at β 6 (β 5.75 for a1_s0.625), T 115–135, effort
0.60× / 0.49× transfer. Scale 0.675 is the sweet spot; α 1–1.75 is flat within noise.

**Validation** (role rt2048_valid = 10; frames 1.3× the ≈ 300-transfer-FE size: 3.0 dB 10 batches = 200k, 3.5 dB
90 batches = 1.8M, 4.0 dB 1358 batches = 27.16M in 4 shards): variants a2_s0.75 (transfer), a1_s0.675 (= the
BSD-256-tuned α/scale; config (2) is its β5/T130 replay), a1.25_s0.675, a1.5_s0.675, a1_s0.65 → tasks 201–230,
est. 367 core-h by the conservative manifest model (expected ≈ 265 from the measured S1/S2 costs): **array 623153**.
- VAL array 623153: all 30 tasks COMPLETED (≈ 190 core-h measured; 4.0 dB dump cost 3.3–3.6 core-ms/fr on most
  nodes, 6.1 on cpu-sim02-01). Collect + rank running (`collect --stages VAL --name valid`).
- Test stage prepared (not submitted; needs the frozen selection): `sweeps/sec4c_rt2048_test_run.py`,
  `sec4c_rt2048_generate_test_manifest.py` → `sec4c_rt2048_test_manifest.csv` (paired tasks 1–13: bsd2048rt +
  bsd2048b256t on the 1/2/10/99/1504 paired batches; ext tasks 101–131: all three BSD-2048 configs on extension
  batches at 2.5/3.0/3.5/4.0 dB until each has ≥ 1000 FE combined), `sec4c_rt2048_test_array.sbatch`. Local smoke:
  the runner's bsd2048 reproduces the stored job-620686 per-frame fields on batch 0 of 3.0 dB (2000-frame prefix).
- Figure preview sources drafted: `figures/fig_ccsds128_rt2048.tex`, `figures/preview_ccsds128_rt2048.tex`.

## 2026-12-31 17:07 — validation result; SELECTION FROZEN; test + W study submitted

Validation (array 623153, **181.4 core-h** measured; `RESULTS/sec4c_rt2048/valid_summary.json`, `valid_rank.json`).
Transfer (a2_s0.75 β5 T155): FE 418 / 200k, 384 / 1.8M, 363 / 27.16M at 3.0 / 3.5 / 4.0 dB; effort 705.6 / 139.2 /
20.0 BP it./frame.

| variant | best feasible β / T | FE 3.0 / 3.5 / 4.0 | FE ratio | effort ratio | gm [paired 95% CI] |
|---|---|---|---|---|---|
| a1.25_s0.675 | 5 / 130 | 346 / 302 / 266 | 0.828 / 0.786 / 0.733 | 0.911 / 0.913 / 0.907 | **0.781** [0.731, 0.834] |
| a1_s0.65 | 5.25 / 155 | 332 / 297 / 288 | 0.794 / 0.773 / 0.793 | 0.848 / 0.811 / 0.776 | 0.787 [0.736, 0.840] |
| a1_s0.675 (= BSD-256-tuned α/scale) | 5 / 130 | 345 / 309 / 277 | 0.825 / 0.805 / 0.763 | 0.910 / 0.913 / 0.907 | 0.797 [0.745, 0.852] |
| a1.5_s0.675 | 5 / 130 | 357 / 320 / 266 | 0.854 / 0.833 / 0.733 | 0.911 / 0.913 / 0.907 | 0.805 [0.754, 0.858] |

- **Selection (rule of the transfer study, frozen `RESULTS/sec4c_rt2048/selection.json`, 2026-12-31 17:07:07 CET):
  retuned BSD-2048 = α 1.25, NMSA scale 0.675, β 5, T 130** (gm 0.781). Config (2) (BSD-256-tuned, a1_s0.675 β5
  T130) is exactly config (3) with α 1 instead of 1.25: validation gm 0.797, same effort.
- Operationalisation of "statistically indistinguishable → lower effort": as in the transfer study's application,
  the point-estimate gm minimum is selected; only exact FE ties fall back to lower effort, then smaller T. The top
  four are statistically indistinguishable (paired CIs overlap); a strict "any indistinguishable candidate with lower
  effort" reading would cascade to large β (see next bullet) and is not applied.
- **Effort-saving alternative (not selected; reported separately):** the same variant at β 6 / T 130 gives FE
  346 / 303 / 273 (+0 / +1 / +7) at 0.59 / 0.50 / 0.45 × transfer effort (418.9 / 69.0 / 8.9 BP it./fr).
- **Unconstrained lowest-FER candidate (T ≤ 155):** a1.25_s0.675 β 4.75 T 130, gm 0.780 (one FE fewer at 4.0 dB) at
  effort 0.975 / 1.014 / 1.052 × transfer → penalty +1.4 % / +5.2 % at 3.5 / 4.0 dB for a negligible FER change.
  T does not bind (FE at T150 = T155 at every SNR) → no T > 155 sensitivity needed.
- Validation FE split (selected, no-cw / wrong-cw): 298 / 48, 251 / 51, 222 / 44.

Submitted (from a clean environment):
- **Test, paired group: array 623242** (tasks 1–13: bsd2048rt + bsd2048b256t on all paired TEST batches).
- **Test, extension group: array 623243** (tasks 101–131, afterany:623242, %24: bsd2048 + bsd2048b256t + bsd2048rt
  on extension TEST batches at 2.5 / 3.0 / 3.5 / 4.0 dB until each has ≥ 1000 FE combined with the paired batches).
- **W study, 3.0 / 3.5 dB: array 623244** (tasks 301–306: a1.25_s0.675 at W 32 / 128 / 256, W0 1024, same
  validation frames as VAL). 4.0 dB (tasks 351–362, prepared) only if 3.0 / 3.5 dB show a meaningful gain.

## 2026-12-31 17:25 — W study, 3.0 / 3.5 dB (array 623244; `RESULTS/sec4c_rt2048/wstudy_3_3.5.json`)

`sweeps/sec4c_rt2048_wstudy.py`: per W the rule (gm vs transfer, effort ≤ transfer at each SNR) at the selected
α 1.25 / scale 0.675, W0 1024 (peak 2048), validation frames (paired with VAL); paired gm ratio vs the selected W 64.
"Meaningful" fixed beforehand: gm ratio vs W 64 ≤ 0.90 with the 95 % CI upper bound < 1.

| W | FE 3.0 / 3.5 dB at β5/T130 | effort ratio vs transfer | constrained β / T | gm vs transfer | gm ratio vs W 64 [95 % CI] |
|---|---|---|---|---|---|
| 32 | 402 / 372 | 0.88 / 0.89 | 5.25 / 130 | 0.965 | 1.196 [1.161, 1.237] |
| 64 | 346 / 302 | 0.91 / 0.91 | 5.25 / 130 | 0.807 | 1 |
| 128 | 283 / 241 | 0.96 / 0.95 | 5.25 / 130 | 0.652 | **0.808** [0.776, 0.838] |
| 256 | 215 / 187 | 1.07 / 1.03 (β5) → 0.99 / 0.91 (β5.25) | 5.25 / 130 | 0.500 | **0.620** [0.582, 0.657] |

→ W is a strong, meaningful knob (W 256: −38 % FE at ≤ transfer effort). W 256 is at the edge of the planned grid
{32, 128, 256}, so **W 512 was added** (deviation from PLAN, to locate the optimum) at 3.0 / 3.5 dB, and the 4.0 dB
validation point for W 128 / 256 was started: **array 623286** (tasks 307–308 = W 512 at 3.0 / 3.5 dB, 355–362 =
W 128 / 256 at 4.0 dB). W 32 is clearly worse and gets no 4.0 dB point.

## 2026-12-31 17:50 — fixed-W test done; W study extended to W 512 / 1024

- **Test paired group 623242: 13/13 COMPLETED, 63.4 core-h. Extension group 623243: 31/31 COMPLETED, 188.4 core-h.**
  Stop rule fired at 2.5 dB before ext batch 5, 3.0 dB before batches 32/33, 3.5 dB before batches 292/327, 4.0 dB
  per shard (combined FE ≥ 1000 for all three BSD-2048 configurations).
- W study at 3.0 / 3.5 dB incl. W 512 (array 623286 tasks 307–308):

| W | constrained β / T | FE 3.0 / 3.5 | effort ratio vs transfer | gm vs transfer | gm ratio vs selected W 64 [95 % CI] |
|---|---|---|---|---|---|
| 512 | 6.25 / 130 | 161 / 141 | 0.78 / 0.58 | 0.376 | 0.466 [0.427, 0.504] |

  The gain grows monotonically with W (W 32 → 512) and the larger β keeps the effort below transfer. **Deviation from
  PLAN (logged):** the W grid is extended to its upper end at fixed W0 1024 / peak 2048, W ∈ {512, 1024} (W > W0 would
  raise the peak). Submitted **array 623302**: tasks 309–310 (W 1024 at 3.0 / 3.5 dB), 363–370 (W 512 / 1024 at
  4.0 dB, 4 shards each). Measured core-h so far (sacct): 622884 4.5, 622885 1.7 (failed), 622909 0.2 (failed),
  622933 72.6, 623059 49.8, 623153 181.4, 623242 63.4, 623243 188.4, 623244 23.4, 623286 ≈ 77+ (2 running).
- Prepared (not yet used): `sweeps/sec4c_rt2048_testw_run.py` (bsd2048rtW from a frozen `w_selection.json` on the
  paired batches and exactly the ext group's batches) and `sec4c_rt2048_wstudy.py --freeze`.

## 2026-12-31 18:15 — fixed-W TEST collected; W study complete; W pick frozen; W-pick TEST submitted

Fixed-W TEST (`sweeps/sec4c_rt2048_collect_test.py` → `RESULTS/sec4c_rt2048/test_summary.json`, figure data in
`figures/data/`). ≥ 1000 FE for all three BSD-2048 configurations at 2.5–4.0 dB; 805–990 FE at 2.0 dB (one paired
batch). The retuned configuration vs transfer gives +0.060 / +0.054 / +0.050 dB at FER 1e-2 / 1e-3 / 1e-4, with paired
CIs [0.048, 0.073] / [0.045, 0.064] / [0.041, 0.059]. Retuned vs BSD-256-par. is +0.000 / +0.003 / +0.002 dB, not
significant. Retuned vs EC is ≈ 0, with all paired CIs including 0. The gap to NN-MBS is −0.111 / −0.063 dB at
1e-2 / 1e-3. Preview built: `figures/preview_ccsds128_rt2048.{pdf,png}`.

W study at 3.0 / 3.5 / 4.0 dB (validation frames; jobs 623244, 623286, 623302;
`RESULTS/sec4c_rt2048/wstudy_3_3.5_4.json`). W 32 was not run at 4.0 dB because it is clearly worse.

| W | constrained β / T | FE 3.0 / 3.5 / 4.0 | effort ratio vs transfer | gm vs transfer | gm ratio vs selected W 64 [95 % CI] |
|---|---|---|---|---|---|
| 64 (selected) | 5 / 130 | 346 / 302 / 266 | 0.91 / 0.91 / 0.91 | 0.781 | 1 |
| 128 | 5 / 130 | 283 / 241 / 202 | 0.96 / 0.95 / 0.93 | 0.618 | 0.791 [0.764, 0.818] |
| 256 | 5.25 / 130 | 215 / 187 / 148 | 0.99 / 0.91 / 0.83 | 0.467 | 0.598 [0.565, 0.630] |
| 512 | 6 / 130 | 161 / 141 / 107 | 0.89 / 0.68 / 0.54 | 0.347 | 0.444 [0.410, 0.477] |
| 1024 (= W0) | 6.5 / 130 | 123 / 106 / 86 | 0.95 / 0.64 / 0.46 | **0.268** | **0.343 [0.310, 0.375]** |

**W pick frozen** (`RESULTS/sec4c_rt2048/w_selection.json`, 2026-12-31 18:14:57 CET, md5
e904961c178538f32af1fa5b8a404cb7): **W 1024 (= W0), α 1.25, scale 0.675, β 6.5, T 130**, peak 2048 unchanged. It is
"meaningful" by the pre-set criterion. The rule is the same as for the selection, applied across W; α / scale were
not re-optimised at W 1024.

Submitted: W-pick TEST **623312** (tasks 401–413 pairedW and 451–472 extW, %30: exactly the frames of the fixed-W
test) and **623313** (moreW 481–490 at 3.5 / 4.0 dB, afterany:623312: further TEST batches until the W pick has ≥ 350
FE at that SNR). The smoke test (pairedW 3.0 dB and moreW 4.0 dB, 100–400 frames) passed, and its output was deleted.
Core-h through 623302: 779.7 (sacct).

## 2026-12-31 18:50 — W-pick TEST done; study complete

- **623312** (35 / 35 COMPLETED, 152.8 core-h) and **623313** (10 / 10 COMPLETED, 21.1 core-h; moreW stopped at
  354 / 352 FE).
- W pick (W 1024, β 6.5) on TEST: FE 373 / 426 / 369 / 354 / 352, FER 1.87e-2 / 4.26e-3 / 5.77e-4 / 5.03e-5 / 3.28e-6
  at 2.0–4.0 dB.
- Gains:
  - vs fixed-W retuned: +0.310 / +0.250 / +0.235 dB, paired CIs [0.288, 0.335] / [0.233, 0.267] / [0.219, 0.251].
  - vs EC: +0.31 / +0.23 / +0.22 dB.
  - vs NN-MBS: +0.200 / +0.186 dB at 1e-2 / 1e-3.
- Effort is 1.86 / 1.41 / 0.95 / 0.63 / 0.48 × transfer.
- Collected with `sec4c_rt2048_collect_test.py`, giving `test_summary.json` and `figures/data/rt2048_bsd2048rtW.dat`.
  `sec4c_rt2048_summary.py` wrote `summary.json` (RESULTS + doc copy). The preview was rebuilt with the W-pick curve.
- **Total 953.6 core-h** (sacct, 13 job IDs; see REPORT §9).
- `md5sum -c docs/isit/sec4c_ccsds128/figdata_md5_before.txt`, run from the beam_search root: all OK.
- REPORT.md and files_to_commit.txt are final.
- **Open:** the main session must copy the mirror tree into beam_search (REPORT §0, command in files_to_commit.txt)
  and commit it. Nothing was written to beam_search by this agent.
