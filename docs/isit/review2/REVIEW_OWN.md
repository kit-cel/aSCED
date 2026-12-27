# Technical review (coordinator's own) — "Belief Propagation Decoding with Beam Search for Short Classical LDPC Codes"

Date: 2026-12-27. Scope: abstract through Sec. V (Conclusion) plus the bibliography; the appendix was not reviewed.
Colouring and editorial marks were ignored, and [24] (GitHub) was treated as a placeholder.

**Materials used**
- the manuscript PDF (7 pages);
- the figure and table data in `docs/isit/figures/data/*.dat` and `docs/isit/tables/{table_numbers.json,table_rules.tex,table_complexity.tex}`;
- the result summaries under `RESULTS/` (paths given per row below);
- the project handoff notes;
- a partial read of arXiv:2610.32807 ([13]).

**Independence caveat.** This reviewer took part in producing many of the simulations in earlier sessions. To limit that bias, every number below was recomputed from the stored data and not taken from earlier notes. Where the only source is a note, the row says so. Code-level verification was left to Reviewer A. The A/B/C reports were **not** read before this file was written.

Interpolation rule used throughout: log10(FER) linear in Eb/N0 (dB) between the bracketing points. Effort is in BP-iteration equivalents and includes the scoring units (as the paper defines it), unless marked "excl".

---

## 1. Verdict in one paragraph

**No P0 problem was found.** Every quantitative claim in the abstract, introduction and conclusion that I could trace reproduces from the stored data within rounding. The headline result is also confirmed by a separate, dense equal-FER run:
- gain over gated aSCED-48 at FER 1e-3: **0.537 dB, 95% CI [0.522, 0.551]**;
- mean-effort reduction: **43.5% [42.0, 45.2]%**.

The main weaknesses are presentation, not results:
1. The abstract's "approximately 40% less mean decoding effort" appears nowhere in the body (P1).
2. "Beam width 256" (B = peak decoders) conflicts with how [12]/[13] use "beam width" (retained paths). With B = 256 the decoder retains only W = 64 paths (P1).
3. The paper is silent on latency and tail effort, although the introduction motivates the work with latency (P2).
4. The (78,60) explanation is incomplete and partly misdirected (P2).
5. Table I has no uncertainty (P2).
6. The pruning score is a heuristic built on NMSA messages, not the sum-product setting of Prop. 2, and the text should say so (P2).

No simulation is needed for the conference version.

---

## 2. Verification table (my own recomputation)

