# Consolidated review — "Belief Propagation Decoding with Beam Search for Short Classical LDPC Codes" (ISIT version)

**Date:** 2026-12-27.
**Scope:** abstract through Sec. V and the bibliography; the appendix is excluded. The GitHub reference [24] is treated as a placeholder. Editorial colouring is ignored.

**Inputs**

| Code | Review | Reviewer and method | File |
|---|---|---|---|
| **O** | Own technical review | coordinator; written before reading A–C | `REVIEW_OWN.md` |
| **A** | Implementation verification | fresh session; re-implemented Algorithm 1 and compared frame by frame with the library | `REVIEW_A_implementation.md` |
| **B** | Numerical consistency and fairness | fresh session; recomputed from raw results | `REVIEW_B_numerics.md`, scripts in `B_scripts/` |
| **C** | Independent ISIT reviewer | fresh session; manuscript and public literature only | `REVIEW_C_isit_reviewer.md` |

**Constraints observed.** No manuscript, code or result file was changed, and no new simulation was run. A and C ran small test scripts (A: under 1 min each; C: toy calculations).

**Independence notes**
- B saw one project-memory note before reading the brief. It contained the earlier 0.537 dB / 43.5% check. B recomputed those values but was not blind to them.
- O took part in earlier simulation work. O did **not** catch the gate dependence (C1). B and C found it independently, and O verified it afterwards from raw data.

Priorities follow GENERAL.md:

| Priority | Meaning |
|---|---|
| P0 | incorrect result or invalid conclusion |
| P1 | important correction before submission |
| P2 | recommended clarification |
| P3 | optional or journal |

"Verified" means O re-derived the claim from the stored data during consolidation.

---

## 1. Executive summary

1. **The numbers are correct.**
   - A re-implemented Algorithm 1 from the text and matched the library on **1,406 frames with 0 mismatches**. This covers decisions, effort, scored candidates and peak paths, on 5G and CCSDS.
   - B reproduced every entry of Tables I and II and every dB figure in the text from raw files.
   - O reproduced the headline values.
   - None of the four reviews found a wrong number beyond rounding.
2. **One headline claim is not robust: the abstract's "approximately 40% less mean decoding effort".**
   - B (rated P0) and C (rated P1) found this independently; O verified it.
   - The saving exists only because aSCED-48 is gated by NMSA-5.
   - With an NMSA-8 gate, aSCED-48 reaches FER 1e-3 at 3.336 dB with mean effort **76.8**. BSD-256 then needs **2.6× as much** (199.6), while the 0.53 dB gain is unchanged (0.54–0.55 dB).
   - The longer gate costs aSCED-48 no measurable FER up to 4 dB.
   - The same dependence applies to "roughly two orders of magnitude" against aSCED-384: 140 and 94 with the 5-iteration gate, but 15 and 6 with the 8-iteration gate.
3. **The novelty framing needs repair (C).**
   - Splitting on the VN in the most unsatisfied checks, with saturation to both values after BP fails, is the core of *augmented BP* (Varnica, Fossorier, Kavčić, TCOM 2007), which is not cited. Later EQML/saturation decoders ([7] among them) are related.
   - The WHD-threshold stop is already evaluated as "plain DET" in the manuscript's own reference [8].
   - What remains clearly new is the **Bethe-based pruning score**, the **pruning diagnosis** (Fig. 1(b), genie) and the **effort analysis**. The paper should lead with these.
4. **Several practical limits are missing.**
   - Sequential latency: 155 vs 37 iterations.
   - Tail effort: p99 above aSCED-48's worst case.
   - Almost all BSD frame errors on the 5G code are wrong codewords, so they are undetected without a CRC.
   - The stop threshold βL_c does not transfer across code lengths and rates. This explains much of (78,60) and makes K the active rule on (180,60).
   - Three reviewers (O, B, C) independently raise latency and tail effort; O and C raise the stop-rule transfer.
