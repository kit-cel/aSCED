# P_rank in Table I: implementation check and first-prune survival (top 64)

Date: 2026-12-30. Analysis only. No manuscript, simulation code or existing result was changed and no new
simulation was run. Everything below comes from existing dumps and the counters of the Table I runs.
The recommendation in Q6 is Claude's proposal and has not been approved by the author.

Files in this folder, each run from the beam_search worktree root (`.venv-isit`, not `uv run`, about 10 s each):
- `surv.py` (needs `nth`, built with `g++ -O2 -std=c++17 -o nth nth.cpp`; `nth.cpp` emulates the decoder's
  `std::nth_element` prune): `.venv-isit/bin/python surv.py <dir with nth> snr3|snr3.5|snr4`
  → `surv_offline_snr*.json`.
- `calib.py` → `calib_lists.json` (the lists used in the α fit).
- `actual_tableI.py` → `surv_actual_tableI.json` (counters of the Table I runs and the Fig. 1(b) decomposition).

Notation as in the manuscript: S2 = −log Ẑ_B + 2·PM_ch (repo "S1", `bethe_msg+2pm_ch`), S1 = α 1, S0 = Bethe only,
wt(s) = #unsat checks with D(x̂) as tie-break, S_Ye = qbeam, D(x̂) = channel LLR discrepancy, PM_post = SCL path metric (`pm_tot`).

## Q1. How P_rank is computed

- **Exhaustive, no sampling.** For each list, the consistent path is compared with **every** other candidate
  in the same list (`sweeps/prunescore_analyze.py:107` `cons_rank`, `:282`):
  P_rank(list) = 1 − (L + T/2)/(n − 1), where L = # candidates scored strictly better (lower), T = # exact ties,
  and n = list size. P_rank is the **unweighted mean over lists**.
- **One consistent path per list.** Verified: max # consistent = 1 in every list. (The code would use the best consistent
  one if there were several.)
- **Lists.** Each frame contributes its first stage with more than 128 candidates. This is exactly the first prune of
  BSD-256 (W0 = 128), taken from the unpruned 3.0 dB dump `RESULTS/prune_scores/dump_fpw1024_snr3.npz`
  (600k frames, seed 4242). A list counts only if the consistent path is present and the transmitted codeword has not
  been found yet: **616 lists**. The qbeam row uses the companion dump `RESULTS/prune_qbeam/dump_fpw1024_snr3.npz`,
  which I verified is row-identical on frame, stage, consistent flag, pm_ch and bethe_msg.
- **Varying list sizes.** n = 215–256 (median 256; 58 % of lists have exactly 256). Each list is normalised by n − 1 and
  weighted equally. Weighting by pairs instead changes P_rank by at most 0.0008.
- **Ties.** Ties get weight ½ by definition. In practice **no list has a tie at the consistent path for any of the
  7 scores** (0/616). The dump stores float32 values, but equal doubles stay equal in float32, so absence of ties in
  float32 implies absence in double. The ½ rule is therefore inert.
- **Reproduction.** All seven Table I values are reproduced exactly (0.890, 0.879, 0.810, 0.718, 0.716, 0.559, 0.487).
  Sources: `docs/isit/tables/make_isit_tables.py:115` `AUC_SRC`, and `offline_pooled.json` /
  `prune_qbeam/offline_new.json` under the key `F128_bw64`.
- **Statistical uncertainty.** Bootstrap 95 % CI over lists: about ±0.013–0.022 (S2: [0.876, 0.903]).

## Q2. The proposed wording

"At the first prune at 3 dB, P_rank denotes the average fraction of competing paths outranked by the consistent path,
counting ties with weight 1/2."

**This is mathematically correct**, given that "outranked" means scored strictly worse. The fraction outranked is
(n − 1 − L − T + T/2)/(n − 1) = 1 − (L + T/2)/(n − 1), which is exactly the formula above. It is also equivalent to the
current "random competitor" wording, if a list is drawn uniformly and then a competitor uniformly from that list.
The new wording is preferable because it does not suggest sampling.

