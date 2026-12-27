# ISIT manuscript review, round 2: summary of findings and proposed actions

**Paper:** "Belief Propagation Decoding with Beam Search for Short Classical LDPC Codes" (ISIT version, main text only)
**Date:** 2026-12-27 · **Prepared by:** Claude (review coordinator) · **For:** the author and the writing agent

> **Status of this document**
>
> - **Sections 1–4 (findings)** come from four independent reviews and were checked against the stored data.
> - **Section 5 (actions)** is a **set of proposals by Claude. The author has NOT approved them.**
> - **Writing agent:** do not change the manuscript based on Section 5. Wait for the author to approve specific items.
> - Every action is tagged **[PROPOSED - not approved]**.

Full reports (in the repository, `docs/isit/review2/`):

- `CONSOLIDATED_REPORT.md` (detailed, IDs C1-C40)
- `REVIEW_OWN.md`
- `REVIEW_A_implementation.md`
- `REVIEW_B_numerics.md`
- `REVIEW_C_isit_reviewer.md`

---

## 1. How the review was done

| Review | Focus | Method |
|---|---|---|
| Own (O) | technical review | recomputed the claims from stored figure and table data |
| A | implementation | re-implemented Algorithm 1 from the text alone; compared it with the library frame by frame |
| B | numerics and fairness | recomputed every table entry and dB value from raw result files |
| C | independent ISIT reviewer | used the manuscript and public literature only |

- No manuscript, code or result file was changed.
- No new decoder simulations were run.
- Priorities: P0 = incorrect result or invalid conclusion; P1 = fix before submission; P2 = recommended; P3 = optional or journal.

## 2. Bottom line

1. **The numbers are correct.**
   - A's re-implementation matches the library on 1,406 frames with 0 mismatches.
   - B reproduced Tables I and II and every dB value in the text.
   - The headline gain is confirmed by a dense equal-FER run: **0.537 dB, 95% CI [0.522, 0.551]**.
2. **One headline claim is not robust (P0).** The abstract's "approximately 40% less mean decoding effort" holds only because aSCED-48 is gated by NMSA-5. With an NMSA-8 gate, BSD-256 needs **2.6x as much** effort at FER 1e-3.
3. **The novelty framing needs repair (P1).** The splitting rule and the stopping rule both have precedents that are not credited.
4. **Several practical limits are not stated (P1):** latency, tail effort, undetected errors, and the dependence of the stopping threshold on the code.
5. **Nothing must be rerun or withdrawn**, except the unqualified effort clause. Every P0 and P1 fix is a text change using existing data.
6. **Reviewer C's verdict:** "weak reject in the present form; weak accept is within reach with mostly textual changes" (confidence 4/5).

## 3. Verified values (no need to re-check)

| Claim | Value in the paper | Recomputed |
|---|---|---|
| Gain over aSCED-48 at FER 1e-3 / 1e-4 / 1e-5 | 0.53 / 0.46 / 0.27 dB | 0.535 (dense run: 0.537) / 0.456 / 0.266 |
| Effort saving at FER 1e-3 (5-iteration gate) | ~40% | 43.5% [42.0, 45.2] incl. scoring |
| Gain over Ye et al. at 1e-4 / 1e-5 | 0.50 / 0.45 dB | 0.498 / 0.446 |
| Gap to OSD-4 at 1e-4 / 1e-5; within 0.3 dB from 1e-3 to 1e-5 | 0.18 / 0.27 | 0.185 / 0.271; 0.148-0.271 |
| Mean effort at 4.5 dB vs NMSA-155 | +13% | +13.2%; p99 = 11 |
| Table I, Table II, bounds 19,579 and 1,541 | — | all entries reproduced |
| Fig. 3 shares (52 / 30 / 3.6 / 84%) | — | reproduced |
| Genie shares (25% / 8%) | — | 113/444 and 36/444 |
| State VNs as share of splits | 44.8-53.5% | reproduced |
| alpha ratio; S1.9 vs S2 | 1.9 | 1.89-1.94; 306 vs 310 FE on the same frames |
| Fig. 4: BSD-32 vs best aSCED; BSD-1024 vs ML lower bound; (78,60) loss | 0.14 / 0.14 / 0.24 dB | 0.141 / 0.144 / 0.24-0.25 dB |
| CCSDS: vs NBP-D; to ML; BP-MBS / NN-MBS ahead | 0.12 / 0.74 / 0.13 / 0.23 dB | 0.124-0.132 / 0.744 / 0.131 / 0.231 dB |
| CCSDS: BSD-2048 / EC gains; EC effort vs BSD-2048 | 0.12 / 0.18 dB; 2-9x | 0.120 / 0.182 dB; 2.06-9.01x at equal SNR |
| [13]: L = 2048; BP-MBS uses 50 sum-product iterations with fresh messages | — | consistent with [13], App. D.3 |

