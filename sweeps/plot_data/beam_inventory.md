# Beam-search FER inventory (aSCED project)

Generated 2026-11-30 22:35 from `RESULTS/` of the `beam_search` worktree; data in `sweeps/plot_data/beam_results.json`.
Read-only inventory: nothing was rerun. Only beam architecture rows (split / score / prune) are inventoried; explore-then-complete (EC),
fallback and aSCED-only rows appear only as references. SNR = Eb/N0 (dB). effort = average total BP iterations per frame over all paths.
Ratios are variant FER / baseline FER at the same SNR, ± one sigma from Poisson counts (sqrt(1/FE_v + 1/FE_b)); eff× = effort ratio.
⚠ marks a point with < 200 frame errors.

## Key table

FER ratio (variant / baseline) ± 1 sigma, and effort ratio, at 3.0 / 3.5 / 4.0 dB. 5G code, H_ext nb 2 unless stated. Full tables in section 2. The beam_rules rows (section 2.13) are against the std_minllr_all row of the same PCM in the same job.

| Dimension | Variant | Baseline | 3.0 dB | 3.5 dB | 4.0 dB | Verdict |
|---|---|---|---|---|---|---|
| beam width | bw32 | bw16 pooled | ×0.76±0.03, eff×1.4 | ×0.73±0.03, eff×1.3 | ×0.67±0.03, eff×1.1 | helps, 1.3–1.5× effort |
| beam width | bw64 (oracle) | bw16 pooled | ×0.61±0.04, eff×2 | ×0.55±0.03, eff×1.8 | ×0.41±0.02, eff×1.2 | helps most at high SNR, ~2× effort below 4 dB |
| iteration budget | max_it 32 | bw16 max1000 | ×1.04±0.05, eff×0.07 | ×1.10±0.05, eff×0.18 | ×1.22±0.06, eff×0.51 | same FER ≤3 dB, 1.1–1.2× worse ≥3.5 dB, much cheaper |
| target_converged | tc 6 (pooled 3 runs) | bw16 tc1 | ×0.98±0.04, eff×34 | ×1.00±0.04, eff×81 | ×0.90±0.03, eff×1.3e+02 | ≤10% gain (only at 4 dB, 3σ), 7–130× effort |
| keep-alive | R=10 rounds | bw16 tc1 (other runs) | ×0.89±0.05, eff×2.4 | ×0.97±0.06, eff×9.9 | ×0.92±0.05, eff×35 | within ~10% of tc1; 2–35× effort from 3 dB on |
| clamp | 1e6 vs 30 (tc6) | clamp 30 tc6, same job | ×0.93±0.07, eff×1.1 | ×1.14±0.09, eff×1.2 | ×1.33±0.10, eff×1.5 | no gain; worse at 4 dB |
| score (split_time) | total_llr (tc6) | channel_llr tc6, same job | ×9.25±0.71, eff×1.1 | ×32.76±2.56, eff×1.2 | ×133.96±10.62, eff×1.6 | much worse |
| prune timing | after_chunk, channel_llr, bw16 | oracle bw16 split_time | ×0.79±0.06, eff×1.4 | ×0.89±0.07, eff×1.5 | ×0.65±0.05, eff×1.1 | 1.1–1.5× better, 1.1–1.5× effort |
| prune timing + score | after_chunk, unsat_checks, bw16 | oracle bw16 split_time | ×0.41±0.03, eff×0.17 | ×0.41±0.03, eff×0.29 | ×0.31±0.02, eff×0.53 | **2.4–3.2× better at 0.2–0.5× effort** |
| prune timing + score | after_chunk, unsat_checks, bw16 | bw16 pooled (6 runs) | ×0.40±0.02, eff×0.17 | ×0.36±0.02, eff×0.26 | ×0.32±0.02, eff×0.55 | **2.5–3.1× better** vs pooled |
| prune timing + score | after_chunk, unsat_checks, bw64 | oracle bw64 split_time | ×0.44±0.03, eff×0.085 | ×0.42±0.03, eff×0.15 | ×0.54±0.04, eff×0.48 | **1.9–2.4× better at 0.1–0.5× effort** |
| quad split | stk2, bw16 tc1 | stk1, same job | ×1.79±0.14, eff×1.8 | ×2.23±0.17, eff×2.2 | ×2.89±0.22, eff×2.2 | worse (1.8–2.9×) at ~2× effort |
| num_ad_blocks | nb 1 (bw32) | nb 2 bw32 pooled | ×0.91±0.06, eff×0.87 | ×0.86±0.05, eff×0.86 | ×0.91±0.06, eff×0.91 | slightly better (0.86–0.91×) |
| num_ad_blocks | nb 10 (bw32) | nb 2 bw32 pooled | ×1.06±0.07, eff×1.2 | ×1.00±0.06, eff×1.1 | ×1.01±0.06, eff×1.1 | flat to 1.1× worse |
| IR VNs | plain H (no IR VNs), bw16 | H_ext bw16, same job | ×0.86±0.06, eff×0.81 | ×0.78±0.06, eff×0.76 | ×0.75±0.05, eff×0.78 | plain H better (0.69–0.86×), less effort |
| split percentile | q = 0.05 (5G) | q = 0, same job | – | ×0.94±0.07, eff×0.97 | ×0.94±0.07, eff×0.98 | tie; q up to 0.2 ties on 5G, 1.2–1.4× worse on CCSDS |
| split rule (beam_rules) | max_unsat, split_time (plain H) | plain H std_minllr_all, same job | ×0.68±0.05, eff×0.44 | ×0.63±0.05, eff×0.5 | ×0.52±0.04, eff×0.69 | 0.49–0.68× FER at 0.4–0.7× effort |
| split rule × pruning (beam_rules) | after_chunk + unsat_checks, min |L| (plain H) | plain H std_minllr_all, same job | ×0.44±0.03, eff×0.14 | ×0.45±0.03, eff×0.28 | ×0.40±0.03, eff×0.61 | 0.34–0.48× FER at 0.1–0.7× effort |
| split rule × pruning (beam_rules) | after_chunk + unsat_checks + max_unsat (plain H) | plain H std_minllr_all, same job | ×0.27±0.02, eff×0.1 | ×0.23±0.02, eff×0.23 | ×0.21±0.01, eff×0.57 | **best bw16 beam: 0.19–0.27× FER at 0.1–0.6× effort** |
| split rule (beam_rules) | max_unsat, split_time (H_ext) | H_ext std_minllr_all, same job | ×0.65±0.05, eff×0.39 | ×0.49±0.04, eff×0.4 | ×0.52±0.04, eff×0.66 | 0.49–0.68× FER at 0.4–0.7× effort |
| split rule × pruning (beam_rules) | after_chunk + unsat_checks, min |L| (H_ext) | H_ext std_minllr_all, same job | ×0.48±0.03, eff×0.2 | ×0.34±0.02, eff×0.26 | ×0.37±0.03, eff×0.58 | 0.34–0.48× FER at 0.1–0.7× effort |
| split rule × pruning (beam_rules) | after_chunk + unsat_checks + max_unsat (H_ext) | H_ext std_minllr_all, same job | ×0.22±0.02, eff×0.095 | ×0.19±0.01, eff×0.18 | ×0.19±0.01, eff×0.53 | **best bw16 beam: 0.19–0.27× FER at 0.1–0.6× effort** |
| split mask (beam_rules) | no state VNs, acu + max_unsat (H_ext) | acu + max_unsat, all VNs | ×1.67±0.11, eff×1.3 | ×1.52±0.10, eff×1.1 | ×1.66±0.12, eff×1 | worse (1.5–1.7×); state VNs must stay eligible |
| IR first (beam_rules) | IR first + 20 initial it, acu + max_unsat (H_ext) | acu + max_unsat, all VNs | ×2.63±0.18, eff×3.1 | ×2.57±0.17, eff×1.7 | ×2.34±0.16, eff×1 | much worse (2.3–2.6×) |
| first_prune_width (beam_rules) | 64, acu min |L| (H_ext) | acu min |L|, fpw 16 | ×0.82±0.05, eff×0.98 | ×0.74±0.05, eff×0.98 | ×0.73±0.05, eff×1 | 0.73–0.82× at about equal effort |

Against aSCED-48 (own simulator; section 3): the best beam point, after_chunk + unsat_checks at bw 64, is 0.77× / 0.91× / 1.19× / 1.83× aSCED-48 at 2.5 / 3.0 / 3.5 / 4.0 dB with 1–12% of its effort (oracle outcome counts: its errors are still dominated by the correct path being pruned, 108–231 of 257–360 per point); the default bw 16 is 3.4–8.3× above aSCED-48 at 3.0–4.0 dB; the best EC decoder is 0.13–0.22× aSCED-48 at 3.0–4.5 dB. Since RESULTS/beam_rules, the best bw16 beam is after_chunk + unsat_checks with the max_unsat split rule on all VNs (section 2.13); its comparison with aSCED-48 is at the end of section 3.

## 0. Counts and provenance

Beam points: **356** (351 full-run + 5 smoke). References: **100** points. Text-only diagnostics (no files): 11.

| Source (RESULTS/…) | points | SNRs (dB) | FE range | lib | venv | SLURM | date |
|---|---|---|---|---|---|---|---|
| beam_rules | 88 | 3, 3.5, 4, 4.5 | 305–472 | feature/beam-split-rules@5bfd6e1 | .venv-bsr | 593156 | 2026-11-30 |
| beam_search_ir_vn_waterfall | 30 | 2, 2.5, 3, 3.5, 4 | 214–247 | beam_search@4636e7b | .venv via `uv run` (uv.lock then pinned to beam_search) | interactive | 2026-11-09 |
| diversity | 55 | 2, 2.5, 3, 3.5, 4 | 309–385 | feature/split-score-policy-interfaces@719d4fb | .venv (since reinstalled) | 575488 | 2026-11-19 |
| noir | 8 | 3, 3.5, 4, 4.5 | 362–410 | feature/ec-combined@03f759c | .venv-comb | 589072 | 2026-11-25 |
| noir_smoke | 2 | 3 | 272–280 | feature/ec-combined@03f759c | .venv-comb (assumed, same runner/day as noir) | smoke (interactive) | 2026-11-25 |
| oracle | 8 | 2.5, 3, 3.5, 4 | 326–356 | feature/split-score-policy-interfaces@5e84be4 | .venv (since reinstalled) | 575652 | 2026-11-19 |
| oracle_prune_timing | 24 | 2.5, 3, 3.5, 4 | 257–369 | feature/split-score-policy-interfaces@97a2dd8 | .venv (since reinstalled) | 575781 | 2026-11-19 |
| phase3 | 110 | 2, 2.5, 3, 3.5, 4 | 317–363 | beam_search@95a687a; beam_search@a2c7aec | .venv via `uv run`; .venv via `uv run` (uv.lock bumped to 95a687a) | 562050, 564855/564878 | 2026-11-09, 2026-11-13 |
| split_pct | 28 | 3.5, 4 | 354–430 | feature/split-percentile@55185f3 | .venv-pct | 589092 | 2026-11-25 |
| split_pct_smoke | 3 | 4 | 196–228 | feature/split-percentile@55185f3 | .venv-pct (assumed) | smoke (interactive) | 2026-11-25 |

Lib provenance evidence (per point in `lib_evidence`):
- `4636e7b`: inferred: run 2026-11-09 00:14; decoder_stats has vn_split_counts (added 4636e7b, 11-08 22:06); next commit 4aa5770 landed 11-09 01:06
- `95a687a`: sweeps/HANDOFF_phase3_beam_search.md (verified by that session); SLURM 562050
- `a2c7aec`: inferred: rerun SLURM 564855/564878 on 2026-11-13 17:19-17:28, 3 min after a2c7aec (merge of GF2 slice heap-overflow + thread_local fixes, 17:16); uv.lock now pins a2c7aec
- `719d4fb`: inferred: SLURM 575488 ran 2026-11-19 17:36-18:10; runner needs clamp_llr (719d4fb, 17:34); next commit 5e84be4 at 22:19
- `5e84be4`: inferred: SLURM 575652 ran 2026-11-19 22:20; needs oracle_trace (5e84be4, 22:19); prune_timing commit 97a2dd8 came at 23:44
- `97a2dd8`: inferred: SLURM 575781 ran 2026-11-19 23:49; needs prune_timing=after_chunk/unsat_checks (97a2dd8, 23:44); next commit c5dd14d 11-20 00:15
- `03f759c`: sweeps/noir_array.sbatch uses .venv-comb; .venv-comb direct_url = worktrees/ec-combined (@03f759c); SLURM 589072
- `03f759c`: inferred: smoke run 2026-11-25 19:26 before noir SLURM 589072
- `55185f3`: sweeps/split_pct_array.sbatch uses .venv-pct (installed 11-25 19:29 from worktrees/split-percentile @55185f3); SLURM 589092
- `55185f3`: inferred: smoke run 2026-11-25 19:33, after .venv-pct install 19:29; split_policy needs 55185f3
- `5bfd6e1`: sweeps/beamrules_array.sbatch + beamrules_task_runner.py use .venv-bsr; .venv-bsr direct_url = channel-code-lib2 worktrees/beam-split-rules (installed 2026-11-30 21:50 from that worktree, whose head 5bfd6e1 was committed 21:57; worktree clean now); split_policy max_unsat, split_allowed, split_priority, beam_initial_iters, first_prune_width need 5bfd6e1; SLURM 593156

