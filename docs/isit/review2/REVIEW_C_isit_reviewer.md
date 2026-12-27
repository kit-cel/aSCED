# Review: "Belief Propagation Decoding with Beam Search for Short Classical LDPC Codes" (ISIT, independent reviewer C)

Tags. Priority P0-P3 as in GENERAL.md. Status: **[error]** = verified error or inconsistency, **[unsupported]** = claim not supported as stated, **[judgement]** = matter of judgement. Effort: **[text]** = text only (possibly with data the authors must already have), **[data]** = new simulation. Numbers read from plots are approximate and marked "≈".

## 1. Summary of the contribution

The paper studies beam-search decoding (BSD) for short binary LDPC codes. A 5-iteration min-sum root acts as a gate. If it fails, the decoder repeatedly picks one variable node (VN) per path, creates both bit assignments with a saturated prior, runs five more iterations from the inherited messages, and prunes. Three design rules are examined:

1. Split on the VN in the most unsatisfied checks.
2. Prune with S_α = −log Ẑ_B + α PM_ch. This score is motivated by an exact posterior decomposition (Prop. 1) and the Bethe formula (Prop. 2).
3. Stop when a found codeword has weighted Hamming distance (WHD) at most βL_c, or after K extra rounds, or after M codewords.

On the 5G code (132,66), BSD-256 gains 0.53 dB over aSCED-48 at FER 10⁻³ and stays within 0.3 dB of OSD-4 down to 10⁻⁵. Results on (180,60), (78,60) and CCSDS (128,64) are mixed.

## 2. Main strengths

- **The pruning score is well motivated and appears new.** Prop. 1 gives an exact target, and the approximation enters only through Ẑ_B. I found no earlier use of a Bethe estimate to prune BP decoding paths. It beats the syndrome-weight and Ye et al. scores by a clear margin (Table I: FER ratios 1.55 and 1.64). The untuned S₁ is already within 3% of S₂.
- **The pruning diagnosis is informative.** Fig. 1(b) splits the FER into first prune, later prune, unpruned and ML-type errors, and adds a genie bound. Few papers on list-type BP decoders do this.
- **Effort reporting is better than usual.** Table II gives mean, p99, p99.9, maximum and a worst-case bound, and counts pruned paths and scoring. I recomputed the bounds and they are exact: 16 635 BP iterations + 2 944 score evaluations = 19 579, and 5 + 48·32 = 1 541.
- **Negative results are reported**: the loss on (78,60), the loss to aSCED-384 at high SNR, and the 0.74 dB gap to ML on CCSDS.
- **The technical core is sound.** I checked Prop. 1, Prop. 2 and eq. (4) numerically on a small tree code with two assigned bits, and they hold. Algorithm 1 agrees with the text on d_max = 30, I_d, W₀/W, the stop-before-prune order and the case P_d = ∅.
- **The dB figures agree with the plots.** This covers 0.53/0.46/0.27, 0.50/0.45, 0.18/0.27, the two 0.14 dB values in Fig. 4, and 0.12/0.74/0.13/0.23/0.05/0.12/0.18 in Fig. 5.

## 3. Main weaknesses

**W1. The effort advantage over aSCED comes largely from the 5-iteration gate and from giving early stopping to BSD only.**
P1 [unsupported] [text; one inexpensive curve preferred]
- *Location:* abstract ("while requiring approximately 40% less mean decoding effort"); Sec. IV-B ("at a small fraction of its effort", "roughly two orders of magnitude more average effort"); Table II; Fig. 2.
- *Issue:* aSCED is started whenever NMSA-5 fails, i.e. on 39.9% of frames at 3 dB. All 48 paths then run, with no ensemble-level stopping. NMSA-155 is already in the paper and is a natural alternative gate. Non-convergence implies a frame error, so the invocation rate is at most FER(NMSA-155). The mean effort of aSCED-48 is therefore at most E[NMSA-155] + FER(NMSA-155)·48·32:

