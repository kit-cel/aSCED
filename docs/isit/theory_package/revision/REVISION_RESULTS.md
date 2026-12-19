# ISIT revision: simulation results (2026-12-18)

Answers to the writing agent's "Simulation request for the ISIT revision" (`REQUEST.md`, items 1–7). Status log and
author decisions: `STATUS.md`. Generated gain / effort tables: `REVISION_TABLES.md` + `REVISION_NUMBERS.json`
(`make_revision_numbers.py`, reads the figure `.dat` files; rerun after every data rebuild). Repo worktree
`/home/pj9034/aSCED/.claude/worktrees/beam_search` (branch `beam_search`, **uncommitted**); all paths below are
repo-relative. Figure / table names follow the package (figccsds128 = request "Fig. 5(a)", fig_pruning = "Fig. 1",
fig_5g = "Fig. 2", root-convergence table = "Table III").

**Bottom line.** With the realizable 5-it. gate and fixed counters, the headline beam (B 256) gains **+0.53 / +0.46 /
+0.27 dB over aSCED-48** at FER 1e-3 / 1e-4 / 1e-5 at **0.065–0.23× its effort** (≥ 3 dB). It is 0.42–0.46× the FER of
aSCED-384 at 2.0–3.0 dB and 0.70× at 3.5 dB, but 1.40 / 2.09× at 4.0 / 4.5 dB, at 0.7–10 % of its effort at every SNR
(+0.23 / +0.10 / −0.07 dB at FER 1e-3 / 1e-4 / 1e-5) [rev 12-19: job 617756 complete]. Everything else requested is
done at ≥ 300 FE (aSCED-384 3.0–4.5 dB: 200–270 FE, its own 200-FE target); the 3000-FE target was not run (author decision).

## 0. Runs, jobs, libraries

| study | job (array; raw task ids differ, e.g. 617182_3 = 617187) | runner / collector | lib | output |
|---|---|---|---|---|
| aSCED-48, 5-it. gate, 2.0–4.5 dB | **617182** [1-6] | `sweeps/isit_gasced5_run.py` | channel-code-lib2 **bpcount-fix**: branch `fix/bpcount-on-452b949` **@e756c3e** (= 452b949 + cherry-pick 387bed1, BP counter fix), local only, overlay build `build/bpfix-cp312/pkg`, .so md5 62754bc853fd6c022a0df0dfb25beb54 | `RESULTS/isit_revision/gasced5/asced48_fp/snr*.json` |
| aSCED-384, 5-it. gate, pilot 2.0–4.5 dB | **617183** [1-6] | same | same | `gasced5/asced384_fp_pilot/` |
| aSCED-384, 5-it. gate, 3.0–4.5 dB to 200 FE | **617756** [1-8] (complete 12-19) | same, manifest `sweeps/isit_gasced5_384_manifest.csv` | same | `gasced5/asced384_fp/snr*__shard*.json` |
| beam B 256 / B 256 T105 / B 64 / B 32 / state VNs excluded / tc8 / union, 3.0–4.5 dB | **617202** [1-5,8,9,12-19] + **617203** [6,7,10,11] | `sweeps/isit_rev_beam_run.py` (decode_batch, stream role 5, T 155), `sweeps/isit_rev_beam_collect.py` | beam: channel-code-lib2 **06e3651** (abl build, .so md5 26032045…); union: **union-bpfix** branch `fix/isit-union-bpfix` **@6fbc291** (= 06e3651 + 387bed1), local only, .so md5 28856482215c33273c4f908322c1dfb9 | `RESULTS/isit_revision/beam/summary.{json,md}` |
| CCSDS (128,64) 2.0 dB beam B 256 + NMSA-155 | local run (seed 2026121720, 8 threads) | `sweeps/isit_rev_ccsds_collect.py` | `feature/isit-ablation` (off feature/beam-cap @2961076), `.venv-isit` | `RESULTS/isit_revision/ccsds/{beam,nmsa155}/` |
| CCSDS (256,128) B 2048, T 155, 2.5–4.0 dB | **617177** [2-5] | `sweeps/isit_rev_ccsds_beam.sbatch` | same | `ccsds/b2048_t155/` |
| CCSDS (256,128) EC (S1) 4.0 dB top-up | **617178** (+ original 609669_5) | `sweeps/isit_rev_ccsds_ec.sbatch` | `feature/isit-ablation` @38c9c66 | `ccsds/ec256_topup/`, pooled in `ccsds/summary.json` |
| item 7: BP cap 5, 5G, 5.0 dB, 1.5e9 frames | **617184** [1-8] | `sweeps/isit_rev_root5_run.py`, `sweeps/isit_rev_root5_collect.py` | `.venv-qb` build of worktree prune-score-qbeam @b673d77 (.so md5 db2bf61d…; old counter irrelevant: only the converged flag and the output word are used) | `RESULTS/isit_revision/root5/pooled.json` |
| Bethe prior check (no rerun requested) | 617157 | – | `feature/bethe-clamp-prior` (uncommitted, base 06e3651) | `RESULTS/bethe_cp/summary.json`, `docs/isit/BETHE_PRIOR_CHECK.md` |