Fixed in every beam point unless the table says otherwise: MSA 0.75, flooding, early stopping, `iters_per_round` 5, `warm_start` true, `eligible_vns` empty (= all VNs, including punctured state VNs and IR VNs), `affine_offset` 0, frame error = any of the n (or n_ext) positions wrong (`Simulation_Env(..., "all")`), random codewords (`init(..., False)`), clamp_llr 30, split rule min |LLR_total|, split_time pruning, channel_llr score, target_converged 1, max_iterations 1000, 5G code on H_ext (num_ad_blocks 2, 110×176).
RESULTS/beam_rules (lib 5bfd6e1) also varies `split_policy` (min_abs_llr / max_unsat), the split mask (`split_allowed`, `split_priority`), `beam_initial_iters` and `first_prune_width`; every other point has split_mask all, beam_initial_iters = iters_per_round (5) and first_prune_width = beam_width.
`oracle_trace` is on in RESULTS/oracle, oracle_prune_timing, noir, split_pct and beam_rules; the lib documents it as observational only (bit-identical decisions).

All 351 full-run beam points have ≥ 200 frame errors (minimum 214, waterfall beam16_capped32 @ 4.0 dB). The 88 RESULTS/beam_rules points have 305–472 FE (300-FE target). Of the 5 smoke points, `split_pct_smoke/0008_beam_bw16_q0_snr4` has 196 FE; smoke points are flagged `smoke: true` and are not used in the tables below.

## 1. Baseline reproducibility across runs and lib versions

The default config (bw 16, tc 1, max_it 1000, split_time, channel_llr, clamp 30, H_ext nb 2) was run 6 times on 5 lib commits; bw 32 three times. Per-run FER (FE, lib):

| Config | SNR | pooled FER | chi² / dof | runs |
|---|---|---|---|---|
| bw16 | 2 | 0.128 | 2.6 / 2 | beam_search_ir_vn_waterfall/beam16_generous: 0.139 (242, 4636e7b); phase3/mpg_beam16_max1000_tc1: 0.122 (343, 95a687a); phase3/quad_bw16_stk1_tc1: 0.126 (343, 95a687a) |
| bw16 | 2.5 | 0.0456 | 0.7 / 3 | beam_search_ir_vn_waterfall/beam16_generous: 0.046 (241, 4636e7b); phase3/mpg_beam16_max1000_tc1: 0.0442 (342, 95a687a); phase3/quad_bw16_stk1_tc1: 0.0453 (350, 95a687a); oracle/bw16: 0.047 (346, 5e84be4) |
| bw16 | 3 | 0.0126 | 2.1 / 4 | beam_search_ir_vn_waterfall/beam16_generous: 0.0135 (243, 4636e7b); phase3/mpg_beam16_max1000_tc1: 0.0124 (346, 95a687a); phase3/quad_bw16_stk1_tc1: 0.0129 (340, 95a687a); oracle/bw16: 0.0122 (341, 5e84be4); noir/Hext_beam_bw16: 0.0122 (362, 03f759c) |
| bw16 | 3.5 | 0.00241 | 9.6 / 5 | beam_search_ir_vn_waterfall/beam16_generous: 0.00264 (239, 4636e7b); phase3/mpg_beam16_max1000_tc1: 0.00236 (338, 95a687a); phase3/quad_bw16_stk1_tc1: 0.00254 (339, 95a687a); oracle/bw16: 0.00211 (337, 5e84be4); noir/Hext_beam_bw16: 0.00249 (368, 03f759c); split_pct/beam_bw16_q0: 0.00246 (376, 55185f3) |
| bw16 | 4 | 0.00036 | 2.5 / 5 | beam_search_ir_vn_waterfall/beam16_generous: 0.000386 (239, 4636e7b); phase3/mpg_beam16_max1000_tc1: 0.000364 (328, 95a687a); phase3/quad_bw16_stk1_tc1: 0.000358 (342, 95a687a); oracle/bw16: 0.000373 (326, 5e84be4); noir/Hext_beam_bw16: 0.000348 (410, 03f759c); split_pct/beam_bw16_q0: 0.000347 (380, 55185f3) |
| bw16 | 4.5 | 4.17e-05 | 0.0 / 0 | noir/Hext_beam_bw16: 4.17e-05 (395, 03f759c) |
| bw32 | 2 | 0.102 | 0.2 / 2 | beam_search_ir_vn_waterfall/beam32_generous: 0.104 (244, 4636e7b); phase3/numblocks_2: 0.101 (343, 95a687a); phase3/quad_bw32_stk1_tc1: 0.101 (350, 95a687a) |
| bw32 | 2.5 | 0.0358 | 0.0 / 2 | beam_search_ir_vn_waterfall/beam32_generous: 0.0358 (242, 4636e7b); phase3/numblocks_2: 0.0356 (346, 95a687a); phase3/quad_bw32_stk1_tc1: 0.0361 (348, 95a687a) |
| bw32 | 3 | 0.0095 | 0.9 / 2 | beam_search_ir_vn_waterfall/beam32_generous: 0.00943 (247, 4636e7b); phase3/numblocks_2: 0.00987 (350, 95a687a); phase3/quad_bw32_stk1_tc1: 0.0092 (357, 95a687a) |
| bw32 | 3.5 | 0.00176 | 0.8 / 2 | beam_search_ir_vn_waterfall/beam32_generous: 0.00185 (237, 4636e7b); phase3/numblocks_2: 0.00173 (350, 95a687a); phase3/quad_bw32_stk1_tc1: 0.00172 (341, 95a687a) |
| bw32 | 4 | 0.00024 | 2.9 / 2 | beam_search_ir_vn_waterfall/beam32_generous: 0.000238 (237, 4636e7b); phase3/numblocks_2: 0.000257 (343, 95a687a); phase3/quad_bw32_stk1_tc1: 0.000226 (339, 95a687a) |

All runs agree within statistics except a mild outlier: RESULTS/oracle bw16 at 3.5 dB (2.11e-3) is 0.87× the pooled 2.41e-3 (chi² 9.6 on 5 dof, p ≈ 0.09). So lib commits 4636e7b … 55185f3 behave the same for the default beam config, which is why `comparable_group` does not split by lib. Below, the baseline is the **pooled** curve of all identical-config runs unless a same-run baseline is named; same-run ratios are given where they differ materially.

**RESULTS/beam_rules repeats three earlier configs** (job 593156, lib 5bfd6e1, 300-FE target). They agree with the earlier runs, so the results page pools them; source_dir keeps them apart. The tables in this file keep the earlier pools (without beam_rules) so that their numbers stay as before.

| beam_rules row | earlier runs (pooled) | SNR | beam_rules FER (FE) | earlier FER (FE) | ratio ± 1σ | chi² / dof with beam_rules |
|---|---|---|---|---|---|---|
| Hext_bw16_std_minllr_all | bw16 default H_ext (6 runs) | 3 | 0.0106 (370) | 0.0126 (1632) | ×0.85±0.05 | 10.4 / 5 |
| Hext_bw16_std_minllr_all | bw16 default H_ext (6 runs) | 3.5 | 0.00249 (358) | 0.00241 (1997) | ×1.03±0.06 | 9.8 / 6 |
| Hext_bw16_std_minllr_all | bw16 default H_ext (6 runs) | 4 | 0.000334 (394) | 0.00036 (2025) | ×0.93±0.05 | 4.5 / 6 |
| Hext_bw16_std_minllr_all | bw16 default H_ext (6 runs) | 4.5 | 3.86e-05 (374) | 4.17e-05 (395) | ×0.93±0.07 | 1.1 / 1 |
| H_bw16_std_minllr_all | noir H_beam_bw16 | 3 | 0.0103 (369) | 0.0105 (377) | ×0.98±0.07 | 0.1 / 1 |
| H_bw16_std_minllr_all | noir H_beam_bw16 | 3.5 | 0.0019 (374) | 0.00194 (366) | ×0.98±0.07 | 0.1 / 1 |
| H_bw16_std_minllr_all | noir H_beam_bw16 | 4 | 0.000274 (472) | 0.000263 (401) | ×1.04±0.07 | 0.4 / 1 |
| H_bw16_std_minllr_all | noir H_beam_bw16 | 4.5 | 2.7e-05 (346) | 2.88e-05 (367) | ×0.94±0.07 | 0.7 / 1 |
| Hext_bw16_acu_minllr_all | oracle_prune_timing ac_unsat_bw16 | 3 | 0.0051 (463) | 0.00507 (366) | ×1.01±0.07 | 0.0 / 1 |
| Hext_bw16_acu_minllr_all | oracle_prune_timing ac_unsat_bw16 | 3.5 | 0.000842 (440) | 0.000873 (339) | ×0.96±0.07 | 0.3 / 1 |
| Hext_bw16_acu_minllr_all | oracle_prune_timing ac_unsat_bw16 | 4 | 0.000123 (412) | 0.000116 (342) | ×1.06±0.08 | 0.7 / 1 |

## 2. Dimensions that were varied

### 2.1 Beam width

Held fixed: defaults (tc 1, max_it 1000, split_time, channel_llr, clamp 30, stk 1). Rows: waterfall beam{16,32,48}_generous (2.0–4.0), phase3 quad_bw{16,32}_stk1_tc1 and mpg_beam16_max1000_tc1 (2.0–4.0), numblocks_2 (bw32), oracle bw16/bw64 rows 1–8 (2.5–4.0), noir Hext_beam_bw16 rows 13–16 (3.0–4.5), split_pct beam q0 rows 1, 8.

**bw 32 / 48 / 64 vs bw 16 (split_time, channel_llr)** — baseline: bw16 pooled (6 runs)

bw48 is from the epoch-A waterfall only (no effort instrumented).


| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|---|---|
| baseline | 0.128 (928 FE, eff 1.82e+03) | 0.0456 (1279 FE, eff 684) | 0.0126 (1632 FE, eff 191) | 0.00241 (1997 FE, eff 41.4) | 0.00036 (2025 FE, eff 10.2) | 4.17e-05 (395 FE, eff 4.63) | 
| bw32 (pooled, 3 runs) | 0.102 (937 FE, eff 2.78e+03) **×0.80**±0.04, eff×1.53 | 0.0358 (936 FE, eff 1.02e+03) **×0.79**±0.03, eff×1.49 | 0.0095 (954 FE, eff 272) **×0.76**±0.03, eff×1.42 | 0.00176 (928 FE, eff 53.7) **×0.73**±0.03, eff×1.30 | 0.00024 (919 FE, eff 11.3) **×0.67**±0.03, eff×1.12 | – | 
| bw48 (waterfall) | 0.106 (243 FE) **×0.83**±0.06 | 0.0359 (236 FE) **×0.79**±0.06 | 0.00914 (234 FE) **×0.73**±0.05 | 0.00176 (246 FE) **×0.73**±0.05 | 0.000193 (240 FE) **×0.53**±0.04 | – | 
| bw64 (oracle) | – | 0.0285 (356 FE, eff 1.43e+03) **×0.63**±0.04, eff×2.09 | 0.00764 (348 FE, eff 389) **×0.61**±0.04, eff×2.04 | 0.00134 (345 FE, eff 72.8) **×0.55**±0.03, eff×1.76 | 0.000147 (350 FE, eff 11.7) **×0.41**±0.02, eff×1.15 | – | 

**bw 64 vs bw 16 within after_chunk channel_llr (RESULTS/oracle_prune_timing, same run)** — baseline: bw16 after_chunk channel_llr

| Variant | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|
| baseline | 0.0359 (347 FE, eff 929) | 0.0097 (346 FE, eff 260) | 0.00188 (342 FE, eff 54.3) | 0.000243 (319 FE, eff 11.2) | 
| bw64 | 0.0234 (351 FE, eff 1.83e+03) **×0.65**±0.05, eff×1.97 | 0.00586 (358 FE, eff 471) **×0.60**±0.05, eff×1.81 | 0.00102 (369 FE, eff 82.1) **×0.54**±0.04, eff×1.51 | 0.000121 (329 FE, eff 13.2) **×0.50**±0.04, eff×1.18 | 

**bw 64 vs bw 16 within after_chunk total_llr (RESULTS/oracle_prune_timing, same run)** — baseline: bw16 after_chunk total_llr

| Variant | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|
| baseline | 0.0382 (347 FE, eff 1.01e+03) | 0.011 (352 FE, eff 288) | 0.00202 (342 FE, eff 56.6) | 0.000323 (340 FE, eff 12.4) | 
| bw64 | 0.0248 (357 FE, eff 1.81e+03) **×0.65**±0.05, eff×1.80 | 0.00618 (350 FE, eff 436) **×0.56**±0.04, eff×1.52 | 0.00124 (361 FE, eff 85.1) **×0.62**±0.05, eff×1.50 | 0.000173 (355 FE, eff 14.4) **×0.53**±0.04, eff×1.16 | 

**bw 64 vs bw 16 within after_chunk unsat_checks (RESULTS/oracle_prune_timing, same run)** — baseline: bw16 after_chunk unsat_checks