| E_b/N_0 | NMSA-155 FER (≈, Fig. 2) | aSCED-48, NMSA-155 gate (bound) | aSCED-48 as reported | BSD-256 |
|---|---|---|---|---|
| 3.0 dB | 1.3·10⁻² | ≤ 28 | 522 | 121 |
| 3.5 dB | 2.6·10⁻³ | ≤ 9.2 | 282 | 30.0 |
| 4.0 dB | 3.5·10⁻⁴ | ≤ 4.6 | 122 | 7.97 |

- At FER 10⁻³, aSCED-48 (≈3.32 dB) would cost about 13 iterations and BSD-256 (≈2.79 dB) about 195-230. The sign of the headline comparison flips, by more than a factor of ten.
- For aSCED-384 the same bound gives ≤ 37 iterations at 3.5 dB, against 30.0 for BSD-256. That is not "a small fraction".
- The cost of the longer gate is extra accepted wrong codewords. The paper's own figure at 4 dB is at most about 1.4·10⁻⁵, against an aSCED-48 FER of ≈ 5·10⁻⁵. Even if 10% of the NMSA-155 errors at 3.3 dB were undetected, aSCED-48 would lose only about 0.1 dB of a 0.53 dB gap.
- The short gate is justified for BSD-256 and aSCED-384 near FER 10⁻⁵. It is not justified for aSCED-48 at 10⁻³. The sentence "A longer gate may reduce mean effort but accept more incorrect codewords" names the trade-off but does not say that the headline depends on it.
- The paper's own reference [8] shows how strongly gating plus sequential stopping cuts ensemble effort: 1.04 to 1.15 of 64 members on average at FER 10⁻³, on longer 802.11 codes and with OSD-1 post-processing.
- *Why P1 and not P0:* the reported numbers are correct for the stated setup, the gate is disclosed in Sec. IV-B, and the FER gain is unaffected. The conclusion drawn from them is not general.

**W2. The closest classical prior art is missing, and it contains the proposed splitting rule.**
P1 [unsupported novelty claim] [text]
- *Location:* abstract and Sec. I ("We propose splitting on the variable involved in the most unsatisfied checks, a criterion also used in bit-flipping decoding [14]"); Sec. III-B ("Our proposed rule").
- *Issue:* there is an established line of work on "BP fails, then saturate a suspicious VN to both values, rerun BP and keep the best codeword".
  - *Augmented BP* (ABP), Varnica, Fossorier and Kavčić, 2007 [R1]. A later patent [R2] describes it as a binary tree of decoding attempts. At each split, the VN is chosen by "the degree of that node with respect to" the current set of unsatisfied checks "and the reliability of its input prior". That degree is exactly U_i. The only apparent difference is the tie-break, which uses the channel LLR instead of |λ_i^tot|. Kang et al. [R3] give a similar account and state the final minimum-distance selection.
  - *Enhanced quasi-ML decoding*, Kang et al. [R3], [R4]. It uses sign-flip-based VN selection and stops sub-branches once a codeword is found. The journal version targets 5G LDPC codes.
  - *Multi-round BP*, Lee et al. [R5] and Ismail et al. [R6]. The latter surveys these methods.
  - *Reference [7] of the manuscript* is cited only as a gate. According to [R3] and [R6], it also saturates unreliable VNs and builds a candidate list.
- *Why it matters:* a reviewer who knows ABP will read the omission as an overclaim. What is new here is a finite beam with an a-priori path score, not the branching variable.
- *Caveat:* I could not access the full text of [R1]. My description relies on [R2], [R3] and the published abstract.

**W3. The WHD stopping rule is presented as new although the manuscript's own reference [8] evaluates one.**
P1 [unsupported novelty claim] [text]
- *Location:* Sec. III-D ("Bezner et al. [8] employ a gradient-boosting classifier. For BSD, we propose a simple stopping criterion reusing the WHD").
- *Issue:* reference [8] also runs "plain DET", which stops a sequential ensemble by thresholding a channel metric (its eq. (6)) identical to D(x) here. It credits the idea to Pillet et al. [R7]. WHD-based stopping rules are also established for OSD [R8]. According to [R3], stopping after a preset number of codewords, i.e. the M rule, was already used in the manuscript's reference [7]. The contrast "classifier versus our simple threshold" is therefore misleading. The combination with K and M inside a beam may still be new.