5. **No result needs to be withdrawn and no simulation needs to be rerun.** Every P0/P1 item can be fixed in the text with data that already exist. The gate-sensitivity numbers are in `RESULTS/isit_revision/gasced8/`, with ≥ 325 FE per point for aSCED-48 and ≥ 201 for aSCED-384.

C's overall verdict: **weak reject as is; weak accept within reach with mostly textual changes.** Confidence 4/5.

---

## 2. Findings found independently by several reviewers

| Topic | O | A | B | C | Consolidated |
|---|---|---|---|---|---|
| Fig. 1(a) and 1(b) show the same configuration from different runs (4.44e-4 vs 5.00e-4) | P2 | P3 | P2 | P2 | **P2** (all four) |
| Table I: no uncertainty; S1 vs S2 and M = 8 at 3 dB not resolved; P_rank in-sample | P2/P3 | P3 | P2/P3 | P2 | **P2** (all four) |
| EC description incomplete or wrong (conditional retries, gate 8, decimation, latency 242) | P2 | **P1** | P2 | P2 | **P1** |
| Effort claim depends on the aSCED gate | — (missed) | — | **P0** | **P1** | **P0** (verified) |
| Latency, tail effort, memory not discussed despite latency motivation | P2 | — | P1 | P1 | **P1** |
| Bethe estimate uses NMSA messages, not sum-product; λ_j in VN term unexplained | P2 | P3 | — | P2 | **P2** |
| Gate-error estimates (8.6e-8 / 1.1e-5 / 1.4e-5) over-precise (5–14 events) | P3 | P2 | P2 | — | **P2** |
| 40% claim never derived in the body (equal-FER effort missing) | P1 | P3 | (P0 context) | P1 | folded into **C1** |
| "Beam width 256" = peak decoders; [13] "width 2048" = survivors | P1 | — | — | P2 | **P1** |
| βL_c does not transfer across codes; (78,60) explanation incomplete | P2 | — | (number for root share) | P1 | **P1** |
| Conclusion broader than evidence; no limitations | P2 | — | — | P1 | **P1** |
| aSCED-48/384 ensembles (Δ, batches) not specified | — | P2 | — | P2 | **P2** |
| External ML curve ≈ 50 FE/point; "≥ 200 FE" applies to own runs only | P3 | — | P2 | — | **P2** |
| Ye et al. effort excludes scoring (BSD includes it) | P3 | — | P3 | — | **P3** |
| "Down to about 1e-4" vs aSCED-384 is conservative (crossing at 2.4e-5) | P3 | — | P3 | — | **P3** |
| Table II "max" depends on sample size | P3 | — | P3 | — | **P3** |
| "M = 1 only" / "M = 8 only" labels unclear (β, K off) | P3 | — | — | P2 | **P3** |
| Typo "from each the BP state" | P3 | — | — | P2 | **P3** |

---

## 3. Consolidated findings

Format: **location** · issue · evidence · found by · validity/severity · correction · simulation?

### P0

**C1. The abstract's effort advantage depends on the baseline's 5-iteration gate.**

- **Location:** Abstract ("while requiring approximately 40% less mean decoding effort"); Sec. IV-B ("at a small fraction of its effort", "roughly two orders of magnitude more average effort"); Table II; Fig. 2.
- **Issue:** aSCED-48 starts all 48 members (≈ 1,290 iterations) on every frame where NMSA-5 fails: 39.9% of frames at 3 dB, 27.5% at 3.32 dB. A frame that BP would solve at iteration 6–8 costs aSCED ≈ 1,290 iterations but costs BSD only ≈ 7, so an equal gate length is not neutral. The abstract does not name the gate. Sec. IV-A only says a longer gate "may reduce mean effort".
- **Evidence (O verified, from `RESULTS/isit_revision/gasced{5,8}/asced48_fp`, pooled shards):**