| Variant | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|
| baseline | 0.0214 (337 FE, eff 78.6) | 0.00507 (366 FE, eff 32) | 0.000873 (339 FE, eff 10.7) | 0.000116 (342 FE, eff 5.55) | 
| bw64 | 0.0152 (336 FE, eff 110) **×0.71**±0.05, eff×1.40 | 0.00339 (360 FE, eff 33.2) **×0.67**±0.05, eff×1.04 | 0.000557 (343 FE, eff 11.1) **×0.64**±0.05, eff×1.03 | 7.94e-05 (257 FE, eff 5.66) **×0.69**±0.06, eff×1.02 | 

**bw 32 vs bw 16 at target_converged 6 (phase3 quad, same run)** — baseline: bw16 tc6 pooled (phase3 mpg+quad, diversity sc_channel_llr_clamp30_tc6)

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.133 (1029 FE, eff 1.24e+04) | 0.0449 (1034 FE, eff 9.84e+03) | 0.0124 (1015 FE, eff 6.49e+03) | 0.00241 (1005 FE, eff 3.36e+03) | 0.000325 (1001 FE, eff 1.28e+03) | 
| bw32 tc6 | 0.109 (317 FE, eff 2.47e+04) **×0.82**±0.05, eff×1.98 | 0.036 (351 FE, eff 1.91e+04) **×0.80**±0.05, eff×1.94 | 0.00897 (349 FE, eff 1.19e+04) **×0.73**±0.05, eff×1.84 | 0.00177 (349 FE, eff 5.87e+03) **×0.73**±0.05, eff×1.75 | 0.000215 (329 FE, eff 2.04e+03) **×0.66**±0.04, eff×1.59 | 

**bw 32 vs bw 16 at split_top_k 2 (phase3 quad)** — baseline: bw16 stk2 tc1 (same job)

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.198 (342 FE, eff 3.06e+03) | 0.0766 (344 FE, eff 1.19e+03) | 0.0231 (343 FE, eff 362) | 0.00566 (335 FE, eff 96.3) | 0.00104 (331 FE, eff 22) | 
| bw32 stk2 tc1 | 0.169 (341 FE, eff 4.94e+03) **×0.85**±0.07, eff×1.62 | 0.0686 (343 FE, eff 2.04e+03) **×0.89**±0.07, eff×1.71 | 0.0204 (345 FE, eff 625) **×0.88**±0.07, eff×1.73 | 0.00484 (342 FE, eff 156) **×0.85**±0.07, eff×1.62 | 0.000779 (339 FE, eff 29.3) **×0.75**±0.06, eff×1.33 | 

**bw 32 vs bw 16 at split_top_k 2, tc 6 (phase3 quad)** — baseline: bw16 stk2 tc6 (same job)

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.199 (334 FE, eff 1.28e+04) | 0.074 (330 FE, eff 9.39e+03) | 0.0235 (322 FE, eff 6.22e+03) | 0.00534 (357 FE, eff 3.01e+03) | 0.000929 (350 FE, eff 1.08e+03) | 
| bw32 stk2 tc6 | 0.188 (363 FE, eff 2.46e+04) **×0.94**±0.07, eff×1.93 | 0.0724 (331 FE, eff 1.84e+04) **×0.98**±0.08, eff×1.96 | 0.0197 (332 FE, eff 1.1e+04) **×0.84**±0.07, eff×1.77 | 0.00428 (318 FE, eff 5e+03) **×0.80**±0.06, eff×1.66 | 0.000868 (350 FE, eff 1.56e+03) **×0.93**±0.07, eff×1.45 | 

Text-only (no files, ~1000 trials, far below 200 FE; `text_only_diagnostics`): tc 6, bw 16/64/256 at 3.0 dB = 1.29e-2 / 6.95e-3 / 3.70e-3, at 4.0 dB = 3.33e-4 / 1.45e-4 / 5.67e-5; effort ~7.7× for 16× beam width.

### 2.2 Iteration budget (max_iterations 32 vs 1000)

Held fixed: defaults. Rows: waterfall beam{16,32,48}_capped32 vs _generous (2.0–4.0, lib 4636e7b, 8 threads); phase3 mpg_beam16_max32_tc{1,6} rows 51–55, 66–70 vs max1000 rows 56–60, 71–75.

**max_it 32 vs 1000, bw16 tc1** — baseline: bw16 max1000 pooled

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|---|---|
| baseline | 0.128 (928 FE, eff 1.82e+03) | 0.0456 (1279 FE, eff 684) | 0.0126 (1632 FE, eff 191) | 0.00241 (1997 FE, eff 41.4) | 0.00036 (2025 FE, eff 10.2) | 4.17e-05 (395 FE, eff 4.63) | 
| bw16 max32 (pooled waterfall + phase3) | 0.129 (595 FE, eff 54.4) **×1.01**±0.05, eff×0.03 | 0.0459 (576 FE, eff 26.5) **×1.01**±0.05, eff×0.04 | 0.013 (570 FE, eff 13.4) **×1.04**±0.05, eff×0.07 | 0.00264 (564 FE, eff 7.64) **×1.10**±0.05, eff×0.18 | 0.000439 (547 FE, eff 5.2) **×1.22**±0.06, eff×0.51 | – | 

**max_it 32 vs 1000, bw32** — baseline: bw32 max1000 pooled

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.102 (937 FE, eff 2.78e+03) | 0.0358 (936 FE, eff 1.02e+03) | 0.0095 (954 FE, eff 272) | 0.00176 (928 FE, eff 53.7) | 0.00024 (919 FE, eff 11.3) | 
| bw32 max32 (waterfall) | 0.121 (238 FE) **×1.19**±0.09 | 0.0378 (233 FE) **×1.06**±0.08 | 0.0105 (238 FE) **×1.10**±0.08 | 0.00218 (240 FE) **×1.24**±0.09 | 0.000372 (225 FE) **×1.55**±0.12 | 

**max_it 32 vs 1000, bw48 (waterfall, same run)** — baseline: bw48 max1000 (waterfall)

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.106 (243 FE, eff –) | 0.0359 (236 FE, eff –) | 0.00914 (234 FE, eff –) | 0.00176 (246 FE, eff –) | 0.000193 (240 FE, eff –) | 
| bw48 max32 | 0.132 (242 FE) **×1.24**±0.11 | 0.0403 (235 FE) **×1.12**±0.10 | 0.01 (245 FE) **×1.10**±0.10 | 0.00207 (231 FE) **×1.18**±0.11 | 0.000314 (230 FE) **×1.63**±0.15 | 

**max_it 32 vs 1000, bw16 tc6 (phase3)** — baseline: bw16 max1000 tc6 pooled

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.133 (1029 FE, eff 1.24e+04) | 0.0449 (1034 FE, eff 9.84e+03) | 0.0124 (1015 FE, eff 6.49e+03) | 0.00241 (1005 FE, eff 3.36e+03) | 0.000325 (1001 FE, eff 1.28e+03) | 
| bw16 max32 tc6 | 0.135 (363 FE, eff 180) **×1.02**±0.06, eff×0.01 | 0.0448 (326 FE, eff 138) **×1.00**±0.06, eff×0.01 | 0.0124 (334 FE, eff 94.1) **×1.01**±0.06, eff×0.01 | 0.00292 (322 FE, eff 54) **×1.21**±0.08, eff×0.02 | 0.000428 (343 FE, eff 26.4) **×1.32**±0.08, eff×0.02 | 

### 2.3 target_converged

Held fixed: defaults; the stopping rule stops when tc paths have frozen and returns the lowest-score frozen path (ranking added in 4aa5770; all tc>1 runs are on 95a687a or later). Rows: phase3 mpg_beam16_max{32,1000}_tc6, quad_bw{16,32}_stk{1,2}_tc6; diversity sc_channel_llr_clamp30_tc6 rows 1–5.

**tc 6 vs tc 1, bw16 max1000** — baseline: bw16 tc1 pooled

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|---|---|
| baseline | 0.128 (928 FE, eff 1.82e+03) | 0.0456 (1279 FE, eff 684) | 0.0126 (1632 FE, eff 191) | 0.00241 (1997 FE, eff 41.4) | 0.00036 (2025 FE, eff 10.2) | 4.17e-05 (395 FE, eff 4.63) | 
| tc6 phase3 mpg (95a687a) | 0.128 (348 FE, eff 1.26e+04) **×1.00**±0.06, eff×6.92 | 0.0454 (356 FE, eff 9.81e+03) **×1.00**±0.06, eff×14.35 | 0.0116 (349 FE, eff 6.47e+03) **×0.93**±0.05, eff×33.88 | 0.0025 (346 FE, eff 3.36e+03) **×1.04**±0.06, eff×81.08 | 0.000334 (336 FE, eff 1.28e+03) **×0.93**±0.05, eff×126.43 | – | 
| tc6 phase3 quad (95a687a) | 0.135 (347 FE, eff 1.24e+04) **×1.06**±0.07, eff×6.81 | 0.0441 (338 FE, eff 9.78e+03) **×0.97**±0.06, eff×14.31 | 0.0127 (333 FE, eff 6.6e+03) **×1.01**±0.06, eff×34.60 | 0.00233 (341 FE, eff 3.35e+03) **×0.97**±0.06, eff×80.97 | 0.000334 (344 FE, eff 1.29e+03) **×0.93**±0.05, eff×126.82 | – | 
| tc6 diversity clamp30 (719d4fb) | 0.135 (334 FE, eff 1.24e+04) **×1.06**±0.07, eff×6.83 | 0.0453 (340 FE, eff 9.95e+03) **×0.99**±0.06, eff×14.55 | 0.0128 (333 FE, eff 6.4e+03) **×1.02**±0.06, eff×33.52 | 0.00241 (318 FE, eff 3.37e+03) **×1.00**±0.06, eff×81.34 | 0.000306 (321 FE, eff 1.28e+03) **×0.85**±0.05, eff×125.67 | – | 

**tc 6 vs tc 1, bw32 (phase3 quad)** — baseline: bw32 tc1 pooled

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.102 (937 FE, eff 2.78e+03) | 0.0358 (936 FE, eff 1.02e+03) | 0.0095 (954 FE, eff 272) | 0.00176 (928 FE, eff 53.7) | 0.00024 (919 FE, eff 11.3) | 
| bw32 tc6 | 0.109 (317 FE, eff 2.47e+04) **×1.07**±0.07, eff×8.87 | 0.036 (351 FE, eff 1.91e+04) **×1.01**±0.06, eff×18.84 | 0.00897 (349 FE, eff 1.19e+04) **×0.94**±0.06, eff×43.97 | 0.00177 (349 FE, eff 5.87e+03) **×1.01**±0.06, eff×109.29 | 0.000215 (329 FE, eff 2.04e+03) **×0.90**±0.06, eff×180.25 | 

**tc 6 vs tc 1, bw16 max32 (phase3 mpg)** — baseline: bw16 max32 tc1 pooled

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.129 (595 FE, eff 54.4) | 0.0459 (576 FE, eff 26.5) | 0.013 (570 FE, eff 13.4) | 0.00264 (564 FE, eff 7.64) | 0.000439 (547 FE, eff 5.2) | 
| max32 tc6 | 0.135 (363 FE, eff 180) **×1.05**±0.07, eff×3.31 | 0.0448 (326 FE, eff 138) **×0.98**±0.07, eff×5.22 | 0.0124 (334 FE, eff 94.1) **×0.95**±0.07, eff×6.99 | 0.00292 (322 FE, eff 54) **×1.10**±0.08, eff×7.07 | 0.000428 (343 FE, eff 26.4) **×0.97**±0.07, eff×5.08 | 

**tc 6 vs tc 1 at split_top_k 2 (phase3 quad)** — baseline: bw16 stk2 tc1

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.198 (342 FE, eff 3.06e+03) | 0.0766 (344 FE, eff 1.19e+03) | 0.0231 (343 FE, eff 362) | 0.00566 (335 FE, eff 96.3) | 0.00104 (331 FE, eff 22) | 
| bw16 stk2 tc6 | 0.199 (334 FE, eff 1.28e+04) **×1.01**±0.08, eff×4.18 | 0.074 (330 FE, eff 9.39e+03) **×0.97**±0.07, eff×7.89 | 0.0235 (322 FE, eff 6.22e+03) **×1.02**±0.08, eff×17.20 | 0.00534 (357 FE, eff 3.01e+03) **×0.94**±0.07, eff×31.22 | 0.000929 (350 FE, eff 1.08e+03) **×0.90**±0.07, eff×48.97 | 

**tc 6 vs tc 1, bw32 stk2 (phase3 quad)** — baseline: bw32 stk2 tc1

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.169 (341 FE, eff 4.94e+03) | 0.0686 (343 FE, eff 2.04e+03) | 0.0204 (345 FE, eff 625) | 0.00484 (342 FE, eff 156) | 0.000779 (339 FE, eff 29.3) | 
| bw32 stk2 tc6 | 0.188 (363 FE, eff 2.46e+04) **×1.11**±0.08, eff×4.98 | 0.0724 (331 FE, eff 1.84e+04) **×1.06**±0.08, eff×9.05 | 0.0197 (332 FE, eff 1.1e+04) **×0.97**±0.07, eff×17.67 | 0.00428 (318 FE, eff 5e+03) **×0.89**±0.07, eff×32.15 | 0.000868 (350 FE, eff 1.56e+03) **×1.11**±0.08, eff×53.14 | 

