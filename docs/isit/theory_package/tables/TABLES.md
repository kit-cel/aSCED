# ISIT tables (beam-search BP decoding): draft 3, 2026-12-18 (ISIT revision; draft 2 of 2026-12-11)

> **[review 1, 12-23]** Table I gains the row "Bethe + 1 PM_ch (α = 1)" in the prune-score group (job 619718, same
> seeds as v00): FER ratio 1.03 ± 0.07 / 1.03 ± 0.08 (grey), effort 1.00 / 1.00, AUC 0.879. Caption: the α = 1 score
> also gets one scoring unit per evaluation. Headline and other rows unchanged.

> **[rev 12-18] What changed in draft 3** (details: `docs/isit/revision/REVISION_RESULTS.md`; changed passages tagged):
> - **Table I:** effort ratios of the qbeam / channel LLR / SCL PM rows without scoring units (only S1 and Bethe-only
>   get one unit per evaluation): 0.96 / 0.99, 0.99 / 0.99, 0.97 / 0.99 (3.0 / 4.0 dB); caption sentence added;
>   paired re-run footnote (state VNs excluded at 4.0 dB, 8 distinct codewords at 3.0 dB).
> - **Table II:** beam columns 3.0–4.5 dB from the revision T = 155 runs (exact per-frame counters: BP-only and
>   incl.-scoring means, p99 / p99.9 / max, peak p99, pruned frames, candidates per prune); aSCED-48 with the **5-it.
>   gate** and fixed counter (ensemble rate + mean effort, worst case 5 + 48·32 = 1,541).
> - Old values: `table_numbers.json` `table_II_pre_revision`; old .tex + json snapshot in `pre_revision/`.
> - New file `ROOT_CONV.md` (copy of `RESULTS/root_conv/README.md`): P(wrong | BP converged), incl. the new 5G
>   BP-5 row at 5.0 dB (4 of 1.49e9 converged frames).

| file | content |
|---|---|
| `table_rules.tex` | **Table I** (rule ablation), complete `table` float (caption above, `\label{tab:rules}`), one column |
| `table_complexity.tex` | **Table II** (complexity / latency), complete `table` float (`\label{tab:complexity}`), one column, footnotes a–d below the tabular |
| `make_isit_tables.py` | builds both `.tex` files and `table_numbers.json` from `RESULTS/*.json`; no hand-typed numbers |
| `table_numbers.json` | every number in both tables + the text numbers below (state-VN split share, v03 ratio), each with its source file |
| `preview/preview_{rules,complexity}.tex` → `.pdf/.png` | IEEEtran conference wrappers (column width 252 pt); the float is typeset into a `\columnwidth` minipage |
| `build_previews.sh [--data] [--collect]` | rebuild: `--data` reruns the generator, `--collect` also refreshes `RESULTS/isit_ablation/summary.json` via `sweeps/isit_abl_collect.py` |

Rebuild: `docs/isit/tables/build_previews.sh --data --collect` (python `.venv-isit/bin/python`). All 22 ablation
tasks are finished (tc8 4.0 dB included since draft 2); no pending cells. Both previews compile without overfull boxes at 252 pt.

**Include in the paper.** Preamble: `booktabs`, `xcolor` (both standard). `\input{tables/table_rules}` /
`\input{tables/table_complexity}` where the floats should be placed. Draft macros (defined in `table_rules.tex` with
`\providecommand`): `\isittabpending` (red *pending*; prints `--` after `\isittabdraftfalse`), `\isittabns{..}` (grey
= not significant). Names follow `docs/isit/figures/FIGURES.md`: S1, #unsat, qbeam (Ye et al.), channel LLR, SCL path
metric (= "SCL PM"), Bethe; NMSA-155; aSCED-48 with the 5-it. gate [rev 12-18]. "Ye et al." is plain text; cite `ye_qbeam` in the
text or caption if wanted.

---

## Table I — split / prune / stop rules (`table_rules.tex`)

### Configuration
Leave-one-out ablation of the headline decoder, job **isit_abl 607703** (manifest `sweeps/isit_abl_manifest.csv`,
runner `sweeps/isit_task_runner.py`, collector `sweeps/isit_abl_collect.py` → `RESULTS/isit_ablation/summary.json`;
lib channel-code-lib2 `feature/isit-ablation` off `feature/beam-cap` @2961076, `.venv-isit`).