## 4. Findings

Findings raised by several reviewers are marked in the "Found by" column (O = own, A, B, C).

### P0

**C1. The effort claim depends on the gate length of the aSCED baseline.** Found by B and C independently; verified by O. O's own review had missed it.

- **Location:** Abstract; Sec. IV-B ("at a small fraction of its effort", "roughly two orders of magnitude"); Table II; Fig. 2.
- **Mechanism:** each gate failure starts all 48 members of aSCED-48, about 1,290 iterations. For BSD, a frame that BP would solve at iterations 6-8 costs only about 7 extra iterations. Equal gate length therefore treats the two decoders unequally.
- **Evidence:** `RESULTS/isit_revision/gasced5`, `gasced8`, `isit_review1/eqfer`.

| aSCED-48 gate | aSCED-48 operating point at FER 1e-3 | aSCED-48 effort | BSD-256 effort | BSD-256 vs aSCED-48 |
|---|---|---|---|---|
| NMSA-5 (as in the paper) | 3.317 dB | 353 | 200 | 43.5% less |
| NMSA-8 | 3.336 dB | 77 | 200 | **2.6x more** |
| NMSA-32 (older counter) | — | ~16 | ~200 | ~12x more |

- **Cost of the 8-iteration gate:** no measurable FER loss up to 4 dB. At 4.5 dB, 42 of 351 FE are wrongly accepted BP codewords (3.3e-6 vs 2.6e-6, z = 3.0).
- **aSCED-384:** its effort relative to BSD-256 at 3.5 / 4 / 4.5 dB is 87 / 140 / 94 with the 5-iteration gate and 15 / 15 / 6 with the 8-iteration gate.
- **What survives:** at equal SNR from 3 to 4.5 dB, BSD-256 has a 2.4-8.6x lower FER **and** a lower mean effort than aSCED-48 with a 5- or 8-iteration gate. This no longer holds with a 32-iteration gate.

### P1

| ID | Finding | Evidence / location | Found by |
|---|---|---|---|
| C2 | The splitting rule is not new. Augmented BP (Varnica, Fossorier, Kavcic, IEEE TCOM 2007) saturates a VN chosen by its number of unsatisfied checks (= U_i) and its reliability, and builds a tree after BP fails. Related work: EQML (Kang et al., ITW 2019; TCOM 2020, 5G LDPC), multi-round BP (Ismail et al. 2025). Ref. [7] also saturates VNs, but is cited only as a gate. | Abstract, Sec. I, Sec. III-B. C read ABP only through secondary sources. | C |
| C3 | The WHD-threshold stop is presented as new. The manuscript's own [8] evaluates "plain DET" on the same channel metric (credited to Pillet et al.); the same idea exists for OSD (Yue et al.). | Sec. III-D | C |
| C4 | The EC description is wrong as written. The "two additional unpruned rounds" are conditional retries, run only if no codeword was found (11% / 1.8% / 0.2% of explored frames at 2 / 3 / 4 dB). The case where NMSA-32 converges late is not described. Maximum latency is 242. "2-9x" is at equal SNR; at equal FER it is about 4.5x. | Sec. IV-C; code `Beam_Search_Decoder.cpp:2517-2660` | A (P1); O, B, C (P2) |
| C5 | Latency, tail effort, undetected errors and memory are not discussed, although the introduction cites latency as motivation. Worst-case serial iterations: 155 vs 37. Worst-case effort: 19,579 vs 1,541. BSD p99 near FER 1e-3: 4,139 vs aSCED-48's worst case 1,541; 3.8% of frames exceed it. About 99.9% of BSD FEs on C5G(132,66) are wrong codewords, so a CRC is needed for retransmission. On CCSDS, 95-96% of FEs end with no codeword. | Sec. I, IV-B, V; Table II; Fig. 3 | O, B, C |
| C6 | "Beam width 256" counts peak decoders, but only W = 64 paths are retained. In [12] and [13], "beam width" means retained paths ([13]: L = 2048). | Abstract, Sec. I, Sec. IV-C | O, C |
| C7 | The stopping threshold β·L_c does not transfer across codes. For the transmitted word, E[D]/L_c = n[σ·φ(1/σ) - Q(1/σ)]. On (180,60) this is ~11-12 L_c, so the correct word is accepted <1% of the time and K decides. On (78,60) it is ~0.4 L_c, so any codeword is accepted. The (78,60) explanation ("root miscorrections ... substantial fraction") gives no number (B: 37-46% of FEs). BSD's mean effort there is ~2.5 iterations for every B. The [5] reference curves are ungated. | Sec. III-D, IV-C, Fig. 4 | O, C, B |
| C8 | The conclusion claims more than the evidence supports. The stopping ablation tests only two extremes, on one code. No limitations are stated (0.74 dB to ML on CCSDS; loss on (78,60); aSCED-384 better below ~2e-5). | Sec. V | O, C |