| aSCED-48 gate | Eb/N0 at FER 1e-3 | aSCED-48 effort | BSD-256 effort (2.78 dB) | BSD relative to aSCED |
|---|---|---|---|---|
| NMSA-5 (manuscript) | 3.317 dB | 353.1 | 199.6 | 43.5% **less** |
| NMSA-8 (same counter) | 3.336 dB | 76.8 | 199.6 | **2.60× more** |
| NMSA-32 (older counter; B) | — | ≈ 16 | ≈ 199 | ≈ 12× more |
| NMSA-155 bound (C, analytic) | ≈ 3.32 dB | ≤ ≈ 13 | ≈ 200 | > 10× more |

- **FER cost of the 8-iteration gate:**
  - Gate-accepted wrong codewords are 0 of 325–342 FE at 2–3 dB, 5 of 349 at 3.5 dB, 8 of 408 at 4 dB and 42 of 351 at 4.5 dB.
  - B finds the FER difference significant only at 4.5 dB (3.3e-6 vs 2.6e-6, z = 3.0).
- **aSCED-384** (verified): the effort ratio to BSD-256 at 3.5 / 4 / 4.5 dB is 87 / 140 / 94 with the 5-iteration gate and **15 / 15 / 6** with the 8-iteration gate. aSCED-384 keeps the lower FER at 4 and 4.5 dB either way.
- **What survives** (B, verified): at **equal SNR** from 3.0 to 4.5 dB, BSD-256 has a 2.4–8.6× lower FER *and* a lower mean effort than aSCED-48 with either gate (8-iteration gate: 156 / 54 / 16 / 5.8 vs BSD 121 / 30 / 8.0 / 3.9). The equal-FER comparison flips because BSD operates 0.54 dB lower, where its own effort is higher.
- **Found by:** B (P0), C (P1). O missed it, having accepted the author's 5-iteration-gate decision without testing it.
- **Severity.** The number is correct for the stated setup. However:
  - the abstract states it as a general advantage;
  - the authors hold unreported data with a reasonable baseline that reverses it;
  - an expert reviewer can derive the reversal from Fig. 2 alone (C did, with an analytic bound).

  We rate it **P0 for the claim as worded**. The fix is text only.
- **Correction (pick one):**
  - (a) Delete the effort clause from the abstract and keep the 0.53 dB statement, preferably with "with the same five-iteration gate".
  - (b) Replace it with the robust equal-SNR statement: "…and achieves a 2.4- to 8.6-fold lower FER at lower mean effort between 3 and 4.5 dB."

  In both cases, add to Sec. IV-B:
  - the equal-FER efforts (≈ 200 vs ≈ 350 iteration equivalents, 5-iteration gate);
  - one sentence on gate sensitivity (8-iteration gate: ≈ 77, at an FER cost visible only at 4.5 dB);
  - a qualified "two orders of magnitude" for aSCED-384.

  Optional (C): lead with BSD-64 vs aSCED-48 (similar peak parallelism; ≈ 0.4 dB gain). Check its effort against the 8-iteration gate before claiming lower effort.
- **Simulation:** none needed; the 8-iteration-gate data exist. An optional Fig. 2 curve for aSCED-48 with the 8-iteration gate can be drawn from these data.

### P1

**C2. Missing classical prior art for the splitting rule; novelty overstated.**
- **Location:** Abstract ("We propose splitting on the variable node involved in the most unsatisfied checks"); Sec. I; Sec. III-B ("Our proposed rule").
- **Issue:** augmented BP [Varnica–Fossorier–Kavčić, TCOM 2007] builds a tree of decoding attempts after BP fails. It saturates a VN chosen by its degree in the unsatisfied-check subgraph (= U_i) and its reliability. Enhanced quasi-ML decoding [Kang et al., ITW 2019; TCOM 2020 for 5G LDPC] and multi-round BP [Lee et al. 2020; Ismail et al. 2025] follow the same line. The manuscript's own [7] (saturated min-sum "afterburner") is cited only as a gate but, according to [R3] and [R6], also saturates VNs and keeps candidates.
- **Found by:** C only, from secondary descriptions; the full text of ABP was not accessed.
- **Validity:** high. O independently recalls ABP's selection rule as described.
- **Correction:** cite ABP, EQML and [R6], and describe [7] correctly. Write "we split on" instead of "we propose splitting on". Present the new parts as: continuing from the parent's BP state (as in [12]), a bounded beam, and the Bethe-based pruning score. C's E2 gives suggested wording.
- **Simulation:** no.