The two fixed libraries (e756c3e, 6fbc291) are **local branches, not pushed**. Lib worktrees were not modified by
this package update.

## 1. Item 1 — aSCED behind a 5-it. gate; gate continuation

**Gate statement.** The initial BP decoder **stops at the gate**: it runs at most 5 iterations (NMSA 0.75 flooding,
syndrome early stop). If the syndrome is zero within 5 it., its codeword is the output; otherwise the ensemble (48 or
384 members, full parallel, each NMSA ≤ 32 it., ML among the converged members; members and caps unchanged) decodes
and the initial BP does **not** continue. Effort = BP it. actually performed (≤ 5) + member it. actually performed
(each ≤ 32), no double counting; with the fixed counter the worst case is 5 + 48·32 = 1,541 (aSCED-48) and the
measured maximum equals it.

**aSCED-48** (job 617182; `fig5g_asced48g5.dat`, Table II):

| Eb/N0 (dB) | frames | FE | FER | gate activation | mean effort (incl. BP) | BP part | ensemble part | BP-converged-wrong FE |
|---|---|---|---|---|---|---|---|---|
| 2.0 | 4,800 | 313 | 6.52e-2 | 0.780 | 1056 | 4.90 | 1051 | 0 |
| 2.5 | 15,520 | 303 | 1.95e-2 | 0.608 | 805 | 4.75 | 801 | 0 |
| 3.0 | 100,320 | 358 | 3.57e-3 | 0.399 | 522 | 4.52 | 518 | 0 |
| 3.5 | 633,504 | 304 | 4.80e-4 | 0.216 | 282 | 4.20 | 278 | 0 |
| 4.0 | 7,161,184 | 335 | 4.68e-5 | 0.092 | 122 | 3.81 | 118 | 0 |
| 4.5 | 118,447,104 | 311 | 2.63e-6 | 0.0305 | 42.4 | 3.42 | 39.0 | 0 |

**aSCED-384** (`fig5g_asced384g5.dat`):

| Eb/N0 (dB) | source | frames | FE | FER | gate activation | mean effort |
|---|---|---|---|---|---|---|
| 2.0 | pilot 617183 (reached its FE target) | 10,688 | 327 | 3.06e-2 | 0.776 | 9406 |
| 2.5 | pilot 617183 | 45,280 | 308 | 6.80e-3 | 0.606 | 7328 |
| 3.0 | **617756** (1 shard) | 255,936 | 270 | 1.055e-3 | 0.399 | 4818 |
| 3.5 | **617756** (1 shard) [rev 12-19] | 2,218,432 | 200 | 9.02e-5 | 0.216 | 2607 |
| 4.0 | **617756** (2 shards pooled) [rev 12-19] | 27,809,632 | 200 | 7.19e-6 | 0.0923 | 1117 |
| 4.5 | **617756** (4 shards pooled) [rev 12-19] | 383,285,312 | 204 | 5.32e-7 | 0.0305 | 372 |

[rev 12-19] Complete; no aSCED-384 point is flagged any more. vs the old 8-it. points the 5-it. gate is 0.91 / 0.86 /
0.66× in FER at 3.5 / 4.0 / 4.5 dB (old 8-it.: 9.92e-5 / 8.41e-6 / 8.02e-7), i.e. aSCED-384 got stronger at high SNR.