### P2 (recommended)

| ID | Finding | Found by |
|---|---|---|
| C9 | Most of the gain over the Ye et al. adaptation is a stopping-rule gain. "M = 1 only" explains about 80% of the 4 dB FER gap. [12, Alg. 3] allows `num_results` > 1. | C |
| C10 | Prop. 2 assumes sum-product messages; Ẑ_B uses NMSA messages after a fixed number of iterations. The λ_j term in the VN prior is unexplained. Rationale (C): with it, S1 is the negative log partition function of the softly constrained code. | O, A, C |
| C11 | Table I gives no uncertainty (sigma ≈ 7%). S1 vs S2 and M = 8 at 3 dB are not resolved. The state-VN result is significant only paired (1.14 [1.03, 1.25]). P_rank is in-sample. | **all four** |
| C12 | Fig. 1(a) and 1(b) use different runs for the same configuration (4.44e-4 vs 5.00e-4; wt(s) and S_Ye are offset too). | **all four** |
| C13 | The gate-error estimates 8.6e-8 / 1.1e-5 / 1.4e-5 rest on 5 / 11 / 14 events. 32 vs 1000 iterations is not resolved. | O, A, B |
| C14 | aSCED-48 and -384 are not specified. aSCED-48 = 2 x (4 x Δ2 + Δ3); aSCED-384 = 4 x (Δ5 + Δ6). | A, C |
| C15 | A split assignment reaches the CNs one half-iteration late, so "L_split = 1e6 emulates masking" is approximate. Immediate assignment: same FER, 8-14% less effort on split frames. | A |
| C16 | Scoring-cost assumption: at 5x the cost per evaluation, the 43.5% saving becomes 33%. State copies and sorting are not counted. | B, C |
| C17 | External curves are below the paper's FE standard: ML [27] has ~50 FE per point; the NBP-D / MBS points are digitized. "≥ 200 FE" applies to own runs only. | O, B |
| C18 | A CCSDS comparator is missing: Rosseel et al. (BP-RNN + OSD-2) reach ≤ 0.2 dB from ML. | C |
| C19 | The Fig. 3 peak at R = 6 is unexplained. It is the K = 5 rule after d1 = 1: 9.4% of frames, about a quarter of the mean effort, spent after a codeword was found. | C |
| C20 | "Mean effort approaches BP" holds for any gated decoder. The specific merit is the cost per gate failure (~20 vs > 1,200 iterations). | C |
| C21 | At high SNR, the stopping rule limits the FER (M = 8 gives 0.68x at 4 dB). | C, O |
| C22 | Sec. III-B says "LLRs oscillate due to degeneracy", citing [12]. Per C, [12] attributes this to short cycles. [12] is now published in PRX Quantum 7, 033002 (2026), per C; not verified by O. | C |
| C23 | "ML-type" is not defined. The rule for filling the genie's W-1 other slots is not stated. The genie run records `score_policy unsat_checks`: check this. | C, O |
| C24 | Results come from at least four library builds. Two of them were identical on 60k frames. | A |
| C25 | "Within 0.14 dB" of the ML bound is 0.144 dB. | B |
| C26 | Choice of alpha: S1 is untuned and only 3% worse (not significant). The "single left shift" argument is weak. | C, O |

### P3 (optional)