**C3. The WHD-threshold stop is presented as new, but [8] evaluates one ("plain DET").**
- **Location:** Sec. III-D, contrast "Bezner et al. [8] employ a gradient-boosting classifier. For BSD, we propose a simple stopping criterion…".
- **Found by:** C (reading the public version of [8]). [8] is the authors' own group's paper, so it is easy to confirm.
- **Correction:** credit threshold stopping to [8] and [Pillet et al.], and for OSD to [Yue et al.]. Present the K/M combination inside a beam as the adaptation.
- **Simulation:** no.

**C4. The EC description is wrong as written.**
- **Location:** Sec. IV-C ("Two additional unpruned rounds allow up to 1024 concurrent paths"; "directly accepts the NMSA-32 output if BP converges within eight iterations").
- **Issue (A, from code `Beam_Search_Decoder.cpp:2517/2607/2660`):**
  - The two extra rounds are **conditional retries**, used only if no codeword was found: 11% / 1.8% / 0.2% of explored frames at 2 / 3 / 4 dB.
  - If NMSA-32 converges after more than 8 iterations, exploration restarts from the channel LLRs and the late codeword stays a candidate.
  - EC rounds run BP → prune → split, whereas BSD runs split → BP → prune.
  - Converged paths stay in the beam.
  - Completion: settle 10 iterations, then fix 2·1.5^k VNs per step with 5 iterations each.
  - No cap was active; the maximum observed latency is 242 iterations.
- **Additional points:**
  - EC's 2–9× effort is quoted at equal SNR; at equal FER 1e-3 it is about 4.5× (B).
  - BSD-2048's own effort is never given (C).
- **Found by:** A (P1), O, B, C (P2, under-specification).
- **Correction:** use A's wording: "…decimation of all 256 paths. If no codeword is found, up to two retries each add one unpruned round, yielding up to 1024 concurrent paths." Add one clause on the late-converging NMSA-32 case and point to the code for the schedule. Give the equal-FER ratio or the absolute BSD-2048 effort.
- **Simulation:** no.

**C5. Latency, tail effort, undetected errors and memory are not discussed, although the introduction motivates the work with latency.**
- **Evidence:**
  - Worst-case sequential iterations: 155 (BSD) vs 37 (aSCED-48).
  - Worst-case effort: 19,579 vs 1,541.
  - Near FER 1e-3 the BSD p99 is 4,139 (B, dense run at 2.78 dB) vs 1,392 for aSCED-48; about 3.8% of BSD frames exceed aSCED-48's worst case.
  - Peak parallel decoders: 256 vs 48.
  - BSD terminates before d_max only when a codeword was found, and Pr(R ≥ 25 | FE) ≈ 1e-3 (Fig. 3). So ≈ 99.9% of BSD-256 FEs on C5G(132,66) are wrong codewords, i.e. undetected without a CRC. On CCSDS it is the opposite: 95–96% of FEs have no codeword.
  - Each split copies all edge messages.
- **Found by:** O (P2), B (P1), C (P1).
- **Correction:** two or three sentences in IV-B or V, and optionally aSCED-48 percentiles in Table II (B has them). Mention the need for a CRC in the retransmission scenario.
- **Simulation:** no (existing data).

**C6. "Beam width 256" is ambiguous and mixes definitions with [13].**
- **Issue:** B counts peak decoders (children), while BSD-256 retains W = 64 paths after the first prune. [12] and [13] use the beam width to mean survivors ([13]: L = 2048).
- **Found by:** O (P1), C (P2).
- **Correction:** "with up to 256 concurrent BP decoders (BSD-256)" in the abstract and introduction; define B once; in IV-C write "[13] retains up to L = 2048 paths"; state W for BSD-2048.
- **Simulation:** no.