### 2.4 Keep-alive after convergence (max_split_rounds)

Held fixed: bw16, channel_llr, split_time, max_it 1000 (target_converged is ignored in this mode). Rows: diversity 21–55 (ka_rounds{3,5,10,20,40}_clamp30, ka_rounds{5,20}_clamp1e+06), 2.0–4.0 dB, lib 719d4fb. No keep-alive-off control was run in the same job; the bw16 tc1 baseline comes from other runs (pooled, 4636e7b…55185f3).

**keep-alive rounds R vs bw16 tc1 (no keep-alive)** — baseline: bw16 tc1 pooled

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|---|---|
| baseline | 0.128 (928 FE, eff 1.82e+03) | 0.0456 (1279 FE, eff 684) | 0.0126 (1632 FE, eff 191) | 0.00241 (1997 FE, eff 41.4) | 0.00036 (2025 FE, eff 10.2) | 4.17e-05 (395 FE, eff 4.63) | 
| ka R=3 clamp30 | 0.202 (320 FE, eff 30) **×1.58**±0.10, eff×0.02 | 0.104 (334 FE, eff 28.7) **×2.29**±0.14, eff×0.04 | 0.0284 (332 FE, eff 27.5) **×2.26**±0.14, eff×0.14 | 0.00795 (344 FE, eff 26.6) **×3.30**±0.19, eff×0.64 | 0.00149 (364 FE, eff 25.5) **×4.14**±0.24, eff×2.51 | – | 
| ka R=5 clamp30 | 0.135 (325 FE, eff 143) **×1.06**±0.07, eff×0.08 | 0.0511 (331 FE, eff 141) **×1.12**±0.07, eff×0.21 | 0.0145 (344 FE, eff 138) **×1.16**±0.07, eff×0.72 | 0.00308 (333 FE, eff 133) **×1.28**±0.08, eff×3.22 | 0.000512 (309 FE, eff 125) **×1.42**±0.09, eff×12.33 | – | 
| ka R=10 clamp30 | 0.126 (340 FE, eff 526) **×0.98**±0.06, eff×0.29 | 0.0467 (344 FE, eff 501) **×1.02**±0.06, eff×0.73 | 0.0112 (351 FE, eff 462) **×0.89**±0.05, eff×2.42 | 0.00233 (351 FE, eff 410) **×0.97**±0.06, eff×9.91 | 0.000333 (385 FE, eff 352) **×0.92**±0.05, eff×34.69 | – | 
| ka R=20 clamp30 | 0.125 (338 FE, eff 1.21e+03) **×0.98**±0.06, eff×0.67 | 0.0454 (346 FE, eff 1.09e+03) **×1.00**±0.06, eff×1.59 | 0.0129 (370 FE, eff 918) **×1.02**±0.06, eff×4.81 | 0.00255 (310 FE, eff 756) **×1.06**±0.06, eff×18.25 | 0.000353 (331 FE, eff 621) **×0.98**±0.06, eff×61.14 | – | 
| ka R=40 clamp30 | 0.143 (349 FE, eff 2.41e+03) **×1.12**±0.07, eff×1.33 | 0.0449 (324 FE, eff 2e+03) **×0.98**±0.06, eff×2.93 | 0.0123 (311 FE, eff 1.57e+03) **×0.98**±0.06, eff×8.22 | 0.00265 (356 FE, eff 1.22e+03) **×1.10**±0.06, eff×29.55 | 0.000358 (338 FE, eff 1e+03) **×0.99**±0.06, eff×98.52 | – | 

**keep-alive R=10 vs bw16 tc6** — baseline: bw16 tc6 pooled

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.133 (1029 FE, eff 1.24e+04) | 0.0449 (1034 FE, eff 9.84e+03) | 0.0124 (1015 FE, eff 6.49e+03) | 0.00241 (1005 FE, eff 3.36e+03) | 0.000325 (1001 FE, eff 1.28e+03) | 
| ka R=10 clamp30 | 0.126 (340 FE, eff 526) **×0.95**±0.06, eff×0.04 | 0.0467 (344 FE, eff 501) **×1.04**±0.06, eff×0.05 | 0.0112 (351 FE, eff 462) **×0.91**±0.06, eff×0.07 | 0.00233 (351 FE, eff 410) **×0.97**±0.06, eff×0.12 | 0.000333 (385 FE, eff 352) **×1.03**±0.06, eff×0.27 | 

### 2.5 Clamp strength (clamp_llr 30 vs 1e6 'hard')

Held fixed: bw16, max_it 1000, split_time; all in RESULTS/diversity (same job 575488, lib 719d4fb), 2.0–4.0 dB. Note: 1e6 is not a truly hard clamp under min-sum (scale invariance; 9.2% of clamps still overridden).

**clamp 1e6 vs 30, tc6 channel_llr** — baseline: clamp 30 tc6 channel_llr (same job)

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.135 (334 FE, eff 1.24e+04) | 0.0453 (340 FE, eff 9.95e+03) | 0.0128 (333 FE, eff 6.4e+03) | 0.00241 (318 FE, eff 3.37e+03) | 0.000306 (321 FE, eff 1.28e+03) | 
| clamp 1e6 | 0.138 (333 FE, eff 1.25e+04) **×1.02**±0.08, eff×1.01 | 0.046 (351 FE, eff 1.01e+04) **×1.02**±0.08, eff×1.02 | 0.0119 (340 FE, eff 6.98e+03) **×0.93**±0.07, eff×1.09 | 0.00275 (329 FE, eff 4.15e+03) **×1.14**±0.09, eff×1.23 | 0.000407 (355 FE, eff 1.95e+03) **×1.33**±0.10, eff×1.53 | 

**clamp 1e6 vs 30, tc6 total_llr** — baseline: clamp 30 tc6 total_llr (same job)

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.274 (330 FE, eff 1.28e+04) | 0.202 (351 FE, eff 1.03e+04) | 0.118 (337 FE, eff 7.1e+03) | 0.0789 (336 FE, eff 4.15e+03) | 0.041 (316 FE, eff 1.99e+03) | 
| clamp 1e6 | 0.192 (335 FE, eff 1.24e+04) **×0.70**±0.05, eff×0.97 | 0.112 (327 FE, eff 1.03e+04) **×0.55**±0.04, eff×1.00 | 0.0592 (353 FE, eff 7.22e+03) **×0.50**±0.04, eff×1.02 | 0.0329 (330 FE, eff 4.26e+03) **×0.42**±0.03, eff×1.03 | 0.0148 (333 FE, eff 2.02e+03) **×0.36**±0.03, eff×1.01 | 

**clamp 1e6 vs 30, keep-alive R=5** — baseline: ka R=5 clamp 30 (same job)

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.135 (325 FE, eff 143) | 0.0511 (331 FE, eff 141) | 0.0145 (344 FE, eff 138) | 0.00308 (333 FE, eff 133) | 0.000512 (309 FE, eff 125) | 
| clamp 1e6 | 0.137 (357 FE, eff 143) **×1.01**±0.08, eff×1.00 | 0.0481 (332 FE, eff 141) **×0.94**±0.07, eff×1.00 | 0.014 (314 FE, eff 140) **×0.96**±0.08, eff×1.01 | 0.00299 (326 FE, eff 139) **×0.97**±0.08, eff×1.04 | 0.000515 (377 FE, eff 138) **×1.01**±0.08, eff×1.10 | 

**clamp 1e6 vs 30, keep-alive R=20** — baseline: ka R=20 clamp 30 (same job)

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.125 (338 FE, eff 1.21e+03) | 0.0454 (346 FE, eff 1.09e+03) | 0.0129 (370 FE, eff 918) | 0.00255 (310 FE, eff 756) | 0.000353 (331 FE, eff 621) | 
| clamp 1e6 | 0.134 (337 FE, eff 1.33e+03) **×1.07**±0.08, eff×1.09 | 0.0498 (335 FE, eff 1.31e+03) **×1.10**±0.08, eff×1.21 | 0.0118 (341 FE, eff 1.3e+03) **×0.92**±0.07, eff×1.41 | 0.00266 (346 FE, eff 1.29e+03) **×1.04**±0.08, eff×1.70 | 0.000416 (365 FE, eff 1.28e+03) **×1.18**±0.09, eff×2.07 | 

### 2.6 Score policy

split_time (score right after the split, before any BP on the new clamp): diversity rows 1–20, tc6, bw16, lib 719d4fb (after the total_llr lineage fix). after_chunk (children iterate one chunk, then re-score and prune): oracle_prune_timing rows 1–24, tc1, bw16/64, lib 97a2dd8.

**total_llr vs channel_llr, split_time, tc6, clamp 30 (same job)** — baseline: channel_llr tc6 clamp 30

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.135 (334 FE, eff 1.24e+04) | 0.0453 (340 FE, eff 9.95e+03) | 0.0128 (333 FE, eff 6.4e+03) | 0.00241 (318 FE, eff 3.37e+03) | 0.000306 (321 FE, eff 1.28e+03) | 
| total_llr | 0.274 (330 FE, eff 1.28e+04) **×2.03**±0.16, eff×1.03 | 0.202 (351 FE, eff 1.03e+04) **×4.46**±0.34, eff×1.03 | 0.118 (337 FE, eff 7.1e+03) **×9.25**±0.71, eff×1.11 | 0.0789 (336 FE, eff 4.15e+03) **×32.76**±2.56, eff×1.23 | 0.041 (316 FE, eff 1.99e+03) **×133.96**±10.62, eff×1.56 | 

**total_llr vs channel_llr, split_time, tc6, clamp 1e6 (same job)** — baseline: channel_llr tc6 clamp 1e6

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.138 (333 FE, eff 1.25e+04) | 0.046 (351 FE, eff 1.01e+04) | 0.0119 (340 FE, eff 6.98e+03) | 0.00275 (329 FE, eff 4.15e+03) | 0.000407 (355 FE, eff 1.95e+03) | 
| total_llr | 0.192 (335 FE, eff 1.24e+04) **×1.40**±0.11, eff×1.00 | 0.112 (327 FE, eff 1.03e+04) **×2.43**±0.19, eff×1.02 | 0.0592 (353 FE, eff 7.22e+03) **×4.98**±0.38, eff×1.04 | 0.0329 (330 FE, eff 4.26e+03) **×11.95**±0.93, eff×1.03 | 0.0148 (333 FE, eff 2.02e+03) **×36.37**±2.77, eff×1.03 | 

**after_chunk score policies, bw16 (same job)** — baseline: after_chunk channel_llr bw16

| Variant | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|
| baseline | 0.0359 (347 FE, eff 929) | 0.0097 (346 FE, eff 260) | 0.00188 (342 FE, eff 54.3) | 0.000243 (319 FE, eff 11.2) | 
| total_llr | 0.0382 (347 FE, eff 1.01e+03) **×1.07**±0.08, eff×1.08 | 0.011 (352 FE, eff 288) **×1.14**±0.09, eff×1.11 | 0.00202 (342 FE, eff 56.6) **×1.07**±0.08, eff×1.04 | 0.000323 (340 FE, eff 12.4) **×1.33**±0.10, eff×1.11 | 
| unsat_checks | 0.0214 (337 FE, eff 78.6) **×0.60**±0.05, eff×0.08 | 0.00507 (366 FE, eff 32) **×0.52**±0.04, eff×0.12 | 0.000873 (339 FE, eff 10.7) **×0.46**±0.04, eff×0.20 | 0.000116 (342 FE, eff 5.55) **×0.47**±0.04, eff×0.50 | 

**after_chunk score policies, bw64 (same job)** — baseline: after_chunk channel_llr bw64

| Variant | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|
| baseline | 0.0234 (351 FE, eff 1.83e+03) | 0.00586 (358 FE, eff 471) | 0.00102 (369 FE, eff 82.1) | 0.000121 (329 FE, eff 13.2) | 
| total_llr | 0.0248 (357 FE, eff 1.81e+03) **×1.06**±0.08, eff×0.99 | 0.00618 (350 FE, eff 436) **×1.06**±0.08, eff×0.93 | 0.00124 (361 FE, eff 85.1) **×1.22**±0.09, eff×1.04 | 0.000173 (355 FE, eff 14.4) **×1.43**±0.11, eff×1.09 | 
| unsat_checks | 0.0152 (336 FE, eff 110) **×0.65**±0.05, eff×0.06 | 0.00339 (360 FE, eff 33.2) **×0.58**±0.04, eff×0.07 | 0.000557 (343 FE, eff 11.1) **×0.55**±0.04, eff×0.13 | 7.94e-05 (257 FE, eff 5.66) **×0.66**±0.05, eff×0.43 | 

### 2.7 Prune timing (after_chunk vs split_time)