- Typo: "from each the BP state" (O, C).
- Table I labels "M = 1 only" / "M = 8 only": say that beta and K are disabled (O, C).
- "Down to about 1e-4" vs aSCED-384 is conservative; the curves cross at 2.4e-5 (O, B).
- The Table II "max" row depends on sample size (O, B).
- The Ye et al. effort excludes its scoring cost (O, B).
- Borderline roundings: 0.185 → 0.18; 0.124-0.132 → 0.12 (O, B).
- The AED-11 configuration is not given (O).
- The Zc = 6 codes do not follow the TS 38.212 lifting rule (C).
- Fig. 4 shows BSD with B ≥ 64 beating OSD-4 on (180,60) by 0.2-0.4 dB, which the text does not mention (C).
- Fig. 5 caption: beta = 5 is listed as retuned (C).
- Notation: C(132,66) vs C5G(132,66) (C).
- Cite guided decimation guessing (C).
- Code release: state-VN LLRs are ±1e-10, and some baselines use the all-zero codeword (A).
- Lost in shortening: the prune-after-BP ablation (O).
- L_split = 30 is not optimal (journal, per author decision) (O).

## 5. Proposed actions — [PROPOSED by Claude - NOT approved by the author]

All actions below are suggestions. None has been applied. The page budget is 5 pages + 1 page of references, so each added sentence must be offset elsewhere (see 5.4).

### 5.1 P0: effort claim (C1). Author decision needed: choose one option

- **Option A (minimal; recommended by Claude) [PROPOSED - not approved].**
  - Abstract: delete ", while requiring approximately 40% less mean decoding effort". Use: "...BSD with up to 256 concurrent BP decoders gains 0.53 dB over gated affine subcode ensemble decoding with 48 paths at a frame error rate of 10^-3, using the same five-iteration BP gate."
  - Sec. IV-B, add: "At an FER of 10^-3, BSD-256 requires a mean of about 200 BP iteration equivalents, compared with about 350 for aSCED-48. With an eight-iteration gate, aSCED-48 requires only about 77, at the cost of more accepted incorrect BP codewords at high SNR (12% of its FEs at 4.5 dB). We use the five-iteration gate for all decoders, since longer gates raise the FER of BSD near 10^-5."
  - Qualify "roughly two orders of magnitude" for aSCED-384, e.g. "...more than an order of magnitude more average effort with a five- or eight-iteration gate".
- **Option B (keep a positive effort statement) [PROPOSED - not approved].**
  - Abstract: "...and, between 3 and 4.5 dB, achieves a 2.4- to 8.6-fold lower FER at lower mean effort than aSCED with a five- or eight-iteration gate."
  - Caveat: this also depends on the gate. It fails for a 32-iteration gate.
- **Option C (show the sensitivity) [PROPOSED - not approved].**
  - Do Option A, and add the aSCED-48 curve with the 8-iteration gate (dashed) to Fig. 2.
  - The data exist (`RESULTS/isit_revision/gasced8/asced48_fp`, ≥ 325 FE per point); no simulation is needed.
- Before Option A's last sentence goes in, the author should confirm its claim (a longer root gate raises BSD's FER near 1e-5). Supporting data:
  - 32-iteration gate: wrong codewords accepted at about 1.1e-5 at 4 dB, against a BSD FER of 1.0e-5.
  - 8-iteration gate: about 4e-7 at 4.5 dB (42 of the 351 aSCED-48 FEs), against a BSD FER of 1.1e-6.

### 5.2 P1 text fixes [PROPOSED - not approved]