**C7. The stop threshold βL_c does not transfer across codes; the (78,60) explanation is incomplete.**
- **Location:** Sec. III-D; IV-C ("Root miscorrections account for a substantial fraction of the FEs. Detecting these is left for future work"); Fig. 4.
- **Evidence:**
  - For the transmitted word, E[D(X)]/L_c = n[σφ(1/σ) − Q(1/σ)]:
    - (132,66): 5.2 / 3.3 / 2.0 at 2 / 3 / 4 dB, so P(D ≤ 5L_c) = 0.49 / 0.89 / 0.99;
    - (180,60) near its operating point: E[D(X)]/L_c ≈ 11–12, so P(D ≤ 5L_c) < 1% and K always decides (C; O checked the formula: 11.6 at 2.5 dB);
    - (78,60): ≈ 0.4, so any codeword is accepted.
  - On (78,60) BSD's mean effort is 2.48–2.49 iterations for every B: it essentially never splits.
  - Root miscorrections are 37–46% of FEs (B).
  - Project studies (journal Z1–Z4) give the share of ML-type errors and what fixes help:
    - about half of the FEs are ML-type;
    - the stop rule dominates near the operating point;
    - a root gate gains only 0.02–0.03 dB;
    - a smaller β gains 0.06–0.08 dB.
  - The reference curves from [5] are ungated ensembles, while BSD accepts the converged root (C), so part of the 0.24 dB is a gate effect.
- **Found by:** O (P2), C (P1), B (root share).
- **Correction:**
  - state that β (and K) were tuned on C5G(132,66);
  - report the mean effort for (180,60) and (78,60) (the data exist);
  - replace "a substantial fraction" with a number;
  - name the rate and length dependence of βL_c and the root acceptance as the cause;
  - present rate-aware stopping and root verification as future work.
- **Simulation:** no.

**C8. The conclusion is broader than the evidence and states no limitations.**
- **Issue:** "An ablation study demonstrates the effectiveness of the … stopping criterion": Table I tests only two extremes (0.14× and 26.4× effort), on one code whose state VNs take 45–54% of splits. The conclusion quotes only the favourable "within 0.3 dB of OSD-4".
- **Found by:** O (P2), C (P1).
- **Correction:** C's E8 wording. The ablation shows that split and score reduce FER at similar or lower effort, and that the stopping rule trades FER for effort. Add: "trails ML by 0.74 dB on CCSDS (128,64); aSCED remains better on (78,60); aSCED-384 is better below FER ≈ 2·10⁻⁵."
- **Simulation:** no.

### P2