**[rev 12-19] 8-it.-gate refresh with the fixed counter** (writing-agent request 12-18; job **617765** [1-13],
`sweeps/isit_gasced5_run.py --gate-it 8`, same lib bpcount-fix @e756c3e; seeds 2026121901–06 / 2026121911–17;
`RESULTS/isit_revision/gasced8/{asced48,asced384}_fp/` → `fig5g_asced{48,384}g8f.dat`, not plotted). BP stops at 8,
members cap 32, actual iterations counted once. FER agrees with the old 8-it. runs at every SNR (|z| ≤ 1.93):

| Eb/N0 | aSCED-48 FER (FE) | effort new / old | aSCED-384 FER (FE) | effort new / old |
|---|---|---|---|---|
| 2.0 | 7.16e-2 (332) | 634 / 665 | 3.11e-2 (216) | 5455 / 5593 |
| 2.5 | 1.97e-2 (325) | 344 / 368 | 6.38e-3 (223) | 3092 / 3152 |
| 3.0 | 3.83e-3 (342) | 156 / 162 | 9.47e-4 (217) | 1363 / 1389 |
| 3.5 | 5.18e-4 (349) | 54.3 / 56.6 | 1.03e-4 (212) | 458 / 471 |
| 4.0 | 4.62e-5 (408) | 16.4 / 16.8 | 7.46e-6 (201) | 117 / 121 |
| 4.5 | 3.31e-6 (351) | 5.75 / 5.83 | 7.83e-7 (204) | 24.4 / 25.1 |

**8-it. results preserved** for comparison: `RESULTS/isit_baselines/gasced*/` (unchanged), the old `.dat` files
`fig5g_asced48g.dat`, `fig5g_asced384g.dat`, `fig1a_asced48g_snr{30,40}.dat` are still generated (data rows identical,
notes say SUPERSEDED, not plotted), and the complete pre-revision state is snapshotted in
`docs/isit/figures/data_pre_revision/` and `docs/isit/tables/pre_revision/` (+ `table_numbers.json`
`table_II_pre_revision`). 8-it. vs 5-it.: aSCED-48 FER 3.50e-3 / 4.38e-5 → 3.57e-3 / 4.68e-5 at 3 / 4 dB (1.02 / 1.07×);
gate rate 0.455 … 0.00174 → 0.780 … 0.0305; effort 665 / 368 / 162 / 56.6 / 16.8 / 5.83 → 1056 … 42.4.

## 2. Item 2 — counter fix, verification, figure/table updates, union effort

- Fix = lib commit 387bed1 (BP `iteration_count` off-by-one), cherry-picked onto 452b949 (aSCED) and 06e3651 (union).
  A run capped at 32 now contributes ≤ 32 (was 33); the initial BP ≤ 5 (was 6).