| # | Manuscript location | Reported | Independently calculated | Source | Verdict |
|---|---|---|---|---|---|
| 1 | Abstract, Intro, IV-B | 0.53 dB over aSCED-48 @ FER 1e-3 | 0.535 (Fig. 2 data: BSD 2.782 / aSCED 3.317 dB); dense run 0.537 [0.522, 0.551] | `fig5g_beam256.dat`, `fig5g_asced48g5.dat`; `RESULTS/isit_review1/eqfer/summary.json` (BSD ≥1473 FE, aSCED ≥1029 FE per point) | ✓ |
| 2 | Abstract | "approximately 40% less mean decoding effort" | 43.5% incl. scoring (199.6 vs 353.1); 46.2% excl.; dense run 43.5% [42.0, 45.2] | same | ✓ value (conservative). **Not stated in the body → P1-1** |
| 3 | IV-B | 0.46 dB @ 1e-4 | 0.456 (effort −74%) | Fig. 2 data | ✓ |
| 4 | IV-B | 0.27 dB @ 1e-5 | 0.266 (effort −88.5%) | Fig. 2 data | ✓ |
| 5 | IV-B | 0.50 / 0.45 dB over Ye adaptation @ 1e-4 / 1e-5 | 0.498 / 0.446 (0.455 @ 1e-3, not stated) | `fig5g_ye.dat` | ✓ |
| 6 | IV-B | gaps to OSD-4: 0.18 / 0.27 dB | 0.185 / 0.271 | `fig5g_osd4.dat` | ✓ (0.185 sits on the rounding boundary) |
| 7 | Conclusion | within 0.3 dB of OSD-4 for FER 1e-3…1e-5 | 0.148 / 0.185 / 0.271 | Fig. 2 data | ✓ |
| 8 | IV-B | BSD-256 beats aSCED-384 "down to about 1e-4" | crossing at 3.758 dB, FER 2.4e-5 | Fig. 2 data | ✓ but understated (P3-6) |
| 9 | IV-B | aSCED-384 needs "roughly two orders of magnitude" more effort at high SNR | effort ratio aSCED-384 / BSD-256 = 10, 19, 40, 87, 140, 94 at 2.0…4.5 dB | Fig. 2 data | ✓ (true from about 3.5 dB on) |
| 10 | IV-B | 4.5 dB: mean effort only 13% above NMSA-155 | 3.942 / 3.482 = 1.132 | `fig5g_beam256_effort.dat`, `fig5g_bp155.dat` | ✓ |
| 11 | IV-B / Table II | p99 = 11 iteration equivalents at 4.5 dB | 11 | `table_numbers.json` table_II | ✓ |
| 12 | Table II | BSD mean 980/382/121/30.0/7.97/3.94 | 980.3/381.9/120.9/29.96/7.968/3.942 | `fig5g_beam256_effort.dat` | ✓ |
| 13 | Table II | 3 dB: p99 3278, p99.9 6511, max 18034 | identical (`effort_incl_p99/p999/max`; 1e6 frames) | `table_numbers.json` table_II/beam/3 | ✓ |
| 14 | Table II | bound 19579 | 5·(511 + 22·128) = 16635 BP + 2944 scoring units (256 at the first prune, then 21 × 128) | derived from the algorithm | ✓ |
| 15 | Table II | aSCED-48 mean 1056/805/522/282/122/42.4, bound 1541, invoked 78.0…3.1% | identical; 1541 = 5 + 48·32 | `fig5g_asced48g5.dat` | ✓ |
| 16 | Table II | NMSA-155 30.5…3.48 | identical | `fig5g_bp155.dat` | ✓ |
| 17 | IV-B, Fig. 3 | 52% at the root, 30% after one split, 3.6% reach round 8, versus 84% of erroneous frames | identical | `figrounds.dat` | ✓ |
| 18 | Table I | all FER and effort ratios (e.g. least-reliable 3.20/2.39; Ye split 2.63/1.92; state VNs excluded 1.17/1.17; M=1 2.94/4.59 at 0.14/0.59 effort; M=8 0.91/0.68 at 26.4/81.8) | identical to 2 decimals | `table_numbers.json` table_I (job 607703 + 619718) | ✓ |
| 19 | IV-A | M=8 needs "about 82 times" the effort | 81.8 | same | ✓ |
| 20 | IV-A | state VNs are 44.8–53.5% of splits; 14.3% of VNs | 44.77% (4 dB) / 53.48% (3 dB); 22/154 = 14.3% | `table_numbers.json` text_state_vn_split_share | ✓ |
| 21 | IV-A | genie: consistent path still alive in 25% of FEs; 8% converge to a wrong codeword | 113/444 = 25.5%; 36/444 = 8.1% | `RESULTS/isit_ablation/raw/0023_…genie…/result.json` | ✓ |
| 22 | IV-A | wt(s) needs 4–8× the beam width of S2 | consistent with the Fig. 1(a) data | `fig1a_*.dat` | ✓ |
| 23 | IV-A | softmax fit gives coefficient ratio 1.9 | the note says 1.9 ("MSA messages") | `RESULTS/prune_scores/README.md` l. 45 | traceable; the fit was not re-run |
| 24 | IV-A | S1.9 and S2 give comparable FER at equal effort on identical frames | source not located | — | **unverified** |
| 25 | IV-A (note) | P(error \| converged) at 4 dB: 8.6e-8 / 1.1e-5 / 1.4e-5 for caps 5 / 32 / 1000 | 5 events in 58.1e6 converged; 11 in 0.999e6; 14 in 0.9998e6 | `RESULTS/root_conv/summary.json` | ✓ values; based on 5–14 events (P3-4) |
| 26 | Intro | "vast majority" of 5G BP FEs detected; all CCSDS BP FEs detected | 5G n=132: undetected 0.7–6.1% (caps 32/1000, 3–5 dB); CCSDS: 0 | handoff (ii), `RESULTS/bp_detected/` | ✓ |
| 27 | IV-C, Fig. 4 | BSD-32 gains 0.14 dB over the best 128-path aSCED (n=180) | 2.812 − 2.672 = 0.141 | `figzc6_*_n180.dat` | ✓ |
| 28 | IV-C | BSD-1024 within 0.14 dB of the empirical ML lower bound | 2.340 − 2.196 = 0.144 | same + handoff §6.5 | ✓ |
| 29 | IV-C | (78,60): BSD about 0.24 dB worse than the best aSCED for all B | 5.266–5.271 vs 5.025 dB, i.e. 0.24–0.25; mean effort 2.48–2.49 it. for every B | `figzc6_*_n78.dat` | ✓ value; **the explanation is incomplete → P2-3** |
| 30 | IV-C | retuning gains about 0.05 dB | about 0.05 | `RESULTS/isit_ec128/compare.json` | ✓ |
| 31 | IV-C | 0.12 dB over NBP-D @ 1e-3 | 0.125 (plotted curve) / 0.132 (paired run) | `ccsds128_references.csv` (digitized) | ✓ borderline (0.12 or 0.13) |
| 32 | IV-C | trails ML by 0.74 dB | 0.744 | ML points from [27] (~50 FE/point) | ✓ (the reference curve has <200 FE) |
| 33 | IV-C | BP-MBS / NN-MBS gain 0.13 / 0.23 dB over BSD-256 | 0.131 / 0.231 (digitized curves) | same | ✓ |
| 34 | IV-C | [13]: beam widths up to 2048; BP-MBS restarts 50 sum-product iterations per call | consistent with a partial read of arXiv:2610.32807 (App. D.3: L = 2048; fresh messages from the channel LLRs; 50 SP iterations) | web (partly a summary, not verbatim) | ✓ likely; the appendix should be checked once by hand |
| 35 | IV-C | BSD-256 finds no codeword in 95–96% of its FEs | 95–96% | EC128 report | ✓ |
| 36 | IV-C | BSD-2048 / EC gain 0.12 / 0.18 dB (same frames) | 0.120 / 0.182 | `RESULTS/isit_ec128/compare.json` | ✓ |
| 37 | IV-C | EC needs about 2–9× the BP iterations of BSD-2048 | 2.06–9.01 (incl. scoring 1.94–8.96) | same | ✓ |