Rows: oracle_prune_timing 1–24 (after_chunk; lib 97a2dd8, SLURM 575781, 2026-11-19 23:49) vs oracle 1–8 (split_time; lib 5e84be4, SLURM 575652, 22:20). **Comparability check (the example in the brief):** both use `sweeps/oracle_task_runner.py` `make_config` unchanged (5G H_ext nb 2, 110×176, MSA 0.75, 5 it/round, max_it 1000, warm start, clamp 30, tc 1, oracle_trace on, `Simulation_Env(66, 176, "all")`, 200-FE target, 20M cap, 32 threads). Same code and same PCM; the lib differs by exactly one commit (97a2dd8 adds after_chunk + unsat_checks; split_time is documented bit-identical). The only caveat is that the split_time run itself is the low outlier at 3.5 dB (section 1), so the same-run ratio overstates the gain by ~15% there; ratios against the pooled baseline are given too. Also note after_chunk runs up to 2× beam_width paths per chunk, so bw16 after_chunk is closer in work per round to bw32 split_time; the effort column shows what it actually cost.

**after_chunk vs split_time, bw16, vs same-day oracle run** — baseline: RESULTS/oracle bw16 split_time channel_llr

| Variant | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|
| baseline | 0.047 (346 FE, eff 705) | 0.0122 (341 FE, eff 188) | 0.00211 (337 FE, eff 37.1) | 0.000373 (326 FE, eff 10.4) | 
| after_chunk channel_llr | 0.0359 (347 FE, eff 929) **×0.76**±0.06, eff×1.32 | 0.0097 (346 FE, eff 260) **×0.79**±0.06, eff×1.38 | 0.00188 (342 FE, eff 54.3) **×0.89**±0.07, eff×1.47 | 0.000243 (319 FE, eff 11.2) **×0.65**±0.05, eff×1.07 | 
| after_chunk total_llr | 0.0382 (347 FE, eff 1.01e+03) **×0.81**±0.06, eff×1.43 | 0.011 (352 FE, eff 288) **×0.90**±0.07, eff×1.53 | 0.00202 (342 FE, eff 56.6) **×0.96**±0.07, eff×1.53 | 0.000323 (340 FE, eff 12.4) **×0.87**±0.07, eff×1.19 | 
| after_chunk unsat_checks | 0.0214 (337 FE, eff 78.6) **×0.46**±0.03, eff×0.11 | 0.00507 (366 FE, eff 32) **×0.41**±0.03, eff×0.17 | 0.000873 (339 FE, eff 10.7) **×0.41**±0.03, eff×0.29 | 0.000116 (342 FE, eff 5.55) **×0.31**±0.02, eff×0.53 | 

**after_chunk vs split_time, bw64, vs same-day oracle run** — baseline: RESULTS/oracle bw64 split_time channel_llr

| Variant | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|
| baseline | 0.0285 (356 FE, eff 1.43e+03) | 0.00764 (348 FE, eff 389) | 0.00134 (345 FE, eff 72.8) | 0.000147 (350 FE, eff 11.7) | 
| after_chunk channel_llr | 0.0234 (351 FE, eff 1.83e+03) **×0.82**±0.06, eff×1.28 | 0.00586 (358 FE, eff 471) **×0.77**±0.06, eff×1.21 | 0.00102 (369 FE, eff 82.1) **×0.76**±0.06, eff×1.13 | 0.000121 (329 FE, eff 13.2) **×0.82**±0.06, eff×1.13 | 
| after_chunk total_llr | 0.0248 (357 FE, eff 1.81e+03) **×0.87**±0.07, eff×1.27 | 0.00618 (350 FE, eff 436) **×0.81**±0.06, eff×1.12 | 0.00124 (361 FE, eff 85.1) **×0.93**±0.07, eff×1.17 | 0.000173 (355 FE, eff 14.4) **×1.17**±0.09, eff×1.23 | 
| after_chunk unsat_checks | 0.0152 (336 FE, eff 110) **×0.53**±0.04, eff×0.08 | 0.00339 (360 FE, eff 33.2) **×0.44**±0.03, eff×0.09 | 0.000557 (343 FE, eff 11.1) **×0.42**±0.03, eff×0.15 | 7.94e-05 (257 FE, eff 5.66) **×0.54**±0.04, eff×0.48 | 

**after_chunk bw16 vs pooled split_time bw16 / bw32** — baseline: bw16 split_time pooled (6 runs)

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|---|---|
| baseline | 0.128 (928 FE, eff 1.82e+03) | 0.0456 (1279 FE, eff 684) | 0.0126 (1632 FE, eff 191) | 0.00241 (1997 FE, eff 41.4) | 0.00036 (2025 FE, eff 10.2) | 4.17e-05 (395 FE, eff 4.63) | 
| after_chunk unsat bw16 | – | 0.0214 (337 FE, eff 78.6) **×0.47**±0.03, eff×0.12 | 0.00507 (366 FE, eff 32) **×0.40**±0.02, eff×0.17 | 0.000873 (339 FE, eff 10.7) **×0.36**±0.02, eff×0.26 | 0.000116 (342 FE, eff 5.55) **×0.32**±0.02, eff×0.55 | – | 
| after_chunk channel_llr bw16 | – | 0.0359 (347 FE, eff 929) **×0.79**±0.05, eff×1.36 | 0.0097 (346 FE, eff 260) **×0.77**±0.05, eff×1.36 | 0.00188 (342 FE, eff 54.3) **×0.78**±0.05, eff×1.31 | 0.000243 (319 FE, eff 11.2) **×0.68**±0.04, eff×1.10 | – | 

**after_chunk unsat bw16 vs split_time bw32 (similar per-round path count)** — baseline: bw32 split_time pooled

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.102 (937 FE, eff 2.78e+03) | 0.0358 (936 FE, eff 1.02e+03) | 0.0095 (954 FE, eff 272) | 0.00176 (928 FE, eff 53.7) | 0.00024 (919 FE, eff 11.3) | 
| after_chunk unsat bw16 | – | 0.0214 (337 FE, eff 78.6) **×0.60**±0.04, eff×0.08 | 0.00507 (366 FE, eff 32) **×0.53**±0.03, eff×0.12 | 0.000873 (339 FE, eff 10.7) **×0.50**±0.03, eff×0.20 | 0.000116 (342 FE, eff 5.55) **×0.48**±0.03, eff×0.49 | 

### 2.8 Quad split (split_top_k 2)

Rows: phase3 81–120 (quad_bw{16,32}_stk{1,2}_tc{1,6}), num_ad_blocks 2, max_it 1000, lib 95a687a, 2.0–4.0 dB. Same job for each pair.

**stk2 vs stk1, bw16 tc1** — baseline: stk1 bw16 tc1 (same job)

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.126 (343 FE, eff 1.83e+03) | 0.0453 (350 FE, eff 675) | 0.0129 (340 FE, eff 196) | 0.00254 (339 FE, eff 43.8) | 0.000358 (342 FE, eff 10.1) | 
| stk2 | 0.198 (342 FE, eff 3.06e+03) **×1.57**±0.12, eff×1.67 | 0.0766 (344 FE, eff 1.19e+03) **×1.69**±0.13, eff×1.76 | 0.0231 (343 FE, eff 362) **×1.79**±0.14, eff×1.85 | 0.00566 (335 FE, eff 96.3) **×2.23**±0.17, eff×2.20 | 0.00104 (331 FE, eff 22) **×2.89**±0.22, eff×2.18 | 

**stk2 vs stk1, bw16 tc6** — baseline: stk1 bw16 tc6 (same job)

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.135 (347 FE, eff 1.24e+04) | 0.0441 (338 FE, eff 9.78e+03) | 0.0127 (333 FE, eff 6.6e+03) | 0.00233 (341 FE, eff 3.35e+03) | 0.000334 (344 FE, eff 1.29e+03) | 
| stk2 | 0.199 (334 FE, eff 1.28e+04) **×1.48**±0.11, eff×1.03 | 0.074 (330 FE, eff 9.39e+03) **×1.68**±0.13, eff×0.96 | 0.0235 (322 FE, eff 6.22e+03) **×1.85**±0.14, eff×0.94 | 0.00534 (357 FE, eff 3.01e+03) **×2.29**±0.17, eff×0.90 | 0.000929 (350 FE, eff 1.08e+03) **×2.78**±0.21, eff×0.84 | 

**stk2 vs stk1, bw32 tc1** — baseline: stk1 bw32 tc1 (same job)

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.101 (350 FE, eff 2.78e+03) | 0.0361 (348 FE, eff 1.03e+03) | 0.0092 (357 FE, eff 262) | 0.00172 (341 FE, eff 54.6) | 0.000226 (339 FE, eff 11) | 
| stk2 | 0.169 (341 FE, eff 4.94e+03) **×1.67**±0.13, eff×1.78 | 0.0686 (343 FE, eff 2.04e+03) **×1.90**±0.14, eff×1.98 | 0.0204 (345 FE, eff 625) **×2.22**±0.17, eff×2.39 | 0.00484 (342 FE, eff 156) **×2.80**±0.21, eff×2.85 | 0.000779 (339 FE, eff 29.3) **×3.45**±0.26, eff×2.67 | 

**stk2 vs stk1, bw32 tc6** — baseline: stk1 bw32 tc6 (same job)

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.109 (317 FE, eff 2.47e+04) | 0.036 (351 FE, eff 1.91e+04) | 0.00897 (349 FE, eff 1.19e+04) | 0.00177 (349 FE, eff 5.87e+03) | 0.000215 (329 FE, eff 2.04e+03) | 
| stk2 | 0.188 (363 FE, eff 2.46e+04) **×1.72**±0.13, eff×1.00 | 0.0724 (331 FE, eff 1.84e+04) **×2.01**±0.15, eff×0.96 | 0.0197 (332 FE, eff 1.1e+04) **×2.20**±0.17, eff×0.92 | 0.00428 (318 FE, eff 5e+03) **×2.42**±0.19, eff×0.85 | 0.000868 (350 FE, eff 1.56e+03) **×4.03**±0.31, eff×0.76 | 

### 2.9 Number of IR-VN blocks (num_ad_blocks)

Rows: phase3 1–50 (numblocks_1 … numblocks_10), bw32, tc1, max_it 1000, stk1. n_ext = 154 + 11·nb, transmitted n = 132 always (IR VNs are punctured). Each nb is a different decoder PCM, hence its own `comparable_group`. **Lib caveat:** nb 1–6, 10 (2.5–4.0 dB) ran on 95a687a (2026-11-09); nb 7–9 crashed there and were rerun with nb 10 @ 2.0 dB on a2c7aec (2026-11-13), after the GF2 slice heap-overflow fix. Section 1 shows no lib effect on the default config.

**nb vs nb 2 (bw32)** — baseline: nb 2 bw32 pooled (numblocks_2, quad_bw32_stk1_tc1, waterfall beam32_generous)

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB |
|---|---|---|---|---|---|
| baseline | 0.102 (937 FE, eff 2.78e+03) | 0.0358 (936 FE, eff 1.02e+03) | 0.0095 (954 FE, eff 272) | 0.00176 (928 FE, eff 53.7) | 0.00024 (919 FE, eff 11.3) | 
| nb 1 | 0.103 (349 FE, eff 2.73e+03) **×1.01**±0.06, eff×0.98 | 0.0371 (346 FE, eff 994) **×1.03**±0.07, eff×0.98 | 0.00863 (342 FE, eff 237) **×0.91**±0.06, eff×0.87 | 0.00151 (345 FE, eff 45.9) **×0.86**±0.05, eff×0.86 | 0.000219 (339 FE, eff 10.3) **×0.91**±0.06, eff×0.91 | 
| nb 3 | 0.113 (351 FE, eff 3.12e+03) **×1.11**±0.07, eff×1.12 | 0.0373 (350 FE, eff 1.04e+03) **×1.04**±0.07, eff×1.02 | 0.0089 (345 FE, eff 246) **×0.94**±0.06, eff×0.91 | 0.00178 (347 FE, eff 55) **×1.02**±0.06, eff×1.02 | 0.000236 (339 FE, eff 11.3) **×0.98**±0.06, eff×1.00 | 
| nb 4 | 0.111 (346 FE, eff 3.1e+03) **×1.09**±0.07, eff×1.11 | 0.0358 (355 FE, eff 1.01e+03) **×1.00**±0.06, eff×1.00 | 0.00935 (355 FE, eff 268) **×0.99**±0.06, eff×0.99 | 0.00185 (341 FE, eff 57.7) **×1.06**±0.07, eff×1.07 | 0.000238 (332 FE, eff 11.4) **×0.99**±0.06, eff×1.01 | 
| nb 5 | 0.11 (350 FE, eff 3.13e+03) **×1.08**±0.07, eff×1.12 | 0.0348 (349 FE, eff 999) **×0.97**±0.06, eff×0.98 | 0.0096 (341 FE, eff 285) **×1.01**±0.06, eff×1.05 | 0.0019 (350 FE, eff 60.3) **×1.08**±0.07, eff×1.12 | 0.000258 (354 FE, eff 12.3) **×1.08**±0.07, eff×1.09 | 
| nb 6 | 0.113 (344 FE, eff 3.36e+03) **×1.11**±0.07, eff×1.21 | 0.036 (346 FE, eff 1.07e+03) **×1.00**±0.06, eff×1.05 | 0.00972 (355 FE, eff 286) **×1.02**±0.06, eff×1.05 | 0.00172 (342 FE, eff 55) **×0.98**±0.06, eff×1.02 | 0.000266 (335 FE, eff 12.7) **×1.11**±0.07, eff×1.12 | 
| nb 7 | 0.112 (350 FE, eff 3.28e+03) **×1.10**±0.07, eff×1.18 | 0.0432 (344 FE, eff 1.29e+03) **×1.21**±0.08, eff×1.27 | 0.0104 (352 FE, eff 308) **×1.10**±0.07, eff×1.13 | 0.00188 (343 FE, eff 60.3) **×1.07**±0.07, eff×1.12 | 0.000264 (337 FE, eff 12.4) **×1.10**±0.07, eff×1.09 | 
| nb 8 | 0.104 (348 FE, eff 3.02e+03) **×1.02**±0.06, eff×1.08 | 0.0422 (350 FE, eff 1.26e+03) **×1.18**±0.07, eff×1.24 | 0.00944 (350 FE, eff 285) **×0.99**±0.06, eff×1.05 | 0.00174 (345 FE, eff 58.4) **×0.99**±0.06, eff×1.09 | 0.000273 (342 FE, eff 12.8) **×1.14**±0.07, eff×1.13 | 
| nb 9 | 0.125 (351 FE, eff 3.64e+03) **×1.23**±0.08, eff×1.31 | 0.0346 (344 FE, eff 1.06e+03) **×0.97**±0.06, eff×1.04 | 0.00942 (345 FE, eff 288) **×0.99**±0.06, eff×1.06 | 0.00191 (361 FE, eff 60.4) **×1.09**±0.07, eff×1.12 | 0.000253 (329 FE, eff 12.3) **×1.05**±0.07, eff×1.09 | 
| nb 10 | 0.113 (342 FE, eff 3.44e+03) **×1.11**±0.07, eff×1.24 | 0.0406 (346 FE, eff 1.22e+03) **×1.13**±0.07, eff×1.20 | 0.0101 (341 FE, eff 318) **×1.06**±0.07, eff×1.17 | 0.00175 (342 FE, eff 58.7) **×1.00**±0.06, eff×1.09 | 0.000241 (340 FE, eff 12.2) **×1.01**±0.06, eff×1.08 | 