- **Small-sample verification before the grid** (`STATUS.md` 12-17; summary `VERIFY_bpfix_summary.json` in the
  orchestrator's scratchpad, not durable): decisions bit-identical to 452b949 (BP-32, BP-5, ensemble, every member);
  non-converged BP-32 / BP-5 / member now count 32 / 5 / 32 (was 33 / 6 / 33); old − new ensemble effort = number of
  non-converged members exactly (aSCED-48 3.0 dB 20k frames, 2.0 dB 4k frames; aSCED-384 3.0 dB 400 frames). Union lib:
  beam bit-identical to the abl build, aSCED decisions identical, aSCED effort ≤ 48·32 (old − fix 0…48 per frame).
- Updated: Fig. 1(a) horizontal lines (`fig1a_asced48g5_snr{30,40}.dat`: 3.57e-3 / 4.68e-5), Fig. 2 (`fig5g_asced48g5`,
  `fig5g_asced384g5`), Table II (aSCED-48 rows: ensemble rate + mean effort, worst 1,541).
- **Union** (beam B 256 + aSCED-48, aSCED triggered iff the beam spent > 200 BP it.; `fig5g_union.dat` columns
  `effort` = BP only, `effort_incl` = incl. one unit per S1-scored candidate), 3.0–4.5 dB, lib 6fbc291:

| Eb/N0 | frames | union FE | union FER | its beam FE | trigger rate | rescued / new errors | effort BP only | effort incl. scoring | paired union/beam [95 % CI] |
|---|---|---|---|---|---|---|---|---|---|
| 3.0 | 1.0e6 | 340 | 3.40e-4 | 444 | 0.109 | 104 / 0 | 192.3 | 197.3 | 0.766 [0.766, 0.780] |
| 3.5 | 8.5e6 | 358 | 4.21e-5 | 561 | 0.0296 | 204 / 1 | 48.5 | 49.3 | 0.638 [0.635, 0.651] |
| 4.0 | 7.52e7 | 404 | 5.37e-6 | 711 | 0.00514 | 308 / 1 | 11.07 | 11.16 | 0.568 [0.566, 0.578] |
| 4.5 | 5.29e8 | 328 | 6.20e-7 | 575 | 0.000528 | 247 / 0 | 4.258 | 4.264 | 0.570 [0.570, 0.580] |

  2.0 / 2.5 dB union points are the old isit_extension run (old aSCED counter, BP-only effort 1355 / 581): **flagged**.

## 3. Item 3 — common budget T = 155; T = 105 check

- Every plotted 5G beam point is a T = 155 run, or a T = 1000 run in which **no frame passed latency 155** (the lib's
  chunk = min(5, T − used) and stop test before the budget break make such runs bit-identical to T = 155; P0 replay
  check 611384). Reused this way: Fig. 1(a) #unsat B 128–2048, qbeam B 128/256/2048, S1 B 128, genie B 128 (genie B 256
  = ablation v11, T 155). Rerun at T 155: S1 B 32 / 64 / 256 (B 32 and B 64 had 21|18 and 6|1 error frames past 155),
  Fig. 2 / Table II B 256, B 64, union at 3.0–4.5 dB. CCSDS: T 155 throughout (B 2048 now T 155).
- **T = 105 vs T = 155, headline B 256, identical frames** (`beam/summary.json` pairs 'T105 vs T155'):
  3.0 dB, 1e6 frames: 444 / 444 FE, **0 / 0 discordant**, effort (incl. scoring) 120.86 vs 120.88 (BP 115.81 vs
  115.83); 4.0 dB, 4e7 frames: 404 / 404 FE, 0 / 0 discordant, effort 7.967 vs 7.968.
- **Which variants have direct T = 105 evidence:** only the **headline B 256** (this paired run + the earlier unpaired
  [BC] `RESULTS/budget_cap` run). For the #unsat / qbeam / genie rows of Fig. 1(a) the evidence is **indirect**: none of
  their frames ran past latency 105, so T = 105 would not have changed them. Every other variant (S1 B 32/64, Table I
  rows, union, CCSDS) has no T = 105 evidence; CCSDS keeps T = 155 (T = 105 adds ≤ 5 FE there, [BC]).

## 4. Item 4 — Fig. 1(a), Fig. 2 and Table II beam points

- Fig. 1(a), 3.0 / 4.0 dB (original (W0, W) settings): S1 B 32 1.13e-3 (1129 FE) / 2.39e-5 (407); B 64 7.10e-4 (710) /
  1.39e-5 (390); B 128 4.89e-4 / 1.12e-5 (reused); B 256 4.44e-4 (444) / 1.01e-5 (404). #unsat, qbeam, genie B 128:
  reused (exact, see §3); genie B 256 = Table I / Fig. 1(b) ablation row v11.
- Fig. 2 / Table II, T 155 (`beam/summary.json`): B 256 FER 4.44e-4 / 6.27e-5 / 1.01e-5 / 1.11e-6 (444 / 326 / 404 /
  396 FE; 1e6 / 5.2e6 / 4e7 / 3.56e8 frames); B 64 7.10e-4 / 9.49e-5 / 1.39e-5 / 1.45e-6 (710 / 332 / 390 / 359 FE).
- B 256 BP iterations (mean BP only / incl. scoring) 115.8 / 120.9, 29.1 / 30.0, 7.88 / 7.97, 3.94 / 3.94; B 64 80.6 /
  86.1, 22.6 / 23.7, 7.07 / 7.20, 3.88 / 3.89.
- **Scored candidates by pruning step** (`beam/summary.md`, `per_step`): 1st prune mean 245 / 244 / 243 / 242 (max 256),
  every later prune 127.6–127.7 (max 128); frames reaching a prune 1.2 % / 0.21 % / 0.025 % / 0.0017 %; full
  histogram of the number of prune stages per frame in `prune_stages_hist`.