---

## 3. Findings

Columns of each entry: location · issue · evidence · validity/severity · proposed correction · simulation needed?

### P0 — none

### P1 — important corrections before submission

**P1-1. The abstract's effort claim is not supported in the body.**
- *Location:* Abstract, last sentence; Sec. IV-B.
- *Issue:* "approximately 40% less mean decoding effort" appears only in the abstract. Neither the introduction nor Sec. IV-B gives the equal-FER effort comparison or says how it was obtained (at equal FER, not equal SNR; scoring included).
- *Evidence:* Fig. 2 data give 199.6 vs 353.1 (43.5%). The dense equal-FER run gives 43.5% [42.0, 45.2].
- *Validity:* the claim is true and conservative; the defect is presentational. An ISIT reviewer will look for it in the body.
- *Correction:* add one sentence to Sec. IV-B, e.g. "At an FER of 10⁻³, BSD-256 requires a mean of about 200 BP iteration equivalents including scoring, compared with about 350 for aSCED-48 at its (0.53 dB higher) operating point." Optionally state the same in the introduction.
- *Simulation:* no.

**P1-2. "Beam width 256" means peak decoders, not retained paths.**
- *Location:* Abstract, Intro ("beam width 256"); Sec. III-A ("BSD-B denotes a peak of B concurrent BP decoders"); Sec. IV ("W = 64 for BSD-256"); Sec. IV-C ("[13] … beam widths up to 2048").
- *Issue:* in SCL and beam-search usage, including [12] and [13], "beam width" is the number of retained paths (here W = 64, or W0 = 128 before the first prune). A reader will take "beam width 256" as 256 survivors. In the CCSDS comparison, "[13] … using beam widths up to 2048" (L = 2048 retained) then sits next to "BSD-256" (64 retained) with no hint that the two "widths" differ by a further factor of about 2–4.
- *Validity:* a genuine clarity and fairness issue. It also understates BSD's economy.
- *Correction:* in the abstract and introduction, write "with up to 256 concurrent BP decoders (BSD-256)", or define B on first use. In IV-C, write "[13] retains up to L = 2048 paths".
- *Simulation:* no.

### P2 — recommended clarifications/improvements