**W4. The threshold βL_c does not transfer across codes, although Sec. IV-C sets out to test "how well the proposed decoder and its parameters generalize".**
P1 [verified by calculation] [text for limits and effort; data for a fix]
- *Location:* Sec. III-D; Sec. IV-C; Fig. 4.
- *Issue:* for the transmitted codeword, E[D(X)]/L_c = n[σφ(1/σ) − Q(1/σ)], which depends on n and on the SNR. A small Monte Carlo check gives the following for β = 5:

| Code, E_b/N_0 | E[D]/L_c | P(D ≤ 5L_c) for the transmitted word |
|---|---|---|
| (132,66), 2 / 3 / 4 dB | 5.2 / 3.3 / 2.0 | 0.49 / 0.89 / 0.99 |
| (180,60), 2.34-2.67 dB | 12.3-10.9 | 0.003-0.009 |
| (78,60), 4 dB | 0.37 | ≈ 1 |

- On (180,60) the criterion almost never accepts the correct codeword, so the K = 5 extra rounds nearly always run. On (78,60) it accepts almost any codeword, so decoding effectively stops at the first one. This may contribute to the unexplained loss there, which hardly depends on B.
- No effort is reported for either code, so the reader cannot see any of this.

**W5. The gain over the Ye et al. adaptation is mostly a stopping-rule gain.**
P1 [unsupported attribution] [text; one curve preferred]
- *Location:* Sec. IV-B ("BSD-256 gains 0.50 and 0.45 dB over our adaptation of Ye et al., albeit at higher mean effort"); Fig. 2.
- *Issue:* the adaptation stops at the first round that yields a codeword. Table I shows that this change alone ("M = 1 only") raises the FER of BSD-256 by a factor of 4.59 at 4 dB. The whole FER gap at 4 dB is only a factor of ≈ 6.5. On a log scale about 80% of it can be explained by stopping, and about two thirds at 3 dB.
- Alg. 3 of [12] also has a parameter `num_results` > 1 that collects several solutions and returns the best. The weakest-FER setting was chosen as the baseline.

**W6. Latency, undetected errors and memory are not discussed, although the motivation is latency.**
P1 [judgement; the undetected-error point is verified from Fig. 3] [text]
- *Location:* Sec. I ("For time-sensitive packets, a retransmission may violate latency constraints"); Table II; Fig. 3.
- *Latency:* BSD-256 can need 155 sequential iterations plus 22 score-and-sort steps. Gated aSCED needs 5 + 32 = 37 iterations and no sorting. The worst-case effort is 19 579 against 1 541. The text discusses only the mean and the p99.
- *Undetected errors:* the paper stresses that BP frame errors are mostly detected. In BSD, any termination before d_max requires F ≠ ∅, i.e. a codeword is returned. Fig. 3 shows that Pr(R ≥ 25 | FE) is only about 10⁻³. So at 2.8 dB on C_5G(132,66) at least ≈ 99.9% of the BSD-256 frame errors are wrong codewords, i.e. undetected without a CRC. On CCSDS the opposite holds (95-96% without a codeword). This matters for the retransmission scenario and is never stated.
- *Memory:* each path stores all edge messages, and each split copies them.

**W7. Stronger published results on the CCSDS code are missing.**
P1 [unsupported positioning] [text]
- *Location:* Fig. 5; Sec. IV-C.
- *Issue:* Rosseel et al. [R9] use the same (128,64) code. With ten parallel BP-RNN paths of 25 iterations, they report a gap to ML of 0.63 dB with OSD-1 post-processing and of at most 0.2 dB with OSD-2. BSD-256 is 0.74 dB from ML at FER 10⁻³. The FER levels are not the same (theirs are mainly around 10⁻⁴), so this is indicative only. More generally, BP followed by low-order OSD is the standard near-ML option for these lengths. OSD-4 appears here only as a bound, without any statement about cost.

