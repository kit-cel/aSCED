# ISIT handoff v2: beam-search BP decoding of short LDPC codes (paper outline)

**Version 2, 2026-12-12; revision update 2026-12-18** (passages changed by the ISIT revision runs are tagged
**[rev 12-18]**; all revision numbers, sources, job ids and flags: **`revision/REVISION_RESULTS.md`**) (v1 of
2026-12-07/11 saved as `ISIT_HANDOFF_beam_search_v1.md`). For the writing/theory agent.
ISIT, 5 pages. One block per paper section: claim, numbers, figure/table, caveats, source. Curve tables, captions and
per-curve configurations live in **`figures/FIGURES.md`** (+ `figures/FIGURES_zc6.md` when present), table cells in
**`tables/TABLES.md`**; this file gives the story and the key numbers and points there. Paths are relative to the
repo worktree `/home/pj9034/aSCED/.claude/worktrees/beam_search/` (in the theory package: relative to the package).

**Superseded in v2 (do not use any more):** figure names "Fig. A/B/C" (now Fig. 1–5, §1); comparisons with
*ungated* or *BP-fail-gated* aSCED-48 (849–875 it., 1460–1510 it. per failed frame, "1.1–3.1× effort"); the BP-32
baseline; the old Table I (mixed configs bw16/tc1/H_ext) → now the same-noise ablation; the "cap B at 128" box (B =
peak, no cap, D2); v1 §9 "scored candidates missing" (exact counts exist, [CAP]); T = 1000 effort numbers on CCSDS.
**[rev 12-18] Superseded by the revision:** the 8-it. gate for aSCED-48/384 (D8 → 5-it. gate, fixed counter) and every
number derived from it; the T = 1000 5G beam points at 3.0–4.5 dB (now T = 155 runs); the (256,128) B 2048 T = 1000
curve; the old D9 wording numbers.

**Source tags** (v1 table unchanged; long technical handoff **[HO]** = `sweeps/HANDOFF_beam_search_isit.md`): [PS]
`RESULTS/prune_scores`, [FPW] `RESULTS/beam_fpw`, [QB] `RESULTS/prune_qbeam`, [BR] split rules, [TC]/[ES] stop rules,
[OPT]/[OR] prune timing/oracle, [CS1]/[CS1F] `RESULTS/ccsds_S1`, `RESULTS/ccsds_S1_followup`, [CAP] `RESULTS/beam_cap`,
[BC] `RESULTS/budget_cap`, [SS] `RESULTS/split_stats`, [BAX] `RESULTS/beam_asced_cross`, [TU] `RESULTS/trig_union`,
[BPD] `RESULTS/bp_detected`, [OSD] `RESULTS/osd4_5g`, [P64] `RESULTS/peak64`, [FT] `RESULTS/finetune_chunk`,
[R5G] `RESULTS/rates_5g`, [BSel] `RESULTS/bethe_select`, [ECPS]/[REL]/[ECG] EC studies (HO §4.6, §8.17), [RPT]
`docs/prune_criteria_report/`. **New in v2:** [ABL] `RESULTS/isit_ablation` (job 607703 + genie rows 0023/0024, job
609032), [BASE] `RESULTS/isit_baselines` (bp155 job 607672; gasced 607673/607775; gasced384), [EXT]
`RESULTS/isit_extension` (job 607704), [RND] `RESULTS/isit_rounds` (job 609099), [ZC6] `RESULTS/isit_zc6` (jobs
609034/609133), [O256] `RESULTS/isit_osd256`, [LAT] `RESULTS/latency_dist`, [CC] `RESULTS/ccsds_combo` (EC on CCSDS),
[FIG] = `docs/isit/figures/FIGURES.md` + `data/*.dat`, [TAB] = `docs/isit/tables/TABLES.md` + `table_numbers.json`.
**[rev 12-18]** [REV] = `RESULTS/isit_revision/` (beam jobs 617202/617203; aSCED 5-it. gate 617182 / 617183 / 617756;
[rev 12-19] aSCED 8-it. gate, fixed counter 617765; CCSDS 617177 / 617178; root count 617184) and `revision/REVISION_RESULTS.md`; [RC] = `tables/ROOT_CONV.md`.
Ratios FER_a/FER_b at equal Eb/N0; ≥ 300 FE per beam point, one σ on a ratio ≈ 8%; |ratio − 1| < ~0.15 = tie.

---

## 0. Decisions (author)

