# Beam search, explore-then-complete and the aSCED-48 fallback: running summary

Last updated: 2026-12-04 (beam-search parts: 2d, 3, 4, 5, 6, 7; EC / fallback parts unchanged).
Living document: sections 1–3 and 6 are rewritten when results change; section 7 is append-only.
Full numbers, plots and the TODO list:
[results page](https://claude.ai/artifact/B9iUPPGFPTJ5iotpHVDafj) (data:
`sweeps/plot_data/plotting_style_data.json`, `sweeps/plot_data/prelim_results.json`).
**Beam search: the authoritative document is `sweeps/HANDOFF_beam_search_isit.md`** (all numbers with
sources, caveats, open items); page source `sweeps/beam_page/`. Section 2d is only a digest of it.

## 1. Question and setup

**Question.** Can a list / tree-search decoder built around BP beat the aSCED-48
ensemble decoder (TCOM paper) on short LDPC codes in FER, at lower complexity?

| Item | Setting |
|---|---|
| Main code | 5G BG2-derived, Zc=11, k=66, n=132 transmitted; H 88×154 (cols 0..21 = punctured state VNs) |
| Decoder PCM | IR-VN-extended H_ext = [[H,0],[C,I22]], 110×176; IR VNs 154..175 (degree 1, punctured) |
| Second code | CCSDS(256,128), no puncturing |
| BP | MSA 0.75, flooding (5G); SPA and MSA 0.75 (CCSDS) |
| Reference | aSCED-48 = fixed_sequential, mpg 16, target_converged 6; rerun on our simulator |
| Policy | every FER point ≥ 200 frame errors (we target 300); max_transmissions only a safety cap |
| Complexity | "effort" = average total BP iterations per frame, summed over all paths / members / stages; "latency" = sequential BP depth |

Code: channel-code-lib2 (`Beam_Search_Decoder`, `Fallback_Decoder`), Python sweeps in
`sweeps/` of the aSCED `beam_search` worktree.

## 2. Headline results (5G code)

FER · total BP iterations per frame. Bold = below aSCED-48.

| Decoder | 3.0 dB | 3.5 dB | 4.0 dB | 4.5 dB |
|---|---|---|---|---|
| aSCED-48 (own simulator) | 3.6e-3 · 875 | 4.7e-4 · 859 | 4.8e-5 · 853 | 3.0e-6 · 849 |
| EC alone, R6 settle 10 + geometric 2×1.5 | **1.1e-3** · 91 | **1.6e-4** · 23 | **1.9e-5** · 7.3 | **2.5e-6** · 4.2 |
| EC alone, R8 (same settings) | **7.7e-4** · 318 | **9.4e-5** · 74 | **1.2e-5** · 16 | **2.1e-6** · 5.4 |
| EC alone, R6 + TODO 6 gate > 8 it | – | **1.3e-4** · 158 | **1.2e-5** · 43 | **1.1e-6** · 11 |
| EC alone, R6 + gate + degree norm | – | **1.1e-4** · 159 | **1.1e-5** · 43 | **8.8e-7** · 11 |
| **EC alone, R8 + gate + normal VNs only + degree norm** | – | **6.6e-5** · 633 | **5.5e-6** · 164 | **6.5e-7** · 34 |
| Fallback aSCED-48 → EC R6 + 2 retries | **1.0e-3** · 895 | **1.2e-4** · 862 | **9.9e-6** · 853 | **8.0e-7** · 849 |
| Fallback aSCED-48 → EC R8, no retries | **7.3e-4** · 930 | **8.2e-5** · 866 | **6.6e-6** · 853 | **6.4e-7** · 849 |