### 2.10 IR VNs at all: plain H (88×154) vs H_ext (110×176)

Rows: noir 9–12 (H) vs 13–16 (H_ext), same job 589072, lib 03f759c, bw16 defaults, 300-FE target. On H, `eligible_vns` = all 154 VNs incl. the 22 punctured state VNs; frame error over all 154 positions.

**H vs H_ext, bw16 (same job)** — baseline: H_ext bw16 (noir, same job)

| Variant | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|
| baseline | 0.0122 (362 FE, eff 189) | 0.00249 (368 FE, eff 42.8) | 0.000348 (410 FE, eff 10.1) | 4.17e-05 (395 FE, eff 4.63) | 
| plain H | 0.0105 (377 FE, eff 152) **×0.86**±0.06, eff×0.81 | 0.00194 (366 FE, eff 32.7) **×0.78**±0.06, eff×0.76 | 0.000263 (401 FE, eff 7.9) **×0.75**±0.05, eff×0.78 | 2.88e-05 (367 FE, eff 4.01) **×0.69**±0.05, eff×0.87 | 

**H vs H_ext, bw16 (pooled H_ext)** — baseline: H_ext bw16 pooled

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|---|---|
| baseline | 0.128 (928 FE, eff 1.82e+03) | 0.0456 (1279 FE, eff 684) | 0.0126 (1632 FE, eff 191) | 0.00241 (1997 FE, eff 41.4) | 0.00036 (2025 FE, eff 10.2) | 4.17e-05 (395 FE, eff 4.63) | 
| plain H | – | – | 0.0105 (377 FE, eff 152) **×0.84**±0.05, eff×0.80 | 0.00194 (366 FE, eff 32.7) **×0.81**±0.05, eff×0.79 | 0.000263 (401 FE, eff 7.9) **×0.73**±0.04, eff×0.78 | 2.88e-05 (367 FE, eff 4.01) **×0.69**±0.05, eff×0.87 | 

### 2.11 Split percentile q (split_policy abs_llr_percentile)

Rows: split_pct 1–14 (5G H_ext bw16, 3.5 / 4.0 dB), 29–35 (CCSDS(256,128) bw16 MSA 0.75, 3.5 dB), 43–49 (CCSDS(128,64) bw16 MSA 0.75, 4.0 dB); lib 55185f3, SLURM 589092, 300-FE target. Baseline q = 0 from the same job (bit-identical to min_abs_llr).

**q vs q=0, 5G BG2 Zc=11 (k=66, n=132 transmitted; aSCED-48 code)** — baseline: q=0 (same job)

| Variant | 3.5 dB | 4 dB |
|---|---|---|
| baseline | 0.00246 (376 FE, eff 42.1) | 0.000347 (380 FE, eff 10.1) | 
| q=0.01 | 0.00241 (361 FE, eff 42.2) **×0.98**±0.07, eff×1.00 | 0.000375 (400 FE, eff 10.6) **×1.08**±0.08, eff×1.05 | 
| q=0.02 | 0.00246 (354 FE, eff 42.3) **×1.00**±0.07, eff×1.00 | 0.000352 (430 FE, eff 10.1) **×1.01**±0.07, eff×1.01 | 
| q=0.05 | 0.00233 (368 FE, eff 40.7) **×0.94**±0.07, eff×0.97 | 0.000328 (412 FE, eff 9.86) **×0.94**±0.07, eff×0.98 | 
| q=0.075 | 0.00261 (368 FE, eff 44.8) **×1.06**±0.08, eff×1.06 | 0.000366 (415 FE, eff 10.5) **×1.05**±0.07, eff×1.04 | 
| q=0.1 | 0.00269 (363 FE, eff 46.9) **×1.09**±0.08, eff×1.11 | 0.000371 (420 FE, eff 10.5) **×1.07**±0.08, eff×1.04 | 
| q=0.2 | 0.00243 (360 FE, eff 43.5) **×0.99**±0.07, eff×1.03 | 0.000359 (426 FE, eff 10.3) **×1.03**±0.07, eff×1.02 | 

**q vs q=0, CCSDS(128,64)** — baseline: q=0 (same job)

| Variant | 4 dB |
|---|---|
| baseline | 0.000847 (372 FE, eff 16.4) | 
| q=0.01 | 0.000872 (370 FE, eff 16.7) **×1.03**±0.08, eff×1.02 | 
| q=0.02 | 0.000865 (366 FE, eff 16.6) **×1.02**±0.08, eff×1.02 | 
| q=0.05 | 0.00091 (357 FE, eff 17.3) **×1.07**±0.08, eff×1.06 | 
| q=0.075 | 0.001 (363 FE, eff 18.9) **×1.18**±0.09, eff×1.15 | 
| q=0.1 | 0.00102 (363 FE, eff 19.1) **×1.21**±0.09, eff×1.17 | 
| q=0.2 | 0.00118 (364 FE, eff 21.8) **×1.40**±0.10, eff×1.33 | 

**q vs q=0, CCSDS(256,128)** — baseline: q=0 (same job)

| Variant | 3.5 dB |
|---|---|
| baseline | 0.000908 (370 FE, eff 18.4) | 
| q=0.01 | 0.000935 (355 FE, eff 18.9) **×1.03**±0.08, eff×1.02 | 
| q=0.02 | 0.000932 (363 FE, eff 18.8) **×1.03**±0.08, eff×1.02 | 
| q=0.05 | 0.000923 (365 FE, eff 18.7) **×1.02**±0.08, eff×1.01 | 
| q=0.075 | 0.000994 (371 FE, eff 19.8) **×1.09**±0.08, eff×1.08 | 
| q=0.1 | 0.000997 (354 FE, eff 19.8) **×1.10**±0.08, eff×1.08 | 
| q=0.2 | 0.00112 (363 FE, eff 21.8) **×1.23**±0.09, eff×1.18 | 

### 2.13 Split rules, split masks, initial BP and first-prune width (RESULTS/beam_rules)

Rows: beam_rules 1–88 (job 593156, lib feature/beam-split-rules @5bfd6e1, .venv-bsr, runner sweeps/beamrules_task_runner.py on the noir beam_bw16 decoder), bw16, tc1, max_it 1000, clamp 30, 3.0 / 3.5 / 4.0 / 4.5 dB, 300-FE target. std = split_time + channel_llr; acu = after_chunk + unsat_checks. minllr = split on min |L|; maxunsat = split on the VN in the most unsatisfied checks (ties to smaller |L|). Masks: all; normal = normal VNs only (H); noState = normal + IR VNs (H_ext); irFirst = noState with IR VNs split first. init20 = 20 BP iterations before the first split (default 5); fpw64 = first prune at width 64 (default 16). Baseline: the std_minllr_all row of the same PCM, same job. forbidden_splits = 0 in every row.

**Split rule × pruning, all VNs, plain H (88×154)** — baseline: H std_minllr_all (same job)

| Variant | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|
| baseline | 0.0103 (369 FE, eff 147) | 0.0019 (374 FE, eff 31.5) | 0.000274 (472 FE, eff 8.19) | 2.7e-05 (346 FE, eff 3.98) | 
| std_maxunsat_all | 0.00704 (404 FE, eff 64.4) **×0.68**±0.05, eff×0.44 | 0.00121 (397 FE, eff 15.7) **×0.63**±0.05, eff×0.50 | 0.000143 (415 FE, eff 5.64) **×0.52**±0.04, eff×0.69 | 1.44e-05 (324 FE, eff 3.73) **×0.53**±0.04, eff×0.94 | 
| acu_minllr_all | 0.00456 (425 FE, eff 20.6) **×0.44**±0.03, eff×0.14 | 0.000864 (446 FE, eff 8.71) **×0.45**±0.03, eff×0.28 | 0.000111 (359 FE, eff 4.97) **×0.40**±0.03, eff×0.61 | 1.33e-05 (320 FE, eff 3.68) **×0.49**±0.04, eff×0.92 | 
| acu_maxunsat_all | 0.00283 (443 FE, eff 15.1) **×0.27**±0.02, eff×0.10 | 0.000434 (421 FE, eff 7.21) **×0.23**±0.02, eff×0.23 | 5.74e-05 (367 FE, eff 4.67) **×0.21**±0.01, eff×0.57 | 9.72e-06 (311 FE, eff 3.66) **×0.36**±0.03, eff×0.92 | 

**Split mask normal vs all under std_minllr, plain H (88×154)** — baseline: H std_minllr_all (same job)

| Variant | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|
| baseline | 0.0103 (369 FE, eff 147) | 0.0019 (374 FE, eff 31.5) | 0.000274 (472 FE, eff 8.19) | 2.7e-05 (346 FE, eff 3.98) | 
| std_minllr_normal | 0.0114 (369 FE, eff 174) **×1.11**±0.08, eff×1.19 | 0.00237 (367 FE, eff 40.7) **×1.24**±0.09, eff×1.29 | 0.00032 (406 FE, eff 9.25) **×1.17**±0.08, eff×1.13 | 3.39e-05 (336 FE, eff 4.11) **×1.25**±0.10, eff×1.03 | 

**Split mask normal vs all under std_maxunsat, plain H (88×154)** — baseline: H std_maxunsat_all (same job)

| Variant | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|
| baseline | 0.00704 (404 FE, eff 64.4) | 0.00121 (397 FE, eff 15.7) | 0.000143 (415 FE, eff 5.64) | 1.44e-05 (324 FE, eff 3.73) | 
| std_maxunsat_normal | 0.00734 (394 FE, eff 99.9) **×1.04**±0.07, eff×1.55 | 0.00124 (406 FE, eff 21.2) **×1.03**±0.07, eff×1.35 | 0.000174 (403 FE, eff 6.61) **×1.21**±0.08, eff×1.17 | 1.68e-05 (324 FE, eff 3.82) **×1.16**±0.09, eff×1.02 | 

**Split mask normal vs all under acu_minllr, plain H (88×154)** — baseline: H acu_minllr_all (same job)

| Variant | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|
| baseline | 0.00456 (425 FE, eff 20.6) | 0.000864 (446 FE, eff 8.71) | 0.000111 (359 FE, eff 4.97) | 1.33e-05 (320 FE, eff 3.68) | 
| acu_minllr_normal | 0.00611 (434 FE, eff 26.1) **×1.34**±0.09, eff×1.27 | 0.00121 (442 FE, eff 9.95) **×1.40**±0.09, eff×1.14 | 0.000156 (425 FE, eff 5.01) **×1.40**±0.10, eff×1.01 | 1.75e-05 (336 FE, eff 3.71) **×1.32**±0.10, eff×1.01 | 

**Split mask normal vs all under acu_maxunsat, plain H (88×154)** — baseline: H acu_maxunsat_all (same job)

| Variant | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|
| baseline | 0.00283 (443 FE, eff 15.1) | 0.000434 (421 FE, eff 7.21) | 5.74e-05 (367 FE, eff 4.67) | 9.72e-06 (311 FE, eff 3.66) | 
| acu_maxunsat_normal | 0.00383 (446 FE, eff 16.7) **×1.35**±0.09, eff×1.10 | 0.000699 (431 FE, eff 7.9) **×1.61**±0.11, eff×1.10 | 0.000103 (402 FE, eff 4.77) **×1.80**±0.13, eff×1.02 | 1.25e-05 (320 FE, eff 3.67) **×1.29**±0.10, eff×1.00 | 