**P2-1. Latency and tail effort are not discussed, although the introduction motivates the work with latency.**
- *Location:* Intro ("time-sensitive packets … latency constraints"); Table II; Conclusion.
- *Issue:* BSD's rounds are sequential. Its worst-case decoding latency is T = 155 iterations; gated aSCED-48 needs 5 + 32 = 37 (all members in parallel).
- *Evidence:*
  - Stored BSD-256 latency at 3 dB: mean 10.3, p99 50, max 130–145 iterations (`table_numbers.json`).
  - Tail effort: BSD's p99 at 3 dB (3278) already exceeds aSCED-48's **worst case** (1541).
  - Bounds: 19579 vs 1541.
  - The mean-effort advantage is real, but peak, tail and latency favour aSCED.
- *Correction:* one sentence in IV-B or the Conclusion, e.g. "BSD processes rounds sequentially; its worst-case latency is T = 155 iterations versus 37 for gated aSCED-48, and its effort distribution has a heavier tail (Table II)." A latency row in Table II could come from existing data.
- *Simulation:* no.

**P2-2. The pruning-score theory differs from the implementation.**
- *Location:* Sec. III-C, Props. 1–2 and the text after them.
- *Issue:* Prop. 2 (Bethe equals the exact partition function) needs sum-product messages on a cycle-free graph. The implementation instead:
  - evaluates (4) with **NMSA (scaled min-sum) messages**;
  - does so after a fixed number of iterations (not at a fixed point);
  - works on a loopy graph;
  - uses a VN prior (L_split + λ_j) that is not the prior BP actually ran with (L_split alone).
  The text says "approximate" and "α … to account for the approximation", but never says the messages are min-sum.
- *Evidence:* Sec. IV states NMSA is used for all decoders; the fit note says "ratio 1.9 (MSA messages)".
- *Validity:* a fair-minded reviewer may object that Prop. 2 is decorative. The empirical value is real: S0 (Bethe alone) has 1.21× the FER of S2 and beats wt(s)/PM-type scores (Table I).
- *Correction:* add "computed from the NMSA messages" and call S_α "a heuristic motivated by (3)–(4)". Say why λ_j is added to the VN term, or drop it (negligible at L_split = 30).
- *Simulation:* no.

**P2-3. The (78,60) explanation is incomplete and partly misdirected.**
- *Location:* Sec. IV-C, "Root miscorrections account for a substantial fraction … left for future work".
- *Issue:* the sentence implies that detecting root miscorrections is the missing piece. Project data say otherwise:
  - About half of the (78,60) FEs are ML-type, which no decoder change removes.
  - Near the FER-1e-3 operating point the **stop rule** dominates: β = 5·Lc, tuned at r = 1/2, is far too loose at r ≈ 0.77 (median first-codeword D/Lc ≈ 0.67).
  - Fixable wrong roots dominate only at ≥ 6.4 dB.
  - A root gate inside the beam gains only 0.02–0.03 dB; a smaller β gains 0.06–0.08 dB (journal Z1–Z4).
  - The mean effort is 2.48–2.49 iterations for every B: BSD essentially never splits. That is why the curve is flat in B, and it is a cost argument in BSD's favour that the text does not make.
  - The best aSCED (5.025 dB) is practically at the ML/OSD-2 point (5.01 dB, handoff §6.5).
- *Correction:* e.g. "At r ≈ 0.77, BSD-256 requires a mean of only about 2.5 BP iterations, since BP usually converges at the root and BSD accepts the root output and, after a split, the first codeword within βLc; the threshold tuned at r = 1/2 is loose at this rate. Rate-dependent stopping and root verification are left for future work."
- *Simulation:* no (the evidence exists; the journal items are already running or done).

**P2-4. Table I has no statistical uncertainty.**
- *Location:* Table I and IV-A text.
- *Issue:* each cell is based on 300–480 FE, so a FER ratio has σ ≈ 7–8% (unpaired). As a result:
  - S1 vs S2 (1.03/1.03) is not significant, as the text concedes.
  - "state VNs excluded" (1.17/1.17) is about 2σ unpaired. A paired re-run supports it at 4 dB: 1.14, CI [1.03, 1.25].
  - M = 8 at 3 dB (0.91) is not significant.
- *Correction:* state in the caption "ratios carry ≈ ±7% (1σ) statistical uncertainty", and cite the paired evidence for the state-VN claim.
- *Simulation:* no.