**Headline (v00)** = D1: 5G NR BG2 Z_c 11, plain H 88 × 154 (VNs 0–21 = punctured state VNs, k 66, n_tx 132, R 1/2),
BPSK/AWGN, random codewords; NMSA 0.75 flooding; root BP 5 it. (frames whose root BP converges never split); I = 5 it.
per chunk; **split** `max_unsat` = VN in the most unsatisfied checks (ties: smaller |L_tot|, then index), all VNs incl.
the 22 state VNs eligible, children get ±30 priors; **prune** after the children's BP chunk with
**S1 = bethe_msg + 2·pm_ch** at every prune; W = 64, W0 = 128 → **B = 256** peak decoders (verified
`peak_active_paths_max = 256`); **stop esD5K5** = accept the first frozen codeword with D ≤ 5·L_c (L_c = 2·10^(Eb/N0/10)),
else stop 5 rounds after the first freeze (or 64 distinct codewords), output min-D codeword; **T = 155**; clamp 30. FE =
any of the 154 decoder positions wrong. Target 300 FE.

| row | variant (task rows 3.0 / 4.0 dB) | the one change |
|---|---|---|
| Headline (B = 256) | v00_headline (0001 / 0012) | – |
| least reliable (min\|L\|) | v01_split_minabs (0002 / 0013) | split `min_abs_llr`: QEC-style rule, VN with the smallest \|L_tot\| (posterior after the chunk), all VNs. (Ye et al.'s own rule is the next row.) |
| Ye et al. (min\|Σ_t L(t)\|) | v12_split_ye (0025 / 0026, job 610093) | split `min_abs_sum_llr`: Ye-Wecker-Delfosse rule (arXiv:2512.07057 Alg. 3), VN with the smallest \|Σ_t L_tot(t)\| summed over the BP iterations of the path's last chunk; everything else = headline, same noise. |
| state VNs excluded | v02_no_state_split (0003 / 0014) | split candidates = the 132 non-punctured VNs only (`mask normal`) |
| #unsat. checks | v04_score_unsat (0005 / 0016) | old score `unsat_checks` (# unsatisfied checks, channel-LLR tie-break) = the "#unsat" curve of Fig. 1 |
| qbeam (Ye et al.) | v05_score_qbeam (0006 / 0017) | prune score `qbeam` (Ye–Wecker–Delfosse Alg. 3 l. 27: iteration-averaged Σ\|LLR\| over unclamped VNs, [QB] implementation) |
| channel LLR | v06_score_channel_llr (0007 / 0018) | prune score `disc` = channel discrepancy D of the post-chunk hard decision |
| SCL path metric | v07_score_pm_tot (0008 / 0019) | prune score `pm_tot` = plain SCL path metric over the clamps with the posterior LLR at split time |
| Bethe + 1 PM_ch (α = 1) | v13_alpha1 (0001 / 0002 of `sweeps/isit_abl_alpha1_tableI_manifest.csv`, job 619718, `RESULTS/isit_abl_alpha1_tableI/raw`) | prune score `bethe_msg:1;pm_ch:1` = the paper's S_1 (headline "S1" = paper's S_2); same seeds and config as v00, only the PM_ch weight 2 → 1. Added 12-23 (review 1, task 3): FER 1.03 ± 0.07 / 1.03 ± 0.08 (427 / 318 FE), effort 1.00 / 1.00, AUC 0.879 (`offline_pooled` `bethe_msg+pm_ch`). Paired re-run on the revision frames (job 619717): only-α1 / only-α2 wrong 35/25 (3 dB, z 1.29, p 0.245), 16/11 (4 dB, z 0.96, p 0.442), see `docs/isit/review1/TASK3_alpha1_ablation.md`. |
| Bethe only (no PM_ch) | v08_score_bethe_msg (0009 / 0020) | prune score `bethe_msg` = S1 without the 2·pm_ch term |
| first codeword | v09_stop_tc1 (0010 / 0021) | stop at the first frozen codeword (tc1; no D test, no K) |
| 8 distinct codewords | v10_stop_tc8 (0011 / 0022) | stop at 8 distinct frozen codewords (tc8; no D test, no K), else budget T |

