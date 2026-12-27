# Reviewer A: implementation verification

Manuscript: "Belief Propagation Decoding with Beam Search for Short Classical LDPC Codes" (`manuscript.txt`/`.pdf`, main text only)
Date: 2026-12-27

## 1. Verdict

**The BSD implementation does what the manuscript describes, and no simulation needs to be rerun.** I wrote Algorithm 1 again from the manuscript text alone and compared it with the library frame by frame: 1,406 frames, 0 mismatches. The reported numbers I recomputed from the raw results all match.

There is one correction to make before submission. The description of the explore-then-complete (EC) decoder, read literally, gives a different and much more expensive decoder than the one simulated.

| ID | Priority | Finding | Results affected? | Action |
|---|---|---|---|---|
| A1 | **P1** | EC: the "two additional unpruned rounds" are conditional retries, not a fixed step | No | Correct the text |
| A2 | P2 | EC: other details needed to reproduce it are missing | No | Clarify, or point to the code |
| A3 | P2 | A split assignment takes effect one half-iteration late, so "L_split = 10⁶ to emulate masking" is not exact | FER: no measurable change. Effort: slightly overstated | Clarify |
| A4 | P2 | 8.6·10⁻⁸ rests on 5 events (1.1·10⁻⁵ on 11, 1.4·10⁻⁵ on 14) | Precision overstated | Soften the numbers |
| A5 | P2 | aSCED-48 and aSCED-384 are not specified | No | Add Δ and the batch structure |
| A6 | P2 | Results come from several library builds; the source commit of each binary is inferred | No difference found | Release one tagged build |
| A7–A12 | P3 | Small clarifications (Section 4) | No | Optional |

No P0 findings.

## 2. Findings that need action

### A1 (P1): EC retries are described as unconditional

- **Manuscript**, Sec. IV-C: "Otherwise, ten exploration rounds with W = 128 precede BP-guided decimation. Two additional unpruned rounds allow up to 1024 concurrent paths."
- **Code**: `Beam_Search_Decoder.cpp:2517` (`decode_explore_complete`), retry logic at `:2607` and `:2660`.
- **What the code does**
  - The ten rounds end with 256 paths, and all 256 are completed by decimation.
  - Only if *no codeword at all* has been found does the decoder return to the saved 256 paths, run one more unpruned round, and complete 512 paths. If that also fails, it completes 1024.
  - Retries are disabled when the initial NMSA-32 converged after more than eight iterations, because a candidate already exists.
- **How often retries run** (from `RESULTS/isit_ec128/raw/main`):

| Eb/N0 | Frames explored | Frames with at least one retry |
|---|---|---|
| 2.0 dB | 10,169 | 1,116 (11%) |
| 3.0 dB | 27,307 | 505 (1.8%) |
| 4.0 dB | 339,170 | 647 (0.2%) |

- **Consequence**: a reader who follows the text completes 1024 paths for every explored frame. Their effort would be far above the reported "2–9 times" BSD-2048, and their FER could differ.
- **Suggested text**: "Otherwise, ten exploration rounds with W = 128 precede BP-guided decimation of all 256 paths. If no codeword is found, up to two retries each add one unpruned round, yielding up to 1024 concurrent paths."
- **Rerun**: no.

### A2 (P2): further EC details missing from the manuscript

Source: `Beam_Search_Decoder.cpp:2232` (`ec_explore_round`), `:2340` (`ec_complete_leaf`), `:2577`.

- If the NMSA-32 run converges after more than eight iterations, exploration **restarts from the channel LLRs**. The converged codeword stays in the candidate set.
- Each exploration round runs BP, then prunes, then splits. BSD splits first. The first EC round is therefore five more root iterations, and only rounds 9 and 10 prune.
- Converged paths **stay in the beam and are split again**. BSD removes them (Alg. 1, line 17).
- Completion runs 10 BP iterations, then fixes VNs permanently in steps that start at 2 VNs and grow by a factor of 1.5, with 5 BP iterations per step. The hard decision is tested for a codeword after every step.
- "Without a per-path budget" is correct in effect. The longest path latency over all EC runs behind Fig. 5 was 242 iterations, so no cap was active.

**Impact**: reproduction only. One sentence plus a pointer to the released configuration is enough.

### A3 (P2): a new assignment reaches the check nodes one update late

- **Manuscript**: Sec. III-A ("replacing the prior LLR at VN i") and Sec. IV-B ("L_split = 10⁶ to emulate masking").
- **Code**: `BP_Decoder.h:227` (`clamp_vn`) changes only the prior. `BP_Flooding.cpp:211–226` then starts each round with the check-node update, which still uses the parent's old variable-to-check messages. Both children therefore compute the same first check-node update.
- **BSD**: this agrees with the text, but the order (check nodes first, on inherited messages) should be stated.
- **Ye et al. adaptation**: masking would act from the first iteration. Here the first of the five iterations in each round does not see the new mask.
- **Test**: I compared the simulated behavior with a variant that also updates the outgoing messages of the split VN at once, on identical frames.