| # | Finding | Found by | Correction (text only unless stated) |
|---|---|---|---|
| C9 | **Gain over the Ye et al. adaptation is mostly a stopping-rule gain.** The adaptation stops at the first codeword. "M = 1 only" alone raises the BSD FER by 4.59× at 4 dB, of a total gap of ≈ 6.3× (≈ 80% on a log scale), and about two thirds at 3 dB. [12, Alg. 3] has `num_results` > 1. | C (P1) | One sentence pointing to the M = 1 row. Optionally one operating point with the Ye split and S_Ye under the proposed stop (moderate cost). |
| C10 | **Prop. 2 vs implementation.** (4) is evaluated with NMSA messages after a fixed number of iterations, which is not exact even on a tree. The VN term uses L_split + λ_j, not BP's prior. C gives the rationale: with this choice S₁ is the negative log partition function of the softly constrained code (the q_j(a_j) factors cancel). | O, A, C | Add "and the use of min-sum messages"; call S_α a heuristic motivated by (3)–(4); give the λ_j rationale in one clause. |
| C11 | **Table I statistics.** About 300–480 FE per cell gives σ ≈ 7% for unpaired ratios. S₁ is 1.03 [0.90, 1.18]; M = 8 at 3 dB is 0.91 [0.79, 1.04]; "state VNs excluded" is 1.17 [1.02, 1.33] (paired at 4 dB: 1.14 [1.03, 1.25]). P_rank is in-sample for S₂ (lists also used to fit α). | O, A, B, C | Uncertainty note in the caption; cite the paired result; say "calibration lists". |
| C12 | **Fig. 1(a) vs 1(b).** BSD-256 S₂ at 3 dB is 4.44e-4 vs 5.00e-4 (z ≈ 1.7); wt(s) and S_Ye are offset likewise. The genie appears in only one run, so the S₂-to-genie ratio is 1.5 or 1.7. | O, A, B, C | Use one run for both panels, or state it in the caption. |
| C13 | **Gate-error estimates over-precise.** 8.6e-8 / 1.1e-5 / 1.4e-5 rest on 5 (B: 6) / 11 / 14 events; 95% CI for the 5-iteration value ≈ [2.8e-8, 2.0e-7]; 32 vs 1000 iterations not resolved. | O, A, B | "On the order of 10⁻⁷ vs 10⁻⁵", or give the counts. |
| C14 | **aSCED ensembles not specified.** aSCED-48 = 2 blocks × (4 batches Δ = 2 + 1 batch Δ = 3); aSCED-384 = 4 × (Δ = 5 + Δ = 6). | A, C | One clause plus a pointer to [5, Sec. VI-A2]. |
| C15 | **The split assignment acts one half-iteration late.** Each round starts with a CN update on the inherited messages, so "L_split = 10⁶ to emulate masking" is approximate. Immediate assignment: same FER (McNemar p = 0.11–0.15), 8–14% less effort on split frames. | A | Write "approximate masking" and state the update order. The immediate variant is a journal item (−8% effort). |
| C16 | **Scoring-cost assumption** (1 iteration per S_α evaluation). Sensitivity: at 5× the cost, 43.5% becomes 33%; parity at about 17×. Split rule, sorting, state copies and aSCED's extra rows are not counted. | B, C, O | One sentence on the sensitivity. |
| C17 | **External curves below the paper's FE standard.** The ML database has ≈ 50 FE per point (0.74 dB gap ≈ [0.69, 0.82]). The NBP-D, BP-MBS and NN-MBS points are digitized without source annotation. | O, B | Limit "≥ 200 FE" to own simulations; footnote. |
| C18 | **Missing CCSDS comparator:** Rosseel et al. (BP-RNN diversity + OSD-1/2) reach ≤ 0.2 dB of ML with OSD-2 (different FER range). BP + low-order OSD is the standard near-ML option at this length. | C (P1) | One citation and sentence; say why OSD post-processing is not considered. |
| C19 | **Fig. 3 peak at R = 6 is unexplained.** It is the K = 5 rule acting on frames with d₁ = 1: 9.4% of frames end there (verified), spending up to ≈ 600 iterations after a codeword was found, roughly a quarter of the mean effort. | C | Explain the peak; it supports C7. |
| C20 | **"Mean effort approaches that of BP"** holds for any gated decoder. The specific result is the cost per gate failure (≈ 20 for BSD vs > 1,200 for aSCED-48 at 4.5 dB). With the 8-iteration gate, aSCED-48 is also at 1.7× BP at 4.5 dB. | C | Rephrase around the cost per failure. |
| C21 | **High-SNR behaviour.** The gain over aSCED-48 shrinks (0.53 → 0.27 dB) and the OSD-4 gap grows. M = 8 lowers the FER at 4 dB to 0.68×, so the stop rule limits high-SNR FER. | C, O | One sentence. |
| C22 | **Attribution in Sec. III-B:** "LLRs oscillate due to degeneracy" ([12]). C reports that [12] attributes the oscillation to short cycles. [12] is now published (PRX Quantum 7, 033002, 2026, per C). | C | Check against [12] and fix the wording and reference. *Not verified by O.* |
| C23 | **"ML-type" in Fig. 1(b) undefined;** genie fill rule for the other W−1 slots unstated. The genie run's recorded `score_policy` is `unsat_checks` while its task name says `linear`: check which ranking was used. | C, O | Define both in the caption; check the genie configuration in code. |
| C24 | **Build provenance:** results come from ≥ 4 library builds; the commit-to-binary mapping is plausible but not proven. Two builds were identical on 60,000 frames each. | A | Release one tagged build and reproduce one point per figure (no campaign rerun). |
| C25 | **"Within 0.14 dB" of the ML lower bound** is 0.144 dB. | B | "about 0.14 dB" |
| C26 | **Choice of α.** S₁ (untuned, from Prop. 1) costs 3% FER (not significant); CCSDS retuning chose α = 1; the "single left shift" argument is weak next to the nonlinear Ẑ_B. | C, O | Say why S₂ is preferred, or default to S₁. Judgement call. |