Takeaways:
- Explore-then-complete (EC, Ziv's architecture) alone already beats aSCED-48 at every SNR,
  with 10–200× fewer total BP iterations.
- aSCED-48 and EC fail on different frames. The fallback (EC only when aSCED-48 finds no
  codeword) is 3.5–4.9× below aSCED-48 at about the same cost.
- TODO 6 (keep exploring when the initial BP converged slowly) is the strongest single EC
  improvement: with R8 it makes EC alone as good as the R8 fallback (6.5e-7 vs 6.4e-7 at
  4.5 dB) at 34 vs 849 iterations per frame. The gate loses nothing against always exploring.
- Degree normalization adds 5–20% (each comparison 1–2 sigma at 300 FE).
- R8 fallback = 0.66–0.81× the R6 fallback, as the replay predicted.
- CCSDS(256,128): EC alone is 3–10× below aSCED31 at 2.0–3.5 dB, cheaper from 3.0 dB on,
  but 3–6× more expensive at 2.0 dB.
- CCSDS(128,64): R8 + gate is 11–104× below a constructed aSCED-31 (3.0–4.5 dB) but still 17–24×
  above ML (R6: 28–54×; section 2b).
- Beam search (section 2d) is no longer stuck above aSCED-48: the S1 beam is 0.12–0.35× aSCED-48 and
  2.0–3.2× OSD-4, but 1.4–1.7× above the best EC on 5G.

## 2b. CCSDS codes: EC alone, R8 + TODO 6 gate (SLURM 580264)

Best of 4 settings per point. FER · total BP iterations per frame. Bold = below the baseline.
All points ≥ 300 FE.

| Code | Eb/N0 | R8 + gate | Setting | R6 EC alone (best) | Baseline | Gain vs R6 |
|---|---|---|---|---|---|---|
| (256,128) | 2.5 | **6.5e-3** · 4583 | 16 equal steps, SPA | 1.0e-2 | 4.4e-2 (aSCED31) | 1.6× |
| (256,128) | 3.0 | **5.3e-4** · 1113 | 16 equal steps, SPA | 9.8e-4 | 6.6e-3 (aSCED31) | 1.9× |
| (256,128) | 3.5 | **2.0e-5** · 136 | settle + geo, MSA | 5.5e-5 | 5.5e-4 (aSCED31) | 2.7× |
| (256,128) | 4.0 | 2.3e-7 · 13 | settle + geo, MSA | 8.3e-7 | – | 3.5× |
| (128,64) | 3.0 | **2.2e-3** · 2345 | 16 equal steps, SPA + degree norm | 3.7e-3 | 2.3e-2 (aSCED-31 c.) = 10.7×; AED-16 4.2e-2; ML 1.3e-4 | 1.7× |
| (128,64) | 3.5 | **2.5e-4** · 583 | settle + geo, MSA | 5.4e-4 | 4.5e-3 (aSCED-31 c.) = 18×; AED-16 1.0e-2; ML 1.0e-5 | 2.2× |
| (128,64) | 4.0 | **1.6e-5** · 127 | settle + geo, MSA | 4.4e-5 | 6.6e-4 (aSCED-31 c.) = 42×; AED-16 1.5e-3 | 2.8× |
| (128,64) | 4.5 | **5.8e-7** · 21 | settle + geo, MSA | 2.2e-6 | 6.0e-5 (aSCED-31 c.) = 104×; AED-16 1.6e-4 | 3.8× |

- R8 + gate is 1.6–3.8× below the R6 EC alone curves on both codes; the gain grows with SNR.
- CCSDS(128,64): gap to ML shrinks from 28–54× to 17–24× (3.0 / 3.5 dB).
- CCSDS(128,64) vs aSCED-31 (SLURM 588144, ≥ 310 FE): 10.7 / 18 / 42 / 104× lower FER at 3.0–4.5 dB,
  at 2345 / 583 / 127 / 21 vs ~530–590 BP iterations per frame (4× more effort at 3.0 dB, equal at
  3.5 dB, 4–25× less from 4.0 dB). aSCED-31 is 1.8–3.0× below AED-16 at 3.0–5.0 dB (1.3–1.4× at
  2.0–2.5 dB), the same direction as on the 256 code. Its ensemble is *constructed* ("aSCED-31 c.";
  none existed for this code): 15 extra rows of weight 2–5 picked greedily to cover 1000 BP32
  failures at 3.5 dB (coverage 0.822), path 0 = plain H, 1 + 15×2 = 31 paths
  (`Codes/TCOM_aSCED/CCSDS128_affine_ensemble`, `sweeps/ccsds128_asced31.py`).
- Degree normalization is inconsistent on CCSDS (within ±30%: worse with MSA, slightly better
  with SPA on (128,64)). CCSDS has only VN degrees 3 and 5; not part of the CCSDS recommendation.
- Recommended for CCSDS: R8 + gate, 16 equal steps with SPA up to 3.0 dB, settle + geometric
  with MSA 0.75 from 3.5 dB on.

## 2c. IR VNs and split percentile (SLURM 589072, 589092)

5G code, FER · total BP iterations per frame. Plain H = 88×154 (no IR VNs); H_ext = 110×176
with 22 degree-1 IR VNs. All points ≥ 300 FE (±~8% one sigma on a ratio). Results in
`RESULTS/noir`, `RESULTS/split_pct`, diagnostic in `RESULTS/split_pct_diag`.

| Decoder | Matrix | 3.0 dB | 3.5 dB | 4.0 dB | 4.5 dB |
|---|---|---|---|---|---|
| Beam bw16 | plain H | **1.05e-2** · 152 | **1.94e-3** · 33 | **2.63e-4** · 7.9 | **2.88e-5** · 4.0 |
| Beam bw16 | H_ext | 1.22e-2 · 189 | 2.49e-3 · 43 | 3.48e-4 · 10 | 4.17e-5 · 4.6 |
| EC R8 + gate | plain H | 9.65e-4 · 1537 | 1.22e-4 · 514 | 1.06e-5 · 130 | 1.04e-6 · 26 |
| EC R8 + gate | H_ext | **6.86e-4** · 1855 | **7.34e-5** · 635 | **6.24e-6** · 164 | **7.58e-7** · 34 |
| EC R8 + gate + normal only + degree norm | plain H | 5.98e-4 · 1673 | 6.80e-5 · 558 | 6.78e-6 · 140 | 7.08e-7 · 28 |
| EC R8 + gate + normal only + degree norm | H_ext | 6.17e-4 · 1845 | 6.64e-5 · 633 | 5.45e-6 · 164 | 6.48e-7 · 34 |

- Beam search: IR VNs hurt, 1.16–1.45× worse and 15–30% more effort (min-|L| splitting picks
  punctured degree-1 IR VNs, whose |L| is small for structural reasons). Old beam only: with
  max_unsat splitting (section 2d) IR VNs are neutral (H/H_ext 0.89–1.23).
- EC without degree norm: IR VNs help, 1.4–1.7× lower FER at 20–30% more effort.
- EC with degree norm (recommended): plain H within 0.97–1.24× of H_ext (only 4.0 dB outside two
  sigma) at 9–16% fewer iterations. The IR-VN gain holds only without degree normalization.
- Mechanism (oracle counters, 3.5 dB): IR VNs act in exploration splits (54% of splits on the
  correct leaf), hardly in completion (1.4% of decimation clamps, 4.2% wrong vs 1.8% for normal
  VNs). Their gain in plain R8 + gate is fewer completion failures on the correct leaf (9.7e-5 →
  4.8e-5 per frame); normal-only + degree norm removes the same failures (4.1e-5 with or without
  IR VNs), so the two fixes do not stack.
- Split percentile q ∈ {0, .01, .02, .05, .075, .1, .2}, beam and EC, 5G (3.5/4.0 dB),
  CCSDS(256,128) 3.5 dB, (128,64) 4.0 dB: q ≤ 0.05 ties q = 0 everywhere (0.92–1.13×); at
  q = 0.2, 5G EC 1.5–2.3×, CCSDS EC 3.5×, CCSDS beam 1.2–1.4× worse; 5G beam flat. Keep
  `min_abs_llr`. The smallest-|L| VN is wrong with probability 0.47–0.50; the median wrong bit
  sits at q ≈ 0.1–0.2, but a VN at that rank is wrong much less often.

## 2d. Beam search: current state (digest of `sweeps/HANDOFF_beam_search_isit.md`)

Headline beam = plain H, W 64, first-prune width W0 128, split on the VN in the most unsatisfied checks
(max_unsat), prune after one BP chunk with score **S1** = Bethe −log Z (messages) + 2 · channel path metric of
the clamped bits at every prune, early stop esD5K5 (`RESULTS/prune_scores` 0005–0008, 300–447 FE). Ratios use the
pooled aSCED-48 values 3.74e-3 / 4.67e-4 / 4.33e-5 / 2.99e-6 (handoff §3), not the single-run values of section 2.

| 5G, FER · effort | 3.0 dB | 3.5 dB | 4.0 dB | 4.5 dB |
|---|---|---|---|---|
| S1 beam, W 64, W0 128, esD5K5 | 4.44e-4 · 114 | 7.28e-5 · 29.1 | 9.43e-6 · 7.84 | 1.06e-6 · 3.94 |
| FER / aSCED-48 | 0.12 | 0.16 | 0.22 | 0.35 |
| FER / OSD-4 (≈ ML) | 1.98 | 2.55 | 3.19 | 2.95 |
| FER / best EC | – | 1.41 | 1.67 | 1.67 |
| effort / gated aSCED-48 (BP-fail gate ; 8-it gate) | 3.09 ; 0.71 | 2.55 ; 0.51 | 1.53 ; 0.47 | 1.08 ; 0.67 |

- Gain 0.41 / 0.29 dB over aSCED-48 at FER 1e-4 / 1e-5; 0.22 / 0.25 dB short of OSD-4. Plain BP on 60–97% of
  frames; 256 parallel paths (2·W0) only on frames that reach the first prune. The best EC is 1.4–1.7× better at
  7–19× the beam's average effort.
- Effort is compared only with the gated aSCED-48 (BP-32 first stage, ensemble iff BP fails / > 8 it); the
  ungated 849–875 is never used. Per BP-failed frame the beam costs ≈ 3900–5600 extra iterations vs ≈ 1460–1510
  for aSCED-48. S1 scoring is not in the effort: ~1 BP iteration per candidate per prune; no timing results.
- **Prune score.** Exact offline replay of the first prune (3.0 dB, W0 64 → W 64), correct path lost / AUC:
  unsat_checks 227 of 1046 / 0.72, quantum beam-search score (qbeam, Ye–Wecker–Delfosse) 173 / 0.73, S1 59 / 0.88;
  later prunes 104 → 11 (unsat → S1). FER: qbeam = 0.94–1.09× unsat_checks and 1.5–1.8× S1, i.e. it ranks like
  #unsat. S1 at W0 128 is within 3–25% of the old unsat_checks beam at W0 1024 (1.05 / 1.25 / 1.15 / 1.03×) at 1/8
  of its peak; a genie at every prune at W0 64 is 0.73–1.07× the old W0 1024: pruning quality, not width, was the
  bottleneck.
- **First-prune scan** (old score, W 64): W0 64 → 1024 gives 0.46 / 0.43 / 0.46 / 0.53× FER at 1.97 / 1.60 /
  1.24 / 1.03× effort; W0 sets the FER, W hardly matters; without early stop W0 is irrelevant.
- **Early stop** esD5K5 (stop when a frozen codeword has D/L_c ≤ 5, or K = 5 rounds after the first freeze):
  plain H W 64 W0 256 esD5K5 / tc8 = 1.02 / 1.06 / 1.16 / 1.52× at 0.01–0.05× the tc8 effort (tc8 costs 67–204×
  tc1); H_ext W 64: 1.03 / 1.06 / 1.38 / 1.46× (`RESULTS/beam_tc`, all 64 tasks done). The 4.5 dB loss and the
  SURVIVED_NOT_FOUND errors of the S1 beam point to the stop rule (SNR-scaled threshold open).
- **CCSDS** (S1 weights from 5G, not refitted; `RESULTS/ccsds_S1`): (128,64) holds — S1 W0 128 = 0.78–0.92× the
  old W0 1024 at 1/8 of its peak (still 23–53× OSD-4); (256,128) has a gap — S1 helps at equal W0 (0.53–0.76×)
  but stays 1.34–1.79× above the old W0 1024; follow-up running. Early stop is FER-neutral on CCSDS
  (0.95–1.11× tc1 at 1.25–2.47× effort): CCSDS beam errors are pruning errors.
- **EC status.** Best EC (R8, gate > 8 it, settle + geometric, normal VNs only, max_unsat split) = 5.18e-5 /
  5.65e-6 / 6.31e-7 at 3.5–4.5 dB = 1.81 / 1.91 / 1.76× OSD-4; its ML errors alone are 0.81–0.97× OSD-4 (close to
  ML-limited). EC gate sweep (job 594152): "it > 8 OR D_norm > 6" = 0.94 / 0.88 / 1.00× FER at 1.22 / 1.20 /
  1.14× effort (4.5 dB unresolved: ML-error excess); "D_norm > 5.5" alone is FER-neutral (0.98–1.06×) at 1.14 /
  1.02 / 0.84× effort.

## 3. Decoder variants (glossary)

- **Beam search**: BP per path; split one VN (originally min-|LLR|, now max_unsat); prune the children after
  one BP chunk to W paths by a score (unsat_checks, now S1), the first prune from 2·W0 candidates; stop at the
  first frozen codeword (tc1), N distinct codewords (tcN) or by early stop esD5K5. Precise definition:
  handoff §2.
- **EC (explore-then-complete)**: 32-iteration initial BP; if not converged, R unpruned
  split rounds (2^R leaves); each leaf completed by BP-guided hard decimation; ML selection
  among codewords; up to 2 doubling retries.
- **Settle / geometric**: a few BP iterations before the first decimation step; decimation
  step sizes growing geometrically (2, 3, 4.5, ...) instead of 16 equal steps.
- **Fallback**: `Fallback_config(H, aSCED-48, H_ext, EC)`; runs EC only if aSCED-48's output
  fails the syndrome check.

## 4. What we learned (in order)

1. **Beam search plateaus — superseded** (2026-11-11 … 11-20, old rules: min-|L| split, bw16).
   Raising target_converged, keep-alive or hard clamps left FER unchanged (~7× above aSCED-48 at
   4.0 dB). Reversed by the beam-search study (section 2d): max_unsat split, pruning after one chunk,
   S1 prune score and early stop give 0.12–0.35× aSCED-48.
2. **Oracle trace: pruning is the bottleneck** (11-19/20). 79–98% of beam errors lose the
   correct clamp pattern at the first full prune. → Drop pruning: Ziv's EC. Later qualified: the
   "coin flip" (loss hazard 0.45–0.5) holds for split-time pruning and error frames only; after one
   chunk unsat_checks has hazard 0.22–0.30 vs random 0.38–0.46 (AUC 0.63–0.72), and S1 (AUC ≈ 0.85–0.88)
   fixes the ranking (section 2d).
3. **EC is the best decoder** (11-20, c5dd14d). Its errors were mostly wrong early decimation
   clamps → settle + geometric steps (6477231) brought it to 0.88× aSCED-48 at 4.5 dB.
4. **aSCED-48 and EC are complementary** (cross-test on shared noise, job 576561). EC decodes
   80% of aSCED-48 failures; aSCED-48 decodes almost all of EC's "initial BP converged to a
   wrong codeword" frames. → Fallback decoder (9681cac), now measured.
5. **More rounds beat retries** (fallback replay). R7/R8 without retries beat R6 + 2 retries
   on FER and worst-case time; retries only help at R ≤ 6.
6. **Decimation errors depend on VN degree** (f575a35 counters). Degree-7 normal VNs and
   degree-7/8 state VNs are clamped wrong 5.6–8% vs ~0–1% for degree ≤ 3. Degree-normalized
   ranking |L_ch + E/d^α| lowers EC FER by 10–21% (prelim.).
7. **Remaining EC-alone errors at 4.5 dB**: 70–80% initial BP converged to a wrong codeword
   (→ TODO 6), the rest decimation and ML errors. ~1/3 of remaining fallback errors are
   aSCED-48 valid-wrong (ML-type) codewords the fallback never sees.

## 5. What did not help (do not retest without a new reason)

| Idea | Result |
|---|---|
| target_converged > 1, keep-alive, hard clamps in beam search | same FER at bw 16 (old rules); at W 64 tc8 helps (0.14–0.45× tc1) but costs 67–204× effort — use early stop esD5K5 |
| total_llr score policy | worse than channel_llr |
| cold restart after a split | 16–58× worse FER |
| quad-split (k=2) | not beneficial |
| IR-first decimation | IR VNs rarely clamped while correct; forced earlier they are worse calibrated (13% wrong at \|LLR\| 6–8) |
| belief-matched IR prior (TODO 7) | no gain in the fallback (t_erase 0–5; LLR_fix ≥ 1 hurts). Dropped 2026-12-03: IR VNs add nothing once EC splits on max_unsat (RESULTS/ec_split) |
| retries at R ≥ 7 | no FER gain, 2–3× worst-case time |
| IR VNs (H_ext) in beam search | 1.16–1.45× worse than plain H (min-\|L\| split); neutral with max_unsat |
| quantum beam-search score (Ye–Wecker–Delfosse) as prune score | ≈ unsat_checks (0.94–1.09×), 1.5–1.8× worse than S1 |
| plain SCL path metric as prune score | AUC 0.46–0.61, worse than #unsat |
| prune score at the first prune only | ≈ genie at the first prune only; later prunes must be scored |
| early stop esD5K5 on CCSDS | FER-neutral vs tc1 (0.95–1.11×) at 1.25–2.47× effort |
| IR VNs in EC with degree norm | within noise of plain H, 9–16% more effort |
| splitting at an \|LLR\| percentile q > 0 | q ≤ 0.05 ties q = 0; larger q up to 3.5× worse |

## 6. Running and next

Running (as of 2026-12-04; handoff §6): complementarity beam vs aSCED (cross-test on shared noise,
`RESULTS/beam_asced_cross/`), CCSDS(256,128) S1 follow-up (`RESULTS/ccsds_S1_followup/`), EC + S1 test
(lib `feature/ec-prune-score`).

Complete (≥ 300 FE): fallback R6 (576846) and R8 (576996), TODO 6
(576962), degree normalization (577056), combination (577110), CCSDS(256,128) (576963),
CCSDS(128,64) (577092), CCSDS R8 + gate (580264), CCSDS(128,64) aSCED-31 baseline (588144), 5G without IR VNs (589072),
split percentile (589092); all beam-study sweeps (jobs in handoff §7), incl. the last target_converged point
(593702_48).

| Item | Status |
|---|---|
| Main decoder: EC alone (R8 + gate + degree norm) vs R8 fallback | open (unchanged) |
| Calibrate the decimation score from per-degree data | done, no gain (`RESULTS/reliability_diag`) |
| Large-ensemble fallback check (384 ensemble, Δ sweep) | open (unchanged) |
| TODO 3: discrepancy test in EC's initial-BP gate | done (job 594152): ≤ 10–15% FER effect (section 2d) |
| TODO 7: belief-matched IR prior | dropped |
| Beam: small first prune via a better prune score | done (S1) |
| Beam: quantum beam-search score as named comparison | done (≈ unsat_checks) |
| Beam: S1 + early stop on CCSDS | done; (256,128) follow-up running |
| Beam: target_converged / early-stop sweep | done (all 64 tasks) |
| Complementarity beam vs aSCED | running |
| EC + S1 | running |
| SNR-scaled early-stop threshold | open |
| Gated beam; gated aSCED-48 to ≥ 200 FE at 4.0–4.5 dB | open |
| EC gate at 4.5 dB to ~1000 FE | open (only if the EC gate is shown) |
| ML reference for CCSDS(256,128) | open |
| Latency distribution (p99, max) | deferred until the final decoders are agreed |
| S1 scoring cost | state ~1 BP iteration per candidate per prune; no timing results |
| Pooled aSCED-48 reference in all collectors / plots | partly done (`RESULTS/beam_tc/README.md`) |

Lib branches to merge (channel-code-lib2): `feature/ec-combined` @ 03f759c (= split-score-policy
@ f575a35 + ec-keep-exploring @ cb91710), `feature/ir-prior-reinforcement` @ 538f45e,
`feature/split-percentile` @ 55185f3 (optional; q = 0 is bit-identical to the old policy).
Beam-study lib branches (local only): handoff §7.

## 7. Log (append-only)

- 2026-11-11 … 11-18: beam search diagnostics (target_converged, warm start, pruning).
- 2026-11-19: policy interfaces, keep-alive (df09a38, 508d11a); oracle trace.
- 2026-11-20: EC landed (c5dd14d); settle + geometric (6477231).
- 2026-11-21: cross-test confirmed; fallback decoder (9681cac) and sweep; R8, TODO B, TODO 7,
  IR-first, TODO 6 (cb91710), normal-only / degree normalization (f575a35); CCSDS sweep.
- 2026-11-22: all sweeps complete; EC alone (R8 + gate + degree norm) matches the R8 fallback
  at 5–25× lower cost; CCSDS(128,64) far above ML.
- 2026-11-24: CCSDS R8 + gate (580264) complete: 1.6–3.8× below R6 EC alone on both codes;
  gap to ML on (128,64) 17–24×; degree norm does not help on CCSDS.
- 2026-11-25: Constructed aSCED-31 baseline for CCSDS(128,64) (588144) complete: R8 + gate is
  10.7–104× below it at 3.0–4.5 dB; aSCED-31 is 1.8–3.0× below AED-16.
- 2026-11-25: No-IR (589072) and split-percentile (589092) sweeps complete: IR VNs hurt beam
  search 1.2–1.45×, help EC 1.4–1.7× only without degree norm; smallest-|L| splitting is best.
- 2026-12-03/04: beam-search study written up in `sweeps/HANDOFF_beam_search_isit.md`: max_unsat split,
  first-prune scan, early stop, prune score S1 (0.12–0.35× aSCED-48, 2.0–3.2× OSD-4), quantum beam-search
  score ≈ unsat_checks, CCSDS generality ((128,64) holds, (256,128) gap), EC gate sweep. Reverses the
  11-20 "beam search plateaus" verdict.
- 2026-12-04: last target_converged point (593702_48, H_ext W 64 tc8 4.5 dB) complete; complementarity
  beam vs aSCED, CCSDS(256,128) S1 follow-up and EC + S1 running.