Excluded (D7): **v03** prune before the children's BP chunk (`prune_timing split_time`: S1 on the post-split, pre-run
state; the 256 children are cut to 64 before running → peak 128). Number for the text (from `table_numbers.json`
`text_v03_prune_before_bp`): FER **1.38 ± 0.09** (3.0 dB, 431 FE) / **1.32 ± 0.11** (4.0 dB, 323 FE) × the headline, effort
incl. scoring 0.81 / 0.94×, peak 128.

**Paired noise.** All variants at one Eb/N0 use the same seed (2026121030 / 2026121040; 32 threads, thread t draws from
mt19937(seed_seq{seed, t})), so they decode the same frames up to the shorter run. The ±1σ is the unpaired Poisson
delta method sqrt(1/FE_a + 1/FE_b) → conservative; "grey" = |ratio − 1| < 2σ under this conservative σ.

### Columns / data source per cell group
- **FER ratio** = FER_variant / FER_v00 at the same Eb/N0 ± 1σ; headline row: absolute FER. Source
  `RESULTS/isit_ablation/summary.json` `tasks[*].fer, .fe` (← `raw/<row>_*/result.json` `fer`, `errors`).
- **Effort ratio** = (BP it./frame + scored candidates/frame) / same for v00 (D3: one unit per candidate scored by the
  prune score; `effort_incl`). Headline row: absolute effort incl. scoring. **[rev 12-18]** Scoring units only for S1
  and the Bethe-only score: the #unsat, qbeam, channel LLR and SCL PM rows use BP it./frame only, divided by the
  headline's `effort_incl` (`NO_SCORING_UNIT` in the script; the old all-units ratios are kept in
  `table_numbers.json` as `effort_incl_ratio_with_all_scoring_units`). Caption: "Effort: one extra unit per
  evaluation of S1 or the Bethe-only score; the other scores add none."