**P2-5. The stopping-rule evidence does not support "demonstrates the effectiveness … of the stopping criterion".**
- *Location:* Sec. III-D; Table I; Conclusion.
- *Issue:* Table I compares only the extremes (M = 1 only; M = 8 only). β = 5 and K = 5 are never justified, and there is no sentence on how β was chosen or that it depends on rate (see P2-3).
- *Evidence:* a replay sweep shows β = 5 is near-optimal on C5G(132,66) (the unconstrained optimum gains +0.002 dB). It is a rate-1/2 tuning.
- *Correction:* add "β and K were tuned on C5G(132,66)", and soften the conclusion to "… and the trade-off of the stopping criterion".
- *Simulation:* no.

**P2-6. EC is under-specified.**
- *Location:* Sec. IV-C, Fig. 5 caption.
- *Issue:*
  - "accepts the NMSA-32 output if BP converges within eight iterations" leaves open what happens if BP converges in iterations 9–32.
  - EC's root gate (8) differs from BSD's (5), without comment. The project's ec_init5 check showed the same FER, which could be cited.
  - The decimation procedure (settle iterations, schedule) is not described.
  - "without a per-path budget" leaves the worst-case effort and latency unstated (the maximum observed latency was about 242).
- *Correction:* two clauses, e.g. "… (BP that converges later is still added to the candidate list)" [check against the code]; give the decimation schedule in one phrase and the observed maximum latency or effort.
- *Simulation:* no.

**P2-7. The Conclusion states no limitations.**
- The Conclusion lists only strengths. Add one sentence covering:
  - the high-rate case (78,60);
  - CCSDS: 0.74 dB from ML, behind BP-MBS/NN-MBS (which retain 2048 paths);
  - sequential latency and the effort tail.
- *Simulation:* no.

**P2-8. Fig. 1(a) and Fig. 1(b) show the same configuration from different runs.**
- *Location:* Fig. 1.
- *Issue:* Fig. 1(a) S2 at B = 256 plots 4.44e-4 (revision run, 1e6 frames). The Fig. 1(b) bars sum to 5.00e-4 (ablation run, 0.84e6 frames, same seed as Table I). The difference is about 1.3σ but visible to a careful reader, and Table I uses 5.00e-4.
- *Correction:* use one run for both panels, or say so in the caption.
- *Simulation:* no.

### P3 — optional / minor

- **P3-1.** Typo: "selects the next VN from each the BP state of a path" (Sec. III, first paragraph).
- **P3-2.** Table I labels "M = 1 only" / "M = 8 only" are cryptic. Suggest "stop at first codeword" / "stop at 8 distinct codewords (β, K off)".
- **P3-3.** The AED-11 [4] curve in Fig. 2 has no configuration (iterations, gate, automorphism set) and is cited to [4], while AED is defined in [2], [3]. Its FE counts are unknown (taken from earlier work).
- **P3-4.** The gate-error estimates (8.6e-8 / 1.1e-5 / 1.4e-5) rest on 5 / 11 / 14 events from different runs. Give the counts or a CI (5 events: 95% CI ≈ 2.8e-8 … 2.0e-7).
- **P3-5.** The Ye adaptation's plotted effort excludes its S_Ye scoring cost, while BSD's solid curve includes scoring (`fig5g_ye.dat` note). The effect is small (≈3% at 3 dB); mention it in the caption.
- **P3-6.** "lower FER than aSCED-384 down to about 10⁻⁴": the crossing is at ≈2.4·10⁻⁵ (3.76 dB), so the text understates BSD.
- **P3-7.** Borderline roundings: OSD-4 gap 0.185 → "0.18"; NBP-D gain 0.125/0.132 → "0.12". Either is fine; be consistent.
- **P3-8.** Table II "max" depends on the number of simulated frames per SNR; say so, or drop the row in favour of the bound.
- **P3-9.** P_rank is evaluated on the 3 dB calibration lists, which are also part of the α fit (3/3.5/4 dB). This is mildly in-sample; with one parameter the bias is negligible, but the caption could say "calibration lists".
- **P3-10.** The ML reference [27] has about 50 FE per point, below the paper's own 200-FE standard ("We collect at least 200 FEs per simulated point" applies to own simulations only). A footnote would help.
- **P3-11.** Fig. 4: one reference point from [5] was removed as an apparent typo (n = 180, Δ = 3, 64 paths). Optionally disclose this in a footnote.
- **P3-12.** Genie definition: the caption says the genie "retains the consistent path whenever present" but not how it fills the remaining W−1 slots. The genie run's recorded options list `score_policy unsat_checks`, while the task name says `linear`. **Verify which ranking the genie used**, since the ML-type share depends on it.
- **P3-13.** L_split = 30 is not optimal. Journal J3 stage 1 finds L_split ≈ 10 gives about 0.75× FER at 0.85× effort. Keep this for the journal (author decision, 12-24); no ISIT change.
- **P3-14.** Lost in shortening (optional to restore):
  - pruning after the children's BP round instead of before it costs effort but is justified: prune-before-BP gives 1.38× / 1.32× FER at 0.81 / 0.94× effort (ablation v03);
  - the BSD + aSCED-48 union result.