### P3 (optional / minor)

| # | Item | Found by |
|---|---|---|
| C27 | Typo: "from each the BP state of a path" → "from the BP state of each path" | O, C |
| C28 | "M = 1 only" / "M = 8 only" → say that β and K are disabled | O, C |
| C29 | aSCED-384 "down to about 10⁻⁴" understates BSD: the crossing is at 2.4·10⁻⁵ (3.76 dB); BSD is still better at 3.5 dB (z = 3.8) | O, B |
| C30 | Table II "max" depends on frames simulated (1e6…3.6e8) | O, B |
| C31 | Ye et al. effort excludes S_Ye scoring (≤ 7% advantage to Ye) | O, B |
| C32 | Rounding on the boundary: OSD-4 gap 0.185 → "0.18"; NBP-D 0.124–0.132 → "0.12"; literature gaps use the plotted run, EC gains use the paired run (Δ 0.007 dB) | O, B |
| C33 | AED-11 [4] configuration undescribed; FE unknown; AED is defined in [2], [3] | O |
| C34 | Zc = 6 codes do not follow the TS 38.212 lifting rule for K = 60 (K_b = 6 → Z_c = 10); write "derived from BG2 as in [5]" | C |
| C35 | Fig. 4: BSD with B ≥ 64 beats OSD-4 on (180,60) by ≈ 0.2–0.4 dB (O: 0.21 and 0.40). A strong, unmentioned result. | C |
| C36 | Fig. 5 caption lists β = 5 among the retuned parameters (it is the default); Fig. 2 dashed curves are hidden; notation C(132,66) vs C5G(132,66) | C |
| C37 | Cite guided decimation guessing (Gong et al.) next to [12], [23] | C |
| C38 | State-VN LLRs are ±10⁻¹⁰ in the code (paper: 0); some baselines use the all-zero codeword (valid by symmetry). Code release note only. | A |
| C39 | Lost in shortening: prune-after-BP is justified by ablation (prune-before: 1.38× / 1.32× FER at 0.81 / 0.94× effort) | O |
| C40 | L_split = 30 is not optimal (J3 stage 1: L ≈ 10 gives 0.75× FER at 0.85× effort). Journal, per the author's decision. | O |

---

## 4. Simulation recommendations

Nothing must be simulated for ISIT. All P0/P1 fixes are textual or use existing data.