| Decoder | Frame errors, as simulated | Frame errors, immediate | Exact McNemar p | BP effort on split frames |
|---|---|---|---|---|
| Ye et al. adaptation (2.0, 2.5, 3.0 dB) | 1,823 | 1,768 | 0.15 | 8–14% lower |
| BSD-256 (2.0, 2.5 dB) | 582 | 551 | 0.11 | about 8% lower |

- **Impact**: the FER comparison with Ye et al. stands. A 3% FER difference is negligible against gains of 0.50 and 0.45 dB. The effort of that baseline is slightly overstated, but it is already the cheaper decoder in the text, so no conclusion changes.
- **Suggested text**: "to approximate masking", plus half a sentence on the update order.
- **Optional (P3)**: the immediate variant lowers BSD effort by about 8% on split frames with no measurable FER change. This could go into the journal version.

### A4 (P2): miscorrection probabilities are given with too much precision

- **Manuscript**, Sec. IV-A: "8.6 · 10⁻⁸, 1.1 · 10⁻⁵, and 1.4 · 10⁻⁵ for limits of 5, 32, and 1000 iterations".
- **Source**: `RESULTS/root_conv/summary.json`, generated by `sweeps/root_conv_summary.py`.

| Iteration limit | Events | Converged frames | Estimate | 95% interval |
|---|---|---|---|---|
| 5 | **5** | 58,090,983 | 8.6·10⁻⁸ | 2.8·10⁻⁸ to 2.0·10⁻⁷ |
| 32 | 11 | 999,204 | 1.1·10⁻⁵ | 5.5·10⁻⁶ to 2.0·10⁻⁵ |
| 1000 | 14 | 999,772 | 1.4·10⁻⁵ | 7.7·10⁻⁶ to 2.3·10⁻⁵ |

- The same quantity taken from the BSD runs at 4 dB is 1.2–1.4·10⁻⁷ (5 and 8 events), which is statistically compatible.
- The conclusion holds: a five-iteration gate is about two orders of magnitude safer. The difference between 32 and 1000 iterations is not resolved by these data.
- The same section promises at least 200 frame errors per simulated point, so a reader will assume similar precision here.
- **Suggested text**: "on the order of 10⁻⁷ for 5 iterations and 10⁻⁵ for 32 and 1000 iterations". More simulation is not needed for that statement.

### A5 (P2): the aSCED reference ensembles are not specified

- **Manuscript**: Sec. IV-B and Fig. 2 name aSCED-48 and aSCED-384 but give neither Δ nor the batch structure.
- **Code** (`soft_asced_hamming.py`, `soft_asced_delta_gt1.py`):
  - aSCED-48: 2 blocks, each with four batches of Δ = 2 and one batch of Δ = 3, i.e. 2·(4·4 + 8) paths.
  - aSCED-384: 4 blocks, each with one batch of Δ = 5 and one of Δ = 6, i.e. 4·(32 + 64) paths.
- The headline gain (0.53 dB) is measured against this ensemble, and Fig. 4 shows that the choice of Δ matters. One clause is enough.

### A6 (P2): provenance of the binaries

- The results come from at least four builds of the decoder library: Table I, the Ye et al. runs, Fig. 4 and the 2.0/2.5 dB points from one; the BSD revision, CCSDS transfer and EC runs from a second; gated aSCED from a third; NMSA-155 from a fourth.
- The binaries I checked carry timestamps shortly **before** the commits they are attributed to. The mapping from commit to binary is therefore plausible but not proven.
- I compared the first two builds on 60,000 identical frames each for BSD-256 and for the Ye et al. adaptation (2.5 dB). Decisions and effort were **identical on every frame**.
- **Action**: publish one tagged commit and check that it reproduces one point per figure. No rerun of the campaign is needed.

## 3. What was verified

**Algorithm 1 (independent re-implementation against the library)**

| Test | Frames | Mismatches |
|---|---|---|
| C5G(132,66), BSD-256, 2.0 and 3.0 dB | 794 | 0 |
| CCSDS (128,64), 5G parameters, 2.5 dB | 250 | 0 |
| CCSDS (128,64), retuned parameters, 2.5 dB | 250 | 0 |
| CCSDS, only frames where no codeword is found, 2.0 dB | 112 | 0 |

- Compared per frame: final decision, BP effort, number of scored candidates and peak path count.
- This covers initialization, message inheritance, the splitting rule and its tie-breaks, the finite prior, PM_ch, the Bethe estimate, W₀/W, stopping before pruning, the β/K/M rules, minimum-WHD selection and the no-codeword fallback.
- A variant of the same code with the Ye et al. rules matched the library on all 80 frames checked.

**Checked by reading the code**