**W8. The conclusion is broader than the evidence.**
P1 [unsupported] [text]
- *Location:* Sec. V.
- *Issue 1:* "An ablation study demonstrates the effectiveness of the proposed splitting rule, pruning score, and stopping criterion." The ablation covers one code. That code has punctured VNs that take 44.8-53.5% of all splits, so the splitting result may be specific to it. For stopping, Table I compares only two extremes (0.14× and 26.4× effort at 3 dB). It shows a trade-off, not superiority at equal effort, and β, K and M are never separated.
- *Issue 2:* the only performance figure quoted is the favourable "within 0.3 dB of OSD-4". The 0.74 dB gap on CCSDS, the 0.24 dB loss on (78,60) and the crossover with aSCED-384 are left out.

## 4. Essential revisions before submission

**E1 (W1, P1) [text; preferably one cheap curve].** Tie the effort claim to the gate or remove it from the abstract.
- Abstract, option A: "... gains 0.53 dB over affine subcode ensemble decoding with 48 paths at a frame error rate of 10⁻³ when both decoders use the same five-iteration gate." Delete the 40% clause. It is also never derived in the body, and the two efforts are taken at different SNRs.
- Sec. IV-B, add: "The effort of aSCED depends strongly on the gate. With an NMSA-155 gate, the mean effort of aSCED-48 at 3 dB would be at most 28 iterations, at the cost of additional undetected errors. We use the NMSA-5 gate for all decoders because longer gates limit the FER of BSD-256 near 10⁻⁵."
- Preferred: add one aSCED-48 curve with an NMSA-32 gate, or with the same WHD threshold applied sequentially.
- Consider leading with **BSD-64 versus aSCED-48**. Peak parallelism is then nearly equal, the gain is still ≈ 0.4 dB, and the effort is lower under the same gate. BSD-64 is plotted but never discussed.

**E2 (W2, P1) [text].** Cite [R1], [R3] or [R4], and [R6], and describe [7] correctly. Suggested wording for Sec. I: "Augmented BP [R1] and later quasi-ML decoders [7], [R3], [R4] also saturate selected VNs to both values after BP fails. As in [R1], we select a VN in the most unsatisfied checks. Unlike these decoders, we continue from the parent's BP state, as in [12], and keep a bounded beam by ranking unfinished paths with a Bethe-based score." Replace "We propose splitting on" by "We split on" in the abstract. Attribute message inheritance to [12], whose Alg. 3 already warm-starts each child.

**E3 (W3, P1) [text].** Suggested wording for Sec. III-D: "Thresholding the metric of the best candidate has been used to stop sequential ensembles [R7], [8] and OSD [R8]. We adapt this idea to BSD and combine it with limits on the number of extra rounds and, as in [7], codewords."

**E4 (W4, P1) [text with existing data].** State that β was chosen for C_5G(132,66), and report the mean effort for (180,60) and (78,60). Add: "Since E[D(X)]/L_c grows with n and with the noise variance, β should be adapted to the code; for C_5G(180,60), decoding mostly stops through K." A threshold β′·n[σφ(1/σ) − Q(1/σ)] is a natural code-independent form. Testing it needs new data and is optional.

**E5 (W5, P1) [text, or one curve].** Add after the 0.50/0.45 dB sentence: "A large part of this gain stems from the stopping rule, cf. the row M = 1 in Table I." Better, add the Ye split rule and S_Ye with the proposed stopping rule as one operating point.

**E6 (W6, P1) [text with existing data].** Add two or three sentences: worst-case sequential iterations (155 against 37), the share of undetected BSD errors on both codes, and the need for a CRC in the retransmission scenario.

**E7 (W7, P1) [text].** Cite [R9] and compare on CCSDS in one sentence. Say why OSD-type post-processing is not considered, e.g. Gaussian elimination in hardware.

**E8 (W8, P1) [text].** Suggested conclusion: "On C_5G(132,66), an ablation study shows that the splitting rule and the pruning score reduce the FER at similar or lower effort, and that the stopping rule trades FER for effort. BSD-256 operates within 0.3 dB of OSD-4 there, but trails ML by 0.74 dB on C_CCSDS(128,64), and aSCED remains better on C_5G(78,60)."

## 5. Minor comments

**Technical and methodological**