| Item | Motivation | Benefit | Cost | ISIT / journal |
|---|---|---|---|---|
| aSCED-48/384 with the 8-iteration gate in Fig. 2 or text | C1 | honest gate sensitivity | **none** (data in `gasced8`) | ISIT, optional |
| aSCED-48 percentiles in Table II | C5 | tail and latency comparison | none (B computed them) | ISIT, optional |
| Mean effort for (180,60), (78,60) | C7 | shows the stop-rule behaviour | none (`figzc6_*.dat`) | ISIT |
| Ye split + S_Ye under the proposed stop rule, 2 SNRs | C9 | separates stop-rule from split/score gain | moderate (≈ 2 points × ≥ 200 FE; low effort per frame) | ISIT optional, else journal |
| aSCED-48 with NMSA-32 gate, fixed counter, or with sequential early stopping | C1 | strongest fair baseline | low–moderate | journal (ISIT if the abstract keeps an effort claim) |
| Rate/length-aware β; root verification | C7 | turns a limitation into a result | partly done (Z1–Z4) | journal |
| Immediate split assignment | C15 | about 8% less effort | low | journal |
| Matched-effort BP-MBS re-implementation; OSD-1/2 post-processing comparison | C6, C18 | removes reliance on digitized curves | high | journal |
| Ablation on further codes (no punctured VNs), degree-normalised U_i | C8 | generality of the split rule | moderate–high | journal |
| L_split refinement (job 620812 running) | C40 | lower FER and effort | running | journal |

---

## 5. Conclusions

### 5.1 Overall technical soundness
- **High for the numerics and the algorithm.**
  - The re-implementation matches the library exactly.
  - All table and text values reproduce.
  - Props. 1–2 hold (C checked them numerically on a toy tree).
  - Tuning, validation and test seeds are disjoint (A).
- **The weak points are interpretation and positioning:**
  - an effort claim that depends on the baseline's gate;
  - missing prior art;
  - a stop rule tuned to one code;
  - no latency discussion.

### 5.2 Prioritised revision checklist
1. **C1 (P0):** remove or qualify the abstract's 40% clause; add the equal-FER efforts and gate sensitivity to IV-B; qualify "two orders of magnitude".
2. **C2–C3 (P1):** cite ABP, EQML and [R6]; describe [7] correctly; credit threshold stopping to [8] / [Pillet] / [Yue]; reposition the novelty around the Bethe score, the pruning diagnosis and the effort analysis.
3. **C4 (P1):** correct the EC description (conditional retries, late NMSA-32 convergence, schedule pointer, effort basis).
4. **C5 (P1):** add latency, tail, undetected-error and memory sentences.
5. **C6 (P1):** define B as peak concurrent decoders; fix the [13] width wording.
6. **C7 (P1):** state that β was tuned on (132,66); report the (180,60) and (78,60) efforts; rewrite the (78,60) explanation with numbers.
7. **C8 (P1):** rewrite the conclusion with limitations.
8. **P2 items, in order of ease:** C13, C25, C14, C10, C11, C12, C9, C17, C19, C21, C20, C16, C18, C22, C23, C24, C26.
9. **P3 as space permits:** the typo (C27) and C35 (a positive result) first.

### 5.3 Withdraw or rerun?
- **Withdraw:** only the unqualified effort clause in the abstract (C1). No numerical result is withdrawn.
- **Rerun:** none. One manual check: the genie's ranking policy (C23).

### 5.4 Main acceptance risks (ISIT)
1. **Novelty versus ABP, EQML and [12]/[13]** (C2, C3). This is the most likely reviewer objection, and is easily mitigated by citation and framing.
2. **Fairness of the effort comparison** (C1). An expert can derive the reversal from the figure.
3. **Practicality:** latency and undetected errors (C5).
4. **Mixed generalisation:** (78,60), CCSDS gap to ML, trailing NN-MBS and BP-MBS (C7, C8, C18).
5. **Heuristic theory** (C10). A minor risk once the text is honest about it.

### 5.5 Journal extensions
- fair-baseline study: aSCED with long gate and sequential stopping, at matched latency;
- rate/length-normalised or learned stopping, with β, K and M studied separately;
- root verification for high-rate codes;
- L_split and immediate-assignment variants;
- prune timing;
- the BSD + aSCED union;
- matched-effort comparison with BP-MBS and BP + OSD-1/2;
- memory and fixed-point analysis, and a min-sum-friendly Ẑ_B;
- ablation on codes without punctured VNs;
- a full EC study with a per-path budget;
- CRC-aided selection;
- analysis of when the Bethe estimate ranks paths reliably.
