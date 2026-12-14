# ISIT handoff: beam-search BP decoding of short classical LDPC codes (paper skeleton)

For the writing/theory agent. Written 2026-12-07. This file is the paper outline: one block per section with
claim, the numbers that support it, source tags, the figure/table it goes in, and caveats. It is a digest of the
long technical handoff **[HO] = `sweeps/HANDOFF_beam_search_isit.md`** (authoritative; its §-numbers are cited as
HO §x). Paths are relative to `/home/pj9034/aSCED/.claude/worktrees/beam_search/`.

**Source tags.** Reused unchanged from the HO tag table (HO lines 12–37): [PS] prune-score study, [FPW] first-prune-width
scan, [BR] split rules, [BS] width scan, [TC]/[ES] stop rules, [OR]/[OPT] oracle / prune timing, [QB] quantum
beam-search score, [CS1]/[CS1F] CCSDS S1 + follow-up, [ECS]/[ECPS]/[ECG]/[REL] EC, [BAX] beam vs aSCED-48 on identical
noise, [OSD] OSD-4 5G, [REF] pooled aSCED-48 + plain BP, [GATED] gated aSCED efforts, [PAGE]/[SUM] older digests,
[HC] = derived in HO from result.json fields. Tags added here:
- [RPT] `docs/prune_criteria_report/prune_criteria_report.tex` + `numbers.json` (+ `figures/*.pdf`, `make_figures.py`).
- [SS] `RESULTS/split_stats/` split / round / effort-tail statistics (§6.5); [CAP] `RESULTS/beam_cap/` counter reruns;
  [BSel] `RESULTS/bethe_select/`; [FT] `RESULTS/finetune_chunk/`; [R5G] `RESULTS/rates_5g/`.
- [NEW] derived for this file from `RESULTS/prune_scores/<task>/result.json` (`oracle.prune_stats.*`) or the dump
  `RESULTS/prune_scores/dump_bw64_fpw64_all_snr3.npz` (columns `prunes`, `first_prune`, `gframe`). Re-derive before quoting.

Ratios: FER_a / FER_b at equal Eb/N0, ±1σ Poisson; at ~300 FE one σ on a ratio ≈ 8%; |ratio − 1| < ~0.15 = tie.
All SNR lists are 3.0 / 3.5 / 4.0 / 4.5 dB (5G) unless stated.

---

## 0. Decisions box (author, 2026-12-07)