Four qualifiers are missing:
- The average is **over first-prune lists**: lists that contain the consistent path and in which the transmitted
  codeword has not been found yet.
- The lists are an **offline replay on separate frames** (616 lists from 600k frames), not the Table I runs.
- The value is an **estimate** (±0.01–0.02), so "denotes" is slightly strong.
- They are **not "the calibration lists"** (see Q3). That phrase in the current text is inaccurate.

## Q3. Calibration lists (α fit) vs. P_rank lists: not identical

| | α fit (ratio 1.89 → α = 2) | P_rank |
|---|---|---|
| Script / output | `prunescore_analyze.py --pooled`, clogit_2 full-data fit → `offline_pooled.json` `clogit_weights.clogit_2` (pm_ch 0.5857, bethe_msg 0.3099) | `evaluate()`, key `F128_bw64` |
| SNRs / frames | 3.0 dB (600k), 3.5 dB (2M), 4.0 dB (6M), all unpruned (W0 = 1024), **plus** a real pruned W = 64, W0 = 64 run at 3.0 dB that prunes with **#unsat** (300k frames, every prune dumped) | 3.0 dB only (the same 600k frames) |
| Stages | **every** stage with more than 16 candidates (not only prunes): 17–32 … 1025–2048 candidates in the unpruned dumps; the first prune at more than 64 candidates and all later prunes in the W0 = 64 run | only the first stage with more than 128 candidates (= the first prune of BSD-256) |
| Selection | consistent path present, transmitted codeword not yet found | same |
| # lists | **14 958** (2.07M candidates) | **616** |

Breakdown of the α-fit lists:
- **By size:** 17–32: 6 695; 33–64: 3 807; 65–128: 2 493; **129–256: 969**; 257–512: 544; 513–1024: 288; 1025–2048: 162.
- **By dump:** 7 012 / 3 464 / 1 283 at 3.0 / 3.5 / 4.0 dB, plus 3 199 from the W0 = 64 run.

The 616 P_rank lists are therefore a **4 % in-sample subset** of the calibration data. They are neither identical to
nor held out from it. With a single rounded scalar, overfitting is negligible.

The conditional logit gives every list equal weight, so the fit is dominated by small early-stage lists. BSD-256 never
prunes those, because nothing is pruned before 128 candidates.

The manuscript's "candidate lists containing the consistent path collected at 3, 3.5, and 4 dB" is correct but
incomplete. It omits the codeword-not-found condition, that all stages with more than 16 candidates enter (not only
prunes), and the fourth, pruned 3 dB run.

## Q4. Survival in the top 64 at the first prune, with the actual tie-breaking rule

**Tie-breaking rule.** In the lib (`feature/isit-ablation`), `Beam_Search_Decoder::prune_to_width` (src l. 782) calls
`std::nth_element(idx 0..n−1, score[a] < score[b])` and keeps the first W indices. Exact ties are therefore broken
arbitrarily but deterministically. I emulated this with the same libstdc++ call (`nth.cpp`) on the dump's row order,
which is the order of `paths` inside `prune_stage()`. The emulation agrees with the random-tie expectation and with
both bounds ("all ties lose" / "all ties win") for every score and SNR, because there are no ties. Float32 near-ties
(within 1e-4 relative) that straddle the cut affect at most 2 of 616 lists, so the numbers do not depend on the rule.

Offline (calibration dumps), with Wilson 95 % CIs:

| Score | P_rank 3 dB | **S64, 3 dB** (616 lists) | S64, 3.5 dB (263) | S64, 4 dB (90) | S64 pooled (969) |
|---|---|---|---|---|---|
| S2 (α 2) | 0.890 | **0.828** [0.796, 0.856] | 0.825 | 0.800 | 0.825 |
| S1 (α 1) | 0.879 | **0.834** [0.803, 0.862] | 0.772 | 0.733 | 0.808 |
| S0 | 0.810 | **0.719** [0.682, 0.753] | 0.654 | 0.567 | 0.687 |
| wt(s) | 0.718 | **0.568** [0.529, 0.607] | 0.506 | 0.433 | 0.539 |
| S_Ye | 0.716 | **0.545** [0.506, 0.584] | 0.468 | 0.433 | 0.514 |
| D(x̂) | 0.559 | **0.320** [0.284, 0.358] | 0.361 | 0.411 | 0.340 |
| PM_post | 0.487 | **0.239** [0.207, 0.274] | 0.266 | 0.356 | 0.257 |
| genie | 1 | 1 | 1 | 1 | 1 |

Paired comparisons (exact McNemar on discordant lists), S2 vs S1:
- 3 dB: 17 vs 21 lists where only one of the two keeps the consistent path (p = 0.63).
- 3.5 dB: 16 vs 2 (p = 0.001).
- 4 dB: 7 vs 1 (p = 0.07).
- Pooled: 40 vs 24 (p = 0.06).

Other pairs at 3 dB:
- wt(s) vs S_Ye: 66 vs 52 (p = 0.23).
- Every other neighbouring pair: p < 0.002.

**Actual decoder, Table I runs** (same noise as the FER cells; counters `prune_stats.prune_loss_first_stage` and
`first_prune_cons_faced`). The denominator here also counts the rare lists where the codeword was already found
(1 of 617 offline):

| Score | S64, 3 dB | S64, 4 dB |
|---|---|---|
| S2 | 0.826 [0.800, 0.850] (858 lists) | 0.786 [0.745, 0.821] (443) |
| S1 | 0.803 [0.775, 0.829] | 0.735 [0.691, 0.774] |
| S0 | 0.688 [0.653, 0.722] | 0.579 [0.527, 0.629] |
| wt(s) | 0.528 [0.486, 0.570] | 0.506 [0.451, 0.562] |
| S_Ye | 0.510 [0.468, 0.553] | 0.511 [0.452, 0.569] |
| D(x̂) | 0.315 [0.272, 0.360] | 0.391 [0.335, 0.449] |
| PM_post | 0.221 [0.184, 0.264] | 0.306 [0.254, 0.364] |
| genie | 1 | 1 |

Offline and actual agree within sampling error. The event rates match too: lists per frame are 1.03e-3 offline and
1.02e-3 in the Table I headline run. The decoders up to the first prune are the same algorithm (clamp 30,
I_round 5, max-unsat split, after-chunk prune). I did not bit-verify the two lib builds against each other.

## Q5. Rankings, and the link to Fig. 1(b)

| Score | P_rank | S64 offline 3 dB | S64 actual 3 / 4 dB | FER ratio 3 / 4 dB | Fig. 1(b) "first" (×1e-4) |
|---|---|---|---|---|---|
| S2 | 0.890 (1) | 0.828 (2) | 0.826 / 0.786 (1 / 1) | 1 / 1 (1 / 1) | 1.60 |
| S1 | 0.879 (2) | 0.834 (1) | 0.803 / 0.735 (2 / 2) | 1.03 / 1.03 (2 / 2) | – |
| S0 | 0.810 (3) | 0.719 (3) | 0.688 / 0.579 (3 / 3) | 1.21 / 1.24 (3 / 3) | 2.79 |
| wt(s) | 0.718 (4) | 0.568 (4) | 0.528 / 0.506 (4 / 5) | 1.55 / 1.55 (4 / 4) | 4.26 |
| S_Ye | 0.716 (5) | 0.545 (5) | 0.510 / 0.511 (5 / 4) | 1.64 / 1.64 (5 / 6) | 4.43 |
| D(x̂) | 0.559 (6) | 0.320 (6) | 0.315 / 0.391 (6 / 6) | 1.95 / 1.62 (6 / 5) | 6.36 |
| PM_post | 0.487 (7) | 0.239 (7) | 0.221 / 0.306 (7 / 7) | 2.00 / 1.82 (7 / 7) | 7.12 |