1. **Sec. III-C, "Due to the suboptimality of BP and the finite split priors".** P2 [error, incomplete] [text]. The messages come from NMSA, not from sum-product, so (4) is not exact even on a tree with L_split → ∞. My toy check confirms this. Add "and the use of min-sum messages".
2. **Sec. III-C, L_j^Bethe = L_j^BP + λ_j.** P2 [unexplained] [text]. BP runs with the prior L_j^BP alone, but the VN term adds λ_j. There is a good reason: with this choice S₁ is the negative log partition function of the softly constrained code, because the q_j(a_j) factors cancel. One clause would help.
3. **Choice of α, Sec. IV-A and Fig. 5.** P2 [judgement] [text]. S₁ follows from Prop. 1 without tuning, costs 3% in FER, and α = 1 was selected on CCSDS. The remark on "a single left shift in fixed-point arithmetic" carries little weight next to the nonlinear functions in Ẑ_B. Recommend S₁ as the default, or say why S₂ is preferred.
4. **Effort metric, Sec. IV, "we count one additional BP iteration per evaluation".** P3 [judgement] [text]. Computing log Z_c^C and log Z_vc needs tanh/log-type operations, unlike an NMSA iteration. The dashed curves show the effect is small, so say so.
5. **Fig. 1(a) versus Fig. 1(b).** P2 [error, inconsistency] [text]. At B = 256 and 3 dB, panel (a) shows S₂ ≈ 4.5, wt(s) ≈ 7.0 and S_Ye ≈ 7.5 (×10⁻⁴). Panel (b) shows ≈ 5.0, 7.8 and 8.2. The genie is ≈ 3.0 in both. The panels seem to use different frames, with the genie taken from only one run. The S₂-to-genie ratio is therefore 1.5 or 1.7 depending on the panel. Use one data set or state the difference.
6. **"ML-type" in Fig. 1(b) is undefined.** P2 [text]. Presumably the returned codeword is at least as likely as the transmitted one. Define it in the caption.
7. **Fig. 3, "This illustrates that BSD adaptively concentrates its effort on difficult frames".** P2 [incomplete interpretation] [text]. The peak at R = 6 is the K = 5 rule acting on frames with d₁ = 1. About 9-10% of all frames spend up to 630 iterations there, roughly a quarter of the mean effort, after a codeword has already been found. Explain the peak.
8. **"Approaches that of stand-alone BP with increasing SNR" (abstract, Sec. IV-B, conclusion).** P2 [judgement] [text]. This holds for any gated decoder with bounded effort, including gated aSCED. The more specific result is the cost once the gate fails: at 4.5 dB roughly 20 iterations per failed gate for BSD against more than 1 200 for aSCED-48.
9. **High-SNR behaviour, Fig. 2.** P2 [missing discussion] [text]. The gain over aSCED-48 falls from 0.53 to 0.27 dB, and the gap to OSD-4 grows. Table I suggests one cause: with M = 8 the FER at 4 dB drops to 0.68 of its value. Mention that the stopping rule limits the FER at high SNR.
10. **"Beam width".** P2 [ambiguous] [text]. B counts children, W₀ and W count survivors, and BSD-256 keeps only 64 paths after the first prune. In [13], the width L = 2048 counts survivors. The comparisons "beam width 256" (abstract) and "using beam widths up to 2048" (Sec. IV-C) therefore mix definitions. Define B once and call it "peak number of parallel decoders". State W for BSD-2048.
11. **(78,60) comparison, Sec. IV-C.** P2 [possibly unfair to BSD] [text]. The curves from [5] are, as far as I can tell, ungated 32-iteration ensembles, while BSD uses the NMSA-5 gate. Part of the 0.24 dB is then a gate effect. Say so, and replace "a substantial fraction" by a number.
12. **Parameter selection and statistics, Sec. IV-A.** P2 [reproducibility] [text]. State how β, K, M, I_round, L_split and W were chosen, and whether the frames used to fit α are disjoint from those in Table I. P_rank is computed on the calibration lists, so it is in-sample for S₂. With 200 errors the relative standard error is about 7%, so give the error counts for Table I or say that the 3% difference between S₁ and S₂ is not resolved.
13. **EC description, Sec. IV-C.** P2 [not reproducible] [text]. "directly accepts the NMSA-32 output if BP converges within eight iterations" is confusing. The decimation schedule, the completion iterations and the stopping rule are missing. "about 2-9 times as many BP iterations" has no absolute reference. Give the BSD-2048 effort, or shorten the EC part.
14. **aSCED ensembles for (132,66).** P2 [reproducibility] [text]. Point to [5, Sec. VI-A2] for the 48- and 384-path constructions, and state that these ensembles are otherwise as in [5].
15. **Table I, "M = 1 only", "M = 8 only".** P2 [text]. Say explicitly that β and K are disabled.