- **Peak concurrency** p50 / p99 / p99.9 / max: 1 / 240 / 256 / 256 (3.0 dB), 1 / 32 / 248 / 256, 1 / 2 / 94 / 256,
  1 / 2 / 4 / 256.
- **Table II percentiles** (BP only; incl.-scoring tails in `table_numbers.json`): p99 / p99.9 / max 3,039 / 5,747 /
  15,350; 325 / 3,752 / 14,059; 14 / 950 / 14,066; 11 / 31 / 12,135 (worst case 16,635). Max latency 145 / 135 / 135 /
  120 ≤ T.

## 5. Item 5 — CCSDS

- **figccsds128 (request Fig. 5(a)) at 2.0 dB:** beam B 256 (unchanged 5G parameters, T 155) 7.06e-2 (325 FE / 4,606
  frames), effort 2465 BP / 2811 incl. scoring; NMSA-155 0.314 (1570 FE / 5,000 frames), effort 56.6. Beam / NMSA =
  0.22. (Buchberger's NBP-D point is not in our data.)
- **(256,128) B 2048 at T 155**, 2.5–4.0 dB: FER 1.103e-2 / 8.02e-4 / 2.54e-5 / 3.45e-7 (444 / 431 / 335 / 300 FE), effort
  BP 1903 / 326 / 35.7 / 4.69, incl. scoring 2040 / 342 / 36.7 / 4.71. vs the old T 1000 curve: FER ratio 1.08 / 0.94 /
  0.99 / 0.96, required Eb/N0 +0.01 / 0.00 / 0.00 dB → same within noise. T 1000 kept as
  `figccsds256_beam2048_T1000.dat` (superseded).
- **EC (S1) 4.0 dB** pooled to **300 FE / 1.616e9 frames = 1.857e-7** (was 1.81e-7 at 200 FE), 623 core-h total.

## 6. Item 6 — Table I paired comparisons, scoring units

Common frames, exact conditional 95 % CI (Clopper–Pearson on the discordant split with the both-wrong count fixed),
exact McNemar p; ratio = variant / headline (`tables/table_numbers.json` `table_I_paired`, footnote under Table I):

| comparison | Eb/N0 | common frames | FE variant / headline | discordant (only variant / only headline) | ratio [95 % CI] | McNemar p | effort incl. scoring variant / headline |
|---|---|---|---|---|---|---|---|
| state VNs excluded | 4.0 dB | 4.0e7 | 459 / 404 | 231 / 176 | **1.14 [1.03, 1.25]** | 0.007 | 8.16 / 7.97 |
| 8 distinct codewords (tc8) | 3.0 dB | 8.4e5 | 321 / 359 | 6 / 44 | **0.89 [0.87, 0.93]** | 3e-8 | 3183 / 121 (BP 2777 / 116) |
| T 105 vs T 155 | 3.0 / 4.0 dB | 1e6 / 4e7 | 444 / 444, 404 / 404 | 0 / 0, 0 / 0 | 1 (identical) | 1 | 120.86 / 120.88, 7.967 / 7.968 |

- Both previously "grey" (unpaired n.s.) cells become significant under pairing; the grey marks in the table are
  unchanged (author decision; noted in TABLES.md).
- **Caps:** every task had a fixed frame budget (no FE stop) and completed all its planned batches (no wall cap hit); all points ≥ 300 FE (`fe_flag` OK).
  tc8 at 3.0 dB: 8.4e5 frames in 3 shards (est. ~0.31 core-s/frame).
- **3000 FE not run:** the author decided that 300 FE per point suffices, also for these paired comparisons.
- **Scoring units:** one unit per evaluation of S1 (request: S2) or the Bethe-only score (S0) only. Table I effort
  ratios (vs the headline's incl.-scoring effort, 3.0 / 4.0 dB): qbeam 0.997 / 0.999 → **0.96 / 0.99**, channel LLR
  1.043 / 1.005 → **0.99 / 0.99**, SCL PM 1.019 / 1.001 → **0.97 / 0.99**; all other rows unchanged.

## 7. Item 7 — root count, BP-5, 5G, 5.0 dB (Table III)

1.5e9 frames (all-zero codeword, symmetric decoder), BP cap 5, 8 seeds 20261219001–008, job 617184: **converged
1,488,394,419; incorrect converged 4** (1 ML-type, 3 non-ML); detected (not converged) 11,605,581.
P(wrong | converged) = 2.69e-9, 95 % CI [7.3e-10, 6.9e-9] (Garwood on 4). Added as the 5.0 dB / 5 it cell of
`RESULTS/root_conv/README.md` (+ `summary.json` row, `sweeps/root_conv_summary.py`; other rows unchanged), copied
into the package as `tables/ROOT_CONV.md`.

## 8. Horizontal gains (dB) at common FER — only where both curves bracket the target

Log10 FER interpolated linearly in dB, subtracted unrounded, then rounded; positive = proposed better. `*` = the
interpolation interval uses a flagged point (aSCED-384 old 8-it. gate at 3.5–4.5 dB). Full table (incl. B 64 and
union vs every reference): `REVISION_TABLES.md`.

| proposed | reference | 1e-3 | 1e-4 | 1e-5 |
|---|---|---|---|---|
| 5G B 256 | aSCED-48 (5-it.) | +0.53 | +0.46 | +0.27 |
| 5G B 256 | aSCED-384 (5-it.) [rev 12-19 final] | +0.23 | +0.10 | −0.07 |
| 5G B 256 | Ye et al. | +0.46 | +0.50 | +0.45 |
| 5G B 256 | AED-11 | +0.91 | +0.86 | +0.76 |
| 5G B 256 | NMSA-155 | +0.95 | +0.94 | +0.86 |
| 5G B 256 | OSD-4 | −0.15 | −0.18 | −0.27 |
| 5G B 256 | B 64 | +0.12 | +0.11 | +0.07 |
| 5G B 64 | aSCED-48 (5-it.) | +0.41 | +0.35 | +0.19 |
| 5G union | B 256 | +0.05 | +0.09 | +0.15 |
| 5G union | aSCED-48 (5-it.) | +0.59 | +0.54 | +0.42 |
| (128,64) B 256 | NMSA-155 | +0.87 | +0.87 | – |
| (128,64) B 256 | AED-16 | +0.80 | +0.82 | – |
| (128,64) B 256 | ML database / OSD-4 | −0.74 | −0.71 | −0.68 |
| (256,128) B 256 | aSCED-31 (ungated, external) | +0.33 | +0.36 | – |
| (256,128) B 256 | AED-32 | +0.42 | +0.45 | – |
| (256,128) B 256 | NMSA-155 | +0.47 | +0.47 | – |
| (256,128) B 256 | OSD-4 (not ML) | −0.20 | −0.06 | – |
| (256,128) B 256 | EC (S1) | −0.16 | −0.16 | −0.15 |
| (256,128) B 2048 (T 155) | aSCED-31 | +0.41 | +0.46 | – |
| (256,128) B 2048 (T 155) | EC (S1) | −0.08 | −0.06 | −0.05 |
| (256,128) B 2048 T 155 | B 2048 T 1000 | +0.01 | +0.00 | +0.00 |

Required Eb/N0 (dB) at 1e-3 / 1e-4 / 1e-5, 5G: B 256 2.782 / 3.381 / 4.002; B 64 2.904 / 3.487 / 4.073; union 2.728 /
3.293 / 3.849; aSCED-48 3.317 / 3.837 / 4.268; aSCED-384 3.011* / 3.498* / 3.965*; Ye 3.237 / 3.879 / 4.448; AED-11
3.688 / 4.243 / 4.763; NMSA-155 3.736 / 4.321 / 4.860; OSD-4 2.634 / 3.196 / 3.731 ([rev 12-18] own OSD-4 over the whole range).

### Gate length: effort vs undetected errors [rev 12-19] (backs the agreed D9 wording, handoff §0)

Same aSCED decoders, gate 5 vs 8 BP it. (jobs 617756/617183 vs 617765). "BP-wrong" = frame errors where BP converged
to a wrong codeword within the gate (accepted, ensemble never runs), field `bp_conv_wrong`.

| Eb/N0 (dB) | 2.0 | 2.5 | 3.0 | 3.5 | 4.0 | 4.5 |
|---|---|---|---|---|---|---|
| aSCED-384 effort, 5-it. / 8-it. gate | 1.7× | 2.4× | 3.5× | 5.7× | 9.5× | 15× |
| aSCED-384 FER, 5-it. / 8-it. gate | 0.98 | 1.07 | 1.11 | 0.87 | 0.96 | 0.68 |
| aSCED-384 BP-wrong share of FE, 8-it. gate | 0 % | 0 % | 2 % | 4 % | 22 % | 51 % |
| aSCED-384 BP-wrong share of FE, 5-it. gate | 0 % | 0 % | 0 % | 0 % | 0.5 % | 6 % |
| aSCED-48 FER, 5-it. / 8-it. gate | 0.91 | 0.99 | 0.93 | 0.93 | 1.01 | 0.79 |
| aSCED-48 BP-wrong share of FE, 8-it. gate (5-it.: 0 everywhere) | 0 % | 0 % | 0 % | 1 % | 2 % | 12 % |

Beam analogue (I_round pilot, `iround/STATUS.md`): root convergences to a wrong codeword at 4 dB 1 / 5 / 27 / 69 /
134 / 260 for I = 4 / 5 / 6 / 7 / 8 / 10. FER ratios 5-it./8-it. above 1 (2.5 / 3.0 dB) are within ~1σ.

## 9. Effort at equal Eb/N0 (5G (132,66), mean BP iterations per frame)

Beam: BP only / incl. one unit per S1-scored candidate. aSCED: 5-it. gate, fixed counter, incl. the initial BP.
[rev 12-19] aSCED-384 3.5–4.5 dB final (job 617756); no pilot effort / 8-it. point used any more.

| Eb/N0 | B 256 | B 64 | union | aSCED-48 | aSCED-384 | NMSA-155 | FER B256/aSCED-48 | effort B256/aSCED-48 | FER B256/aSCED-384 | effort B256/aSCED-384 | FER union/B256 | effort union/B256 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2.0 | 908 / 980 | 543 / 601 | 1355 / – ᵃ | 1056 | 9406 | 30.5 | 0.217 | 0.928 | 0.462 | 0.104 | 0.961 | 1.49 (BP/BP) ᵃ |
| 2.5 | 360 / 382 | 231 / 251 | 581 / – ᵃ | 805 | 7328 | 15.3 | 0.146 | 0.474 | 0.420 | 0.052 | 0.865 | 1.61 (BP/BP) ᵃ |
| 3.0 | 116 / 121 | 80.6 / 86.1 | 192 / 197 | 522 | 4818 | 8.08 | 0.124 | 0.232 | 0.421 | 0.025 | 0.766 | 1.63 |
| 3.5 | 29.1 / 30.0 | 22.6 / 23.7 | 48.5 / 49.3 | 282 | 2607 | 5.20 | 0.131 | 0.106 | 0.695 | 0.0115 | 0.672 | 1.65 |
| 4.0 | 7.88 / 7.97 | 7.07 / 7.20 | 11.07 / 11.16 | 122 | 1117 | 4.06 | 0.216 | 0.065 | 1.40 | 0.0071 | 0.532 | 1.40 |
| 4.5 | 3.94 / 3.94 | 3.88 / 3.89 | 4.26 / 4.26 | 42.4 | 372 | 3.48 | 0.424 | 0.093 | 2.09 | 0.0106 | 0.557 | 1.08 |

ᵃ old aSCED counter, BP only. More columns (B 64 / aSCED-384, B 256 / OSD-4, 8-it. efforts with the fixed counter): `REVISION_TABLES.md`.
CCSDS effort at equal SNR: (256,128) B 2048 / B 256 = 2.3 / 2.0 / 1.6 / 1.1× (2.5–4.0 dB), EC / B 256 = 5.9 / 7.1 / 9.6 /
11.2 / 6.0× (2.0–4.0 dB, BP only); (128,64) beam / NMSA-155 at 2.0 dB 2465 / 56.6.

## 10. Flag list — points still using an older gate, counter or budget (or external)

| where | point(s) | what is old | shown as |
|---|---|---|---|
| Fig. 2 union | 2.0 / 2.5 dB | old aSCED counter (≤ +48 it. per triggered frame), effort BP only (no scoring units) | `manifest.json` `caveats`; FER unaffected |
| Fig. 3b EC (S1) | all | EC's own 8-it. BP gate (gi8, MSA), no budget T | caveat |
| handoff §6.3 | gated aSCED-31 effort ratios on (256,128) (4.1 / 2.5 / 1.4 / 0.93×) | 8-it. gate, old counter (not rerun) | text flag |
| Fig. 3b | B 2048 T 1000 | superseded by the T 155 run | not plotted (`_T1000.dat` kept) |
| Fig. 1(a) | #unsat B 128–2048, qbeam B 128/256/2048, S1 B 128, genie B 128 | T 1000 runs, **exact** at T 155 (0 frames past latency 155) | not flagged |
| external | AED-11, AED-16/32, aSCED-31 (ungated), ML database (50 FE/pt), Fig. 5 TCOM data | FE unknown / different gate | caveats |
| Table I | ablation rows | T 155, unchanged; S1/Bethe-only scoring units only | ok |

## 11. Remaining gaps

1. ~~aSCED-384 at 3.5–4.5 dB~~ [rev 12-19] done (job 617756, 200 / 200 / 204 FE); D9 wording awaits the author.
2. **3000 FE per point not run** (author: 300 FE suffices). Estimated cost to take every simulated curve to 3000 FE:
   **~14,200 core-h fresh / ~12,900 core-h as a top-up** (baselines NMSA, aSCED-48/384, OSD-4 not included). Dominant
   terms: EC (S1) 4.0 dB ~4,900; Table I tc8 4.0 dB ~4,000 (417 core-h now for 310 FE); (128,64) beam 5.0 dB ~1,290;
   B 2048 4.0 dB ~910; union 4.5 dB ~500; Table I tc8 3.0 dB ~290; everything else ~2,300. Per family (fresh / top-up):
   Fig. 2 B 256 145 / 129, B 64 60 / 53, Ye 17, union ~650; Fig. 3a B 256 1375 / 1237; Fig. 3b B 256 312 / 280, B 2048
   ~1100 (estimated at T 1000), EC 5746 / 5322; Table I (26 rows) 4556 / 4072; Fig. 1(a) 286.
3. Union 2.0 / 2.5 dB with the fixed counter and scoring units (not requested).
4. The small-sample verification summary of the counter fix lives in a scratchpad (not durable); the fact and
   numbers are recorded in `STATUS.md`.
5. Lib branches e756c3e / 6fbc291 are local only (push before quoting commits externally).

## 12. Files changed by this package update (commit ab785cf)

- Generators: `docs/isit/figures/make_isit_figure_data.py` (revision readers, 5-it. aSCED, automatic 617756
  pickup, `caveats`), `docs/isit/tables/make_isit_tables.py` (Table I units + paired footnote, Table II rows),
  `docs/isit/revision/make_revision_numbers.py` (new), `sweeps/root_conv_summary.py` (5.0 dB row),
  `docs/isit/theory_package/sync_package.sh` (copies `revision/`, `notes/BETHE_PRIOR_CHECK.md`, `tables/ROOT_CONV.md`).
- Figures: `fig_5g.tex`, `fig_pruning.tex` (read the `*g5` files); data: new `fig1a_asced48g5_snr{30,40}`,
  `fig5g_asced48g5`, `fig5g_asced384g5` (+ `_flag`), `figccsds256_beam2048_T1000`; changed `fig1a_S1_snr{30,40}`,
  `fig5g_beam{256,64}` (+ `_effort`), `fig5g_union`, `figccsds128_{beam256,bp155}`, `figccsds256_{beam2048,ec}`,
  `manifest.json`; old files kept (data rows unchanged, header notes only); previews rebuilt.
- Tables: `table_rules.tex`, `table_complexity.tex`, `table_numbers.json`, previews.
- Docs: `FIGURES.md`, `TABLES.md`, `ISIT_HANDOFF_beam_search.md`, `theory_package/README.md` (changes tagged
  [rev 12-18]), `RESULTS/root_conv/{README.md,summary.json}`, this file, `REVISION_TABLES.md`, `REVISION_NUMBERS.json`.
- Snapshots: `docs/isit/figures/data_pre_revision/`, `docs/isit/tables/pre_revision/`.