**Agreement.** All metrics give the same tiers: {S2, S1} > S0 > {wt(s), S_Ye} > D(x̂) > PM_post. The orderings
within the two tied pairs are not resolved by any metric:
- S2 vs S1: FER 1.03 ± 0.07; S64 3 dB paired p = 0.63.
- wt(s) vs S_Ye: P_rank differs by 0.001; S64 p = 0.23.

At 3 dB, the FER order equals the P_rank order and the actual-run S64 order exactly.

**The S2 > S1 gap in P_rank** (+0.011 [0.005, 0.018]) comes from thresholds other than 64. On the 3 dB survival
curves, S2 leads at W = 16 / 32 / 128 (0.620 / 0.735 / 0.955 vs 0.596 / 0.721 / 0.937), but not at the operating
point W = 64 (0.828 vs 0.834).

**Identity.** For a list of size n, with random tie-breaking:
P_rank = (1/(n − 1)) Σ_{w=1}^{n−1} P(consistent path among the best w).
So P_rank is the **survival probability averaged over all beam widths**: the normalised area under the survival
curve, which is why it is also called AUC. S64 is the point of that curve at BSD-256's first prune (W/n = 1/4).
Later prunes keep 64 of at most 128 candidates, so their operating point is W/n = 1/2.

**Fig. 1(b).** The first-prune bar is, exactly from the same counters:

first = 1e4 · p_reach · (1 − S64) · q

- p_reach = P(a frame reaches the first prune with the consistent path present) ≈ 1.0e-3 at 3 dB. It does not depend
  on the score, because the score plays no role before the first prune.
- q = the share of first-prune losses that end as frame errors attributed to pruning rather than to an ML-type error:
  0.90 (S2, S0), 0.92 (wt(s)), 0.93 (S_Ye), 0.95 (D(x̂), PM_post).

This reproduces all six bars, e.g. S2: 1e4 · 1.021e-3 · 0.174 · 0.900 = 1.596. The offline S64 alone predicts the bars
within about 5 %. For S2 the bar is 32 % of the FER at 3 dB; for #unsat 55 %, for PM_post 71 %. The rest of the FER
comes from later prunes, not-found paths, and ML-type errors, which S64 does not measure.

## Q6. Should the survival probability replace P_rank? (my assessment, not approved)

**For replacing it with first-prune retention P_keep(64):**
- It measures exactly the decision BSD-256 makes at its first prune, and it maps one-to-one onto the Fig. 1(b) bar.
- It is easy to interpret ("S2 keeps the transmitted path in 83 % of lists, #unsat in 53–57 %"), and its range
  (0.22–0.83) separates the scores more clearly than P_rank (0.49–0.89).
- Tie handling does not matter.
- It can be taken from **the Table I runs themselves**: actual decoder, same noise as the FER/effort cells, both
  SNRs. That removes the separate offline replay and the "calibration lists" issue.
- It follows FER at least as closely as P_rank.

**Against:**
- It holds for one operating point only (W = 64, W0 = 128, first prune). P_rank is threshold-free and describes the
  whole ranking.
- It is binary per list, so it is noisier: ±0.03–0.04 vs ±0.013. Paired S2 vs S1 is not resolved at 3 dB.
- For 6 of the 7 rows it is largely redundant with the first-prune bar of Fig. 1(b).
- It says nothing about later prunes, which account for a substantial share of the remaining FER.

**Recommendation.**
- Replace P_rank with P_keep(64) **from the Table I runs** at 3 dB (and 4 dB if space allows), defined as: "fraction
  of frames reaching the first prune with the consistent path in the list in which that path is among the W = 64
  retained candidates".
- Drop "calibration lists" from the text, and describe the α-fit data accurately.
- With either metric, **do not claim S2 ranks better than S1 at the first prune**. The differences are within noise
  at W = 64. P_rank's significant gap comes from parts of the ranking that BSD-256 does not use.
- If P_rank is kept instead, use the proposed "average fraction" wording plus the Q2 qualifiers, and add one clause:
  "equivalently, the survival probability averaged over all beam widths".