---

## 4. Theory vs implementation (checked items)

- **Prop. 1** (posterior factorisation into PM_ch − log Z_J + log Z): correct for a uniform prior on C_v and a memoryless channel. The state-VN remark (both children cost log 2) follows.
- **Algorithm 1:** the stop check comes before pruning (line 18 vs 20); w = W0 until the first prune; I_d = min{I_round, T − d·I_round}; d_max = ⌈T/I_round⌉ − 1 = 30. Peak 2W0 = B is consistent with the B/W/W0 values given for 5G and Zc = 6.
- **Root acceptance** without a WHD check is stated in III-D and matches the (78,60) behaviour (P2-3).
- **Effort accounting:** BP iterations of all paths, including pruned ones, plus one unit per S_α evaluation; stated in Sec. IV and consistent with the data. Not counted: state copying and memory (2W0 message sets), sorting, and the log/tanh cost of scoring relative to an NMSA iteration. This is acceptable if stated, which it partly is ("We neglect other scoring costs").
- **Prop. 2 vs NMSA messages:** see P2-2.

## 5. Simulation recommendations

| Item | Motivation | Benefit | Cost | ISIT / journal |
|---|---|---|---|---|
| none required | all P1/P2 fixes are textual or use existing data | — | — | ISIT |
| latency / percentile rows from existing result files | P2-1 | quantifies the trade-off | minutes (no new runs) | ISIT (optional) |
| rate-aware β and root gate on (78,60), plus CCSDS/R 2/3 | P2-3, P2-5 | turns a limitation into a result | already done in part (Z1–Z4) | journal |
| L_split refinement (J3 stage 2, job 620812) | P3-13 | possibly 0.75× FER at lower effort | running | journal |
| EC with an explicit per-path budget; latency-bounded comparison | P2-6 | fairer EC comparison | moderate | journal |
| matched-effort comparison with BP-MBS (re-implement [13]-BP at L = 64…2048) | P1-2 / fairness | removes reliance on digitized curves | high | journal |

## 6. Withdraw / rerun assessment

Nothing needs to be withdrawn or rerun for the conference version. The headline numbers are robust: the dense equal-FER run confirms the gain to ±0.015 dB and the effort reduction to ±1.6 points.

## 7. Acceptance risks (ISIT)

1. **Novelty versus [12] and [13].** BP beam search exists, including a classical BP variant in [13]. The contribution is the rule study (split, prune, stop) plus the effort analysis. The introduction should make this framing explicit.
2. **Modest gains in the strongest comparisons.** aSCED-384 is better below about 2·10⁻⁵; NN-MBS and BP-MBS beat BSD-256 on CCSDS by 0.13–0.23 dB.
3. **Effort metric.** It is a mean-iteration count. Reviewers may ask about latency, memory and tail (P2-1).
4. **Heuristic theory** (P2-2).
5. **High-rate weakness** (P2-3).

## 8. Prioritized checklist

1. P1-1: add the equal-FER effort sentence to IV-B.
2. P1-2: define B as peak decoders where it first appears; fix the [13] width wording.
3. P2-1: latency and tail sentence.
4. P2-3: rewrite the (78,60) explanation.
5. P2-2: say that NMSA messages are used and that S_α is a heuristic.
6. P2-4: uncertainty note for Table I.
7. P2-5 and P2-7: β tuning sentence; limitations sentence in the Conclusion.
8. P2-6: EC clarifications.
9. P2-8: Fig. 1 consistency.
10. P3 items as space permits (P3-1 typo first; P3-12 needs a code check).

## 9. Journal extensions (from this review)

- rate-aware stopping and root verification;
- L_split tuning;
- explicit latency/effort budgets and percentiles;
- a re-implemented, matched-effort BP-MBS comparison;
- the prune-timing ablation;
- the BSD + aSCED union;
- the S1.9-vs-S2 evidence (currently not located: item 24).