| # | Decision | Status |
|---|---|---|
| D1 | **Headline beam** = S1 prune score (`bethe_msg + 2·pm_ch`, every prune), plain H, steady-state width **W = 64**, first-prune width **W0 = 128**, early stop **esD5K5** (accept D ≤ 5·L_c, else stop K = 5 rounds after the first frozen codeword), split rule **max_unsat**, prune after the BP chunk, 5 NMSA it/round, **iteration budget T = 155** (per-path latency budget = 31 chunks = ≤ 30 split rounds; decided 2026-12-09, was T = 1000 — see D6). [PS 0005–0008], HO §2. | fixed; **fine-tuning TODO** (other W/W0, iterations per chunk; §10) |
| D2 | **Naming (revised 2026-12-07).** **Beam width B := the peak number of BP decoders run at once** (conservative naming; no hard cap). Configurations with B > 128 are allowed and reported. Headline W0 = 128 → **B = 256** (round before the first prune runs 2·W0 children); W0 = 64 → **B = 128**. W (= 64) = paths kept after a prune. Reducing the peak later (e.g. pre-run child selection) is optional future work. **Scope (author, 2026-12-09):** ISIT keeps the larger peaks (headline B = 256, B = 128 variant); the fixed-peak-64 beam (W = W0 = 32, [P64]) is mainly of interest for hardware (follow-up paper), at most one sentence/curve in ISIT. | **decided**; B labels verified from `peak_active_paths_max` in the counter rerun (T0/T3) |
| D6 | **Iteration budget T = 155 (author, 2026-12-09).** Rerun [BC] `RESULTS/budget_cap/`: 0 budget-caused frame errors on 5G (even at T = 105) and on both CCSDS codes at T = 155; FER ratios vs T = 1000 within noise (0.91–1.15). Consequences: (i) every T = 1000 **FER** number in this file stays valid for T = 155 (the decoder is identical up to the budget and no frame that needed > 155 succeeded); (ii) 5G **effort** unchanged (5G never ran past latency 160); (iii) CCSDS **effort** must be quoted from the T = 155 rows (§6.3; −48% / −67% at the lowest SNR); (iv) worst case drops from 100–125k to **16,635 BP iterations, latency 155** (§6.5). Origin of the old T = 1000: phase-3 setup, "generous budget" (commit 488495b). | **decided** |
| D7 | **Table I scope (author, 2026-12-10):** the prune-timing variant (prune before the children's BP chunk, ablation v03 in `RESULTS/isit_ablation/`, job 607703) is **not a Table I row**; the text states that pruning after the BP chunk matters, quoting the v03 ratio (note: v03 peaks at 128 decoders, not 256). | decided |
| D3 | **Effort plots**: dashed = BP iterations only; solid = BP iterations + S1 scoring, counted as 1 BP iteration per scored candidate per prune. Text: "scoring one candidate costs about as much as one BP iteration (Bethe terms over all edges + clamp path metric)". **No timing results.** | data partly missing → §9, TODO T3 |
| D4 | CCSDS reference curves and AED curves are supplied by the author. | placeholders `[AUTHOR-REF]` |
| D5 | Figures: **Fig. A** 5G waterfall (FER + effort), **Fig. B** pruning (FER vs W0 per score + AUC table), **Fig. C** both CCSDS codes in one plot, **Table I** split/prune/stop rules. ~5 pages. | – |

> **DECIDED (revised): beam width B = peak concurrent decoders; no hard cap. The current headline is B = 256; W0 = 64 is B = 128.**
> (The facts below remain correct; the "required change" bullet is superseded: no cap is required.)
> Facts (verified in the code and the result files):
> - Today the beam is unpruned before the first prune: 1, 2, 4, …, 128 kept paths, each splitting; the prune fires when
>   the running set exceeds W0, so **the round before the first prune runs 2·W0 = 256 decoders** (minus frozen paths).
>   `oracle.prune_stats.peak_active_paths_max = 256` in all four headline tasks [NEW: PS 0005–0008 result.json]; HO §2
>   "Notes", §5. The first prune cuts 2·W0 → W (256 → 64). Candidates at the first prune: 245 / 244 / 243 / 242 per
>   pruned frame [NEW: `first_prune_candidates_sum / first_prune_trials`].
> - After the first prune W = 64 kept paths split, so 2W = **128 decoders run per round** (127.2 candidates per later
>   prune in the W0 64 all-stage dump [NEW]) — already within the cap.
> - Peak 256 occurs only on frames that reach the first prune: 1.2e-2 / 2.1e-3 / 2.4e-4 / 1.8e-5 of frames [HO §4.0].
> - **Required change (TODO T0):** cap the concurrent decoders at B = 128 by pruning / limiting the children *before*
>   the first-prune round instead of after it; then rerun the headline points. Until then every "S1, W0 128" number in
>   this file is tagged **(B = 256)**.
> - Existing runs that already respect B = 128 (peak 128): **S1 W0 64** [PS 0001–04] 4.89e-4 / 7.70e-5 / 1.12e-5 / 1.12e-6
>   (1.15 / 1.32 / 1.36 / 1.10× the old W0 1024) and **S2 W0 64** [PS 0017–20] 5.07e-4 / 6.34e-5 / 8.95e-6 / 1.20e-6
>   (1.19 / 1.08 / 1.09 / 1.18×) [HO §4.0]. These bracket what the capped decoder should reach (prune-before-run of the
>   256 children is a different trajectory: the 256-round becomes a 128-round, with a score evaluated one chunk earlier).
> - Apply the same convention to the comparisons: old W0 1024 → peak 2048, EC 256 leaves, aSCED-48 = 16 in parallel
>   (fixed_sequential, mpg 16) [HO §5].

---

## 1. Section → claim → figure/table map

| Paper section | Main claim | Figure / table | Main tags |
|---|---|---|---|
| I Introduction | BP errors are mostly detected non-convergence; ED is predesigned + costly; beam = adaptive aSCED | Intro (ii) table [BPD] |  [BPD], [GATED], [HO §4.1] |
| II Preliminaries | notation, L_c, BP, effort/latency/B_max | – | HO §2, §3 |
| III Beam search decoder | structure, split, prune (S1 from BP state; SCL link), stop, discussion vs AED/aSCED, EC remark | Algorithm 1 (pseudocode HO §2); Table I (rules) | [BR], [OPT], [PS], [TC], [ES], [ECPS] |
| IV-A Splitting/pruning rules | max_unsat > min|L|; after-chunk > split-time; S1 ≫ #unsat/SCL PM/qbeam; genie bound | **Table I**, **Fig. B** (+ AUC table) | [BR], [OPT], [PS], [QB], [RPT] |
| IV-B CCSDS | S1 cuts FER at equal W0 on both codes; small W0 suffices on (128,64) only | **Fig. C** | [CS1], [CS1F] |
| IV-C 5G | headline vs BP / aSCED-48 / old beam / OSD-4; IR + state nodes; (optional) beam+aSCED | **Fig. A** | [PS], [FPW], [REF], [GATED], [OSD], [BR], [BAX], [TU] |
| III-E / IV (complexity) | BP is the gate; split frames need ~1 round; rare heavy effort tail; CCSDS no-codeword frames hit the budget | text + optional **Table II** (§6.5) | [SS], [CAP] |
| V Conclusion | – | – | – |

---

## 2. Introduction

**(i) Beam search for qLDPC.** Ye, Wecker, Delfosse, "Beam search decoder for quantum LDPC codes", arXiv:2512.07057;
PRX Quantum 7, 033002 (2026): BP + branching on a VN + keep the best paths, to fix BP non-convergence caused by
degeneracy. Their path score (iteration-averaged Σ|LLR| over unclamped VNs, App. B Alg. 3) is our named comparison
`qbeam` [QB] (§6.2). Literature beyond this: separate agent (TODO T9).

**(ii) Classical FEC: BP errors are mostly non-convergence (detected).**
**DONE — [BPD] `RESULTS/bp_detected/`** (README.md, tables.md, per-point JSON; scripts `sweeps/bpdet_*`). Plain
NMSA-0.75 flooding BP (= the beam's root BP), both caps on the same noise, all-zero codeword; ≥ 200 detected FE per
point except CCSDS top SNR at cap 1000 (95 / 138 FE, frame cap) and BG1 1.7/1.85 dB (wall-time limited, < 200 FE, see table).

Undetected share of BP frame errors (in brackets: ML-type undetected / undetected):

| Code (n_tx) | Eb/N0 points | cap 32 | cap 1000 |
|---|---|---|---|
| 5G BG2 Z11 (132) | 3 / 4 / 5 dB | 0.7 / 1.4 / 1.5% | 2.0% (11/37) / 5.8% (1/14) / 6.1% (0/13) |
| 5G BG2 Z32 (512) | 2.25 / 2.75 / 3.25 | 0.3 / 1.4 / 5.6% | 1.4% / 6.4% (7/14) / 9.1% (10/20) |
| 5G BG2 Z64 (1024) | 1.8 / 2.2 / 2.6 | 0 / 0.5 / 1.0% | 0 / 0.5 / 1.0% |
| 5G BG2 Z104 (2080) | 1.55 / 1.85 / 2.1 | 0 / 0 / 2.0% | 0 / 4.3% (7/9) / 10.7% (18/24) |
| CCSDS (128,64), (256,128) | 3 points each | 0 | 0 (95% upper bounds 0.1–5%) |
| 5G BG1 Z96 (4224) | 1.5 / 1.7 / 1.85 | 0 | 0 / 0.9% (0/1) / 0 — **1.7 / 1.85 dB incomplete: 141 (cap 32, 1.85) / 113 / 12 detected FE, 6 h wall limit; below the 200-FE rule, do not quote** |

FER spans ~1e-2 … 1e-5 (cap 32); cap 1000 lowers FER 2–50×. Wrong codewords have weight 12–30.
**Verdict for (ii):** ≥ 89% of BP frame errors are detected (non-convergence) at every point, for all codes and
lengths tested (n = 128 … 4224). But "rarely undetected" is code-dependent, not length-dependent: CCSDS shows none;
5G BG2 shows undetected errors at every n, growing with SNR and with the iteration cap (more iterations fix detected
failures but not undetected ones) up to ~6% (n = 132) and ~11% (n = 2080) at cap 1000. Phrase: "the vast majority of
BP failures are detected non-convergence", citing MacKay (IEEE T-IT 45(2), 1999: all errors on Gallager codes were
detected) and Richardson (Allerton 2003: error floors from trapping sets, i.e. detected failures).
**Link to the beam:** on n = 132 the undetected errors at high SNR are mostly NOT ML (0/13 at 5 dB, cap 1000): BP
converged to a wrong, less likely codeword. A BP-gated decoder (beam, EC, aSCED) accepts these; they are the
"initial BP wrong accepted" class (38% of EC FE at 4.5 dB [REL]) and part of the beam's residual early-stop errors —
a candidate future-work item (verify the BP codeword, e.g. the EC discrepancy gate [ECG]).

Earlier indirect indications (superseded by [BPD]; consistent with it):
- Behind the 8-iteration gate, BP-32 converged to a wrong codeword in 2 / 0 / 1 / 3 of the gated frames; rate 1.1e-6
  at 4.5 dB vs BP-32 FER 1.14e-4 [HO §5 "Gated-aSCED caveats", [GATED]; BP FER [REF]] → ~1% undetected at 4.5 dB.
- In [BAX], BP-5 converged to a wrong word in 0 / 2 / 5 / 18 frames out of 1.0e6 / 7.4e6 / 6.4e7 / 7.302e8 [HO §4.6].
- Caveat for the story: the undetected share **grows with SNR** among the residual errors of strong decoders: EC errors
  "initial BP converged wrong and accepted" = 7 / 19 / 38% of EC FE at 3.5 / 4.0 / 4.5 dB [REL]. Any BP-gated decoder
  (beam included) inherits these; phrase (ii) as "most BP errors", not "all".

**(iii) Ensemble decoding (AED, aSCED)** fixes non-convergence with many suboptimal decoders but (a) the ensemble is
predesigned and ignores the decoder state for the received word, (b) it costs a lot: aSCED-48 ungated 849–875 BP
it/frame [REF]; even behind a BP gate, per BP-failed frame ≈ 1460–1510 it [HO §5].

**(iv) Beam search = adaptive aSCED.** Runs only the initial BP on most frames: the tree is entered on 39.8 / 21.5 /
9.2 / 3.1% of frames (root BP-5 not converged; W0 256 run, identical for any W0 / score) [HC: BS 0021–24, HO §4.1];
otherwise the initial BP state chooses the split VN (most unsatisfied checks) and ranks the branches (Bethe free
energy + clamp path metric). Average effort 114 / 29.1 / 7.84 / 3.94 BP it/frame vs plain BP-32 6.21 / 4.82 / 4.01 /
3.48 [PS, REF]. Be explicit that a split frame is expensive: (beam − BP effort)/BP failure rate ≈ 5300 / 5600 / 5000 /
3900 extra it per failed frame vs ≈ 1460–1510 for aSCED-48 [HC, HO §5] — the beam wins on average because it is BP
on almost every frame and its search is targeted.

**(v) Three questions:** when to stop, where to split, how to prune. (The HO also treats "BP gate" and "when to start
pruning" (W0); fold them into split/prune.)

---

## 3. Preliminaries

- **Codes.** 5G NR BG2, Z_c = 11: H 88 × 154, VNs 0–21 = punctured state VNs, k = 66, n_tx = 132, R = 1/2 (plain H; the
  22 degree-1 IR VNs of H_ext 110 × 176 are an ablation only). CCSDS (128,64) and (256,128), plain H, no puncturing. [HO §3]
- **Channel.** BPSK/AWGN, random codewords, σ² = 1/(2R·Eb/N0), R = k/n_tx; LLR L_ch,i = L_c·y_i with
  **L_c = 4R·Eb/N0 (linear)**; at R = 1/2 the sweeps pass L_c = 2·10^(Eb/N0[dB]/10) (5·L_c = 19.95 at 3.0 dB in
  `accept_max_discrepancy`) [HO §2 "D/L_c normalisation"; NEW: PS 0005 result.json]. Punctured VNs: L_ch = ±1e-10.
- **BP.** NMSA (min-sum, normalisation 0.75), flooding, syndrome early stop, everywhere (beam, EC, aSCED, plain BP). Clamp
  = prior of the split VN replaced by ±30 (not a hard clamp under min-sum) [HO §2].
- **FER.** Error if any of the decoder's n positions (incl. punctured) is wrong (upper-bounds info-bit FER) [HO §3].
  ≥ 300 FE per beam point (300–495) [HO §3, CS1].
- **Effort E** = BP iterations summed over all paths that ran in the frame (pruned paths included; converging paths
  count the iterations actually run), averaged over frames; same definition for EC and aSCED (sum over members)
  [HO §2]. Scoring cost not included (→ D3, §9).
- **Latency** = Σ_rounds chunk length (full chunk counted even if all paths converged early) — differs from EC's
  actual-iteration counting [HO §2, §8.6]. Not used in the paper (author: latency distribution later, TODO T6).
- **Beam width B** = peak number of concurrent BP decoders (decided, no hard cap; box §0); **W** = kept paths after a prune; B_max = measured peak.
- **Channel discrepancy** D(x) = Σ_{i: x_i ≠ sign L_ch,i} |L_ch,i| (= −log-likelihood ratio to the hard decision);
  output = min-D codeword among those found (ML among the found).

---

## 4. Beam Search Decoder (Section III)

**Algorithm 1** = HO §2 pseudocode (verified against lib `Beam_Search_Decoder.cpp`; headline lib `feature/prune-scores`
@2b0c7a3). Round r: every live path runs I = 5 warm-started NMSA iterations → converged paths freeze (leave the beam,
D computed) → stop test → if |P| > (first prune ? W0 : W) score all candidates and keep the W best → every survivor
splits on one VN (two children with ±30 priors). Output min-D frozen codeword; failure = best active path.

**4.1 General structure + SCL link.** The beam is a list decoder over BP states: like SCL it keeps the W most likely
partial "paths" (here: sets of clamped bits), but the decisions are taken by BP on the whole graph rather than in a
fixed bit order. S1's channel term `pm_ch` = Σ_{j ∈ clamps} ln(1 + exp(−(1−2u_j)·L_ch,j)) **is the SCL path metric
restricted to the clamped bits**, evaluated with the channel LLR [HO §2]. **The plain SCL path metric (with the
posterior LLR at split time, `pm_tot`) fails as a prune score**: within-stage AUC 0.46–0.61 (0.48 at W0 64, 3.0 dB),
worse than #unsat (0.63–0.72), because the split VNs are the least reliable ones (L_j ≈ 0 after 5 it, so PM ≈ ln 2 per
clamp) [PS tables.md; HO §4.4 "Negatives"].

**4.2 Where to split.** `max_unsat`: VN in the most unsatisfied checks (ties → smaller |L_tot|, then index), all VNs
incl. punctured state VNs eligible. Beats the QEC-style min|LLR| rule under both prune timings (Table I).

**4.3 How to prune.** Prune *after* the children ran one BP chunk (not right after the split); score
**S1 = B + 2·PM_ch**, B = −log Z_Bethe from the messages (priors incl. clamps). Rationale: the ±30 clamp prior absorbs
the clamped bits' channel likelihood into the Bethe factors, so −log P(y, x_J = u_J) ≈ B + PM_ch; the free 2-feature
conditional-logit fit gives the ratio 1.9 (0.586/0.310), 2 is used — one fitted scalar, no other training [PS
`offline_pooled.json` → clogit_2; HO §2]. Applied at **every** prune (first-prune-only S1F ≈ genie-first-only, worse).
Cost ≈ 1 BP iteration per candidate per prune (D3).

**4.4 When to stop (esD5K5).** Stop at the first frozen codeword with D ≤ 5·L_c (Σ_{flipped}|y_i| ≤ 5 in BPSK units,
SNR-free); otherwise stop K = 5 rounds after the first freeze (or at 64 distinct codewords, never binding); output min D.
Feature AUC of D/L_c for "first codeword is wrong" 0.983–0.991; median D/L_c ≈ 3.3–3.7 (correct) vs ≈ 9–10 (wrong) [ES].
Hard budget: each path runs at most **T = 155** BP iterations (≤ 30 split rounds); frames without a frozen codeword by then
output the best active path (detected failure). T = 155 adds no frame errors on any code [BC] (D6).

**4.5 Discussion: vs AED / aSCED.** Adaptive vs predesigned ensemble: the beam's "ensemble members" (clamp patterns) are
generated from the current BP state and pruned by a likelihood score; AED/aSCED members are fixed offline. Effort:
headline = 3.09 / 2.55 / 1.53 / 1.08× aSCED-48 behind the BP-fail gate and 0.71 / 0.51 / 0.47 / 0.67× behind the
8-iteration gate [HC, HO §4.0/§5]; FER 0.12–0.35× aSCED-48 (§6.3). AED curves: `[AUTHOR-REF AED]` (no AED numbers in
our results except the CCSDS AED-16 in [SUM] §2b — use the author's curves).

**Remark (EC = Ziv's explore-then-complete; proposed placement: one remark here, one results sentence).** EC explores
2^8 unpruned branches and completes each leaf by BP-guided decimation (no pruning). Sentence: "Spending more effort
helps: an explore-then-complete variant reaches 1.4–1.9× OSD-4, 1.3–2.0× below the beam's FER, at 7–22× its BP
iterations." Numbers: ref EC 1.76 / 1.81 / 1.91 / 1.76× OSD-4, S1-ranked R10 EC 1.50 / 1.40 / 1.56 / 1.82×; beam / R10 EC
= 1.32 / 1.81 / 2.04 / 1.62; EC effort / beam = 14.7 / 19.2 / 17.9 / 7.1× (ref) and 17.0 / 22.3 / 20.7 / 8.2× (R10)
[ECPS, HC; HO §4.6, §8.17]. EC with exploration pruned to 32 is dominated by the beam on both axes [ECPS].

---

## 5. Table I — split / prune / stop rules (one table; Section IV-A)

FER ratio vs the stated baseline at 3.0 / 3.5 / 4.0 / 4.5 dB (5G, unless stated); effort ratio in brackets.

| Rule (change) | Baseline | FER ratio | Effort × | Source |
|---|---|---|---|---|
| **Split** max_unsat (prune after chunk, unsat score) | min\|L\|, same pruning | 0.62 / 0.50 / 0.52 / 0.73 | 0.73–0.99 | [BR] 0025–28 vs 0017–20 (bw16, tc1) |
| Split max_unsat (split-time pruning) | min\|L\| | 0.68 / 0.63 / 0.52 / 0.53 | 0.44–0.94 | [BR] 0009–12 vs 0001–04 |
| Forbid state VNs as split candidates | all VNs (max_unsat) | 1.35 / 1.61 / 1.80 / 1.29 | – | [BR] 0029–32 vs 0025–28 |
| **Prune timing** after chunk (channel_llr score) | split time | bw16 0.76 / 0.79 / 0.89 / 0.65 (2.5–4.0 dB) | 1.07–1.47 | [OPT, OR] |
| **Prune score** unsat_checks (after chunk) | channel_llr | bw16 0.60 / 0.52 / 0.46 / 0.47 (2.5–4.0 dB) | 0.08–0.50 | [OPT] |
| **Prune score S1** at equal W0 = 64 | unsat_checks | 0.53 / 0.56 / 0.63 / 0.58 (±.04–.05) | ≈ 1 (≤ 1.5%) | [RPT], [PS] |
| S1 W0 128 (B = 256) | unsat_checks W0 1024 | 1.05 / 1.25 / 1.15 / 1.03 | 0.56 / 0.67 / 0.83 / 0.98; B_max 256 vs 2048 | [PS, HC] |
| qbeam (Ye et al.) at W0 64 | unsat_checks W0 64 | 0.94 / 1.01 / 1.08 / 1.01 (tie) | ≈ 1 | [QB] |
| **Stop** esD5K5 | tc1 (first codeword) | 0.46 / 0.34 / 0.25 / 0.22 | 7.6 / 4.3 / 1.8 / 1.1 | [TC 0057–60, BS 0021–24] (W 64 W0 256, unsat) |
| tc8 (8 distinct codewords) | tc1 | 0.45 / 0.32 / 0.22 / 0.14 | 154 / 204 / 148 / 67 | [TC 0021–24] |
| esD5K5 on CCSDS | tc1 | 0.95–1.11 (neutral) | 1.25–2.47 | [CS1] |

Combined (old rules → acu · max_unsat, bw16 tc1): FER 1.03e-2 → 2.83e-3, 1.91e-3 → 4.34e-4, 2.75e-4 → 5.74e-5,
2.70e-5 → 9.72e-6 (ratio 0.27 / 0.23 / 0.21 / 0.36) [BR]. Caveats: rules were tuned in different configs (bw16 tc1,
oracle runs on H_ext at 2.5–4.0 dB, W 64 W0 256 for the stop); state this in the caption. Two repeats of acu ·
max_unsat bw16 ([BS] vs [BR]) differ by 2.7σ at 3.0 and 4.0 dB (HO §8.4) — do not pool them. Negative results for one
sentence: split_top_k 2, keep-alive, cold restart, hard clamp, more root BP (20 it), IR-first splitting [HO §6 table].

---

## 6. Numerical results (Section IV)

### 6.1 Setup sentence
NMSA-0.75 flooding, 5 it/round, T = 155 (D6; FER runs at T = 1000 are equivalent), ≥ 300 FE/point, random codewords; OSD-4 as ≈ ML reference on 5G (ML lower
bound 1.954e-4 / 2.636e-5 / 2.839e-6 / 3.473e-7) [OSD].

### 6.2 Splitting rules and pruning metric — Fig. B + AUC table

**Claim.** Pruning quality, not width, is the bottleneck: a genie that keeps the correct path at every prune with
W0 64 (B_max 128) is 0.73 / 0.83 / 0.95 / 1.07× the old score at W0 1024 (B_max 2048) [PS, HC]. S1 recovers most of
that gap (56–95% of the log-FER gap at W0 64 [HC]); the old remedy (huge W0) becomes unnecessary on 5G.

**Fig. B (left): FER vs W0, W = 64, per score** (data [RPT] `numbers.json → fer`; existing plot
`docs/prune_criteria_report/figures/fig_fer_vs_w0.pdf`, or `RESULTS/prune_scores/fer_vs_fpw.png`). FER (FE) at 3.0 / 4.0 dB:

| score \ W0 | 64 | 128 | 256 | 512 | 1024 |
|---|---|---|---|---|---|
| unsat_checks (old) | 9.21e-4 (435) / 1.78e-5 (337) | 7.02e-4 (422) / 1.40e-5 (314) | 6.32e-4 (445) / 1.12e-5 (321) | 4.84e-4 (431) / 8.55e-6 (318) | 4.25e-4 (422) / 8.22e-6 (309) |
| qbeam [QB] | 8.66e-4 (427) / 1.92e-5 (314) | 7.50e-4 (441) / 1.42e-5 (322) | – | – | 4.52e-4 (449) / 8.70e-6 (313) |
| **S1** | 4.89e-4 (423) / 1.12e-5 (321) | **4.44e-4 (432) / 9.43e-6 (319)** (peak 256) | – | – | – |
| S2 (3-feature clogit) | 5.07e-4 (407) / 8.95e-6 (314) | – | – | – | – |
| genie first prune (G1) | 7.58e-4 (411) / 1.40e-5 (315) | 6.81e-4 / 1.12e-5 | – | – | – |
| **genie every prune (GA)** | 3.09e-4 (437) / 7.78e-6 (302) | – | – | – | – |
| OSD-4 | 2.245e-4 / 2.957e-6 | | | | |

(3.5 / 4.5 dB in [RPT] Table `tab:fer` and HO §4.4.) Equivalent W0 of the old score reached by S1 W0 128: 807 / 565 /
398 / 540 [PS].

**AUC table (Fig. B right or inline table)** — offline exact replay of the first prune, W0 = W = 64, within-stage AUC
of the correct candidate at 3.0 / 3.5 / 4.0 dB, and correct paths lost at the first prune (3.0 dB, F64, of 1046 events)
[PS tables.md; QB `offline_new.json`]:

| score | AUC 3.0 / 3.5 / 4.0 | lost /1046 |
|---|---|---|
| pm_tot (plain SCL path metric) | 0.480 / 0.499 / 0.546 | 559 |
| channel_llr (D of hard decision) | 0.538 / 0.541 / 0.574 | 497 |
| unsat_checks (old) | 0.719 / 0.697 / 0.673 | 227 |
| qbeam (Ye–Wecker–Delfosse) | 0.725 / 0.699 / 0.692ᵃ | 173 |
| bethe_msg | 0.808 / 0.772 / 0.721 | 146 |
| **S1 = bethe_msg + 2·pm_ch** | **0.883 / 0.865 / 0.844** | **59** |
| S2 (clogit, 3 features) | 0.898 / 0.887 / 0.877 | 42 |
| GBT / MLP (offline only) | 0.933 / 0.913 / 0.921; 0.927 / 0.921 / 0.928 | 23 / 25 |

ᵃ 4.0 dB qbeam from a 12M-frame dump, not the same frames as the other rows [QB; HO §8.10]. Later prunes (real W0 64
run, 3.0 dB): lost first | later = unsat 106 | 104, S1 26 | 11, qbeam 80 | 108 [PS, QB] → S1 cuts first-prune losses 4×
and later-prune losses 9×. Alternative figure: `docs/prune_criteria_report/figures/fig_offline_loss_vs_w0.pdf` (loss vs
W0 per score). AUC ranges over all cells [RPT `auc_ranges`]: unsat 0.632–0.733, S1 0.833–0.946.

Supporting statements:
- "Coin flip" wording is only literally true for split-time + channel_llr and for error frames; for after-chunk +
  unsat the first-prune hazard is 0.22–0.30 vs random 0.38–0.46. Safe wording: "the standard scores rank the correct
  path barely better than chance" [HO §4.3 qualifier, §8.5].
- qbeam ranks like #unsat because it measures BP confidence, not the branch posterior (our interpretation) [QB].
- Learned scores: S3 (24 features) in the decoder = 0.93 / 0.99 / 0.92 / 0.93× S1 (noise); headroom to the genie
  GA/S2 = 0.61–0.91 → at most ~0.05–0.1 dB [PS]. Keep S1 (training-free up to one scalar).
- Residual under the genie is the stop rule: GA non-ML errors are all SURVIVED_NOT_FOUND (186 / 167 / 188 / 203 FE) [PS].

**Caveats.** S1 weight fitted on 5G dumps at 3.0–4.0 dB (FER runs use fresh frames). Scoring cost not in the effort
(D3, §9).

### 6.3 CCSDS codes — Fig. C (both codes in one plot)

**Claim.** With the 5G weight (not refitted) S1 cuts the FER of the old score at equal W0 = 128 by 2.3–6× on (128,64)
and 1.3–1.9× on (256,128); on (128,64) S1 W0 128 matches the old W0 1024 at 1/8 of its peak, on (256,128) it does not
(needs W0 1024: then 0.76–0.87× the old W0 1024). Transferable claim: **"S1 reduces the first-prune width needed"**,
not "a small W0 suffices" [CS1, CS1F].

FER (FE) · effort [CS1 `summary.json`; CS1F `fer_summary.json`]. Curves for Fig. C: A (S1 W0 128, headline), C (old W0
1024), optionally G (S1 W0 1024, 256 only), OSD-4 (128 only), `[AUTHOR-REF CCSDS]` (author's reference curves).

| CCSDS(128,64) | 3.0 | 3.5 | 4.0 | 4.5 | 5.0 dB |
|---|---|---|---|---|---|
| A: S1 W0 128 (B = 256) | 3.29e-3 (474) · 520 | 3.82e-4 (399) · 86.5 | 2.98e-5 (357) · 12.3 | 1.46e-6 (305) · 2.72 | 4.12e-8 (300) · 1.63 |
| **A @ T = 155** [BC] (FER · effort · effort incl. scoring) | 3.23e-3 (444) · 275 · 304 | 3.99e-4 (427) · 60.3 · 65.5 | 2.90e-5 (364) · 10.2 · 10.7 | 1.50e-6 (304) · 2.62 · 2.66 | 4.31e-8 (300) · 1.63 · 1.63 |
| C: old W0 1024 (B_max 2048) | 3.74e-3 (409) · 813 | 4.92e-4 (430) · 159 | 3.54e-5 (358) · 21.3 | 1.70e-6 (305) · 3.37 | 4.48e-8 (301) · 1.65 |
| D: old W0 128 | 7.59e-3 (413) | 1.20e-3 (414) | 1.09e-4 (447) | 7.08e-6 (315) | 2.54e-7 (300) |
| OSD-4 (near ML) | 1.43e-4 (301) | 1.13e-5 (300) | 5.79e-7 (300) | 2.74e-8 (300) | – |
| A / C | 0.88 | 0.78 | 0.84 | 0.86 | 0.92 |
| A / OSD-4 | 23 | 34 | 51 | 53 | – |
| **effort A / C @ T = 155** [BC; C est.] | 0.40 | 0.42 | 0.50 | 0.79 | 0.96 |
| (effort A / C @ T = 1000, old) | 0.65 | 0.55 | 0.58 | 0.80 | 0.98 |

| CCSDS(256,128) | 2.5 | 3.0 | 3.5 | 4.0 dB |
|---|---|---|---|---|
| A: S1 W0 128 (B = 256) | 1.57e-2 (356) · 2540 | 1.33e-3 (362) · 307 | 5.25e-5 (379) · 28.4 | 8.18e-7 (302) · 4.25 |
| **A @ T = 155** [BC] (FER · effort · effort incl. scoring) | 1.53e-2 (420) · 838 · 930 | 1.29e-3 (425) · 162 · 174 | 5.32e-5 (352) · 22.7 · 23.5 | 8.33e-7 (302) · 4.17 · 4.20 |
| C: old W0 1024 | 1.17e-2 (435) · 3090 | 9.82e-4 (425) · 431 | 3.35e-5 (351) · 38.9 | 4.58e-7 (302) · 4.74 |
| G: S1 W0 1024 | 1.02e-2 (399) · 2960 | 8.52e-4 (412) · 422 | 2.56e-5 (337) · 38.6 | 3.59e-7 (300) · 4.73 |
| D: old W0 128 | 2.06e-2 (365) | 1.80e-3 (366) | 8.31e-5 (495) | 1.55e-6 (303) |
| A / C ; G / C | 1.34 ; 0.87 | 1.35 ; 0.87 | 1.56 ; 0.76 | 1.79 ; 0.78 |
| A / D | 0.76 | 0.74 | 0.63 | 0.53 |
| **effort A / C ; A / G @ T = 155** [BC; C, G est.] | 0.45 ; 0.45 | 0.49 ; 0.49 | 0.64 ; 0.63 | 0.89 ; 0.89 |
| (effort A / C @ T = 1000, old) | 0.82 | 0.71 | 0.73 | 0.90 |
| **effort A @ T = 155 / gated aSCED-31, 8-it ; BP-fail gate** (A incl. scoring in brackets) | 4.1 (4.5) ; 8.0 (8.9) | 2.5 (2.7) ; 6.3 (6.8) | 1.4 (1.4) ; 3.5 (3.6) | 0.93 (0.94) ; 1.4 (1.4) |
| (same @ T = 1000, old: 8-it ; BP-fail) | 12.4 ; 24 | 4.8 ; 12 | 1.7 ; 4.4 | 0.95 ; 1.4 |

**Findings / caveats for the text.**
- **Effort for Fig. C = the T = 155 rows** (D6); the T = 1000 A rows are equivalent in FER (ratios 0.94–1.06) but
  include no-codeword frames running to latency 1000.
- **Effort ratios recomputed at T = 155 (2026-12-09), all decoders at the same budget.** A = measured [BC]. C and G
  were not rerun: their T = 155 effort is estimated from the exact round histograms of their T = 1000 runs (each round
  beyond 30 costs 128 paths × 5 it., 64 × 5 once all n VNs are clamped; `sweeps/budgetcap_effort_estimate.py`). The
  estimator reproduces A's measured T = 155 effort within −1.3…+3.2% at all 9 points. C and G keep their FER at T = 155:
  0 successful frames needed > 30 rounds (1 frame for G at 2.5 dB). aSCED-31 gated efforts: 8-it 205 / 64.5 / 16.4 / 4.46,
  BP-fail 105 / 25.5 / 6.47 / 3.01 [HO §6 CCSDS table].
- **Text:** at the same budget A needs **0.40–0.50× the effort of the old W0-1024 beam** on (128,64) at 3–4 dB (it had
  0.55–0.65× at T = 1000), and **0.45–0.64× of C/G** on (256,128) at 2.5–3.5 dB, converging to ≈ 0.9–1 at the highest
  SNR. Versus gated aSCED-31 on (256,128): **4.1 → 0.93× (8-it gate)** and 8.0 → 1.4× (BP-fail gate), down from
  12.4 / 24× at T = 1000; the beam is cheaper than the 8-it-gated aSCED-31 only at 4 dB.
- (128,64): A is still 23–53× above OSD-4 (near ML) → the beam is far from ML on this code; the only aSCED-31 reference
  for (128,64) is a constructed, ungated ensemble — weak; do not sell "0.01–0.14× aSCED-31" [CS1; HO §8 caveats].
- (256,128): no ML reference (OSD-3/4 ML-certain 0/1282 and 1/622 FE) → no "gap to ML" claim [CS1].
- Why (256,128) needs a larger W0: not the weights (robust refit ratio 2.06 vs 1.89 on 5G; ≤ 8–9% offline gain), not
  candidate generation (correct path always among the candidates), but S1's ranking at **later** prunes: 57–78% of
  S1's errors, AUC 0.79–0.83 vs 0.86–0.90 at the first prune [CS1F] → open problem (TODO T7).
- 87–100% of CCSDS errors are PRUNED (5G: mostly SURVIVED_NOT_FOUND) → early stop is FER-neutral there (Table I) [CS1].
- CCSDS(256,128) genie row (0 FE in 1e10 frames at 4.0 dB) is a probable artifact — never plot it [CS1F; HO §6 2e].

### 6.4 5G code — Fig. A (FER + effort)

**Claim** (headline numbers: B = 256 — T0). The headline beam reaches **0.12–0.35× the FER of aSCED-48** (0.41 / 0.29 dB at FER 1e-4 / 1e-5) and
**2.0–3.2× OSD-4** (0.22 / 0.25 dB), matching the old beam (W0 1024, B_max 2048) within 3–25% at B_max 256 and
0.56–0.98× its effort; average effort 1.1–3.1× aSCED-48 behind a BP-fail gate and 0.47–0.71× behind the 8-it gate
[PS, HC; HO §4.0].

Fig. A curves (FER panel; effort panel dashed = BP it, solid = + scoring per D3):

| Curve | 3.0 | 3.5 | 4.0 | 4.5 dB | Effort (BP it/frame) | Source |
|---|---|---|---|---|---|---|
| Plain BP (NMSA, 32 it) | 2.10e-2 (229) | 4.37e-3 (237) | 8.60e-4 (231) | 1.14e-4 (1507) | 6.21 / 4.82 / 4.01 / 3.48 | [REF] |
| aSCED-48 (FER pooled, ungated) | 3.74e-3 (794) | 4.67e-4 (725) | 4.33e-5 (970) | 2.99e-6 (353) | – (never use ungated 849–875) | [REF] |
| aSCED-48 effort, BP-fail gate | | | | | 36.8 / 11.4 / 5.14 / 3.64 | [GATED] |
| aSCED-48 effort, 8-it gate | | | | | 160 / 56.5 / 16.9 / 5.87 | [GATED] |
| Old beam: unsat, W0 1024 (B_max 2048) | 4.25e-4 (422) | 5.84e-5 (378) | 8.22e-6 (309) | 1.02e-6 (305) | 205 / 43.6 / 9.44 / 4.04 | [FPW 0017–20] |
| **Beam: S1, W0 128 (B = 256)** | **4.44e-4 (432)** | **7.28e-5 (447)** | **9.43e-6 (319)** | **1.06e-6 (300)** | **114 / 29.1 / 7.84 / 3.94** | [PS 0005–08] |
| (opt.) Beam (peak 256) + aSCED-48, effort-triggered union | 3.51e-4 (351) | 4.55e-5 (337) | 5.53e-6 (354) | 6.44e-7 (470) | 195 / 48.9 / 11.1 / 4.27 | [BAX]; confirmed on fresh frames [TU] §8 (3.5 / 4.0 / 4.5 dB: 4.47e-5 / 4.99e-6 / 7.09e-7) |
| OSD-4 (≈ ML) | 2.245e-4 (301) | 2.855e-5 (300) | 2.957e-6 (300) | 3.580e-7 (300) | – | [OSD] |
| AED | `[AUTHOR-REF AED]` | | | | | author |

Ratios (±1σ) [HC, HO §4.0]: S1 W0 128 / aSCED-48 = 0.119 / 0.156 / 0.218 / 0.353; / OSD-4 = 1.98 / 2.55 / 3.19 / 2.95;
/ old W0 1024 = 1.05 / 1.25 / 1.15 / 1.03. Effort / gated aSCED-48 = 3.09 / 2.55 / 1.53 / 1.08 (BP-fail) and 0.71 / 0.51 /
0.47 / 0.67 (8-it). Existing plot: `RESULTS/prune_scores/fer_vs_ebn0.png`; [RPT] `fig_waterfall_decomp.pdf` (b) splits
FER by oracle outcome (useful if space allows).

**IR and state (punctured) nodes — paragraph for this subsection.**
- State VNs (22 punctured, 14% of VNs) are the best split candidates: max_unsat puts 38% of its splits on them (H, bw16,
  3.5 dB; 53% at W 64 W0 1024 + early stop), min|L| 12–15%; forbidding them costs 1.29–1.80× FER [BR, FPW; HO §4.2].
  Mechanism: a punctured VN has L_ch ≈ 0, so with a channel-LLR score its two children tie (|L_ch| = 1e-10) and the prune
  falls back on the parent's hard decision [HO §4.2]; for `pm_ch` a punctured clamp costs exactly ln 2 [HO §2].
- IR VNs (H_ext = H + 22 degree-1 punctured IR VNs): helped nothing under the final rules (H/H_ext 0.89–1.23, neutral);
  under the old rules plain H was better (0.69–0.86× H_ext); IR-first splitting is 1.14–1.39× worse than all-VN min|L|
  and 1.9–2.6× worse than acu · max_unsat [BR 0073–80; PAGE; HO §6 table]. → Final decoder uses plain H.
- **Sentence for the text (author, 2026-12-10):** "We also tested appending the 22 degree-1 IR VNs (H_ext): under the final rules they neither help nor hurt (FER ratio H/H_ext 0.89–1.23), so the decoder uses the plain H; X% of all splits fall on the 22 punctured state VNs (14% of the VNs), and forbidding them costs 1.17× FER." **X = 53.5% at 3.0 dB, 44.8% at 4.0 dB** (headline, share of all split operations, counter `split_counts_by_vn_type`, ablation job 607703 v00; T = 1000 runs: 53.6 / 50.6 / 44.8 / 33.7% at 3.0–4.5 dB; on the transmitted path only: 38.7 / 23.9%). Forbidding them (ablation v02, same noise): FER 1.17 ± 0.08 / 1.17 ± 0.09× — the older 1.3–1.8× was the bw16 config [BR]; quote 1.17× [docs/isit/tables/TABLES.md].
- Early-stop threshold is SNR-free in BPSK units (Σ_{flipped}|y_i| ≤ 5); for another rate use L_c = 4R·Eb/N0.

**Caveats.** Gain over aSCED-48 shrinks with SNR (0.12 → 0.35); at 4.5 dB esD5K5 leaves 1.52× vs tc8 (stop rule, not
search, limits the high-SNR end; SURVIVED_NOT_FOUND = 183 of 300 FE) [TC, PS; HO §4.0, §4.5]. aSCED-48 reference values
differ ≤ 1.2% across files — use the pooled values above [HO §8.1]. Gated aSCED-48 FER was not measured to 200 FE
("≈ ungated" assumption, weakest at 4.5 dB) [HO §5].

---

### 6.5 Split statistics and complexity tail — text (Sec. III-E / IV-C) + optional Table II

**Where in the paper.** (i) Sec. III "When to stop" / Discussion: the beam is adaptive, so most frames never split and
split frames mostly need 1–3 rounds; (ii) Sec. IV-C (5G) and IV-B (CCSDS): one or two sentences + optionally a compact
Table II (5G rows); (iii) worst-case sentence (parameter bound vs observed). Latency *distributions* for the final
decoder set remain T6.

**Sources.** [SS] = `RESULTS/split_stats/` (README.md, tables.md, summary.json; `sweeps/splitstats_*`, commit 7fa8dd9).
Exact counters from [CAP] (`RESULTS/beam_cap` rows 0009–0012 5G, 0031–0039 CCSDS; 2.3e4–6.8e9 frames): split fraction,
rounds histogram, total split operations, latency = 5·(1 + rounds) frame by frame (reproduces
`average_beam_search_latency` of all 39 rows to 1e-12). Per-frame percentiles of split operations / effort / peak from
exact histograms on fresh frames (job 598253, seed 20261208; 5G 1e6–2e7, CCSDS 2e5–2e7 frames per point); cross-checked
against [BAX] raw (e.g. 4.5 dB effort p99.9 2204 vs 2209). Decoder = headline (S1, W 64, W0 128 → B 256, I 5, T 1000,
esD5K5). Definitions: "split frame" = root BP-5 did not converge; one *round* = split → BP chunk → prune; every live path
splits once per round, so a round performs (# active paths) split operations; percentile = smallest v with
P(X ≤ v) ≥ q.

**Table II candidate (5G BG2 n = 154, headline).**

| Eb/N0 | split frames | rounds / split frame: mean · p50 · p99 · max | split ops / split frame: mean · p99 · max | BP it. / frame: mean all · mean split · p99.9 split · max | latency split frames: p99 · max |
|---|---|---|---|---|---|
| 3.0 | 39.9% | 2.66 · 1 · 11 · 24 | 28.0 · 443 · 1535 | 115 · 286 · 6390 · 15347 | 60 · 125 |
| 3.5 | 21.6% | 1.82 · 1 · 8 · 31 | 12.0 · 224 · 1471 | 29.3 · 120 · 5099 · 14703 | 45 · 160 |
| 4.0 | 9.2% | 1.34 · 1 · 7 · 27 | 4.7 · 96 · 1279 | 7.85 · 49.2 · 3760 · 12786 | 40 · 140 |
| 4.5 | 3.1% | 1.12 · 1 · 6 · 19 | 2.0 · 32 · 703 | 3.94 · 22.0 · 2204 · 7031 | 35 · 100 |

- Over **all** frames the median is 0 rounds (latency 5 = root BP only) at every SNR; p99 rounds 9 / 6 / 1 / 1.
- 5G **never ended without a codeword** in 2.8e7 [SS] frames: every frame error is a wrong codeword. Max observed over
  all [CAP]+[SS]+[BAX] frames: 31 rounds (latency 160), 15347 BP iterations. Peak concurrent decoders on split frames
  [SS]: p50 2, p90 92 / 32 / 2 / 2, p99 250 / 224 / 96 / 32, p99.9 256 / 254 / 248 / 220.
- W0 64 (B 128): identical rounds/latency distributions; split ops per frame 10.1 / 2.37 / 0.41 / 0.061.

**CCSDS (same decoder, W0 128).**
- (128,64) at 3.0–5.0 dB: split frames 24% → 0.11%; rounds per split frame 6.5 / 3.6 / 2.3 / 1.6 / 1.3 (median 1–2); split
  ops per split frame 193 / 77 / 31 / 12 / 4.4.
- (256,128) at 2.5–4.0 dB: split frames 54% → 1.3%; rounds per split frame 11.7 / 5.6 / 3.5 / 2.4; split ops per split
  frame 472 / 119 / 33 / 12.
- **Unlike 5G, CCSDS beam errors are mostly "no codeword found"** (detected failures): (128,64) 1287 of 1598 FE at
  3 dB … 12 of 13 at 4.5 dB; (256,128) **all** FE (3069/3069 at 2.5 dB … 7/7 at 4 dB) [SS]. Those frames run to the hard
  budget (latency 1000, effort 102075 / 124795), which drives the CCSDS effort means and tails (e.g. (128,64) 3 dB mean
  effort 532). Rare: 0.26% of frames at (128,64) 3 dB, 12 in 1e7 at 4.5 dB; 1.5% at (256,128) 2.5 dB, 7 in 1e7 at 4 dB.

**Headline budget T = 155 (D6): worst case = latency 155, ≤ 30 split rounds, 5·(511 + 22·128) = 16,635 BP iterations, peak 256,
on every code** (5G under T = 1000: observed max latency 160 / 15,347 BP it., but no successfully decoded frame needed latency > 105;
CCSDS no-codeword frames now stop at 155). The T = 1000 table below is kept for reference.

**Worst case implied by the parameters at T = 1000** (every path survives, nothing freezes; T 1000 = 200 chunks of 5; chunk k runs
min(2^(k−1), 256) paths, then 128 per chunk after the prune to W = 64 + split; splits stop once all n VNs are clamped):

| code | latency | split rounds | split ops | BP iterations | peak paths | observed max (split ops / BP it. / latency) |
|---|---|---|---|---|---|---|
| 5G (n 154) | 1000 | 154 | 9599 | 110395 | 256 | 1535 / 15347 / 160 — never reached |
| CCSDS(128,64) | 1000 | 128 | 7935 | 102075 | 256 | = bound (no-codeword frames) |
| CCSDS(256,128) | 1000 | 199 | 12479 | 124795 | 256 | = bound (no-codeword frames) |

**Claims for the text.**
1. "BP is the gate: the beam splits only when the initial 5 BP iterations fail (3–40% of frames on 5G), and a split frame
   typically needs one round (median 1, mean 1.1–2.7)." [SS/CAP]
2. "The average effort is dominated by a rare tail: p99.9 of the BP iterations on split frames is 2.2–6.4k, max ≈ 15k,
   against a mean of 4–115 over all frames." → motivates the latency/effort-distribution TODO (T6) and is the honest
   hardware caveat.
3. "The beam width B = 256 is a peak: a typical split frame runs only 2 decoders at once (median), and ≥ 220 decoders
   occur in about 1% of split frames at 3.0–3.5 dB and 0.1% at 4.0–4.5 dB." [SS]
4. **Resolved by D6 (T = 155, [BC]).** Original note: CCSDS: the decoder needs a **practical round cap** (or a no-codeword early exit): frames with no codeword exhaust the
   T = 1000 budget. Since these are detected failures, capping rounds trades nothing in FER only if the cap is above the
   rounds at which codewords are still found — **untested** (5G max 31 rounds; CCSDS p99.9 rounds over split frames, failures included,
   = 21 / 14 / 11 for (128,64) at 4.0 / 4.5 / 5.0 dB and 17 / 11 for (256,128) at 3.5 / 4.0 dB). Either state T explicitly as the worst case or run a round-cap check before submission (T12).

**Caveats.** Per-frame percentiles of split ops / effort / peak are sampled (fresh frames), not from the FER runs;
rounds/latency percentiles are exact. CCSDS (128,64): rounds > 128 split nothing (all VNs clamped) but still run a chunk.

---

## 7. Conclusion (claims to restate)
1. The vast majority of BP errors are detected non-convergence (≥ 89% at every point tested, n = 128 … 4224) [BPD] → targeted search after BP.
2. Beam = adaptive aSCED: BP on 60–97% of frames, state-driven split (max_unsat) and a training-free prune score (S1:
   Bethe free energy + clamp path metric; SCL path metric alone fails).
3. Pruning quality, not width, is the bottleneck (genie bound); S1 reduces the first-prune width needed (peak 256 vs
   2048 today on 5G and CCSDS(128,64), beam width B = 128 after T0; not enough on CCSDS(256,128): later-prune ranking open).
4. 5G (132,66): 0.12–0.35× aSCED-48 FER, 2.0–3.2× OSD-4, average effort comparable to gated aSCED-48.
5. Outlook: completion phase (EC), beam + aSCED union, later-prune score for longer codes, rate/SNR-aware stop.

---

## 8. Open placement question: EC and beam + aSCED

**Proposal.** (a) **EC** → remark in §III Discussion (text in §4.5 above) + one results sentence ("1.4–1.9× OSD-4 at
7–22× the beam's effort"); no curve in Fig. A. (b) **Beam + aSCED-48** → one curve in Fig. A + one paragraph **iff**
the effort-triggered union is confirmed on fresh frames; otherwise one outlook sentence in the Conclusion.

Evidence so far [BAX] (identical noise, aSCED-48 behind a BP-5 gate, weaker than the [GATED] BP-32 gate):
- aSCED-48 fixes 23 / 42 / 52 / 65% of the beam's errors; the beam fixes 86–91% of aSCED-48's; shared errors 50 → 80%
  ML-certain.
- Union / ML-select = 0.80 / 0.61 / 0.51 / 0.39× the beam (1.22× OSD-4 at 4.5 dB) at 3.0 / 5.1 / 7.2 / 5.0× its effort.
- Effort-triggered union (aSCED-48 only if the beam spent > 200 BP it; 11 / 3.0 / 0.51 / 0.053% of frames) = 0.81 /
  0.63 / 0.57 / 0.57× the beam at 1.68 / 1.68 / 1.41 / 1.08× its effort. **X = 200 was chosen post hoc on the same frames.**
- Fallback beam → aSCED-48 is identical to the beam (the esD5K5 beam always returns a codeword).

**CONFIRMED on fresh frames: [TU] `RESULTS/trig_union/`** (README.md, tables.md, summary.json; job 597513;
seed 20261207, independent of [BAX]'s 20261204; X = 200 fixed a priori; aSCED-48 run on triggered frames).
Beam = headline (B = 256). Ratios are paired (fixed / broken frames on the same noise).

| Eb/N0 | union FER (FE) | beam FER (FE), same frames | union / beam | fixed / broken | trigger rate | effort union (beam) | × OSD-4 |
|---|---|---|---|---|---|---|---|
| 3.5 | 4.47e-5 (411) | 7.02e-5 (646) | 0.636 ± 0.019 | 237 / 2 | 2.97e-2 | 49.0 (29.3, +68%) | 1.56 ± 0.12 |
| 4.0 | 4.99e-6 (359) | 8.83e-6 (636) | 0.564 ± 0.020 | 280 / 3 | 5.12e-3 | 11.1 (7.86, +41%) | 1.69 ± 0.13 |
| 4.5 | 7.09e-7 (454) | 1.17e-6 (751) | 0.605 ± 0.018 | 299 / 2 | 5.27e-4 | 4.26 (3.94, +8%) | 1.98 ± 0.15 |

- Agrees with the post-hoc [BAX] values within 1.5σ (0.630 / 0.567 / 0.573). All points ≥ 359 FE.
- Threshold sensitivity (union / beam at 3.5 / 4.0 / 4.5 dB): X = 100: 0.636 / 0.563 / 0.601 (slightly more effort);
  X = 400: 0.666 / 0.648 / 0.714. Any X ≤ 200 works; 200 is not a fragile optimum.
- Remaining errors at 4.5 dB: 349 of 454 are untriggered frames (beam effort ≤ 200); 175 of them are non-ML early-stop
  errors. ML-certain union errors = 3.4e-7, matching OSD-4's ML lower bound 3.47e-7.
- Effort excludes the S1 scoring cost (D3).
- **Decision rule met** (≈0.56–0.64× the beam at ≤ 1.7× effort) → one curve in Fig. A + one paragraph (author to confirm).

---

## 9. Scored-candidates data for the solid effort curves (D3)

**UPDATE 2026-12-07 — exact counts available: [CAP] `RESULTS/beam_cap/`** (README.md, summary.json; lib
`feature/beam-cap` @2961076, pushed; result.json `oracle.prune_stats.scored_candidates_{post,pre}_sum`; bit-identical
at defaults on 70k frames). 5G, S1, W 64, esD5K5; all points ≥ 300 FE; peaks verified (W0 64 → 128, W0 128 → 256):

| Config | FER 3.0 / 3.5 / 4.0 / 4.5 dB | Effort (BP it) | Scored candidates / frame (added effort) |
|---|---|---|---|
| W0 128, **B = 256** (headline) | 4.44e-4 / 6.96e-5 / 9.67e-6 / 1.11e-6 | 115 / 29.3 / 7.85 / 3.94 | 4.97 / 0.82 / 0.088 / 0.006 (+4.3 / 2.8 / 1.1 / 0.2%) |
| W0 64, **B = 128** | 4.83e-4 / 7.29e-5 / 8.91e-6 / 1.17e-6 | 104 / 27.1 / 7.60 / 3.92 | 6.0 / 1.0 / 0.12 / 0.009 |

- Reruns reproduce [PS] 0001–0008 within noise. The earlier first-prune-only lower bound (below) was 1.4–1.7× too low.
- CCSDS: scoring adds 7–17% to effort at FER ≥ 1e-5; W0 128 beats W0 64 by 3–30% on (128,64), up to 13% on (256,128).
- Solid effort curve = BP iterations + scored candidates (D3). The dashed/solid gap is ≤ 4.3% on 5G.
- **Ablation "score before vs after the BP chunk"** (row a: rank the 256 children before their chunk, keep 128, B = 128):
  never better than W0 64 (FER 0.91–1.24×) and 2–24% worse than W0 128 → supports "iterate after splitting, then prune".
  Not a paper configuration; at most one sentence.

**Is the number of scored candidates per frame available? Only partly.**
- S1 is computed only when a prune fires (`prune_stage()`: features evaluated iff |P| > limit, for all |P| candidates;
  lib `Beam_Search_Decoder.cpp` @8c49aa0 l. 1103–1149). So scored candidates = Σ over prune stages of |P|.
- **First prune: exact** from `oracle.prune_stats.first_prune_candidates_sum` (error + success) / trials. Headline
  S1 W0 128: **2.875 / 0.508 / 0.0593 / 0.00428 candidates per frame** (245 / 244 / 243 / 242 per pruned frame), vs
  effort 113.9 / 29.06 / 7.84 / 3.94 → +2.5 / +1.7 / +0.76 / +0.11% [NEW, PS 0005–08]. This is a **lower bound**.
- **Later prunes: missing.** result.json has no per-round path counts: `round_*` lists count frames / consistent paths,
  `peak_active_paths_sum` is the per-frame maximum, `effort_until_first_prune_sum` covers only pruned frames and
  `effort_sum` all frames, so the post-first-prune effort of pruned frames (and hence #later candidates) cannot be
  recovered. Indicative only: in the all-stage dump of the **old-score W0 64** decoder at 3.0 dB (300k frames) later
  prunes add 3.62 candidates/frame to 2.44 at the first prune (6.05 total = 5.7% of its 105.4 effort; 2.37 prune
  stages per pruned frame, 127.2 candidates per later stage) [NEW, `dump_bw64_fpw64_all_snr3.npz`] — different score
  and W0, not the headline.
- **TODO T3 (exact):** add a counter to the lib, e.g. `prune_stats.scored_candidates_sum` (Σ_stages |P| where the prune
  score is evaluated, split error/success) and `prune_stages_sum`, and rerun the headline points (5G PS 0005–08, CCSDS A
  rows, and the old W0 1024 rows if their solid curve is wanted — for the old unsat score the "scoring" is the syndrome
  count, so its solid = dashed). Zero-lib alternative: rerun the headline with the existing `prune_dump_all_stages`
  option and count rows with `prunes = 1` (exact, but heavy at 4.0–4.5 dB where only 2.4e-4 / 1.8e-5 of frames prune).

---

## 10. TODO list

| # | Item | Notes |
|---|---|---|
| **T0** | DONE [CAP] `RESULTS/beam_cap/`: counter reruns, B labels verified (W0 64 → B 128, W0 128 → B 256); headline stays W0 128 = B 256, W0 64 = the B = 128 variant | pre-run child selection (ablation a) never helps → dropped |
| T1 | **I per chunk DONE** [FT] `RESULTS/finetune_chunk/`: I ∈ {2,3,5,8,10}, root gate fixed at 5. FER/I=5: I=2 1.7–2.1×, I=3 1.2–1.4×, I=8 0.82–0.89×, I=10 0.80–0.95×; effort @3 dB 97/103/115/136/152 (→3.9–4.2 @4.5 dB); latency 7.6→15 @3 dB. **Keep I = 5**; I = 8 is the one alternative (≈15% lower FER for +4–18% effort). Open: other W / W0 | ≥ 300 FE/point; B = 256 in all runs |
| T2 | **DONE** [R5G] `RESULTS/rates_5g/`: BG2 Zc 11, k 66, 5G circular buffer rv0. **R 2/3** (n_tx 99): beam 7.4e-4…8.3e-7 @4.0–5.8 dB, 3.1–3.6× OSD-4 (= ML), 6–8× below BP-1000, effort 5.8→2.2; ~70% of errors = early stop accepts wrong codeword (τ = 5·L_c too loose → rate-aware τ untested). **R 1/3** (n_tx 198): beam 2.05e-3…2.3e-6 @2.0–3.8 dB, 13–30× below BP-1000, 1.25–1.7× its own ML lower bound; OSD-4 not ML here (5–11× worse than beam); effort 584→59 (gate 5 rarely converges) vs gate-20 variant 193→5.1 at 0.94–1.63× FER | no aSCED-48 references at these rates; L_c = 4R·Eb/N0 |
| T3 | DONE [CAP]: exact scored-candidate counts per frame (§9 update) | lib `feature/beam-cap` @2961076, pushed |
| T4 | DONE [BPD] `RESULTS/bp_detected/` → Intro (ii) table | caps 32 / 1000 (1000 = the beam's T); BG1 1.7/1.85 dB ended at the 6 h wall limit with < 200 FE; rerun with a longer limit only if BG1 is quoted |
| T5 | DONE [TU] `RESULTS/trig_union/`: confirmed, 0.56–0.64× the beam → Fig. A curve | author to confirm inclusion |
| T6 | **Latency distribution** (p99, max) of the final decoders; unify beam (full chunk) vs EC (actual) counting | only after the decoder set is fixed (author's decision) [HO §6.4] |
| T7 | **Better later-prune score for long codes** (CCSDS(256,128): 57–78% of S1 errors at later prunes, AUC 0.79–0.83) | refit on later-prune dumps of an S1 trajectory, depth-dependent weights [CS1F; HO §6 2d] |
| T8 | Placeholders: `[AUTHOR-REF CCSDS]`, `[AUTHOR-REF AED]` curves | D4 |
| T9 | **Literature check** (separate agent): Ye–Wecker–Delfosse, BP+decimation/guessing, BP-OSD, list-BP, AED/aSCED, SCL, OSD references | HO §6.10 |
| T10 | Minor before submission: pooled aSCED-48 reference everywhere (HO §8.1); [BS]/[BR] 2.7σ repeat discrepancy unexplained (HO §8.4); gated aSCED-48 FER to ≥ 200 FE (HO §6.3); SNR-aware early-stop threshold at 4.5 dB (HO §6.5); push local lib branches before quoting [ECPS] (HO §6.13) | from HO §6/§8 |

**Added 2026-12-09 (from [SS], [BSel], commit 7fa8dd9):**
- *Splits / worst case*: now §6.5 [SS].
- *T12 — DONE, decided T = 155 (D6)*: CCSDS round cap / no-codeword early exit — check that a cap (e.g. 30–50 rounds) leaves FER unchanged; else state T = 1000 as the worst case (§6.5 claim 4).
  **DONE 2026-12-09 [BC] `RESULTS/budget_cap/`** (jobs 601610; ≥ 300 FE; "FE caused by T" = transmitted path alive when
  the budget ran out = exact extra errors). **5G: T = 105** → 0 budget-caused FE, FER ratio 0.91–1.15 (±0.07–0.09), effort
  unchanged; T = 55 → 1.17–1.32× FER (budget causes 7–33% of FE). **CCSDS (both): T = 155** → 0 budget-caused FE, FER
  ratio 0.94–1.06, mean effort −48% (128,64) / −67% (256,128) at the lowest SNR, −0–4% at the highest; T = 105 adds
  ≤ 5 FE at the two lowest SNRs. → Paper: one budget **T = 155** for all codes (worst case ≈ 17k BP it. instead of
  100–125k). Earlier histogram bound: Histogram bound from
  [CAP]: 5G no successful frame needs > 20 rounds (T = 105 free); CCSDS T = 155 → ≤ 0.3–2% extra FE, −44–67% mean effort
  at the two lowest SNRs. Budget T = 1000 originates from the phase-3 setup (commit 488495b, "generous budget").
- *Fixed-peak-64 beam* (W = W0 = 32) on 5G rate 1/2: **DONE [P64] `RESULTS/peak64/`** (job 601609): FER 7.00e-4 / 1.14e-4 /
  1.37e-5 / 1.52e-6 = 1.37–1.64× headline (B 256), 0.61–0.71× fixed peak 32; effort 80.4 / 22.7 / 7.07 / 3.88 (incl.
  scoring 85.9 / 23.7 / 7.20 / 3.89); extra errors vs headline = PRUNED. Each 2–4× in peak ≈ 1.4–1.6× FER. Fixed peak 32 (W = W0 = 16) exists:
  [PS] 0009–0012, FER 1.14e-3 / 1.68e-4 / 2.25e-5 / 2.14e-6 (1.9–2.6× the headline), effort 61.6 / 19.0 / 6.6 / 3.8.
- *Post-ISIT TODO (author, 2026-12-09)*: beam points (fixed peak 32 / 64, optionally B 256) in the Zc = 6 scatter plot
  (required Eb/N0 at FER 1e-3 vs # paths; n = 78 / 180 / 276; `reproduce_fig5_scatter_plot_zc6_5G_LDPC.py`). Recheck the
  author's n180 point (Δ = 3, 4 blocks, 64 paths, 2.29 dB: outlier, left of the OSD-4 line at 2.735 dB).
- *Selection* [BSel] `RESULTS/bethe_select/`: keep min-D for ML-in-the-list and early stop. Selecting by S1 agrees 99.2–99.7%
  but FER 1.26–1.36× worse (messages not saturated at freeze; clamp override shifts S1 by ≈ +31). S1 = pruning only.
- *T13 (author, 2026-12-10)*: **push the beam width** — can a larger peak (e.g. S1 with W0 256/512, W 128) close the gap to OSD-4 on 5G and beat gated aSCED-384 by a wider margin? Motivated by including gated aSCED-384 in the 5G figure (realizable BP-32 gate: beam B = 256 is 0.43 / 0.61 / 0.65× its FER at 3.0 / 3.5 / 4.0 dB at 0.44 / 0.48 / 0.57× its effort; source hungry-benz `RESULTS/soft_asced_bpfirst/asced384_b0_fp_gate32/`).
- *J1 — journal extension (author, 2026-12-10), not run*: **long gate + discrepancy check on BP's codeword.** Accept the gate BP's codeword only if D ≤ 5·L_c (the beam's stop test); otherwise hand the frame to the ensemble/beam. Cheap, and removes most wrong acceptances (BP converges to a wrong codeword in 1.0e-5 of frames within 32 it. vs 1.5e-6 within 8 it. at 4.0 dB [isit_baselines gasced]; BP-5 ≈ 7.8e-8 [BAX]). The beam's own 5-it root BP could use it too: today a converged root codeword is output without a D test (lib `Beam_Search_Decoder.cpp` ~l. 1744). Also journal: beam + aSCED-48 union (§8).
- *Meeting with Henry (2026-12-11)*: (i) **J2 future work:** BP (or beam search) + low-order OSD (OSD-0/1) on the output/soft state — does it match higher-order OSD? (ii) CCSDS (256,128) plot gets the highest affordable OSD order (job isit_osd256). (iii) Zc = 6 beam-width sweep in the TCOM Fig. 5 scatter (required Eb/N0 at FER 1e-3 vs peak B; job isit_zc6) — now for ISIT, no longer post-ISIT. (iv) Table II: latency rows removed. (v) New figure: rounds histogram of the headline 5G beam at FER 1e-3 (t = split rounds; 2^t decoders up to the peak 256, then pruned to W = 64 → 128 per round; job isit_rounds). (vi) Question: EC-style completion on CCSDS (256,128) (most beam errors there are "no codeword found"; possibility discussed in Ziv's paper) — lookup pending. (vii) Fig. 1: genie errors = ML-type + stop-rule (SURVIVED_NOT_FOUND); the S1–OSD-4 gap = pruned + stop-rule errors (≈ everything except ML-type).
- *T14 (author, 2026-12-11; ISIT or journal)*: **FER vs maximum work** — cap the per-frame work (total BP iterations, e.g. a hard cap below the 16,635 worst case at T = 155) and plot FER vs the cap, to see how much reducing the max work hurts. Start point: the effort tails in Table II (p99.9 31–5,747, max 12k–15k at 3.0–4.5 dB) and the budget-cap study [BC].
- *EC on CCSDS (found 2026-12-11, was missing here)*: unpruned EC (Ziv; R 8 → 256 leaves, min|L| split, decimation completion, MSA, gate 8; `RESULTS/ccsds_combo/` rows 0009–0012 / 0025–0028, lib `feature/ec-combined` @03f759c, inventory `sweeps/plot_data/beam_inventory.md`). **(256,128): EC / beam B256 (T 155) FER = 0.61 / 0.48 / 0.38 / 0.28 at 2.5–4.0 dB at 5.4 / 6.0 / 6.0 / 3.2× effort; EC / beam B2048 = 0.65–0.91; EC ≈ 1.19× OSD-4 at 3.0 dB.** (128,64): 0.73–0.39× the beam at 7–12× effort, still 16–28× OSD-4. Every CCSDS(256,128) beam error at T 155 is "no codeword found" (420/420 … 302/302) → a completion phase targets exactly these. Options (not run): A = EC with max_unsat + S1-pruned exploration (~280 core-h), B = beam then EC fallback on no-codeword frames (~15 core-h at 2.0–3.5 dB + 110–220 at 4.0), C = completion of surviving beam paths (lib change). OSD for (256,128): OSD-4 at 2.0/2.5/3.0 dB = 1.92e-2 / 3.88e-3 / 5.25e-4 (not ML), OSD-3 is beaten by the beam from 2.5 dB; OSD-4 4.0 dB held (360–540 core-h) [RESULTS/isit_osd256].
- *T11 (new, optional)*: rate-aware early-stop threshold τ (R 2/3 loses ~70% of frames to the stop); rate-1/3 gate length.