| ID | Proposed action | Needs author input? |
|---|---|---|
| C2 | Cite augmented BP (Varnica et al. 2007), EQML (Kang et al. 2019/2020) and Ismail et al. 2025; describe [7] correctly. Abstract: "We propose splitting on..." → "We split on the variable node involved in the most unsatisfied checks, as in augmented BP [x], and propose pruning based on...". Sec. I: list as new the inheritance of BP state within a bounded beam (with [12]) and the Bethe-based pruning score. | Yes: confirm ABP's selection rule from the full text; choose which references fit in the reference page. |
| C3 | Sec. III-D: "Thresholding the channel metric of the best candidate has been used to stop sequential ensembles [8] (cf. [Pillet et al.]) and OSD [Yue et al.]. We adapt it to BSD and combine it with limits on extra rounds (K) and distinct codewords (M)." | Yes: confirm the content of [8] (own group). |
| C4 | Sec. IV-C: "...ten exploration rounds with W = 128 precede BP-guided decimation of all 256 paths. If no codeword is found, up to two retries each add one unpruned round, yielding up to 1024 concurrent paths." Add a clause on late NMSA-32 convergence (the codeword stays a candidate; exploration restarts from the channel LLRs). State "at equal SNR", or give the equal-FER ratio (~4.5x). | No (A checked the code). |
| C5 | Sec. IV-B or V: "BSD processes rounds sequentially; its worst-case latency is T = 155 iterations versus 37 for gated aSCED-48, and its effort has a heavier tail (Table II). Since BSD stops early only after finding a codeword, almost all of its FEs on C5G(132,66) are undetected, so retransmission requires a CRC." | No |
| C6 | Define B once as "peak number of concurrent BP decoders" and replace "beam width 256" in the abstract and Sec. I. Sec. IV-C: "[13] retains up to L = 2048 paths". State W for BSD-2048. | No |
| C7 | State that beta and K were tuned on C5G(132,66). Rewrite the (78,60) passage: "At r ≈ 0.77, BP usually converges at the root (mean effort ≈ 2.5 iterations for all B), and 37-46% of the FEs are root miscorrections, which BSD accepts. Moreover, β·L_c accepts almost any codeword at this rate, whereas on C5G(180,60) it rarely accepts the transmitted one, so K terminates decoding. Rate- and length-aware stopping and root verification are left for future work." Report mean effort for (180,60): 210 (B = 32) to 748 (B = 1024). | Light: wording. |
| C8 | Conclusion: "On C5G(132,66), the ablation shows that the splitting rule and the pruning score lower the FER at similar or lower effort, and that the stopping rule trades FER for effort. BSD-256 operates within 0.3 dB of OSD-4 there, but trails ML by 0.74 dB on C_CCSDS(128,64), and aSCED remains better on C5G(78,60)." | Light |

### 5.3 P2 quick fixes [PROPOSED - not approved]

- **C9:** after the 0.50/0.45 dB sentence, add "A large part of this gain stems from the stopping rule (cf. M = 1 in Table I)."
- **C10:** "Due to the suboptimality of BP, the finite split priors, and the use of min-sum messages, ..." Call S_α a heuristic motivated by (3)-(4). Add one clause on lambda_j.
- **C11:** Table I caption: "Ratios carry about ±7% (1σ) statistical uncertainty." Cite the paired state-VN result.
- **C12:** use one run for both Fig. 1 panels (data exist), or note the difference in the caption.
- **C13:** "on the order of 10^-7 for 5 iterations and 10^-5 for 32 and 1000 iterations", or give the event counts.
- **C14:** "aSCED-48 and aSCED-384 follow [5, Sec. VI-A2] with Δ ∈ {2, 3} and {5, 6}, respectively."
- **C15:** "L_split = 10^6 to approximate masking", plus half a sentence on the update order (CN update first, on inherited messages).
- **C17:** "We collect at least 200 FEs per point in our own simulations." Footnote that the ML curve [27] has about 50.
- **C19:** one clause explaining the R = 6 peak.
- **C25:** "about 0.14 dB". **C27:** fix the typo.
- **C22, C23:** check against [12] and the genie code before writing. **Needs a check, not author approval.**
- **C26:** author decision: keep S2 (state why) or switch to S1.

### 5.4 Space and optional work [PROPOSED - not approved]

- **Space candidates:**
  - shorten the EC paragraph (C);
  - drop the dashed BSD curves in Fig. 2 and give one number instead (C);
  - shorten Sec. II notation.
- **Optional simulation (needs author approval; moderate cost):** Ye et al. split and S_Ye combined with the proposed stopping rule, at 3 and 4 dB, ≥ 200 FE each. This separates the stopping-rule gain from the split/score gain (C9).
- **Not needed for ISIT:** any rerun of the existing campaign.
- **Journal items:**
  - rate/length-aware stopping;
  - root verification;
  - aSCED with long gate and sequential stopping;
  - immediate split assignment (−8% effort);
  - L_split refinement (job 620812 running);
  - matched-effort BP-MBS;
  - BP + OSD-1/2 comparison;
  - ablation on codes without punctured VNs;
  - memory and fixed-point analysis.

### 5.5 Open decisions for the author

1. C1: Option A, B or C.
2. C2/C3: how to reposition the novelty, and which new references fit.
3. C26: alpha = 2 or alpha = 1.
4. Keep or shorten the EC part.
5. Whether to run the optional Ye + stopping-rule point.
6. Whether to push commit 197fdcd and this summary.