- wt(s), D(x̂), PM_post and S_Ye follow Sec. III-C. S_Ye also matches Alg. 3, line 27 of Ye et al.
- Each row of Table I changes only the rule it names.
- State VNs can be split. They account for 53.5% (3 dB) and 44.8% (4 dB) of splits, as stated.
- Gated aSCED follows Sec. IV-B: NMSA-5 gate, NMSA-32 members from the channel LLRs, minimum WHD among converged paths, otherwise among all.
- σ² = 1/(2r·Eb/N0) and L_c = 2/σ². The stopping threshold 5L_c is correct at every code and SNR checked.
- A frame error is any wrong position, state VNs included, for BSD, aSCED and NMSA alike. OSD-4 counts transmitted positions only, which is equivalent because it always outputs a codeword.
- The streams used for tuning, validation and testing have disjoint seeds.
- H for C(132,66) is 88 × 154 with full rank.

**Numbers recomputed from raw results (all match)**

- Table I: all FER ratios, effort ratios and P_rank values.
- Table II: means, percentiles, maxima, split shares, and the bounds 19,579 and 1,541.
- Fig. 1: error shares, genie statements (25% and 8%), and the factor of four to eight for wt(s).
- Fig. 2: gains over aSCED-48, Ye et al. and OSD-4; crossover with aSCED-384; effort ratio of about two orders of magnitude (140 at 4.0 dB, 94 at 4.5 dB).
- Fig. 3: 52%, 30%, 3.6% and 84%.
- Fig. 4: 0.14 dB, 0.14 dB and 0.24 dB.
- Fig. 5: 0.74 dB to ML, 0.12 dB and 0.18 dB for BSD-2048 and EC, 0.05 dB for retuning, no codeword in 95–96% of errors, effort factor 2–9.
- The α fit gives a ratio of 1.89. S₁.₉ and S₂ give 306 and 310 errors on the same 720,000 frames at 3 dB.
- Every simulated curve I checked has at least 200 frame errors per point.

## 4. Minor points (P3)

- **A7, state-VN LLRs.** Sec. II sets λ_i = 0. The simulations use ±10⁻¹⁰ with random sign (`isit_transfer_common.py:153`). On 60,000 paired frames at 2.5 dB the errors were the same (185 vs 185), one decision differed, and effort changed on 21 frames. Mention it in the code release only.
- **A8, all-zero codeword.** Sec. II says x is drawn uniformly. NMSA-155, OSD-4 and the 32- and 1000-iteration miscorrection estimates use the all-zero codeword. This is valid by symmetry. BSD correctly uses random codewords, since its tie-breaks are not symmetric.
- **A9, Bethe estimate.** Proposition 2 assumes sum-product messages, while Ẑ_B uses NMSA messages. The text implies this but should say so, because (4) is then a heuristic even without cycles.
- **A10, statistical resolution of Table I.** With about 420 errors per entry, an unpaired FER ratio has a relative standard error of about 7%. The values 1.03 (S₁) and 0.91 (M = 8, 3 dB) are not distinguishable from 1 on that basis. P_rank uses 616 pruning events from data that were also used to fit α. The wording "lowest observed FER" is appropriate.
- **A11, two values for the same point.** BSD-256 at 3 dB is 4.4·10⁻⁴ in Fig. 1(a) and 5.0·10⁻⁴ in Fig. 1(b) and Table I. These are independent runs that differ by 1.7 standard errors. Using one run for both panels would avoid questions.
- **A12, abstract.** "Approximately 40% less mean decoding effort" holds at equal FER (about 200 vs 353, i.e. 43%). Adding "at the same FER" would make that clear.

## 5. Not verified

- Curves taken from the literature: NBP-D, BP-MBS, NN-MBS, AED-11, the ML curve, and the aSCED/AED points in Fig. 4. I also did not check the statement about 50 sum-product iterations in BP-MBS.
- The base-graph shift values against TS 38.212, except the first two block rows of C(132,66), which I compared from memory. I did not check whether Zc = 6 is the lifting size the standard prescribes for K = 60.
- The parity-check matrix of C(180,60).
- Gated aSCED, EC and OSD-4 were checked by reading code and recomputing results, not by re-implementation. I read the OSD-4 source only in part.
- Whether each binary was built from the commit it is attributed to (A6).

## 6. Materials used and outside influence

**Used**

- `isit_review2/A/` (manuscript and `GENERAL.md`) and the task brief.
- The simulation repository (branch `beam_search`), its raw results, manifests, runners and figure data.
- The decoder library worktrees and compiled builds.
- Ye et al., arXiv:2512.07057, for their Algorithms 2 and 3.

Small test runs of up to about one minute each were done in a temporary folder. The manuscript, code and results were not modified.

**Possible outside influence**

- An index of project memory notes was in my context from the start. It includes one-line remarks on this paper, such as earlier review status and parameter decisions. I disregarded it and opened none of the notes.
- I saw git commit subjects, README files and script comments that mention earlier checks. I used them to locate files. Where a finding depends on such a statement, I checked it against code or raw data.
- I did not open the folders with other reviews (`docs/isit/review*`) or the manuscript copies in the parent folder.