**Initial BP / first-prune width under acu min |L|, plain H (88×154)** — baseline: H acu_minllr_all (same job)

| Variant | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|
| baseline | 0.00456 (425 FE, eff 20.6) | 0.000864 (446 FE, eff 8.71) | 0.000111 (359 FE, eff 4.97) | 1.33e-05 (320 FE, eff 3.68) | 
| acu_minllr_all_init20 | 0.00431 (444 FE, eff 20.2) **×0.95**±0.06, eff×0.98 | 0.000791 (453 FE, eff 7.3) **×0.92**±0.06, eff×0.84 | 0.000119 (378 FE, eff 4.36) **×1.07**±0.08, eff×0.88 | 1.36e-05 (306 FE, eff 3.52) **×1.02**±0.08, eff×0.96 | 
| acu_minllr_all_fpw64 | 0.00379 (461 FE, eff 25.4) **×0.83**±0.06, eff×1.23 | 0.000631 (418 FE, eff 9) **×0.73**±0.05, eff×1.03 | 8.18e-05 (453 FE, eff 4.98) **×0.74**±0.05, eff×1.00 | 9.69e-06 (311 FE, eff 3.69) **×0.73**±0.06, eff×1.00 | 

**Split rule × pruning, all VNs, H_ext (110×176)** — baseline: Hext std_minllr_all (same job)

| Variant | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|
| baseline | 0.0106 (370 FE, eff 162) | 0.00249 (358 FE, eff 42.6) | 0.000334 (394 FE, eff 9.78) | 3.86e-05 (374 FE, eff 4.61) | 
| std_maxunsat_all | 0.00696 (456 FE, eff 63.7) **×0.65**±0.05, eff×0.39 | 0.00122 (421 FE, eff 17.1) **×0.49**±0.04, eff×0.40 | 0.000173 (435 FE, eff 6.42) **×0.52**±0.04, eff×0.66 | 1.59e-05 (310 FE, eff 4.19) **×0.41**±0.03, eff×0.91 | 
| acu_minllr_all | 0.0051 (463 FE, eff 32.2) **×0.48**±0.03, eff×0.20 | 0.000842 (440 FE, eff 11.1) **×0.34**±0.02, eff×0.26 | 0.000123 (412 FE, eff 5.65) **×0.37**±0.03, eff×0.58 | 1.42e-05 (317 FE, eff 4.13) **×0.37**±0.03, eff×0.90 | 
| acu_maxunsat_all | 0.0023 (425 FE, eff 15.4) **×0.22**±0.02, eff×0.09 | 0.000468 (436 FE, eff 7.86) **×0.19**±0.01, eff×0.18 | 6.43e-05 (384 FE, eff 5.22) **×0.19**±0.01, eff×0.53 | 9.04e-06 (317 FE, eff 4.09) **×0.23**±0.02, eff×0.89 | 

**Split mask noState vs all under std_minllr, H_ext (110×176)** — baseline: Hext std_minllr_all (same job)

| Variant | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|
| baseline | 0.0106 (370 FE, eff 162) | 0.00249 (358 FE, eff 42.6) | 0.000334 (394 FE, eff 9.78) | 3.86e-05 (374 FE, eff 4.61) | 
| std_minllr_noState | 0.0134 (353 FE, eff 216) **×1.26**±0.09, eff×1.33 | 0.00262 (359 FE, eff 46.8) **×1.06**±0.08, eff×1.10 | 0.000374 (396 FE, eff 10.7) **×1.12**±0.08, eff×1.10 | 4.62e-05 (423 FE, eff 4.76) **×1.20**±0.08, eff×1.03 | 

**Split mask noState vs all under std_maxunsat, H_ext (110×176)** — baseline: Hext std_maxunsat_all (same job)

| Variant | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|
| baseline | 0.00696 (456 FE, eff 63.7) | 0.00122 (421 FE, eff 17.1) | 0.000173 (435 FE, eff 6.42) | 1.59e-05 (310 FE, eff 4.19) | 
| std_maxunsat_noState | 0.0079 (395 FE, eff 108) **×1.13**±0.08, eff×1.70 | 0.00141 (384 FE, eff 24.4) **×1.16**±0.08, eff×1.43 | 0.000158 (450 FE, eff 6.95) **×0.91**±0.06, eff×1.08 | 1.76e-05 (339 FE, eff 4.26) **×1.11**±0.09, eff×1.02 | 

**Split mask noState vs all under acu_minllr, H_ext (110×176)** — baseline: Hext acu_minllr_all (same job)

| Variant | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|
| baseline | 0.0051 (463 FE, eff 32.2) | 0.000842 (440 FE, eff 11.1) | 0.000123 (412 FE, eff 5.65) | 1.42e-05 (317 FE, eff 4.13) | 
| acu_minllr_noState | 0.00605 (449 FE, eff 34.9) **×1.19**±0.08, eff×1.08 | 0.000971 (457 FE, eff 11.6) **×1.15**±0.08, eff×1.05 | 0.000153 (431 FE, eff 5.79) **×1.24**±0.09, eff×1.02 | 1.66e-05 (320 FE, eff 4.14) **×1.17**±0.09, eff×1.00 | 

**Split mask noState vs all under acu_maxunsat, H_ext (110×176)** — baseline: Hext acu_maxunsat_all (same job)

| Variant | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|
| baseline | 0.0023 (425 FE, eff 15.4) | 0.000468 (436 FE, eff 7.86) | 6.43e-05 (384 FE, eff 5.22) | 9.04e-06 (317 FE, eff 4.09) | 
| acu_maxunsat_noState | 0.00384 (466 FE, eff 19.5) **×1.67**±0.11, eff×1.27 | 0.000713 (463 FE, eff 8.89) **×1.52**±0.10, eff×1.13 | 0.000107 (455 FE, eff 5.43) **×1.66**±0.12, eff×1.04 | 1.32e-05 (335 FE, eff 4.11) **×1.46**±0.11, eff×1.00 | 

**Initial BP / first-prune width under acu min |L|, H_ext (110×176)** — baseline: Hext acu_minllr_all (same job)

| Variant | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|
| baseline | 0.0051 (463 FE, eff 32.2) | 0.000842 (440 FE, eff 11.1) | 0.000123 (412 FE, eff 5.65) | 1.42e-05 (317 FE, eff 4.13) | 
| acu_minllr_all_init20 | 0.00524 (432 FE, eff 29.4) **×1.03**±0.07, eff×0.92 | 0.000881 (432 FE, eff 9.97) **×1.05**±0.07, eff×0.90 | 0.000113 (436 FE, eff 4.81) **×0.92**±0.06, eff×0.85 | 1.28e-05 (326 FE, eff 3.88) **×0.90**±0.07, eff×0.94 | 
| acu_minllr_all_fpw64 | 0.0042 (449 FE, eff 31.5) **×0.82**±0.05, eff×0.98 | 0.000626 (415 FE, eff 10.8) **×0.74**±0.05, eff×0.98 | 8.99e-05 (443 FE, eff 5.67) **×0.73**±0.05, eff×1.00 | 9.43e-06 (305 FE, eff 4.13) **×0.67**±0.05, eff×1.00 | 

**IR first (+ 20 initial iterations), H_ext acu** — baseline: Hext std_minllr_all (same job)

| Variant | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|
| baseline | 0.0106 (370 FE, eff 162) | 0.00249 (358 FE, eff 42.6) | 0.000334 (394 FE, eff 9.78) | 3.86e-05 (374 FE, eff 4.61) | 
| acu_minllr_irFirst_init20 | 0.00663 (423 FE, eff 53.4) **×0.62**±0.04, eff×0.33 | 0.00117 (441 FE, eff 13.7) **×0.47**±0.03, eff×0.32 | 0.000145 (449 FE, eff 5.32) **×0.43**±0.03, eff×0.54 | 1.62e-05 (315 FE, eff 3.93) **×0.42**±0.03, eff×0.85 | 
| acu_maxunsat_irFirst_init20 | 0.00604 (431 FE, eff 46.9) **×0.57**±0.04, eff×0.29 | 0.0012 (453 FE, eff 13.4) **×0.48**±0.03, eff×0.32 | 0.00015 (449 FE, eff 5.34) **×0.45**±0.03, eff×0.55 | 1.7e-05 (324 FE, eff 3.92) **×0.44**±0.03, eff×0.85 | 
| acu_minllr_all_init20 | 0.00524 (432 FE, eff 29.4) **×0.49**±0.03, eff×0.18 | 0.000881 (432 FE, eff 9.97) **×0.35**±0.03, eff×0.23 | 0.000113 (436 FE, eff 4.81) **×0.34**±0.02, eff×0.49 | 1.28e-05 (326 FE, eff 3.88) **×0.33**±0.03, eff×0.84 | 
| acu_minllr_noState | 0.00605 (449 FE, eff 34.9) **×0.57**±0.04, eff×0.22 | 0.000971 (457 FE, eff 11.6) **×0.39**±0.03, eff×0.27 | 0.000153 (431 FE, eff 5.79) **×0.46**±0.03, eff×0.59 | 1.66e-05 (320 FE, eff 4.14) **×0.43**±0.03, eff×0.90 | 
| acu_maxunsat_noState | 0.00384 (466 FE, eff 19.5) **×0.36**±0.03, eff×0.12 | 0.000713 (463 FE, eff 8.89) **×0.29**±0.02, eff×0.21 | 0.000107 (455 FE, eff 5.43) **×0.32**±0.02, eff×0.55 | 1.32e-05 (335 FE, eff 4.11) **×0.34**±0.03, eff×0.89 | 
| acu_minllr_all | 0.0051 (463 FE, eff 32.2) **×0.48**±0.03, eff×0.20 | 0.000842 (440 FE, eff 11.1) **×0.34**±0.02, eff×0.26 | 0.000123 (412 FE, eff 5.65) **×0.37**±0.03, eff×0.58 | 1.42e-05 (317 FE, eff 4.13) **×0.37**±0.03, eff×0.90 | 
| acu_maxunsat_all | 0.0023 (425 FE, eff 15.4) **×0.22**±0.02, eff×0.09 | 0.000468 (436 FE, eff 7.86) **×0.19**±0.01, eff×0.18 | 6.43e-05 (384 FE, eff 5.22) **×0.19**±0.01, eff×0.53 | 9.04e-06 (317 FE, eff 4.09) **×0.23**±0.02, eff×0.89 | 

**IR first vs no-state mask (same rule), H_ext acu** — baseline: Hext acu_minllr_noState

| Variant | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|
| baseline | 0.00605 (449 FE, eff 34.9) | 0.000971 (457 FE, eff 11.6) | 0.000153 (431 FE, eff 5.79) | 1.66e-05 (320 FE, eff 4.14) | 
| acu_minllr_irFirst_init20 | 0.00663 (423 FE, eff 53.4) **×1.09**±0.07, eff×1.53 | 0.00117 (441 FE, eff 13.7) **×1.21**±0.08, eff×1.18 | 0.000145 (449 FE, eff 5.32) **×0.95**±0.06, eff×0.92 | 1.62e-05 (315 FE, eff 3.93) **×0.97**±0.08, eff×0.95 | 

**IR first vs no-state mask (max_unsat), H_ext acu** — baseline: Hext acu_maxunsat_noState

| Variant | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|
| baseline | 0.00384 (466 FE, eff 19.5) | 0.000713 (463 FE, eff 8.89) | 0.000107 (455 FE, eff 5.43) | 1.32e-05 (335 FE, eff 4.11) | 
| acu_maxunsat_irFirst_init20 | 0.00604 (431 FE, eff 46.9) **×1.57**±0.11, eff×2.41 | 0.0012 (453 FE, eff 13.4) **×1.69**±0.11, eff×1.51 | 0.00015 (449 FE, eff 5.34) **×1.40**±0.09, eff×0.98 | 1.7e-05 (324 FE, eff 3.92) **×1.29**±0.10, eff×0.95 | 

**plain H vs H_ext under acu + max_unsat, all VNs (cross PCM)** — baseline: Hext acu_maxunsat_all (same job)

| Variant | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|
| baseline | 0.0023 (425 FE, eff 15.4) | 0.000468 (436 FE, eff 7.86) | 6.43e-05 (384 FE, eff 5.22) | 9.04e-06 (317 FE, eff 4.09) | 
| H acu_maxunsat_all | 0.00283 (443 FE, eff 15.1) **×1.23**±0.08, eff×0.98 | 0.000434 (421 FE, eff 7.21) **×0.93**±0.06, eff×0.92 | 5.74e-05 (367 FE, eff 4.67) **×0.89**±0.07, eff×0.89 | 9.72e-06 (311 FE, eff 3.66) **×1.08**±0.09, eff×0.89 | 

Split share by VN type (normal / state / IR) at 3.5 dB, all split events on all paths over all frames (`split_share_by_vn_type`):