**Attribution and references**

16. **"LLRs oscillate due to degeneracy" (Sec. III-B, citing [12]).** P2 [error in attribution] [text]. The arXiv version of [12] attributes the oscillations to short cycles and does not mention degeneracy in this context. Write "due to short cycles", or cite a source for degeneracy.
17. **[12] has been published**: PRX Quantum 7, 033002, 2026. P2 [text].
18. **Guided decimation guessing [R10].** P3 [text]. This quantum LDPC decoder also keeps both values open in a decision tree, and Ye et al. discuss it as their closest relative. One citation next to [12] and [23] would do.
19. **C_5G(180,60) and C_5G(78,60) with Z_c = 6.** P3 [text]. For 60 information bits, TS 38.212 Sec. 5.2.2 sets K_b = 6 and hence Z_c = 10. These codes use base graph 2 but not the standard's lifting rule. Write "derived from base graph 2 as in [5]".

**Language and presentation**

20. **Sec. III, first paragraph.** P2 [error] [text]. "BSD selects the next VN from each the BP state of a path" should read "from the BP state of each path".
21. **Fig. 5 caption.** P3 [text]. β = 5 is listed among the retuned parameters but equals the default.
22. **Fig. 2, lower panel.** P3 [text]. The dashed BSD curves are hidden under the solid ones. Drop them and give one number in the text.
23. **Code notation.** P3 [text]. The abstract and Sec. I use C(132,66), while Sec. IV uses C_5G(132,66).
24. **Fig. 4.** P3 [text]. BSD with B ≥ 64 beats OSD-4 by about 0.2-0.4 dB on (180,60). This is one of the strongest results and is not mentioned.

## 6. Overall recommendation

**Weak reject in the present form; weak accept is within reach with mostly textual changes.**

The Bethe-based pruning score and the pruning diagnosis are a real, conference-sized contribution. The FER gains on the rate-1/2 and rate-1/3 5G codes are convincing, and I found no error in the propositions or the algorithm. Two things prevent a positive recommendation now. First, two of the three "proposed" rules have direct precedents, and the closest one (augmented BP) is not cited. Second, the headline effort advantage over ensemble decoding depends on a gate that penalises the baseline, and the paper's own numbers indicate that it reverses with a longer gate. Neither problem undermines the core idea.

## 7. Reviewer confidence

**4 out of 5.** I am confident about the prior-art gap, the effort bound, the β calculation and the consistency checks. I am less certain about the exact wording of the ABP selection rule, because I relied on secondary descriptions, and about the FER cost of a longer gate at 3.3 dB, which I bounded but did not simulate.

## 8. The three changes most likely to improve the acceptance probability

1. **Reposition the novelty.** Cite augmented BP and its successors, present the splitting and stopping rules as adaptations, and put the Bethe pruning score and the pruning analysis first (E2, E3).
2. **Make the comparison with aSCED fair.** Tie or drop the 40% claim, add a longer-gate or early-stopping aSCED reference, and lead with BSD-64 versus aSCED-48 (E1).
3. **Scope the claims and add the practical limits.** Give worst-case latency, undetected errors, effort on the other codes and the limits of β, and write a conclusion that mentions the CCSDS and (78,60) results (E4, E6, E8).

## Better suited to a journal extension