- **AUC** (score rows + headline): offline within-stage AUC of the transmitted (consistent) path at the **first prune
  of a W0 = 128 decoder** (key `F128_bw64`: the 256 candidates of the round after 7 unpruned splits), 3.0 dB,
  unpruned dump `dump_fpw1024_snr3` (600k frames, T 1000 — irrelevant before the first prune, 616 events). Sources:
  `RESULTS/prune_scores/offline_pooled.json` `dumps.dump_fpw1024_snr3.scores.{bethe_msg+2pm_ch, unsat_checks,
  channel_llr, pm_tot, bethe_msg}.F128_bw64.auc`; qbeam from `RESULTS/prune_qbeam/offline_new.json` (same dump, same
  key; its S1 value is asserted equal to the pooled file's). **Not the handoff §6.2 AUC table**, which uses the
  W0 = 64 first prune (`F64_bw64`, 1046 events): F128 / F64 = S1 0.890 / 0.883, Bethe 0.810 / 0.808, #unsat 0.718 /
  0.719, qbeam 0.716 / 0.725, channel LLR 0.559 / 0.538, SCL PM 0.487 / 0.480. F128 was chosen because it is the
  first prune of the decoder in the table; if the paper also prints the §6.2 table, either switch the key
  (`AUC_KEY` in the script) or say "W0 = 128" there.

### Values (current; `table_numbers.json`)

| row | FER 3.0 dB (FE) | ratio ±1σ | FER 4.0 dB (FE) | ratio ±1σ | effort ratio 3.0 / 4.0 | AUC |
|---|---|---|---|---|---|---|
| Headline | 5.00e-4 (420) | – | 9.58e-6 (311) | – | 121 / 7.93 BP it. (abs.) | 0.890 |
| min\|L\| split | 1.60e-3 (438) | 3.20 ± 0.22 | 2.29e-5 (355) | 2.39 ± 0.19 | 1.26 / 1.08 | – |
| Ye et al. split | 1.32e-3 (455) | 2.63 ± 0.18 | 1.84e-5 (346) | 1.92 ± 0.15 | 1.18 / 1.06 | – |
| state VNs excluded | 5.83e-4 (483) | 1.17 ± 0.08 (2.1σ) | 1.12e-5 (315) | 1.17 ± 0.09 (1.8σ, grey) | 1.05 / 1.02 | – |
| #unsat | 7.74e-4 (435) | 1.55 ± 0.11 | 1.49e-5 (330) | 1.55 ± 0.12 | 0.96 / 0.99 | 0.718 |
| qbeam | 8.22e-4 (449) | 1.64 ± 0.11 | 1.57e-5 (309) | 1.64 ± 0.13 | **0.96 / 0.99** [rev 12-18; was 1.00 / 1.00] | 0.716 |
| channel LLR | 9.75e-4 (427) | 1.95 ± 0.13 | 1.55e-5 (308) | 1.62 ± 0.13 | **0.99 / 0.99** [rev 12-18; was 1.04 / 1.00] | 0.559 |
| SCL path metric | 1.00e-3 (437) | 2.00 ± 0.14 | 1.74e-5 (333) | 1.82 ± 0.14 | **0.97 / 0.99** [rev 12-18; was 1.02 / 1.00] | 0.487 |
| Bethe only | 6.03e-4 (427) | 1.21 ± 0.08 (2.5σ) | 1.19e-5 (310) | 1.24 ± 0.10 (2.4σ) | 1.00 / 1.00 | 0.810 |
| first codeword | 1.47e-3 (435) | 2.94 ± 0.20 | 4.40e-5 (420) | 4.59 ± 0.34 | 0.14 / 0.59 | – |
| 8 distinct codewords | 4.53e-4 (406) | 0.91 ± 0.06 (1.5σ, grey) | 6.47e-6 (310) | 0.68 ± 0.05 (6.0σ) | 26.4 / 81.8 | – |

**[rev 12-18] Paired re-runs** (`table_numbers.json` `table_I_paired`; source `RESULTS/isit_revision/beam/summary.json`
`pairs`, jobs 617202/617203, T 155, common frames; exact conditional 95 % CI = Clopper–Pearson on the discordant
split with the both-wrong count fixed; McNemar exact p). Printed as a footnote under Table I:

| pair | Eb/N0 | frames | FE variant / headline | only variant / only headline | FER ratio variant/headline [95 % CI] | McNemar p | effort (incl. scoring) variant / headline |
|---|---|---|---|---|---|---|---|
| state VNs excluded | 4.0 dB | 4.0e7 | 459 / 404 | 231 / 176 | 1.14 [1.03, 1.25] | 0.007 | 8.16 / 7.97 (1.02×) |
| 8 distinct codewords (tc8) | 3.0 dB | 8.4e5 | 321 / 359 | 6 / 44 | 0.89 [0.87, 0.93] | 3e-8 | 3183 / 121 (26.3×; BP only 2777 / 116) |
| T = 105 vs T = 155 (text, not a row) | 3.0 / 4.0 dB | 1e6 / 4e7 | 444 / 444, 404 / 404 | 0 / 0, 0 / 0 | 1 (identical decisions) | 1 | 120.86 / 120.88, 7.967 / 7.968 |

Consequence for the table's grey marks (author decision, not changed by the script): under pairing both previously
grey cells are significant — state VNs excluded at 4.0 dB (unpaired 1.17 ± 0.09, grey) is 1.14 [1.03, 1.25] paired,
and tc8 at 3.0 dB (unpaired 0.91 ± 0.06, grey) is 0.89 [0.87, 0.93] paired (p = 3e-8): tc8 gains ≈ 11 % at 3.0 dB at
26× effort. The paired re-run uses a different noise stream than the ablation, so its headline FE (404 at 4.0 dB,
359 of the first 8.4e5 frames at 3.0 dB) differ from the table's ablation headline.

### Caption (in the file)
Rule ablation on the 5G NR (132,66) code. Each row changes one rule of the headline decoder (W = 64, W0 = 128, i.e.,
B = 256; T = 155) and is simulated on the same noise. Headline row: FER and effort (BP iterations per frame incl. one
per S1-scored candidate); other rows: ratios to the headline; FER ratio ±1σ (Poisson, unpaired, hence conservative),
grey if within 2σ of 1; ≥ 300 frame errors per cell. AUC: offline ranking quality of the transmitted path among the
256 candidates of the first prune (3.0 dB, separate frames). [rev 12-18] + "Effort: one extra unit per evaluation of
S1 or the Bethe-only score; the other scores add none." + paired footnote (above).

### Main takeaway
Every rule of the headline decoder matters except the size of the stop list: the split rule is the largest single
factor (QEC-style reliability splitting costs 1.9–3.2× FER: min|L| 2.4–3.2×, Ye et al.'s iteration-summed rule 1.9–2.6×), the prune score is next (every standard score costs 1.5–2.0×,
S1's channel term alone 1.2×), all at equal effort; the esD5K5 stop rule buys 2.9–4.6× over stopping at the first
codeword for 1.7–6.9× the effort; collecting 8 codewords instead gains little at 3.0 dB (unpaired n.s.; paired
[rev 12-18] 0.89 [0.87, 0.93], at 26× effort) and 1.5× at 4.0 dB (0.68×, at 82× effort) — the stop rule, not the
search, limits the high-SNR end.

### Key observations (for the text)
- **Split.** max_unsat vs min|L|: 3.20 / 2.39× at only 1.26 / 1.08× effort ratio (min|L| is *both* worse and more
  expensive). Ye et al.'s rule (min|Σ_t L(t)|) in our decoder: 2.63 / 1.92× at 1.18 / 1.06× effort — summing over
  the iterations helps a little vs min|L|, but it stays 1.9–2.6× worse than max_unsat. Excluding the 22 state VNs: 1.17 / 1.17× — much smaller than the 1.29–1.80× of the old bw16 config in
  the handoff (§5, §6.4 sentence "forbidding them costs 1.3–1.8× FER" → **update to 1.17×** for the final decoder).
- **Prune score at equal effort** (effort ratios 0.96–1.00 [rev 12-18; was 0.96–1.04]): at 3.0 dB the FER order is exactly the AUC order:
  S1 (AUC 0.890) < Bethe (0.810, 1.21×) < #unsat (0.718, 1.55×) ≈ qbeam (0.716, 1.64×; tie, < 1σ apart) < channel LLR
  (0.559, 1.95×) < SCL path metric (0.487 = below chance, 2.00×). At 4.0 dB #unsat, qbeam and channel LLR tie
  (1.55–1.64×); the SCL path metric is the worst score at both SNRs.
- **Stop.** tc1: 2.94 / 4.59× FER at 0.14 / 0.59× effort (the stop rule matters more at high SNR). tc8: 0.91 ± 0.06
  (not significant unpaired; paired [rev 12-18] 0.89 [0.87, 0.93], p = 3e-8) at 26× effort at 3.0 dB, but 0.68 ± 0.05 at 82× effort (649 BP it./frame) at 4.0 dB: esD5K5 captures
  the benefit of a longer list at 3.0 dB, not at 4.0 dB (consistent with handoff §6.4: SURVIVED_NOT_FOUND dominates at
  high SNR).
- **Prune timing (v03, text only).** Pruning the 256 children before their BP chunk: 1.38 / 1.32× FER (peak 128 instead
  of 256), effort 0.81 / 0.94×.
- **State-VN split share (requested number X).** Counter `split_counts_by_vn_type` (= `oracle.all_splits_by_vn_type`,
  one count per split operation of any path; vn types normal / state / ir) exists in every ablation result.json:
  - Headline v00, T 155: **53.5 % at 3.0 dB** (5,048,064 of 9,439,188 split ops), **44.8 % at 4.0 dB** (6,322,423 of
    14,122,012). Same decoder at T 1000 ([CAP] `RESULTS/beam_cap/0009–0012`, via `RESULTS/split_stats/summary.json`
    `cap`): 53.6 / 50.6 / 44.8 / 33.7 % at 3.0 / 3.5 / 4.0 / 4.5 dB. The 22 state VNs are 14.3 % of the 154 VNs.
  - Restricted to splits made on the transmitted (consistent) path (`oracle.consistent_splits_by_vn_type`): 38.7 %
    (3.0 dB) / 23.9 % (4.0 dB).
  - For comparison, min|L| (v01) puts 17.9 / 14.4 % of its splits on state VNs.
  - Caveat: the share is over split *operations*, so frames with many active paths weigh more; a per-frame share
    (e.g. of the root split) is not recorded. Suggested sentence: "about half of all splits (53 % at 3.0 dB, 45 % at
    4.0 dB) fall on the 22 punctured state VNs (14 % of the VNs), and forbidding them costs 1.17× FER."

### Caveats
- No pending cells (tc8 4.0 dB finished: 310 FE). `\isittabpending` stays defined for future reruns; the generator
  refuses cells with < 300 FE (caption claim) and never estimates.
- The ablation headline (T 155, fresh seed) is 5.00e-4 (420 FE) at 3.0 dB vs 4.44e-4 (432 FE, T 1000) in [PS] /
  Fig. 2: ratio 1.12 ≈ 1.7σ (noise; also noted in FIGURES.md). 4.0 dB: 9.58e-6 vs 9.43e-6. Table I only uses the
  same-seed ablation values.
- All FER cells ≥ 300 FE (min 308). σ is conservative (paired runs); differences of 1.8–2.5σ (state VNs, Bethe) are
  likely real under pairing but are not claimed beyond what the table shows.
- Effort ratios are near 1 for all score rows by construction (same budget and stop rule); the score changes the
  FER, not the cost.
- AUC is offline (separate frames, first prune only); later prunes are not covered by this column.
- The stop rows change the effort a lot; their FER ratio must be read together with the effort ratio.

---

## Table II — complexity (`table_complexity.tex`)

**Draft 2 (author meeting 2026-12-11): latency rows removed** — latency / rounds go into a separate rounds-histogram
figure. The latency-155 worst-case entry moved to a footnote sentence ("the latency of the beam is at most T = 155 BP
iterations"); NMSA-155 rows are now mean / max *effort* (BP iterations), its p99 row was dropped; the aSCED-48
latency bound (≤ 40) was dropped with the latency rows (still documented below).

### Layout
Transposed (columns = Eb/N0 2.0 … 4.5 dB + "worst" = worst case implied by the parameters). **[rev 12-18]** Rows: beam
(split frames; effort mean BP only / mean + scoring / p99 / p99.9 / max; peak decoders p99; pruned frames; S1-scored
candidates per prune, 1st prune and later prunes), NMSA-155 (mean / max effort), aSCED-48 with the **5-it. gate**
(ensemble rate, mean effort). All statistics are **over all frames** (not only split frames). CCSDS is not in the table.

### Definitions
- **Beam** = headline (Table I config, B = 256). *Split frame* = root BP-5 not converged.
- **Effort** = BP iterations summed over all paths of the frame (pruned paths included). [rev 12-18] Two mean rows:
  BP only, and + one unit per S1-scored candidate (D3; +7.9 / 6.0 / 4.4 / 2.8 / 1.1 / 0.15 % at 2.0 … 4.5 dB); p99 /
  p99.9 / max rows are BP iterations only (the incl.-scoring tails are in `table_numbers.json`, e.g. max 18,034 at
  3.0 dB).
- **[rev 12-18] Pruned fr.** = frames with ≥ 1 prune; **Cand./prune** = mean number of S1-scored candidates per prune
  at the 1st prune (≤ 256) and at later prunes (≤ 128; frame-weighted over prune steps ≥ 2).
- **Peak decoders** = max number of concurrent BP decoders in the frame (1 for frames that do not split).
- **Percentile** = smallest v with P(X ≤ v) ≥ q (as `sweeps/splitstats_collect.py`).
- **Worst case (T = 155)**: every path survives and nothing freezes; chunk k runs min(2^(k−1), 256) paths, then 128 per
  chunk: 5·(511 + 22·128) = **16,635** BP iterations, peak **256** (handoff §6.5; recomputed and asserted by
  `worst_case()`); latency 155 (footnote only). S1 scoring would add at most 2,944 = 256 + 21·128 evaluations (upper bound; no prune after the last chunk,
  `table_numbers.json`), not in the table.
- **NMSA-155**: iterations actually run; max = 155 at every SNR (non-converged frames run to the cap).
- **aSCED-48 worst case [rev 12-18]** 5 + 48·32 = **1,541** BP iterations (gate BP 5 it., BP stops there, then 48
  decoders ≤ 32 it.); latency ≤ 5 + 32 = 37 in full parallel (not in the table). (8-it. gate: 1,544 / 40.)

### Data source per cell group
| cells | source | T |
|---|---|---|
| **[rev 12-18]** every beam cell, 3.0–4.5 dB | `RESULTS/isit_revision/beam/summary.json` `points['B256@<snr>']` (jobs 617202/617203, `sweeps/isit_rev_beam_run.py`, decode_batch, stream role 5, lib 06e3651 abl build; exact per-frame counters over 1e6 / 5.2e6 / 4e7 / 3.56e8 frames; 444 / 326 / 404 / 396 FE) | 155 |
| *(pre-revision, kept in `table_II_pre_revision`)* 3.0–4.5 dB | split: `RESULTS/latency_dist` `beam_full_T155`; mean: `RESULTS/beam_cap` rows 0009–0012; p99.9 / peak: [SS] `RESULTS/split_stats/raw/H.json`; max: [SS] / [BAX] | 1000 |
| beam cells, 2.0 / 2.5 dB | `RESULTS/isit_extension/raw/0007_H_headline_*_snr2`, `0010_*_snr2.5` `result.json` (`latency_dist.hist['5']` for the split fraction, `average_beam_search_effort`, `oracle.prune_stats.scored_candidates_*`), job isit_ext 607704, 30,699 / 150,380 frames; p99.9 / max effort and peak p99 not recorded → "--" | 155 |
| NMSA-155 | `RESULTS/isit_baselines/bp155/5g_bg2_z11_snr<snr>.json` `caps.155` (`mean_iters`, `hist`), job 607672 | – |
| **[rev 12-18]** aSCED-48 5-it. gate | `RESULTS/isit_revision/gasced5/asced48_fp/snr<snr>.json` `p_gate`, `mean_effort` (job 617182; lib e756c3e; 303–358 FE) = `fig5g_asced48g5.dat` | – |
| *(superseded)* aSCED-48 8-it. gate | `RESULTS/isit_baselines/gasced/asced48_fp/snr<snr>.json` `gate8.effort` (job 607673) + 3.5 dB rerun 607775 | – |

**T = 1000 vs T = 155 (D6).** [rev 12-18: superseded — every beam cell is now a T = 155 run; paragraph kept for the
pre-revision values.] The 3.0–4.5 dB statistics came from T = 1000 runs; the 5G decoder is identical up to the
budget and no successfully decoded frame needed more than 105 iterations per path ([BC], [CAP]). In the sampled tail
runs no frame ran past latency 145 ([SS]) / 135 ([BAX]) (asserted by the script), so their effort values are exactly
those of T = 155. 2.0 / 2.5 dB are T = 155 runs.

### Values (current) [rev 12-18]
| Eb/N0 | 2.0 | 2.5 | 3.0 | 3.5 | 4.0 | 4.5 | worst |
|---|---|---|---|---|---|---|---|
| split frames | 77.7 % | 60.1 % | 39.8 % | 21.6 % | 9.2 % | 3.1 % | |
| effort mean, BP only | 908 | 360 | 116 | 29.1 | 7.88 | 3.94 | |
| effort mean, + scoring | 980 | 382 | 121 | 30.0 | 7.97 | 3.94 | |
| effort p99 / p99.9 / max | – | – | 3,039 / 5,747 / 15,350 | 325 / 3,752 / 14,059 | 14 / 950 / 14,066 | 11 / 31 / 12,135 | 16,635 |
| peak decoders p99 (all frames; p99.9 text) | – | – | 240 (256) | 32 (248) | 2 (94) | 2 (4) | 256 |
| pruned frames | – | – | 1.2 % | 0.21 % | 0.025 % | 0.0017 % | |
| S1 candidates per prune, 1st / later | – | – | 245 / 128 | 244 / 128 | 243 / 128 | 242 / 128 | 256 / 128 |
| NMSA-155 mean / max effort | 30.5 / 155 | 15.3 / 155 | 8.08 / 155 | 5.20 / 155 | 4.06 / 155 | 3.48 / 155 | 155 |
| aSCED-48 5-it. gate: ensemble rate | 78.0 % | 60.8 % | 39.9 % | 21.6 % | 9.2 % | 3.1 % | |
| aSCED-48 5-it. gate: mean effort | 1,056 | 805 | 522 | 282 | 122 | 42.4 | 1,541 |

Pre-revision row values (8-it. gate / T 1000 tails; `table_II_pre_revision`): beam mean incl. scoring 980 / 382 / 120 /
30.1 / 7.93 / 3.94; p99.9 / max 5,747 / 15,347, 3,753 / 14,703, 951 / 12,786, 31 / 12,146; aSCED-48 8-it. gate mean
665 / 368 / 162 / 56.6 / 16.8 / 5.83 (worst 1,544).

Latency values (removed from the table, kept for the rounds figure / text; exact at T = 155, `RESULTS/latency_dist/
summary.json` `beam_full_T155` and the 2.0/2.5 dB result.json `latency_dist`): mean / p99 / max = 26.3 / 75 / 120,
16.7 / 65 / 130, 10.3 / 50 / 125, 6.96 / 35 / 155, 5.62 / 10 / 140, 5.17 / 10 / 100 at 2.0 … 4.5 dB (still in
`table_numbers.json` `table_II.beam.*.lat_*`).

### Caption (in the file)
Complexity of the beam search on the 5G NR (132,66) code (W = 64, W0 = 128, T = 155), in BP iterations, over all
frames. Last column: worst case implied by the parameters. Footnotes a (scoring), b (BP only; 1e6–4e8 frames per point;
peak max 256 at every SNR; definitions of pruned frames / candidates per prune), c (5-it. gate: BP stops after 5 it.,
48 decoders ≤ 32 it. iff not converged, effort incl. the gate iterations) + "the latency of the beam is at most
T = 155 BP iterations" [rev 12-18: the T = 1000 sentence was removed].

### Main takeaway
The beam is BP on most frames and searches only where BP fails (split on 3–40 % of frames at 3.0–4.5 dB); its mean
effort (3.9–121 BP iterations incl. scoring) is **0.065–0.23× that of the 5-it.-gated aSCED-48 at 3.0–4.5 dB** (0.93 /
0.47× at 2.0 / 2.5 dB) [rev 12-18; was 0.47–0.74× vs the 8-it. gate], at the price of a rare
effort tail (p99.9 of 31–5,747 and max 12k–15k BP iterations, worst case 16,635) and a peak of 256 decoders that
99 % of the frames at ≥ 4.0 dB never approach (≤ 2 decoders).

### Key observations
- [rev 12-18] Mean effort (incl. scoring) / aSCED-48 (5-it. gate) = 0.928 / 0.474 / 0.232 / 0.106 / 0.065 / 0.093 at
  2.0 … 4.5 dB (same ratios as Fig. 2b). The beam splits on fewer frames than aSCED-48 gates (the same BP-5 test;
  77.7 vs 78.0 % … 3.05 vs 3.05 %), so the difference is the cost per searched frame: aSCED-48 always runs 48 members.
- Peak decoders: 256 is reached at every SNR, but at ≥ 4.0 dB 99 % of frames use ≤ 2 decoders; p99.9 over all frames
  256 / 248 / 94 / 4 at 3.0–4.5 dB. Only 1.2 % / 0.21 % / 0.025 % / 0.0017 % of the frames reach a prune.
- More than 0.1 % of the frames exceed aSCED-48's worst case (1,541) at 3.0–3.5 dB (p99.9 5,747 / 3,752), fewer than
  0.1 % at 4.0–4.5 dB (p99.9 950 / 31). At 3.0 dB the beam's p99 (3,039) also exceeds it.
- Observed effort max at 3.0 dB (15,350, latency ≤ 145) is close to the latency-145 bound 5·(511 + 20·128) = 15,355:
  that frame kept the full beam for 29 chunks.

### Caveats
- Effort tails / peak percentiles are **sampled** ([rev 12-18] 1e6 / 5.2e6 / 4e7 / 3.56e8 frames, T 155, exact
  per-frame counters); the maxima depend on the sample size.
- Tails exclude the scoring cost; the mean includes it.
- [rev 12-18] **Resolved:** aSCED-48 is now the realizable 5-it.-gate decoder (`sweeps/isit_gasced5_run.py`: BP stops
  at the gate; fixed lib counter, non-converged = cap), measured max = 1,541 = the stated worst case. *(Old caveat, 8-it.
  gate: BP-32 ran to completion with cap + 1 counting, measured max 1,617 > 1,544, mean slightly pessimistic.)*
- NMSA-155 uses the all-zero codeword (symmetric decoder), the beam random codewords.
- **CCSDS (optional line, not in the table).** Same decoder at T = 155 ([BC], `RESULTS/budget_cap/summary.json`):
  unlike 5G, frames without a codeword run to the budget (e.g. (128,64) 3.0 dB: 3.1e-3 of the frames;
  `RESULTS/latency_dist/tables.md` §1), which drives the CCSDS effort tails.