| # | Decision (date) |
|---|---|
| D1 | **Headline beam**: S1 prune score (`bethe_msg + 2·pm_ch`) at every prune, plain H, W = 64 kept paths, first-prune width W0 = 128, split `max_unsat`, prune **after** the children's BP chunk, I = 5 NMSA it./round, stop esD5K5, budget T = 155 (12-07; T from D6). |
| D2 | **B = peak number of concurrent BP decoders**, no hard cap. Headline W0 128 → **B = 256**; W0 64 → B 128; W = W0 = 32 → B 64 (hardware variant, one curve). (12-07/12-09) |
| D3 | Effort = BP iterations summed over all paths; "+ scoring" adds 1 unit per S1-scored candidate (≈ one BP iteration: Bethe terms over all edges + clamp PM). Dashed = BP only, solid = incl. scoring. No timing results. |
| D4 | AED / CCSDS literature curves come from the author (now in `figures/external_src/`, plotted). |
| D5 | ~5 pages; figure set → D10. |
| D6 | **T = 155** per path (31 chunks, ≤ 30 split rounds). 0 budget-caused FE on 5G (even at T = 105) and CCSDS; FER ratios vs T = 1000 0.91–1.15 → T = 1000 FER numbers stay valid; CCSDS effort only from T = 155 rows. Worst case 16,635 BP it., latency 155 [BC]. (12-09) **[rev 12-18]** Every plotted 5G beam point is now a T = 155 run or a T = 1000 run with 0 frames past latency 155 (bit-identical). T = 105 ≡ T = 155 on the headline, paired: 444 / 444 FE (1e6 fr, 3.0 dB) and 404 / 404 (4e7 fr, 4.0 dB), 0 discordant [REV]. |
| D7 | Prune-before-BP (ablation v03) is **not** a Table I row; text only (§8). (12-10) |
| D8 | **[rev 12-18] References are BP-gated with the 5-iteration gate** (= the beam's root): initial BP runs ≤ 5 it. and **stops at the gate**; converged → BP's codeword, else the ensemble (members/caps unchanged) decodes. Effort = BP it. performed (≤ 5) + member it. (each ≤ 32), fixed lib counter (non-converged = cap). FER and effort from the same run. **BP baseline = NMSA-155** (= the beam's per-path budget T). (12-10/12-12; gate changed 12-17) *Old: 8-it. gate, BP-32 run to the end, cap + 1 counter.* |
| D9 | **[rev 12-19] AGREED wording (author, 12-19), use as is, no numbers in the sentence (Fig. 2 carries them):** "The gate length trades effort against undetected errors: a longer gate sends fewer frames to the stronger decoder, but accepts more BP convergences to wrong codewords, especially at high SNR. With the same 5-iteration gate, the beam achieves a lower FER than aSCED-384 down to about $10^{-4}$, at a small fraction of its effort; at higher SNR, aSCED-384 is better, at roughly two orders of magnitude more effort." Supporting numbers (not for the sentence): `revision/REVISION_RESULTS.md` "Gate length: effort vs undetected errors". Background: Old: "beats aSCED-384 by about 2× at low SNR and stays within 1.3× of it at high SNR, at 6–18% of its effort" — **no longer supported**. Final data (5-it. gate, ≥ 200 FE): FER ratio B 256 / aSCED-384 **0.46 / 0.42 / 0.42 / 0.70 / 1.40 / 2.09** at 2.0–4.5 dB; effort ratio **0.104 / 0.052 / 0.025 / 0.0115 / 0.0071 / 0.0106**; horizontal gain **+0.23 / +0.10 / −0.07 dB** at FER 1e-3 / 1e-4 / 1e-5 (crossover near 1e-5). The 5-it. gate makes aSCED-384 stronger at high SNR than the old 8-it. points (0.63 / 1.20 / 1.39).  vs aSCED-48 (5-it. gate, final): **0.12–0.42× FER** (0.217 / 0.146 / 0.124 / 0.131 / 0.216 / 0.424 at 2.0–4.5 dB) at **0.065–0.23× its effort at ≥ 3 dB** (0.93 / 0.47 at 2.0 / 2.5 dB); **+0.53 / +0.46 / +0.27 dB** at FER 1e-3 / 1e-4 / 1e-5. (12-12; numbers 12-18) |
| D10 | **Figure/table set** (§1): Fig. 1 pruning (a FER vs B per score, b error classes per score incl. same-noise genie bar); Fig. 2 5G FER + effort (union curve dotted = journal candidate); Fig. 3a CCSDS (128,64), Fig. 3b CCSDS (256,128) (separate plots, NA only, x 2.0–4.0 dB for 256, OSD-4 2.0–3.5 dB, EC (S1) curve = option A, job `isit_ec256` done 12-14); Fig. 4 rounds histogram (2.80 dB, FER ≈ 1e-3); Fig. 5 Z_c = 6 scatter (TCOM Fig. 5 style, B = 32…1024, TCOM data kept, n180 typo row removed); Table I same-noise ablation; Table II complexity (no latency rows). (12-11/12-12) |
| D11 | OSD-4 at 4.0 dB on CCSDS (256,128): skipped. OSD-3 is not used anywhere (the beam beats it from 2.5 dB). (12-12) |
| D12 | **Journal / future work** (not ISIT results): beam + aSCED-48 union; J1 long gate + D check on BP's codeword; J2 BP/beam + OSD-0/1; J3 clamp-LLR sweep; T13 push the width; T14 FER vs max work; T11 rate-aware stop (Z_c 6 n78, R 0.77, is stop-rule limited); T7 later-prune score. (12-12) |

> **Page-budget flag (for the author, not decided).** 6 figure files (Fig. 1 two panels, Fig. 2 two panels, Fig. 3a,
> 3b, 4, 5 with optional n276 panel) + 2 tables very likely exceed 5 ISIT pages. Candidates: (i) Fig. 1b and Table I
> score rows show the same same-noise runs (v04–v08) → keep one (e.g. drop the score rows from Table I, keep AUC in
> the text); (ii) Fig. 4 rounds vs Table II: the split-fraction row + one sentence ("52% stop after root BP, 0.27%
> reach the peak") can replace the figure, or Table II's tail rows move into the Fig. 4 caption; (iii) Fig. 5 Z_c 6
> scatter → journal, or keep n180 only (drop the n276 panel, its TCOM data is untraceable, §6.5); (iv) Fig. 3a+3b as
> one two-panel figure*, or (128,64) → one sentence; (v) Fig. 2 effort panel → Table II mean row.

---

## 1. Section → claim → figure/table map

| Paper section | Main claim | Figure / table | Sources |
|---|---|---|---|
| I Introduction | BP errors are mostly detected non-convergence; ensembles are predesigned and costly; beam = adaptive ensemble | – (Intro table optional) | [BPD], [BASE] |
| II Preliminaries | codes, channel, NMSA, FER, effort, B, D(x) | – | HO §2–3 |
| III Decoder | Alg. 1; split max_unsat; prune S1 after the chunk (SCL link); stop esD5K5; T; vs AED/aSCED; EC remark | Alg. 1 | [BR], [PS], [ES], [BC] |
| IV-A Rules | every rule matters; split rule largest, prune score next, stop rule limits high SNR | **Table I** | [ABL], [TAB] |
| IV-B Pruning | pruning quality, not width, limits the beam; S1 ≈ 4–8× fewer decoders than #unsat | **Fig. 1a, 1b** | [FPW], [PS], [QB], [ABL], [FIG] |
| IV-C 5G | [rev 12-18] 0.12–0.42× aSCED-48 FER (+0.27…0.53 dB) at 0.07–0.23× effort (≥ 3 dB); ~2× better than aSCED-384 at low SNR, 1.4 / 2.1× worse at 4.0 / 4.5 dB, at 0.7–10% of its effort; 1.6–3.4× OSD-4 | **Fig. 2** | [REV], [EXT], [OSD], [FIG] |
| IV-D CCSDS | no retuning; 3–350× below NMSA-155, 2–28× below aSCED-31; far from ML on (128,64) | **Fig. 3a, 3b** | [BC], [CS1F], [O256], [FIG] |
| IV-E Complexity | BP is the gate; most frames 0–1 rounds; peak 256 rare; rare heavy tail; worst case 16,635 | **Table II**, **Fig. 4** | [CAP], [SS], [RND], [LAT], [TAB] |
| IV-F Width scaling | beam width vs required SNR in the TCOM Z_c 6 scatter | **Fig. 5** | [ZC6] |
| V Conclusion | §7 | – | – |

---

## 2. Introduction (Section I)

**(i) Beam search for qLDPC.** Ye, Wecker, Delfosse, arXiv:2512.07057 / PRX Quantum 7, 033002 (2026): BP + branching
on a VN + keep the best paths, against BP non-convergence from degeneracy. Their score (iteration-averaged Σ|LLR| over
unclamped VNs, App. B Alg. 3) = our `qbeam` comparison; their decoder **as-is** (min |Σ LLR| split, qbeam prune, first
codeword, hard clamp, W = W0 = 128, peak 256) is **2.6–7.6× worse** than our beam at the same peak 256 on 5G
(2.6 / 3.5 / 5.1 / 5.6 / 6.8 / 7.6 at 2.0–4.5 dB) [EXT rows 0001–0006, FIG Fig. 2]. Literature beyond this: T9.

**(ii) Classical FEC: BP errors are mostly detected non-convergence** [BPD] `RESULTS/bp_detected/` (plain NMSA-0.75
flooding, caps 32 and 1000 on the same noise, ≥ 200 detected FE per point except where noted):

| Code (n_tx) | Eb/N0 points | undetected share, cap 32 | cap 1000 (ML-type / undetected) |
|---|---|---|---|
| 5G BG2 Z11 (132) | 3 / 4 / 5 dB | 0.7 / 1.4 / 1.5% | 2.0% (11/37) / 5.8% (1/14) / 6.1% (0/13) |
| 5G BG2 Z32 (512) | 2.25 / 2.75 / 3.25 | 0.3 / 1.4 / 5.6% | 1.4% / 6.4% (7/14) / 9.1% (10/20) |
| 5G BG2 Z64 (1024) | 1.8 / 2.2 / 2.6 | 0 / 0.5 / 1.0% | 0 / 0.5 / 1.0% |
| 5G BG2 Z104 (2080) | 1.55 / 1.85 / 2.1 | 0 / 0 / 2.0% | 0 / 4.3% (7/9) / 10.7% (18/24) |
| CCSDS (128,64), (256,128) | 3 points each | 0 | 0 (95% upper bounds 0.1–5%) |
| 5G BG1 Z96 (4224) | 1.5 / 1.7 / 1.85 | 0 | 0 / 0.9% / 0 — 1.7/1.85 dB < 200 FE (wall limit): do not quote |

Verdict: ≥ 89% of BP frame errors are detected at every point (n = 128 … 4224); "rarely undetected" is code-dependent
(CCSDS none; 5G BG2 up to ~6% at n = 132, ~11% at n = 2080, cap 1000). Phrase: "the vast majority of BP failures are
detected non-convergence" (cite MacKay T-IT 1999; Richardson Allerton 2003). At n = 132 the undetected errors at high
SNR are mostly **not** ML (0/13 at 5 dB): BP converged to a wrong, less likely codeword; every BP-gated decoder (beam,
EC, aSCED) accepts these (journal item J1). A short gate lets few of them through: BP converges to a wrong word within
8 it. in 1.5e-6 of the frames at 4.0 dB vs 1.0e-5 within 32 it. [BASE gasced, FIG gate section]; the beam's 5-it. root
BP: 7.8e-8 at 4.0 dB [BAX]. **[rev 12-18]** With the 5-it. gate the aSCED-48 runs had 0 BP-converged-wrong frame errors
at every SNR [REV]; BP-5 at 5.0 dB: P(wrong | converged) = 4 / 1,488,394,419 = 2.7e-9 (95% CI [7.3e-10, 6.9e-9]; job
617184) [RC]. The beam does **not** D-test a converged root codeword (lib `Beam_Search_Decoder.cpp` ≈ l. 1744).

**(iii) Ensemble decoding (AED, aSCED)** fixes non-convergence with many predesigned decoders: (a) the ensemble ignores
the decoder state for the received word, (b) it is costly even behind the [rev 12-18] **5-it. gate**: aSCED-48 1056 /
805 / 522 / 282 / 122 / 42.4 BP it./frame at 2.0–4.5 dB (ensemble on 78 / 61 / 40 / 22 / 9.2 / 3.1% of frames),
aSCED-384 9406 / 7328 / 4818 at 2.0 / 2.5 / 3.0 dB (pilot 2624 / 1122 / 374 at 3.5–4.5 dB) [REV, FIG `fig5g_asced*g5.dat`,
TAB Table II]. *(8-it. gate, superseded: aSCED-48 665 … 5.83, aSCED-384 5593 … 25.1.)*

**(iv) Beam search = adaptive ensemble.** Runs only the 5-it. root BP on most frames (split on 77.7 / 60.1 / 39.8 /
21.6 / 9.2 / 3.1% of frames at 2.0–4.5 dB [TAB Table II, REV, EXT]); otherwise the BP state chooses the split VN
(most unsatisfied checks) and ranks the branches (Bethe free energy + clamp path metric). Mean effort incl. scoring
[rev 12-18] 980 / 382 / 121 / 30.0 / 7.97 / 3.94 vs NMSA-155 30.5 / 15.3 / 8.08 / 5.20 / 4.06 / 3.48 [TAB]. Be explicit: a split
frame is expensive (rare tail, Table II); the beam wins on average because it is BP on most frames and its search is
targeted.

**(v) Three questions:** where to split, how to prune, when to stop.

---

## 3. Preliminaries (Section II) — unchanged from v1 except T and the baseline

- **Codes.** 5G NR BG2, Z_c = 11: H 88 × 154, VNs 0–21 = punctured state VNs, k = 66, n_tx = 132, R = 1/2 (plain H;
  H_ext with 22 degree-1 IR VNs = ablation only). CCSDS (128,64), (256,128), plain H. Z_c = 6 codes (Fig. 5) = TCOM
  construction, k = 60, n = 78 / 180 / 276, 12 punctured VNs [ZC6 README].
- **Channel.** BPSK/AWGN, random codewords, σ² = 1/(2R·Eb/N0); L_ch,i = L_c·y_i, **L_c = 4R·Eb/N0** (linear). Punctured
  VNs: L_ch = ±1e-10. (NMSA-155 and OSD runs use the all-zero codeword; symmetric decoders.)
- **BP.** NMSA (min-sum, normalisation 0.75), flooding, syndrome stop — everywhere (beam, EC, aSCED, NMSA-155). Clamp =
  prior of the split VN replaced by ±30 (not a hard clamp under min-sum).
- **FER.** Error if any of the decoder's n positions (incl. punctured) is wrong (upper-bounds info-bit FER).
- **Effort** = BP iterations summed over all paths that ran in the frame (pruned included), averaged over frames;
  same definition for EC/aSCED (sum over members; aSCED counts a non-converged member as 33, < 3% difference) [FIG].
  "+ scoring" per D3. **Latency** = Σ chunk lengths; ≤ T = 155 (only a footnote now).
- **B** = peak concurrent BP decoders (D2); **W** = kept paths after a prune; W0 = first-prune limit (B = 2·W0).
- **Channel discrepancy** D(x) = Σ_{i: x_i ≠ sign L_ch,i} |L_ch,i|; output = min-D codeword among those found.

---

## 4. Beam search decoder (Section III)

**Algorithm 1** = HO §2 pseudocode (verified against lib `Beam_Search_Decoder.cpp`). Root: 5 NMSA it.; converged →
output (no split). Round r: every live path splits on one VN (two children, ±30 priors) → each child runs I = 5
warm-started it. → converged paths freeze (D computed) → stop test → if |P| > (first prune ? W0 : W) score all
candidates with S1 and keep the W best. Output min-D frozen codeword; no codeword by T → best active path (detected).
Decoders per round: ≤ 2^t up to t = 8 (first prune, peak 256 → W = 64), then 128 per round [RND, verified from the lib].

**4.1 SCL link.** S1's channel term `pm_ch` = Σ_{j ∈ clamps} ln(1 + exp(−(1−2u_j)·L_ch,j)) is the SCL path metric
restricted to the clamped bits with the channel LLR. The **plain SCL path metric with the posterior LLR at split time
(`pm_tot`) fails** as a prune score: AUC 0.487 (below chance), FER 2.00 / 1.82× the headline — the worst score [TAB
Table I], because split VNs are the least reliable (L_j ≈ 0 → PM ≈ ln 2 per clamp).

**4.2 Where to split.** `max_unsat`: VN in the most unsatisfied checks (ties → smaller |L_tot|, then index); all VNs
incl. punctured state VNs eligible. QEC-style min|L| costs 3.20 / 2.39× FER at 1.26 / 1.08× effort; **Ye et al.'s rule
(min|Σ_t L(t)|) tested in our decoder costs 2.63 / 1.92× at 1.18 / 1.06× effort** (Table I, v12).
State VNs: **53.5% of all split operations at 3.0 dB, 44.8% at 4.0 dB** fall on the 22 punctured state VNs (14.3% of
the VNs; counter `split_counts_by_vn_type`, ablation v00, T 155); on the transmitted path only 38.7 / 23.9%; min|L|
puts 17.9 / 14.4% there. Forbidding them: **1.17 ± 0.08 / 1.17 ± 0.09×** FER at 1.05 / 1.02× effort [ABL v02, TAB]
(v1's 1.3–1.8× was the old bw16 config: superseded). Mechanism: punctured VN has L_ch ≈ 0 → its two children tie on
any channel score; for `pm_ch` a punctured clamp costs exactly ln 2. IR VNs (H_ext): neutral under the final rules
(H/H_ext 0.89–1.23) → plain H [BR]. Sentence: "about half of all splits (53% at 3.0 dB, 45% at 4.0 dB) fall on the 22
punctured state VNs (14% of the VNs), and forbidding them costs 1.17× FER."

**4.3 How to prune.** After the children's BP chunk; **S1 = B_Bethe + 2·PM_ch**, B_Bethe = −log Z_Bethe from the
messages (priors incl. clamps). Rationale: the ±30 clamp prior absorbs the clamped bits' channel likelihood into the
Bethe factors, so −log P(y, x_J = u_J) ≈ B_Bethe + PM_ch; the free conditional-logit fit gives the weight 1.9, 2 is
used — one fitted scalar, no other training [PS `offline_pooled.json`]. Weight fitted on 5G dumps at 3.0–4.0 dB,
reused unchanged on CCSDS and Z_c 6. Cost ≈ 1 BP it. per candidate per prune (D3; +7.9 … +0.15% effort on 5G).

**4.4 When to stop (esD5K5).** Accept the first frozen codeword with D ≤ 5·L_c (Σ_flipped |y_i| ≤ 5 in BPSK units,
SNR-free); else stop K = 5 rounds after the first freeze (or 64 distinct codewords, never binding); output min D. AUC of
D/L_c for "first codeword wrong" 0.983–0.991 [ES]. Stop at the first codeword: 2.94 / 4.59× FER; 8 codewords: 0.91
(n.s.) / 0.68× FER at 26 / 82× effort (Table I) → the stop rule limits the high-SNR end. Threshold tuned at R = 1/2:
too loose at R 2/3 (~70% of errors) and R 0.77 (Z_c 6 n78) → T11.

**4.5 Budget.** T = 155 per path (D6): worst case latency 155, ≤ 30 split rounds, 5·(511 + 22·128) = 16,635 BP it.,
peak 256; 0 budget-caused FE on 5G and CCSDS [BC].

**4.6 Discussion vs AED / aSCED.** Adaptive vs predesigned ensemble: the beam's "members" (clamp patterns) are
generated from the current BP state and pruned by a likelihood score. Numbers in §6.2 (D9).

**Remark (EC = Ziv's explore-then-complete).** EC explores 2^8 unpruned branches and completes each leaf by BP-guided
decimation. One remark here + one results sentence (§8.1). No EC curve in Fig. 2; EC (S1) curve in Fig. 3b (done 12-14).

---

## 5. Table I — same-noise rule ablation (Section IV-A) — `tables/table_rules.tex`

Leave-one-out ablation of the headline (W 64, W0 128, B 256, T 155), same seed per Eb/N0 for all rows, 3.0 and 4.0 dB,
≥ 300 FE per cell [ABL job 607703; all cells, AUC and caption in **TAB Table I**]. Rows: headline (abs. FER 5.00e-4 /
9.58e-6, effort 121 / 7.93 incl. scoring, AUC 0.890), split min|L|, split Ye et al. (v12, job 610093), state VNs excluded, scores #unsat / qbeam /
channel LLR / SCL PM / Bethe only, stops tc1 / tc8. Key ratios (FER × headline, 3.0 / 4.0 dB):
- split min|L| 3.20 / 2.39 (1.26 / 1.08× effort); split Ye et al. min|Σ_t L| 2.63 / 1.92 (1.18 / 1.06×); state VNs excluded 1.17 / 1.17 (grey at 4.0 dB);
- scores at equal effort (0.96–1.00 [rev 12-18]: scoring units only for S1 / Bethe-only): Bethe only 1.21 / 1.24, #unsat 1.55 / 1.55, qbeam 1.64 / 1.64, channel LLR
  1.95 / 1.62, SCL PM 2.00 / 1.82; at 3.0 dB the FER order equals the AUC order (0.890 > 0.810 > 0.718 ≈ 0.716 >
  0.559 > 0.487);
- stop tc1 2.94 / 4.59 (0.14 / 0.59× effort); tc8 0.91 (n.s.) / 0.68 (26 / 82× effort).
- **[rev 12-18] paired re-runs** (footnote of Table I, TAB): state VNs excluded 4.0 dB 1.14 [1.03, 1.25] (McNemar p =
  0.007; unpaired cell grey); tc8 3.0 dB 0.89 [0.87, 0.93] (p = 3e-8; unpaired cell grey) at 26× effort. Effort ratios
  of qbeam / channel LLR / SCL PM: 0.96 / 0.99, 0.99 / 0.99, 0.97 / 0.99 (no scoring units).
Takeaway: every rule matters; split rule largest, prune score next (all at equal effort), the stop rule limits the
high-SNR end. **AUC column = first prune of a W0 = 128 decoder (key F128)**; v1's §6.2 AUC table used W0 = 64 (F64):
if both are printed, label them. ±1σ unpaired (conservative). Prune timing (v03) and 8-it. gate are not rows (§8).
Caveat: ablation headline 5.00e-4 (T 155, fresh seed) vs Fig. 2 headline 4.44e-4 ([rev 12-18] T 155 revision run,
444 FE / 1e6) = 1.13 ≈ 1.8σ: noise.

---

## 6. Numerical results (Section IV) — one block per figure

**Setup sentence [rev 12-18].** NMSA-0.75 flooding, I = 5 it./round, T = 155 (D6; all plotted beam points are T = 155
runs or bit-identical to one), ≥ 300 FE per beam point, random codewords. References gated with the 5-it. gate, BP
stopping at the gate (D8).

### 6.1 Fig. 1 — pruning (`fig_pruning.tex`; FIG "Fig. 1")
**Claim.** Pruning quality, not width, limits the beam: with S1 the same FER needs **4–8× fewer concurrent decoders**
than with #unsat, and B = 256 matches the old B = 2048 beam; S1 cuts pruning losses 2–3× vs every other score, so its
remaining errors are mostly ML-type or stop-rule errors.
**(a) FER vs B per score, 3.0 / 4.0 dB** ([FPW], [QB], [PS], [REV]): [rev 12-18] S1 B 32 / 64 / 256 are T = 155 runs:
S1 B 64 = 7.10e-4 ≈ #unsat B 256 (7.02e-4); S1 B 128 = 4.89e-4 ≈ #unsat B 1024 (4.84e-4); 4.0 dB S1 B 128 = #unsat B
512 (1.12e-5). S1 B 256 / #unsat B 2048 = 1.04 / 1.23 (was 1.05 / 1.15). At equal B 128: S1 / #unsat 0.53 / 0.63; qbeam / #unsat 0.94 / 1.08 (tie). Genie (keeps the transmitted
path at every prune): B 128 3.09e-4 / 7.78e-6 [PS 0029–32]; **B 256 2.99e-4 (444 FE) / 7.91e-6 (311 FE)** [ABL rows
0023/0024, job 609032, done] = 0.60 / 0.83× S1 (ablation, same seed). Lines: OSD-4 2.25e-4 / 2.96e-6, aSCED-48
[rev 12-18] (5-it. gate) 3.57e-3 / 4.68e-5 (8-it.: 3.50e-3 / 4.38e-5).
**(b) error classes at 3.0 dB, B 256, same noise** ([ABL] v00, v04–v08, v11; `data/fig1b_decomp.dat`): FER (FE)
#unsat 7.74e-4 (435), channel LLR 9.75e-4 (427), SCL PM 1.00e-3 (437), qbeam 8.22e-4 (449), Bethe 6.03e-4 (427), S1
5.00e-4 (420), genie 2.99e-4 (444). S1 = 2.3 pruned + 0.7 stop rule + 2.0 ML-type (×1e-4); ML-type ≈ OSD-4 (2.25e-4).
Genie: 0 pruned, stop rule 149 FE (1.0e-4), ML-type 295 FE (2.0e-4). At 4.0 dB the genie's errors are mostly stop-rule
(189 of 311) [ABL 0024 `outcome_counts`] — consistent with Table I tc8 (stop rule limits high SNR).
Meeting point (Henry): genie errors = ML-type + stop-rule; S1–OSD-4 gap ≈ S1's pruned + stop-rule parts.
**Caveats.** First/later split of PRUNED in (b) is approximate (no per-frame traces; S1 first ∈ [128, 148]). S1 at B
32/64 uses W = W0; other S1 points W = 64. The plain-SCL/AUC numbers of v1 §6.2 (F64 table, lost-paths counts 559 …
59) remain valid as text/backup [PS tables.md, QB `offline_new.json`]; later prunes: S1 cuts first-prune losses 4× and
later-prune losses 9× vs #unsat (W0 64, 3.0 dB) [PS, QB].

### 6.2 Fig. 2 — 5G (132,66): FER + effort (`fig_5g.tex`; FIG "Fig. 2")
Curves: NMSA-155, AED-11 (author), aSCED-48 and aSCED-384 ([rev 12-18] 5-it. gate; [rev 12-19] aSCED-384 complete,
no squares), Ye et al. as-is, Beam B 64, **Beam B 256**,
Beam₂₅₆ + aSCED-48 union (dotted, journal candidate), OSD-4 (own, 2.0–4.5 dB, job 594005; [rev 12-18] literature points dropped). Curve table: FIG.
**Claim (D9) [rev 12-19: aSCED-384 sentence = the AGREED wording in §0 D9].** Beam B 256 is **0.12–0.42× the FER of 5-it.-gated aSCED-48** (0.217 / 0.146 / 0.124 /
0.131 / 0.216 / 0.424 at 2.0–4.5 dB) at **0.065–0.23× its effort** at ≥ 3 dB (0.232 / 0.106 / 0.065 / 0.093; 0.928 /
0.474 at 2.0 / 2.5); horizontal gain **+0.53 / +0.46 / +0.27 dB** at FER 1e-3 / 1e-4 / 1e-5. vs aSCED-384 [rev 12-19, final]: FER
0.46 / 0.42 / 0.42 / 0.70 / 1.40 / 2.09 at 2.0–4.5 dB (5-it. gate) at 0.104 / 0.052 / 0.025 / 0.0115 / 0.0071 / 0.0106×
its effort; +0.23 / +0.10 / −0.07 dB at 1e-3 / 1e-4 / 1e-5 — see D9. Within 0.15 /
0.18 / 0.27 dB of OSD-4 at FER 1e-3 / 1e-4 / 1e-5 (B 256 / OSD-4 = 1.59 / 1.66 / 1.98 / 2.20 / 3.42 / 3.11), +0.46 /
+0.50 / +0.45 dB vs Ye et al., +0.91 / +0.86 / +0.76 dB vs AED-11, +0.95 / +0.94 / +0.86 dB vs NMSA-155 (FER ratio
0.106 … 0.022) [FIG key observations, `revision/REVISION_TABLES.md`].
Eb/N0 at FER 1e-4: union 3.29, B 256 3.38, B 64 3.49, aSCED-48 3.84, Ye 3.88, AED-11 4.24, NMSA-155 4.32, OSD-4 3.20.
Beam B 256 FER 1.41e-2 / 2.86e-3 / 4.44e-4 / 6.27e-5 / 1.01e-5 / 1.11e-6 at 2.0–4.5 dB [EXT 0007/0010; REV B256,
T 155, 326–444 FE]. B 64 (W = W0 = 32): 1.30–1.60× the B 256 FER; vs aSCED-384 0.61 / 0.62 / 0.67 (2.0 / 2.5 / 3.0 dB) at 0.06 /
0.03 / 0.02× effort; +0.41 / +0.35 / +0.19 dB vs aSCED-48. Scoring overhead (solid vs dashed): 7.9 / 6.0 / 4.4 / 2.8 / 1.1 /
0.15% [REV, EXT].
**Union (journal candidate, D12) [rev 12-18]:** aSCED-48 also decodes iff the beam spent > 200 BP it. (X fixed a
priori); paired vs its own beam on identical frames 0.766 / 0.638 / 0.568 / 0.570 at 3.0–4.5 dB (rescued 104 / 204 /
308 / 247, new errors 0 / 1 / 1 / 0) at 1.63 / 1.65 / 1.40 / 1.08× the B 256 effort (incl. scoring, fixed aSCED
counter); +0.05 / +0.09 / +0.15 dB over B 256 at 1e-3 / 1e-4 / 1e-5; helps little below 3 dB (0.96 / 0.87 at 2.0 /
2.5, old counter) [REV, EXT trig_union]; union / OSD-4 1.35 … 1.82. ML-certain union errors at 4.5 dB 3.4e-7 ≈ OSD-4's
ML lower bound 3.47e-7 (old [TU] run).
**Caveats.** Gain over aSCED shrinks with SNR (stop rule, Table I tc8; 4.5 dB: SURVIVED_NOT_FOUND 183 of 300 FE [PS]).
Gated references inherit BP's undetected errors (beam: BP-5's, rarer; [rev 12-18] 0 such FE in the 5-it.-gated
aSCED-48 runs). External curves (AED-11) have unknown FE counts. [rev 12-18] aSCED effort is now the
realizable 5-it.-gate decoder with the fixed counter; **flagged:** union 2.0 / 2.5 dB (old aSCED counter, BP only).
[rev 12-19] 8-it.-gate references re-run with the fixed counter (job 617765, not plotted): FER agrees with the old
8-it. runs (|z| ≤ 1.93); effort aSCED-48 634 … 5.75, aSCED-384 5455 … 24.4 (2.0–4.5 dB; `revision/REVISION_TABLES.md`).

### 6.3 Fig. 3a / 3b — CCSDS codes (`fig_ccsds128.tex`, `fig_ccsds256.tex`; FIG "Fig. 3")
[rev 12-22] Both plots now also show **"Beam, B = 256, retuned"** (per-code parameters, §6.3').
Beam = headline (S1 with 5G weights, W 64, W0 128 → B 256, T 155) [BC; rev 12-18: (128,64) 2.0 dB added, REV]; (256,128)
also B 2048 (W0 1024, [rev 12-18] **T 155**, job 617177; 2.0 dB not simulated: curve 2.5–4.0 dB) and EC (S1) [EC1, REV];
NA only (no meta-converse).
**Claim.** Without retuning, the beam lowers the FER **9–350× vs NMSA-155 on (128,64)** and **3–50× on (256,128)**,
beats **aSCED-31 2–28×** (0.51 / 0.33 / 0.22 / 0.10 / 0.036 at 2.0–4.0 dB) and AED-32 2.3–50× on (256,128) and AED-16
7–250× on (128,64); on (128,64) it stays **14–55× above ML** (0.71 dB at FER 1e-4) → far from ML [FIG].
- (128,64): Eb/N0 at 1e-4: beam 3.76, ML 3.05, NA 2.92, AED-16 4.59, NMSA-155 4.63 dB; [rev 12-18] gains at 1e-3 / 1e-4:
  +0.87 / +0.87 dB vs NMSA-155, +0.80 / +0.82 dB vs AED-16; −0.74 / −0.71 / −0.68 dB to ML (1e-3 / 1e-4 / 1e-5). 2.0 dB
  [rev 12-18]: beam 7.06e-2 (325 FE) vs NMSA-155 0.314 (0.22×), effort 2465 (2811 incl. scoring) vs 56.6. Effort (incl.
  scoring) 1048 / 304 / 66 / 10.7 / 2.6 / 1.6 at 2.5–5.0 dB vs NMSA-155 30 / 13.6 / 5.6 / 2.8 / 2.0 / 1.6.
- (256,128): Eb/N0 at 1e-4: B 256 3.40, B 2048 3.30 [rev 12-18: T 155; T 1000 3.31], aSCED-31 3.76, AED-32 3.85,
  NMSA-155 3.87, EC 3.24, NA 2.26 dB. [rev 12-18] Gains at 1e-3 / 1e-4: B 256 vs aSCED-31 +0.33 / +0.36, vs AED-32 +0.42 /
  +0.45, vs NMSA-155 +0.47 / +0.47; B 2048 vs aSCED-31 +0.41 / +0.46; EC ahead of B 256 by 0.16 / 0.16 / 0.15 dB and of
  B 2048 by 0.08 / 0.06 / 0.05 dB (1e-3 / 1e-4 / 1e-5). B 2048 (T 155) FER 1.10e-2 / 8.02e-4 / 2.54e-5 / 3.45e-7 at
  2.5–4.0 dB (444 / 431 / 335 / 300 FE), effort incl. scoring 2040 / 342 / 36.7 / 4.71 (2.3 / 2.0 / 1.6 / 1.1× B 256). **OSD-4 (not
  ML here) 1.92e-2 / 3.88e-3 / 5.25e-4 / 4.68e-5 at 2.0–3.5 dB; beam B 256 / OSD-4 = 4.9 / 3.9 / 2.45 / 1.14** [O256;
  3.5 dB done since FIGURES draft 5]. Effort B 256 (incl. scoring) 3404 / 930 / 174 / 23.5 / 4.2 at 2.0–4.0 dB.
- Text: S1 vs the old #unsat score at equal W0 128: 2.3–6× lower FER on (128,64), 1.3–1.9× on (256,128); on (128,64)
  B 256 matches the old B 2048 beam (A/C 0.78–0.92), on (256,128) it needs B 2048 (B 2048 / old B 2048 0.76–0.87) [CS1,
  CS1F, v1 §6.3 tables]. Transferable claim: "S1 reduces the first-prune width needed", not "a small W0 suffices".
  Effort at the same budget: 0.40–0.50× the old B-2048 beam on (128,64) at 3–4 dB [BC; old-beam effort estimated from
  its round histogram]. vs gated aSCED-31 on (256,128): 4.1 / 2.5 / 1.4 / 0.93× its effort with the 8-it. gate (2.5–4.0
  dB) [BC, HO §6 CCSDS table].
- Why (256,128) needs a larger width: S1's ranking at **later** prunes (57–78% of S1's errors; AUC 0.79–0.83 vs 0.86–0.90
  at the first prune) [CS1F] → T7. Every (256,128) beam error at T 155 is "no codeword found" (420/420 … 302/302),
  (128,64) mostly (1287 of 1598 FE at 3 dB) [SS, CC] → motivates a completion phase (EC, §8.1).
- **EC (S1) curve (option A, job `isit_ec256`, done 12-14)** [EC1 = `RESULTS/isit_ec256/README.md`]: EC with max_unsat
  split + S1-pruned exploration (R10, W 128, ≤ 256 leaves) + decimation completion, output min-D codeword; MSA, gate 8.
  FER 5.79e-2 / 7.70e-3 / 5.17e-4 / 1.63e-5 / **1.86e-7** at 2.0 / 2.5 / 3.0 / 3.5 / 4.0 dB (415 / 464 / 434 / 315 / **300**
  FE; [rev 12-18] 4.0 dB pooled with top-up job 617178: 300 FE / 1.616e9 frames, 623 core-h total; was 1.81e-7 at 200 FE). **EC (S1) / beam B 256 = 0.61 / 0.50 / 0.40 / 0.31 / 0.22 at 5.9 / 7.1 /
  9.6 / 11.2 / 6.0× effort**; / unpruned EC R8 = 0.83 / 0.83 / 0.80 / 0.77 (2.5–4.0 dB) at 1.3–1.9× effort; / OSD-4 =
  3.02 / 1.98 / 0.98 / 0.35 (2.0–3.5 dB) → **EC (S1) is the best (256,128) decoder we have, below OSD-4 from 3.0 dB**.
  Effort (BP it./frame) 17577 / 5940 / 1557 / 255 / 24.9. Errors split ~55/45 into "decimation found a wrong codeword"
  and PRUNED; 0 ML-certain errors (no gap-to-ML claim). Message: max_unsat + S1 also improve EC, and on (256,128) a
  completion phase pays off (beam errors are all "no codeword found"), at 6–11× the beam's effort.
**Caveats.** NMSA-155 / OSD all-zero codeword. AED / aSCED-31 / ML curves external (ML database 50 FE/point; ML ↔ our
OSD-4 join 0.93 / 0.91). No gap-to-ML claim on (256,128) (OSD-4 ML-certain errors 7 / 1 / 0). aSCED-31 curve ungated
(author's), the beam has the BP-5 root gate. [rev 12-18] B 2048 effort is now T = 155 (quotable). The gated aSCED-31
effort ratios above (4.1 / 2.5 / 1.4 / 0.93×) still use the **8-it. gate and old counter** (not rerun; flag). EC (S1)
uses its own gate 8 and no budget T (flag). Genie row of CCSDS(256,128)
(0 FE in 1e10 at 4.0 dB) = artifact, never plot [CS1F]. (128,64): the only aSCED-31 reference is a constructed,
ungated ensemble: do not quote.

### 6.3' Retuned parameters on CCSDS [rev 12-22] — curve in Fig. 3a/3b; the separate Fig. 3' is NOT used
**Author 12-22: the retuned B = 256 curve goes into the existing CCSDS plots** (`fig_ccsds128.tex`, `fig_ccsds256.tex`,
legend "Beam, $B=256$, retuned", data `figccsds{128,256}_ded256.dat`). The stand-alone `fig_ccsds{128,256}_ded.tex`
(B 256 / 128 / 64, preview only) stays for reference / the journal. Numbers below are the PAIRED comparison (same test
frames); the Fig. 3a/3b "Beam, B = 256" curve is the headline run on other frames (test / headline 5G B 256 FER 0.88–1.12×, within noise).
Background (author 12-17): beam B = 256 / 128 / 64 with the **per-code parameters** selected on a separate
validation stream (`transfer_study/selection.json`), vs the **transferred 5G parameters** at B = 256, all on the same
TEST frames (paired; jobs 617121/617122; 262–1792 FE per point, ≥ 200 everywhere). Fig. 3a/3b stay as they are.
- Selected parameters (rule: lowest FER subject to effort ≤ transferred at every SNR): (128,64) min-sum scale 0.675,
  S1 weight α 1 (5G: 2), T 130; (256,128) scale 0.65, α 1, β 7.5 (5G: 5), T 125. Z_c = 6 (78,60): no setting met the
  effort rule → 5G parameters kept (smaller scale: 0.82–0.92× FER at +0.6…+20% effort; validation only, no curve).
- **Storyline (author 12-22):** reusing the 5G parameters works quite well; as expected, retuning per code still gains.
- Numbers (own / 5G, B 256): (128,64) FER 0.85 / 0.80 / 0.81 / 0.82 at 2.5–4.0 dB at 0.88–0.93× effort, **+0.04–0.05 dB**
  (1e-2 … 1e-4); (256,128) FER 0.82 / 0.80 / 0.73 / 0.59 at 2.0–3.5 dB at 0.82–0.95× effort, **+0.05–0.07 dB**.
  Own-parameter B 128 already beats 5G-parameter B 256 (+0.02–0.03 dB / +0.04–0.06 dB) at 0.76–0.90× effort; B 64 is
  0.03–0.12 dB worse than 5G B 256 at 0.46–0.77× effort. (128,64) 4.5 dB (no paired 5G run): own B 256 / 128 / 64
  = 1.54e-6 / 1.97e-6 / 3.93e-6; the Fig. 3a 5G curve (other frames) has 1.50e-6 there → no visible gain at 4.5 dB.
- Suggested text: "Reusing the 5G parameters is close to the best per-code choice: retuning gains 0.04–0.07 dB at no
  extra effort." Unbiased: parameters chosen on validation frames, curves on separate test frames.
**Caveats.** Effort here = BP iterations only (this runner did not log S1 scoring; D3 effort incl. scoring not
available for Fig. 3'); FER unaffected. Gains are small (15–40% FER) → keep the claim qualitative.

### 6.4 Fig. 4 — split rounds (`fig_rounds.tex`; FIG "Fig. 4") and Table II (`table_complexity.tex`; TAB Table II)
**Fig. 4.** Headline beam, 5G, 2.80 dB (FER 1.015e-3, 1015 FE, 1e6 frames) [RND job 609099]: bars P(R = t), lines
P(R ≥ t) (all frames, error frames). **52% of frames stop after the root BP, 30% after one round; 3.6% reach the first
prune (t ≥ 8); only 0.27% reach the peak of 256 decoders**; max R = 25 (latency 130 < 155). Plateau t = 2…6 = the K = 5
stop. Error frames all split, 84% reach t = 8; mean effort 4979 on error frames vs 185 on successful ones.
**Table II [rev 12-18]** (5G, over all frames, 2.0–4.5 dB + worst case; 3.0–4.5 dB from the T = 155 revision runs,
exact per-frame counters, 1e6–3.56e8 frames): split frames 77.7 → 3.1%; mean effort BP only 908 / 360 / 116 / 29.1 /
7.88 / 3.94, incl. scoring 980 / 382 / 121 / 30.0 / 7.97 / 3.94; p99 / p99.9 / max (3.0–4.5 dB) 3,039 / 5,747 / 15,350
… 11 / 31 / 12,135; worst case 16,635; peak decoders p99 240 / 32 / 2 / 2 (max 256 at every SNR); pruned frames 1.2 /
0.21 / 0.025 / 0.0017%; S1 candidates per prune 245–242 (1st) / 128 (later); NMSA-155 mean 30.5 … 3.48 (max 155);
aSCED-48 5-it. gate: ensemble 78.0 … 3.1%, mean 1,056 / 805 / 522 / 282 / 122 / 42.4 (worst 5 + 48·32 = 1,541).
Footnote: latency ≤ T = 155.
**Claims.** (1) BP is the gate; split frames typically need one round. (2) The mean is dominated by a rare tail
(p99.9 31–5,747, max 12k–15k vs mean 3.9–120) — honest hardware caveat. (3) B = 256 is a peak: ≥ 4.0 dB 99% of frames
use ≤ 2 decoders. (4) >0.1% of frames exceed aSCED-48's worst case (1,541) at 3.0–3.5 dB. [rev 12-18] (5) The mean
effort is 0.065–0.23× the 5-it.-gated aSCED-48 at ≥ 3 dB.
**Caveats.** Tails/peaks sampled ([rev 12-18] 1e6 / 5.2e6 / 4e7 / 3.56e8 frames, T 155); 2.0/2.5 dB tail cells "--"
(not recorded). CCSDS not in Table II: no-codeword frames run to the budget there.

### 6.5 Fig. 5 — Z_c = 6 width scaling (`fig_zc6_scatter.tex` n78 + n180; optional `fig_zc6_scatter_n276.tex`)
TCOM Fig. 5 layout: required Eb/N0 at FER 1e-3 vs # paths (ensembles) / peak B (beam), TCOM ensemble data kept (NMSA,
AED, aSCED Δ = 1/2/3/6), beam B = 32…1024 (W/W0 in [ZC6] tables.md), log2 y axis. All 94 tasks done (≥ 300 FE target,
paired noise per (n, Eb/N0)); interpolation reproduces TCOM's bisection to ≤ 0.027 dB; NMSA sanity within 0.013 dB of
TCOM [ZC6 README]. Curve table, caption draft, takeaway, caveats: **`figures/FIGURES_zc6.md`**.
**Key numbers (dB at FER 1e-3)** [ZC6]: n180 (R 1/3): beam B 32 2.672 → B 256 2.400 → B 1024 2.340; TCOM best ensemble
2.812 (128 paths, Δ 3), NMSA 3.923 → **beam B 32 is 0.14 dB better than the best 128-path aSCED, B 256 0.41 dB**.
n276 (R 0.217): B 32 2.412 → B 1024 1.910; TCOM best 2.675 (48 paths, Δ 1). n78 (R 0.769): 5.27 dB for every B (never
reaches the first prune for B ≥ 256) vs TCOM best 5.025 (128 paths) and OSD-2 (ML) 5.01 → **stop-rule limited** at this
rate (errors ML-type + SURVIVED_NOT_FOUND; T11). Effort at the required SNR (incl. scoring): n180 210 → 748, n276 244 →
1083 (B 32 → 1024); n78 2.5.
**TCOM data issues (for the author).** (i) n180 outlier row (Δ 3, 64 paths, 2.2921875 dB) = typo of 2.921875 (raw
FER.json holds its FER at 2.921875; fits the Δ 3 trend) → **removed** from the figure data (user decision 2026-12-12);
TCOM repo .dat unchanged (author 12-14: published, stays; author aware). (ii) The "OSD-4 n = 180" line at 2.735 dB is
OSD-4 performance, **not claimed as ML** (author 12-14: OSD-4 FER 1.02e-3 at 2.73 dB, 300 FE; the author's OSD-based ML
lower bound there is 1.60e-4, 47 FE). Our beam B 1024 at 2.75 dB: FER 2.71e-4, ML-certain errors 1.52e-4 (233 FE) —
matches the author's bound → beam within 1.8× of ML and 3.8× below OSD-4 at 2.75 dB. **ML bracket at FER 1e-3 from the
beam's ML-certain errors** (an output more likely than the sent codeword → ML fails too, so their rate lower-bounds the
ML FER): n180 1.25e-3 / 8.43e-4 at 2.125 / 2.25 dB → ML needs ≥ 2.20 dB, and ≤ 2.340 (beam B 1024) → **beam B 1024 within
0.14 dB of ML**; n78 crossing ≈ 4.98 dB vs OSD-2 (ML) 5.01 (consistent; beam 0.26 dB away); n276: bound already 6.8e-4
at the lowest point 1.875 dB → no bracket without lower-SNR points. Fig. 5 shows this as a dashed "ML LB n = 180"
line at 2.196 dB (author decision 12-14) [FIGURES_zc6.md caveats]. (iii) The n276 TCOM .dat cannot be traced to raw data (0/12 rows found in
`fig_x_zc6_n=276`) → plot n276 only with this caveat, or drop it.

---

## 7. Conclusion (claims to restate)
1. The vast majority of BP errors are detected non-convergence (≥ 89% at every point, n = 128 … 4224) → a targeted
   search after BP [BPD].
2. Beam = adaptive ensemble: BP alone on 60–97% of frames (3.0–4.5 dB), state-driven split (max_unsat, state VNs ≈ half
   the splits) and a training-free prune score (S1 = Bethe free energy + clamp path metric; the SCL path metric alone
   is the worst score).
3. Pruning quality, not width, is the bottleneck: S1 needs 4–8× fewer concurrent decoders than #unsat; the genie shows
   the remaining loss is stop rule + ML-type.
4. [rev 12-18] 5G (132,66): 0.12–0.42× the FER of 5-it.-gated aSCED-48 (+0.27…0.53 dB) at 0.065–0.23× its effort
   (≥ 3 dB); ~2× better than aSCED-384 at low SNR, 1.4 / 2.1× worse at 4.0 / 4.5 dB, at 0.7–10% of its effort (D9); 1.6–3.4×
   OSD-4 (0.15 / 0.18 / 0.27 dB at 1e-3 / 1e-4 / 1e-5); 2.6–7.2× better than the quantum beam search of Ye et al. at
   the same peak.
5. Transfers without retuning to CCSDS (2–28× below aSCED-31 on (256,128)) and to the Z_c = 6 codes (beam B 32 beats
   the best 128-path aSCED at n = 180); limited by later-prune ranking on (256,128) and by the stop rule at high rate.
6. Outlook (D12): completion phase (EC), beam + aSCED union, later-prune score, rate-aware stop, BP/beam + low-order OSD,
   D-check of BP's codeword, FER vs max work.

---

## 8. Text-only results (one sentence or a short paragraph each)

**8.1 EC (Ziv's explore-then-complete).** 5G: "Spending more effort helps: an explore-then-complete variant reaches
1.4–1.9× OSD-4, 1.3–2.0× below the beam's FER, at 7–22× its BP iterations" (ref EC 1.76 / 1.81 / 1.91 / 1.76× OSD-4;
S1-ranked R10 EC 1.50 / 1.40 / 1.56 / 1.82×; EC effort / beam 14.7 / 19.2 / 17.9 / 7.1× (ref), 17.0 / 22.3 / 20.7 /
8.2× (R10); EC with exploration pruned to 32 is dominated by the beam) [ECPS, HO §4.6, §8.17]. **CCSDS** (unpruned EC:
R 8 → 256 leaves, min|L| split, decimation completion, MSA, gate 8; [CC] rows 0009–0012 / 0025–0028, lib
`feature/ec-combined` @03f759c): (256,128) EC / beam B 256 (T 155) FER = 0.61 / 0.48 / 0.38 / 0.28 at 2.5–4.0 dB at 5.4
/ 6.0 / 6.0 / 3.2× effort; EC / beam B 2048 = 0.65–0.91; EC ≈ 1.19× OSD-4 at 3.0 dB. (128,64): EC 0.73–0.39× the beam
at 7–12× effort, still 16–28× OSD-4. Completion targets exactly the beam's "no codeword found" errors. Option A (EC
with max_unsat + S1-pruned exploration) = job `isit_ec256` (`sweeps/isit_ec256_run.py`, `RESULTS/isit_ec256/`), done:
0.22–0.61× the beam B 256 at 6–11× effort, 0.77–0.83× unpruned EC, 0.35× OSD-4 at 3.5 dB (§6.3 Fig. 3b bullet).
**8.2 Beam + aSCED-48 union** → Fig. 2 dotted curve, journal candidate (§6.2; [TU], [BAX]: aSCED-48 fixes 23–65% of the
beam's errors, the beam fixes 86–91% of aSCED-48's).
**8.3 Other rates (5G BG2 Z_c 11)** [R5G]: R 2/3 (n_tx 99): beam 3.1–3.6× OSD-4 (= ML), 6–8× below BP-1000, ~70% of
errors = early stop accepting a wrong codeword (τ too loose → T11). R 1/3 (n_tx 198): 13–30× below BP-1000, 1.25–1.7×
its own ML lower bound; gate 20 cuts effort 584 → 193 at 0.94–1.63× FER. No aSCED references at these rates.
**8.4 Chunk size** [FT]: FER / (I = 5): I = 2 1.7–2.1×, I = 3 1.2–1.4×, I = 8 0.82–0.89×, I = 10 0.80–0.95×; effort at 3 dB
97 / 103 / 115 / 136 / 152 → keep I = 5.
**8.5 Budget T** (D6) [BC]: T = 105 is FER-free on 5G ([rev 12-18] direct paired evidence for the headline B 256
only: identical decisions on 1e6 / 4e7 frames at 3.0 / 4.0 dB [REV] + the unpaired [BC] run; for the #unsat / qbeam /
genie rows of Fig. 1(a) indirect: 0 of their frames ran past latency 105), T = 55 costs 1.17–1.32×; CCSDS needs 155 (T = 105 adds ≤ 5 FE);
T = 155 cut CCSDS mean effort by 48% / 67% at the lowest SNR.
**8.6 Prune before the BP chunk** (D7, ablation v03): FER **1.38 ± 0.09 / 1.32 ± 0.11×** the headline at 3.0 / 4.0 dB,
effort 0.81 / 0.94×, peak 128 [TAB `text_v03_prune_before_bp`] → "iterate after splitting, then prune".
**8.7 Output selection** [BSel]: keep min-D; selecting by S1 agrees 99.2–99.7% but FER 1.26–1.36× worse (messages not
saturated at freeze). S1 = pruning only.
**8.8 Negative results (one sentence)**: split_top_k 2, keep-alive, cold restart, hard clamp, more root BP (20 it.),
IR-first splitting; learned scores (24 features) 0.92–0.99× S1 → at most ~0.05–0.1 dB headroom [HO §6, PS].
**8.9 Fixed-peak beams** (hardware, follow-up paper): B 64 = Fig. 2 curve; B 32 (W = W0 = 16) 1.9–2.6× the headline.

---

## 9. Open items and pending runs

| Item | Status | Where it lands |
|---|---|---|
| [rev 12-19] aSCED-384 5-it. gate, 3.0–4.5 dB (job 617756) | **done** (270 / 200 / 200 / 204 FE), in Fig. 2; D9 wording awaits the author | D9 |
| [rev 12-19] I_round × T study (`iround/STATUS.md`) | **moved to the journal version (author 12-19, J4)**; pilot done (job 617764); author 12-19: **I_round = 5 stays**; controls (5-it. root, longer child rounds; A 25) job 617997 complete | – |
| [rev 12-18] 3000 FE for every curve | **not run** (author: 300 FE suffices); estimate ~14,200 core-h fresh / ~12,900 top-up (`revision/REVISION_RESULTS.md`) | – |
| EC (S1) on CCSDS (256,128), option A, job `isit_ec256` | **done** 12-14; [rev 12-18] 4.0 dB top-up done (job 617178): 300 FE pooled | Fig. 3b curve `figccsds256_ec.dat`, §6.3, §8.1 |
| Beam B 2048 on CCSDS (256,128) at 2.0 dB (`isit_extension` row 0015) | **dropped** (author 12-14): task 607704_15 died OUT_OF_MEMORY; the B 2048 curve stays at 2.5–4.0 dB | Fig. 3b |
| v12 Ye et al.'s split rule (min \|Σ_t L\|) in our decoder, Table I (job 610093, rows 25-26, same noise as v00) | **done** 12-14: 1.32e-3 (455 FE) / 1.84e-5 (346 FE) = 2.63 / 1.92× headline | Table I split row (author: "we tested their rule in our decoder") |
| Genie B 256 (job 609032) | **done**: 2.99e-4 / 7.91e-6 | Fig. 1a/1b (data already regenerated) |
| CCSDS (256,128) OSD-4 3.5 dB | **done**: 4.68e-5 (300 FE, job 609116_2) | Fig. 3b (`figccsds256_osd4.dat`, FIGURES draft 6) |
| Z_c = 6 sweep (jobs 609034/609133) | **done** (94/94) | Fig. 5; notes in `FIGURES_zc6.md` |
| Fig. 5 ML lower-bound mark (n180 ≥ 2.20 dB, from the beam's ML-certain errors; §6.5) | **done** 12-14 (dashed line, x axis now from 2.0 dB) | Fig. 5 |
| Fig. 1b exact first/later split | optional (needs per-frame traces) | – |
| Bib keys | `ye_qbeam`, `channelcodes` vs `kldatabase` (author) | – |
| Placement / page budget | author (flag in §0) | – |
| T9 literature check | separate agent | Intro |
| T10 minor | [BS]/[BR] 2.7σ repeat discrepancy unexplained (HO §8.4); push local lib branches before quoting [ECPS] | – |
| T6 latency distribution of the final decoders | dropped for ISIT (Table II no latency rows; Fig. 4 covers rounds) | journal |

**Journal / future work list (D12):** beam + aSCED-48 union (Fig. 2 dotted); **J1** long gate + D ≤ 5·L_c check on BP's
codeword (also for the beam's root BP); **J2** BP/beam + OSD-0/1 vs higher-order OSD (Henry); **J3** sweep of the clamp LLR (below); **T13** push the width
(W0 256/512, W 128) to close the OSD-4 gap / beat aSCED-384 at high SNR; **T14** FER vs a cap on the per-frame work
(below the 16,635 worst case); **T11** rate-aware stop threshold (R 2/3, Z_c 6 n78); **T7** later-prune score for longer
codes (CCSDS(256,128)); completion phase on surviving beam paths (EC option C, lib change).

- *R1 — public reproducibility repository (author, 2026-12-23): FUTURE TODO, implementation NOT started.* One
  self-contained entry point (e.g. `reproduce_isit.py`), selectable figure/table, three modes:
  `--mode plot` (published figures from stored aggregate results, no simulation), `--mode replay` (original experiments
  from prerecorded channel realizations or deterministic regeneration from the original seeds; verify bit-exact
  regeneration before claiming exact reproducibility), `--mode simulate` (fresh Monte Carlo). Where storing frames is
  too large: deterministic regeneration via documented seeds / RNGs / configs (our runners already regenerate frames
  from master seed + batch index; to be checked per experiment). Uses the existing decoder library, no cluster
  dependencies, a small quick example, documented compute cost per figure. Review when implemented: the author and a
  completely fresh subagent co-review independently (correctness, readability, reproducibility, ease of use).
- *J5 — journal, for discussion (author, 2026-12-22), no simulations planned*: **search without BP, or with
  cheaper decoders on each path.** (a) Pure A* with no BP: priority-first search over flips of the hard decision
  (Han, Hartmann, Chen, IEEE T-IT 1993). Path cost = sum of |LLR| over the flipped bits; estimate of the remaining cost
  (must not overestimate) from the syndrome weight: at least ceil(w(s)/d_v,max) more flips, priced at the smallest
  unflipped |LLR|. Exact ML, so no wrong roots or BP traps, but the number of expanded nodes grows fast at low SNR,
  so it needs a node budget and then competes with OSD-4 more than with BP. Likely gain at high SNR, where the beam
  loses to aSCED-384 (residual errors = a few unreliable bits or BP converging to a wrong codeword). (b) Bit-flipping
  / Gallager B / GDBF as the decoder on each beam path: much cheaper iterations, so effort needs a common unit (e.g.
  edge operations weighted by message bit width), not iteration counts; baseline to beat = noisy GDBF (random
  restarts vs our structured splits). Question: do 256 cheap paths match fewer BP paths at equal hardware cost?
  (c) Fano / sequential decoding: LDPC codes have no short-memory tree, so it needs an ordered systematic form as in
  OSD and ends up close to (a); compare with the existing syndrome_sequential work first. Cheap first check if
  pursued (local, no cluster job): re-decode the ~700 logged beam error frames at 4 dB (iround pilot / controls
  error_gids, same stream) with an A* flip search under a node budget, and with Gallager B / GDBF as the root decoder.
- *J4 — journal (author, 2026-12-19)*: **round length I_round × path budget T** (`iround/STATUS.md`). ISIT keeps
  I_round = 5, T = 155. Search-stream results so far: a common root/child limit trades FER at 3 dB against wrong roots
  at 4 dB (I 10: 0.89× / 1.13×); a 5-it. root with longer child rounds avoids the wrong roots and gains at 3 dB
  (child 10: 0.83× FER at 1.27× effort, T ≥ 130), and the gain holds at 4 dB with no extra wrong roots (child 8 / 10:
  0.87× / 0.85× FER at 1.10× / 1.19× effort; job 617997); a fixed 25-it. allowance instead of K = 5 rounds stops too
  early with long rounds. Open for the journal: validation stream, CCSDS transfer for root 5 + child rounds 8–10.
- *J3 addendum (author, 2026-12-23)*: if the hard-assignment experiment (`docs/isit/review1/HARD_ASSIGN.md`) shows that
  L_split = 30 performs like L_split = ∞, sweep SMALLER L_split for the journal (does a soft split prior help?).
  *Result (12-24, job 619757):* L_split = 30 is BETTER than ∞ (hard assignments 1.40× FER at 4.0 dB, paired; 1.05×
  n.s. at 3.0 dB). The smaller-L_split sweep is therefore well motivated for the journal.
- *J3 — journal (author, 2026-12-14), not run*: **sweep the LLR the split VN is set to** (today ±30 everywhere, never
  swept; ISIT text: state the value, no emphasis). Preliminary evidence, old setup only (bw 16, max_it 1000, split-time
  pruning, tc 6, 5G H_ext; job 575488, lib 719d4fb; `sweeps/plot_data/beam_inventory.md` §2.5), only 30 vs 1e6:
  (i) with a clamp-blind score (channel LLR) 1e6 / 30 = 1.02 / 1.02 / 0.93 / 1.14 / 1.33× FER at 2.0–4.0 dB, effort
  1.0–1.5× → no gain, worse at high SNR; neutral with keep-alive (R 5: 0.94–1.01×). (ii) with a score that sees the clamp
  (total LLR) 1e6 / 30 = 0.70 → 0.36× → **the clamp value acts through the score**, not only through BP. (iii) S1 depends on
  it too: B_Bethe includes the clamp priors (the ±30 prior absorbs the clamped bit's likelihood, §4.3; a clamp override
  shifts S1 by ≈ +31 [BSel]), and the weight 2 was fitted at ±30 → a sweep must refit the S1 weight per value. 1e6 is not
  a truly hard clamp under min-sum (9.2% of clamps still overridden). Untested: soft values (≈ 2–10, BP may undo a wrong
  split, but siblings may then converge to the same codeword) and a truly hard clamp (decoder change). Sweep e.g.
  {2, 5, 10, 30, 1e3} × S1 refit on the headline beam (5G, 3.0/4.0 dB, same noise as Table I).

## 10. Source tags → files (quick reference)

| Tag | Path (repo-relative) | Used for |
|---|---|---|
| [FIG] | `docs/isit/figures/FIGURES.md`, `data/*.dat`, `data/manifest.json` | all curves, captions, key observations |
| [TAB] | `docs/isit/tables/TABLES.md`, `table_numbers.json` | Table I/II cells, v03, state-VN share |
| [ABL] | `RESULTS/isit_ablation/summary.json`, `raw/00xx_*/result.json` (0023/0024 = genie) | Table I, Fig. 1b, genie |
| [BASE] | `RESULTS/isit_baselines/{bp155,gasced,gasced_rerun35,gasced384}/` | NMSA-155; aSCED-48/384 8-it. gate, old counter ([rev 12-18] superseded; [rev 12-19] fixed-counter rerun in `RESULTS/isit_revision/gasced8/`, job 617765) |
| [REV] [rev 12-18] | `RESULTS/isit_revision/{beam,gasced5,ccsds,root5}/`, `docs/isit/revision/{REVISION_RESULTS.md,REVISION_TABLES.md,STATUS.md}` | revision runs: T 155 beams, union, paired pairs, 5-it. aSCED, CCSDS, root count |
| [RC] [rev 12-18] | `docs/isit/tables/ROOT_CONV.md` (= `RESULTS/root_conv/README.md`) | P(wrong | BP converged) |
| [EXT] | `RESULTS/isit_extension/raw/` (0001–0006 Ye as-is, 0007/0010 headline 2.0/2.5 dB, 0008/0011 B 64, 0013–0015 CCSDS), `trig_union/` | Fig. 2, Fig. 3 |
| [RND] | `RESULTS/isit_rounds/summary.json`, `rounds_perframe.dat`, README | Fig. 4 |
| [ZC6] | `RESULTS/isit_zc6/README.md`, `tables.md`, `summary.json` | Fig. 5, TCOM data issues |
| [O256] | `RESULTS/isit_osd256/README.md`, `summary.json` | Fig. 3b OSD-4 |
| [BC] / [CAP] / [SS] / [LAT] | `RESULTS/budget_cap/`, `beam_cap/`, `split_stats/`, `latency_dist/` | T = 155, effort, Table II |
| [PS] / [FPW] / [QB] / [P64] | `RESULTS/prune_scores/`, `beam_fpw/`, `prune_qbeam/`, `peak64/` | Fig. 1a, Fig. 2 (3.0–4.5 dB) |
| [CS1] / [CS1F] / [CC] | `RESULTS/ccsds_S1/`, `ccsds_S1_followup/`, `ccsds_combo/` | CCSDS text, EC on CCSDS |
| [TU] / [BAX] | `RESULTS/trig_union/`, `beam_asced_cross/` | union, BP-5 undetected |
| [BPD] / [R5G] / [FT] / [BSel] / [OSD] | `RESULTS/bp_detected/`, `rates_5g/`, `finetune_chunk/`, `bethe_select/`, `osd4_5g/` | Intro (ii), §8 |
| [HO] | `sweeps/HANDOFF_beam_search_isit.md` | everything older; §-numbers cited as HO §x |
| v1 | `docs/isit/ISIT_HANDOFF_beam_search_v1.md` | superseded tables (old Table I, T = 1000 CCSDS tables, AUC F64 table, Table II candidate) |
| Meeting | `docs/isit/meetings/2026-12-11_henry.md` | D10, J2, genie, rounds, Z_c 6 |