None of the following should be required for ISIT.
- Ablation of all rules on several codes, including codes without punctured VNs, and degree-normalised variants of U_i.
- A normalised or learned stopping threshold, and a separate study of β, K and M at equal effort.
- A comparison with low-order OSD post-processing in a common operation-count or hardware metric.
- Fixed-point and memory analysis, layered scheduling, and a min-sum-friendly approximation of Ẑ_B.
- CRC-aided selection, and detection of root miscorrections for high-rate codes.
- A full study of the explore-then-complete variant.
- Analysis of when the Bethe estimate ranks paths reliably.

## References cited in this review

- [R1] N. Varnica, M. P. C. Fossorier, A. Kavčić, "Augmented belief propagation decoding of low-density parity check codes," IEEE Trans. Commun., vol. 55, no. 7, pp. 1308-1317, 2007. DOI 10.1109/TCOMM.2007.900611. Existence and abstract verified through search records; full text not accessed.
- [R2] W. Gross et al., "Method and system for decoding," US Patent 8,677,227 B2 (describes [R1] in its background section). https://patents.google.com/patent/US8677227B2/en
- [R3] P. Kang, Y. Xie, L. Yang, C. Zheng, J. Yuan, Y. Wei, "Enhanced quasi-maximum likelihood decoding of short LDPC codes based on saturation," IEEE ITW, 2019. https://arxiv.org/abs/1810.13111 (read)
- [R4] P. Kang, Y. Xie, L. Yang, J. Yuan, "Enhanced quasi-maximum likelihood decoding based on 2D modified min-sum algorithm for 5G LDPC codes," IEEE Trans. Commun., vol. 68, no. 11, pp. 6669-6682, 2020. DOI 10.1109/TCOMM.2020.3015213 (abstract only)
- [R5] H. Lee, Y. S. Kil, M. Jang, S.-H. Kim, O.-S. Park, G. Park, "Multi-round belief propagation decoding with impulsive perturbation for short LDPC codes," IEEE Wireless Commun. Lett., vol. 9, no. 9, pp. 1491-1494, 2020. DOI 10.1109/LWC.2020.2994770 (abstract only)
- [R6] A. Ismail, R. Le Bidan, E. Dupraz, C. Abdel Nour, "Learning variable node selection for improved multi-round belief propagation decoding," arXiv:2507.03461, 2025. https://arxiv.org/abs/2507.03461 (read in part)
- [R7] C. Pillet, P. Giard, B. Selim, F. Leduc-Primeau, "Sequential automorphism ensemble decoding with early stopping," arXiv:2605.00255, 2026. https://arxiv.org/abs/2605.00255 (read in part). Its threshold is on the SC path metric of polar codes; [8] carries it over to the channel metric.
- [R8] C. Yue, M. Shirvanimoghaddam, B. Vucetic, Y. Li, "A revisit to ordered statistics decoding: Distance distribution and decoding rules," IEEE Trans. Inf. Theory, 2021. DOI 10.1109/TIT.2021.3078575. https://arxiv.org/abs/2004.04913 (read in part)
- [R9] J. Rosseel, V. Mannoni, I. Fijalkow, V. Savin, "Decoding short LDPC codes via BP-RNN diversity and reliability-based post-processing," IEEE Trans. Commun., vol. 70, no. 12, pp. 7830-7842, 2022. https://arxiv.org/abs/2206.12150 (read in part)
- [R10] A. Gong, S. Cammerer, J. M. Renes, "Toward low-latency iterative decoding of QLDPC codes under circuit-level noise," arXiv:2403.18901, 2024. https://arxiv.org/abs/2403.18901 (read in part)

## Materials used

- **Provided files:** GENERAL.md, manuscript.pdf (all pages rendered, figures enlarged) and manuscript.txt. I opened nothing else from the project.
- **Public literature:** web searches by topic and by titles of published works; the works listed above; the public versions of the manuscript's references [5], [8], [11], [12], [13] and [26]. No search contained the manuscript's title, text or authors as its source.
- **Calculations:** small scripts for the effort bounds, the interpolated effort at FER 10⁻³, the distribution of D(X), the two propositions on a toy tree code, and values read off the plots. No decoder performance simulations were run.
- **Outside influence:** a project memory index, a repository path and a short excerpt of the coordinator's instructions appeared automatically in my context. I disregarded them, did not open the underlying files, and did not base any point of this review on them.