| Row | normal | state | IR | FER at 3.5 dB |
|---|---|---|---|---|
| H_bw16_acu_maxunsat_all | 0.62 | 0.38 | 0.00 | 0.000434 |
| H_bw16_acu_maxunsat_normal | 1.00 | 0.00 | 0.00 | 0.000699 |
| H_bw16_acu_minllr_all | 0.88 | 0.12 | 0.00 | 0.000864 |
| H_bw16_acu_minllr_all_fpw64 | 0.87 | 0.13 | 0.00 | 0.000631 |
| H_bw16_acu_minllr_all_init20 | 0.84 | 0.16 | 0.00 | 0.000791 |
| H_bw16_acu_minllr_normal | 1.00 | 0.00 | 0.00 | 0.00121 |
| H_bw16_std_maxunsat_all | 0.77 | 0.23 | 0.00 | 0.00121 |
| H_bw16_std_maxunsat_normal | 1.00 | 0.00 | 0.00 | 0.00124 |
| H_bw16_std_minllr_all | 0.85 | 0.15 | 0.00 | 0.0019 |
| H_bw16_std_minllr_normal | 1.00 | 0.00 | 0.00 | 0.00237 |
| Hext_bw16_acu_maxunsat_all | 0.44 | 0.42 | 0.14 | 0.000468 |
| Hext_bw16_acu_maxunsat_irFirst_init20 | 0.51 | 0.00 | 0.49 | 0.0012 |
| Hext_bw16_acu_maxunsat_noState | 0.85 | 0.00 | 0.15 | 0.000713 |
| Hext_bw16_acu_minllr_all | 0.59 | 0.08 | 0.32 | 0.000842 |
| Hext_bw16_acu_minllr_all_fpw64 | 0.56 | 0.09 | 0.35 | 0.000626 |
| Hext_bw16_acu_minllr_all_init20 | 0.67 | 0.12 | 0.21 | 0.000881 |
| Hext_bw16_acu_minllr_irFirst_init20 | 0.51 | 0.00 | 0.49 | 0.00117 |
| Hext_bw16_acu_minllr_noState | 0.66 | 0.00 | 0.34 | 0.000971 |
| Hext_bw16_std_maxunsat_all | 0.71 | 0.22 | 0.08 | 0.00122 |
| Hext_bw16_std_maxunsat_noState | 0.88 | 0.00 | 0.12 | 0.00141 |
| Hext_bw16_std_minllr_all | 0.74 | 0.13 | 0.12 | 0.00249 |
| Hext_bw16_std_minllr_noState | 0.87 | 0.00 | 0.13 | 0.00262 |

### 2.12 Cold restart (warm_start false)

Only a text-only diagnostic (2026-11-13, branch diag/target-converged-check @a2c7aec, tc 6, bw 16, ~4000 trials): '16–58× worse FER' than warm start. No result files; no FER numbers were recorded. Not in `points`.

## 3. Beam variants against the references

aSCED-48 (own simulator, fixed_sequential mpg16 tc6) pooled over phase3 rows 76–80, fallback rows 23–25 and cross_test shards; EC = best EC (R8 + gate + normal-only + degree norm) on H_ext, oracle_ec_combo 14–16 + noir 18.

**Best beam variants vs aSCED-48** — baseline: aSCED-48 own simulator (pooled)

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|---|---|
| baseline | 0.0573 (350 FE, eff 983) | 0.0196 (334 FE, eff 912) | 0.00374 (794 FE, eff 875) | 0.000467 (725 FE, eff 859) | 4.33e-05 (970 FE, eff 853) | 2.99e-06 (353 FE, eff 849) | 
| bw16 default (pooled) | 0.128 (928 FE, eff 1.82e+03) **×2.23**±0.14, eff×1.85 | 0.0456 (1279 FE, eff 684) **×2.32**±0.14, eff×0.75 | 0.0126 (1632 FE, eff 191) **×3.36**±0.15, eff×0.22 | 0.00241 (1997 FE, eff 41.4) **×5.17**±0.22, eff×0.05 | 0.00036 (2025 FE, eff 10.2) **×8.32**±0.32, eff×0.01 | 4.17e-05 (395 FE, eff 4.63) **×13.94**±1.02, eff×0.01 | 
| bw32 default (pooled) | 0.102 (937 FE, eff 2.78e+03) **×1.78**±0.11, eff×2.83 | 0.0358 (936 FE, eff 1.02e+03) **×1.83**±0.12, eff×1.11 | 0.0095 (954 FE, eff 272) **×2.54**±0.12, eff×0.31 | 0.00176 (928 FE, eff 53.7) **×3.76**±0.19, eff×0.06 | 0.00024 (919 FE, eff 11.3) **×5.54**±0.26, eff×0.01 | – | 
| bw64 split_time (oracle) | – | 0.0285 (356 FE, eff 1.43e+03) **×1.45**±0.11, eff×1.57 | 0.00764 (348 FE, eff 389) **×2.04**±0.13, eff×0.44 | 0.00134 (345 FE, eff 72.8) **×2.87**±0.19, eff×0.08 | 0.000147 (350 FE, eff 11.7) **×3.39**±0.21, eff×0.01 | – | 
| after_chunk unsat bw16 | – | 0.0214 (337 FE, eff 78.6) **×1.09**±0.08, eff×0.09 | 0.00507 (366 FE, eff 32) **×1.36**±0.09, eff×0.04 | 0.000873 (339 FE, eff 10.7) **×1.87**±0.12, eff×0.01 | 0.000116 (342 FE, eff 5.55) **×2.67**±0.17, eff×0.01 | – | 
| after_chunk unsat bw64 | – | 0.0152 (336 FE, eff 110) **×0.77**±0.06, eff×0.12 | 0.00339 (360 FE, eff 33.2) **×0.91**±0.06, eff×0.04 | 0.000557 (343 FE, eff 11.1) **×1.19**±0.08, eff×0.01 | 7.94e-05 (257 FE, eff 5.66) **×1.83**±0.13, eff×0.01 | – | 
| plain H bw16 (noir) | – | – | 0.0105 (377 FE, eff 152) **×2.82**±0.18, eff×0.17 | 0.00194 (366 FE, eff 32.7) **×4.16**±0.27, eff×0.04 | 0.000263 (401 FE, eff 7.9) **×6.07**±0.36, eff×0.01 | 2.88e-05 (367 FE, eff 4.01) **×9.63**±0.72, eff×0.00 | 
| EC best (reference) | – | – | 0.000617 (396 FE, eff 1.85e+03) **×0.17**±0.01, eff×2.11 | 6.64e-05 (422 FE, eff 633) **×0.14**±0.01, eff×0.74 | 5.45e-06 (313 FE, eff 164) **×0.13**±0.01, eff×0.19 | 6.48e-07 (302 FE, eff 33.7) **×0.22**±0.02, eff×0.04 | 

**Best split-rule beam (RESULTS/beam_rules) vs aSCED-48** — baseline: aSCED-48 own simulator (pooled)

| Variant | 2 dB | 2.5 dB | 3 dB | 3.5 dB | 4 dB | 4.5 dB |
|---|---|---|---|---|---|---|
| baseline | 0.0573 (350 FE, eff 983) | 0.0196 (334 FE, eff 912) | 0.00374 (794 FE, eff 875) | 0.000467 (725 FE, eff 859) | 4.33e-05 (970 FE, eff 853) | 2.99e-06 (353 FE, eff 849) | 
| H_ext acu + max_unsat, all VNs, bw16 | – | – | 0.0023 (425 FE, eff 15.4) **×0.62**±0.04, eff×0.02 | 0.000468 (436 FE, eff 7.86) **×1.00**±0.06, eff×0.01 | 6.43e-05 (384 FE, eff 5.22) **×1.48**±0.09, eff×0.01 | 9.04e-06 (317 FE, eff 4.09) **×3.02**±0.23, eff×0.00 | 
| plain H acu + max_unsat, all VNs, bw16 | – | – | 0.00283 (443 FE, eff 15.1) **×0.76**±0.04, eff×0.02 | 0.000434 (421 FE, eff 7.21) **×0.93**±0.06, eff×0.01 | 5.74e-05 (367 FE, eff 4.67) **×1.32**±0.08, eff×0.01 | 9.72e-06 (311 FE, eff 3.66) **×3.25**±0.25, eff×0.00 | 
| H_ext std_minllr_all (beam_rules) | – | – | 0.0106 (370 FE, eff 162) **×2.85**±0.18, eff×0.19 | 0.00249 (358 FE, eff 42.6) **×5.33**±0.34, eff×0.05 | 0.000334 (394 FE, eff 9.78) **×7.71**±0.46, eff×0.01 | 3.86e-05 (374 FE, eff 4.61) **×12.93**±0.96, eff×0.01 | 

**CCSDS(256,128)** beam bw16 MSA (split_pct q=0): 3.5 dB 0.000908 (370 FE, eff 18.4). References at the same SNR: EC R8 + gate (best of 4 settings per SNR): 2.03e-05; CCSDS(256,128) SPA (fig_4_random_cw): 0.0031; CCSDS(256,128) aSCED31 (fig_4_random_cw): 0.000552; CCSDS(256,128) AED (fig_4_random_cw): 0.000835.

**CCSDS(128,64)** beam bw16 MSA (split_pct q=0): 4 dB 0.000847 (372 FE, eff 16.4). References at the same SNR: EC R8 + gate (best of 4 settings per SNR): 1.59e-05; CCSDS(128,64) aSCED-31 (constructed): 0.000661; CCSDS(128,64) BP32 (user TikZ figure): 0.00386; CCSDS(128,64) AED-16 (user TikZ figure): 0.00146.

## 4. Beam-decoder options never swept (as of this inventory)

- `iters_per_round` (always 5) — the chunk length between splits; also the after_chunk scoring horizon.
- `warm_start` = false at ≥200 FE (only the text-only cold-restart diagnostic).
- `eligible_vns` restriction: now swept through `split_allowed` / `split_priority` in RESULTS/beam_rules (normal only, no state VNs, IR first); IR-only splitting and masks at bw ≠ 16 were never run at 200 FE (IR-only only in a 100k-frame smoke run).
- `split_top_k` > 2 (lib allows up to 8); stk 2 combined with after_chunk, unsat_checks, keep-alive or bw 64.
- `score_policy` unsat_checks with split_time; unsat_checks / after_chunk with tc > 1; after_chunk at bw 32 or ≥ 128; total_llr with keep-alive.
- after_chunk with keep-alive (rejected by the lib) — not testable without a lib change.
- `clamp_llr` values other than 30 and 1e6; truly hard clamps (needs a decoder change).
- `max_iterations` other than 32 and 1000; target_converged other than 1 and 6; keep-alive at bw ≠ 16.
- beam width > 64 at ≥ 200 FE (bw 256 only in the text-only diagnostic); bw 48 only in the epoch-A waterfall (no effort).
- BP variant inside beam search: SPA (CCSDS beam rows used MSA only), other `norm_factor`, layered scheduling (not supported by the beam decoder).
- Beam search on plain H at any width but 16 (beam_rules ran plain H with several split rules, all at bw16); beam on H_ext with `block_offset` ≠ 0.
- `max_unsat_ratio` split policy (smoke only); max_unsat with first_prune_width or beam_initial_iters ≠ default; split-rule options under split_top_k 2, tc > 1 or keep-alive; any split-rule option on CCSDS.
- CCSDS beam curves over SNR (one SNR per code only: 3.5 dB for (256,128), 4.0 dB for (128,64)); beam points at 4.5 dB exist only for noir bw16 (H, H_ext) and RESULTS/beam_rules.
- `split_policy` other than min_abs_llr / abs_llr_percentile / max_unsat; the planned randomized split policy and hybrid warm/cold restart were never implemented.

## 5. Files not attributed / not included

Every beam `result.json` (and the 6 waterfall `run_result.json`) under `RESULTS/` was attributed to a manifest row and runner. Not included, by design or because they hold no beam FER:
- `RESULTS/beam_search_ir_vn_waterfall/nmsa_fresh` — plain NMSA BP, used as a reference.
- `RESULTS/phase3/*mpg_sequential*` (10) and `RESULTS/fig_x_zc11_r4_seq_fixed_sequential_mpg16_n132/` — aSCED-48 fixed_sequential runs (references; the latter is the raw output of the phase3 sequential rows).
- `RESULTS/cross_test/collect` (EC R6 c16 + aSCED-48 shards; aSCED-48 used as reference), `cross_test/decode*` (npz replays, no FER file).
- `RESULTS/noir/0001–0008, 0017–0018`, `split_pct` EC rows 15–28, 36–42, 50–56, and all of alpha, irblocks, oracle_ec*, ccsds_*, ccsds128_ec*, fallback*, ec_keepexp_replay, ir_prior_replay, decim_calibration, split_pct_diag: explore-then-complete / fallback / diagnostics.
- Directories without result.json (unfinished or crashed, all EC or reference runs): 41 in irblocks (rows 10, 12, 14–20, 38–69; SLURM 592856/593105 still running or pending at inventory time), alpha_smoke/0001, ccsds_combo_probe 0001/0003/0007, ccsds_combo_smoke 0007; `ccsds128_asced31/snr*` use the Simulation_Env layout (stats.json) and are read as references.
- No beam-search FER files were found outside this worktree (searched /home/pj9034/aSCED/RESULTS and every other worktree's RESULTS for `average_beam_search_effort` / `beam_search` meta).
- Text-only numbers in `sweeps/build_plotting_style_data.py` (bw 16/64/256 tc6 diagnostic, keep-alive smoke, invalid pre-719d4fb total_llr) are kept separately under `text_only_diagnostics`, not as points.

