# Handoff: ISIT paper on beam-search BP decoding of short classical LDPC codes

Written 2026-12-03 for the writing/theory agent; **updated the same day with the prune-score study
([PS], new headline configuration) and the EC gate sweep ([ECG]); updated 2026-12-04 with the quantum
beam-search prune score ([QB], §4.4a) and S1 + early stop on CCSDS ([CS1], §4.4b); updated 2026-12-07 with the
CCSDS(256,128) S1 follow-up ([CS1F], §4.4b), S1-ranked exploration pruning inside EC ([ECPS], §4.6) and the beam vs
aSCED-48 complementarity test on identical noise ([BAX], §4.6)**. Documentation only: every number below
was copied from the listed result files and re-checked against `result.json` / `*.json` (or is marked otherwise).
All paths are relative to the aSCED worktree `/home/pj9034/aSCED/.claude/worktrees/beam_search/`
unless they start with `/`.

**Source tags** (used throughout; "0021" = task directory prefix inside the RESULTS dir):

| Tag | Source |
|---|---|
| [BR] | `RESULTS/beam_rules/<task>/result.json` (split rules, bw16, job 593156) |
| [BS] | `RESULTS/beam_scan/<task>/result.json` (beam width × fpw, 5G + CCSDS, job 593562) |
| [TC] | `RESULTS/beam_tc/<task>/result.json` + `README.md` (target_converged, early stop; jobs 593702, 593760) |
| [ES] | `RESULTS/beam_earlystop/README.md` (offline replay of stop rules, job 593756) |
| [FPW] | `RESULTS/beam_fpw/<task>/result.json`, `fpw_scan.json`, `README.md` (job 593950) |
| [OR] / [OPT] | `RESULTS/oracle` (lib 5e84be4, job 575652) / `RESULTS/oracle_prune_timing` (lib 97a2dd8, job 575781) |
| [ECS] | `RESULTS/ec_split/<task>/result.json` (EC split rules, job 593666) |
| [OSD] | `RESULTS/osd4_5g/README.md` (OSD-4 ≈ ML; jobs 593996 validation, 594005 production) |
| [REL] | `RESULTS/reliability_diag/README.md` (offline EC reliability checks, job 593997) |
| [REF] | `sweeps/plot_data/beam_results.json` → `references` (aSCED-48 pooled, plain BP) |
| [GATED] | `/home/pj9034/aSCED/.claude/worktrees/hungry-benz-b765c0/RESULTS/soft_asced_gated/{5g/asced48_b0,ccsds/asced31_b0}/snrX.json` |
| [CT] / [FB] | `RESULTS/cross_test/*/summary.json` / `RESULTS/fallback_R8/*/result.json` |
| [PS] | `RESULTS/prune_scores/` — `README.md`, `tables.md`, `prune_scores.json` (FER points `fer_points`, baseline fpw points `baseline_points` copied from [FPW], OSD-4), `offline_pooled.json` (offline losses + fitted weights), `<task>/result.json` (prune-score study; jobs 594148 dumps, 594159 offline analysis, 594161 FER) |
| [ECG] | `RESULTS/ec_gate/<task>/result.json` + `README.md` (EC initial-BP gate FER sweep, job 594152) |
| [QB] | `RESULTS/prune_qbeam/` — `README.md`, `offline_new.json` (offline losses incl. `qbeam`, new dumps; 4.0 dB = 12M frames), `offline_old.json` (same analysis on the [PS] dumps, no `qbeam`), `prune_qbeam.json` (`fer`: qbeam + copied unsat_checks [FPW] / S1 [PS] points), `<task>/result.json` (quantum beam-search score of Ye–Wecker–Delfosse as prune score; jobs 595275 bit identity, 595277 dumps, 595282/595344 offline, 595285 FER) |
| [CS1] | `RESULTS/ccsds_S1/` — `README.md`, `summary.json` (`beam`, `tc1`, `asced31`, `osd`, `earlystop`), `<task>/result.json`, `earlystop/*.json`, `osd/` (S1 + esD5K5 on CCSDS(128,64) / (256,128) with OSD references; jobs 595302 FER, 595303 OSD, 595343 early-stop replay — job ids from `sweeps/logs/` file names) |
| [CS1F] | `RESULTS/ccsds_S1_followup/` — `README.md`, `fer_summary.json` (A/C/F/G FER), `offline.json` (first/later-prune losses + AUC on CCSDS256 dumps), `refit.json` (robust clogit refit, ratio scan), `<task>/result.json` (S1 at W0 256 / 1024 and genie rows on CCSDS(256,128); jobs 595414 dumps, 595470 offline analysis, 597510 refit, 595422 FER) |
| [ECPS] | `RESULTS/ec_prune_score/` — `README.md`, `<task>/result.json` (EC exploration pruned to W_e paths by S1 / unsat_checks; jobs 595434 bit identity, 595437 FER; reference rows 3.5–4.5 dB = [ECS] 0007–0009) |
| [BAX] | `RESULTS/beam_asced_cross/` — `README.md`, `tables.md`, `summary.json` (overlap, combinations, effort per SNR), `validate.json` (headline S1 W0 128 beam and aSCED-48 on identical frames + OSD-4 on every error frame; jobs 595450 FER, 595458 validation) |
| [SUM] | `sweeps/SUMMARY.md` (project history; beam-search digest §2d updated 2026-12-04, this handoff is authoritative) |
| [PAGE] | Beam Search Study page https://claude.ai/artifact/NP5MaZ11ZLdYdKwJ7XrDf2 (source `build_page.py`, `template.html` in a session scratchpad, see §7) |
| [HC] | **computed for this handoff** from fields of the listed result.json files; not in any README. Re-derive before quoting. |

Ratios are FER_a / FER_b at equal Eb/N0 with ±1σ = ratio·√(1/FE_a + 1/FE_b) (Poisson). At 300 FE per point one
sigma on a ratio is ≈ 8%; treat |ratio − 1| < ~0.15 as a tie.

---

## 1. Pitch and candidate contributions

**Pitch.** Beam search over BP (run BP, split on one variable node by clamping it to 0/1, keep the best W
partial paths) was proposed for decoding quantum LDPC codes [LIT-PLACEHOLDER: QEC beam-search / BP+branching
references, collected by the literature agent]. We ask what it takes to make the same idea work for short
classical LDPC codes, where plain BP is far from ML and the strongest practical competitors are
ensemble decoders (aSCED-48 / AED) and OSD. We decompose the decoder into five design decisions — the BP
gate before the first split, the split variable, when pruning starts, how candidates are pruned and
when to stop — and quantify each with a genie (oracle) trace that attributes every frame error to
"correct path pruned", "correct path alive but not found", or "ML error". The genie bound shows that
**pruning quality, not beam width, is the bottleneck**: keeping the correct path at every prune at a first-prune
width of only 64 beats the standard (#unsatisfied-checks) score at width 1024. A training-free prune score
from the BP state — Bethe free energy of the messages + 2 × channel path metric of the clamped bits (S1) —
recovers most of that gap. The resulting decoder on the 5G NR BG2 (132,66) code (W 64, W0 128, S1, early
stop) reaches **0.12–0.35× the FER of aSCED-48** at 3.0–4.5 dB (0.41 / 0.29 dB gain at FER 1e-4 / 1e-5) and is
within **2.0–3.2× of OSD-4 (≈ ML)** with a peak of 256 parallel BP paths (2048 for the old score at W0 1024,
which it matches within 3–25%). It is plain BP on 60–97% of frames (average 3.9–114 BP iterations per frame
= 1.1–3.1× the effort of aSCED-48 behind a BP-fail gate and 0.47–0.71× behind EC's 8-iteration gate).
It still trails our explore-then-complete (EC) decoder by 1.4–1.7× on 5G (at 7–19× lower average effort
than EC) and by 2.4–8.9× on CCSDS (tc1 beam with the old score only). With S1 also ranking EC's exploration
(R10, keep 128) the best EC is 1.3–2.0× better than the S1 beam at 8–22× its effort [ECPS, HC]: **the beam is the
efficient decoder, EC the "spend more to approach ML" variant**. **Beam and aSCED-48 are complementary** [BAX]: on
identical noise aSCED-48 decodes 23 / 42 / 52 / 65% of the beam's errors at 3.0–4.5 dB and the beam 86–91% of
aSCED-48's; the union (run both, keep the more likely codeword) is 0.39–0.80× the beam FER and 1.22× OSD-4 at 4.5 dB,
at 3–7× the beam effort; running aSCED-48 only when the beam spent > 200 BP iterations keeps 0.57× the beam FER at
4.0–4.5 dB for +41% / +8% effort (threshold chosen post hoc on the same frames: needs confirmation).
**Generality (CCSDS, S1 weights fixed from 5G, not refitted) [CS1]:** at equal W0 = 128 S1 cuts the FER of the old
score 2.3–6× on CCSDS(128,64) and 1.3–1.9× on CCSDS(256,128). On (128,64) S1 at W0 128 reaches 0.78–0.92× the old
W0 1024 at 1/8 of its peak, as on 5G; **on (256,128) it does not: S1 W0 128 stays 1.34–1.79× above the old W0 1024**.
So the transferable claim is "S1 reduces the first-prune width needed"; "a small W0 suffices" holds on 5G and
CCSDS(128,64) only. The (256,128) gap is now explained [CS1F]: not the weights (CCSDS256 refit ratio 2.06 vs 1.89 on 5G)
and not candidate generation (the correct path is always among the first-prune candidates), but S1's ranking at the
*later* prunes (57–78% of S1's errors, AUC 0.79–0.83 vs 0.86–0.90 at the first prune); S1 at W0 1024 is 0.76–0.87×
the old W0 1024. The scoring rule of the quantum beam-search decoder (Ye, Wecker, Delfosse, arXiv:2512.07057)
was tested as a named comparison and ranks like #unsat, not like S1 [QB, §4.4a].

**Candidate contributions** (pick 3–4 for ISIT):
- C1. Oracle-trace methodology: per-error attribution (PRUNED / SURVIVED_NOT_FOUND / ML_ERROR), per-prune
  loss hazard, an exact offline replay of the first prune for every first-prune width (one unpruned run), and
  a genie-pruning bound. Shows the QEC/SCL-style scores rank the correct path barely better than chance
  (within-stage AUC 0.46–0.61 for the SCL path metric, 0.51–0.70 for channel_llr; #unsat 0.63–0.72 [PS tables.md]);
  "coin flip" is literally true only for split-time pruning and for error frames (§4.3 qualifier).
  The quantum beam-search score (Ye–Wecker–Delfosse, iteration-averaged Σ|LLR| over unclamped VNs) has AUC
  0.69–0.73 at W0 64 (#unsat 0.68–0.72, S1 0.85–0.88) [QB]. The genie bound itself was run on 5G only; on CCSDS
  87–100% of beam errors are PRUNED [CS1], consistent with the pruning bottleneck, but no genie run exists there.
- C2. Split rule: split on the VN in the most unsatisfied checks (`max_unsat`) instead of min |LLR|;
  0.41–0.68× FER, and punctured state VNs are the most useful split candidates (§4.2).
- C3. Pruning after one BP chunk on the children, scored by #unsatisfied checks: 0.34–0.49× FER at lower
  effort; combined with C2 0.19–0.36× (§4.3–4.4).
- C4. Prune score from the BP state + genie bound (§4.4): pruning quality, not width, is the bottleneck
  (genie at W0 64 = 0.73–1.07× the old score at W0 1024). S1 = Bethe −log Z (messages) + 2·channel path
  metric of the clamped bits, applied at every prune, cuts correct-path losses 4× at the first and 9× at later
  prunes (AUC 0.72 → 0.88) and reaches the W0 1024 FER within 3–25% at W0 128 (peak 256 vs 2048 paths,
  0.56× effort at 3.0 dB). The old remedy — decoupling W0 from W (FER set by W0, not W, at the cost of a
  rare 2·W0 peak, §4.3) — becomes the comparison point. **Qualified by CCSDS [CS1]:** S1 reduces the first-prune
  width needed on every code tested (S1/old at W0 128 = 0.16–0.43 on (128,64), 0.53–0.76 on (256,128)), and at W0 128
  it matches the old W0 1024 on (128,64) (0.78–0.92×); on CCSDS(256,128) a gap remains at W0 128 (1.34–1.79× the old
  W0 1024; 5G-fitted weights, not refitted). Write the claim as "S1 reduces the first-prune width needed", not
  "S1 removes the need for a large first prune". **The CCSDS256 qualifier is explained [CS1F]:** S1's first prune at
  W0 128 already loses fewer correct paths than the old score's at W0 1024 (173 vs 342 per 300k frames at 3.0 dB), a
  robust refit of the weights gains ≤ 8–9% offline, and the correct path is always among the candidates; the residual is
  S1's weaker ranking at later prunes on the longer code (AUC 0.79–0.83), which W0 1024 hides by finishing more frames
  before any prune (S1 W0 256 / 1024 = 1.19–1.36× / 0.76–0.87× the old W0 1024).
- C5. Discrepancy-based early stop (accept a codeword with D/L_c ≤ 5 within K = 5 extra rounds): gets the
  gain of collecting 8 distinct codewords at 1–8× instead of 67–204× the tc=1 effort (§4.5). 5G-specific: on
  CCSDS it is FER-neutral vs tc1 (0.95–1.11×) at 1.25–2.47× tc1 effort, because CCSDS errors are pruning errors [CS1].
- C6 (new candidate, supported by [BAX], §4.6). **Beam + aSCED union / effort-triggered union**: on identical noise
  aSCED-48 fixes 23 → 65% of the beam's errors (rising with SNR; mostly SURVIVED_NOT_FOUND / PRUNED frames) and the beam
  fixes 86–91% of aSCED-48's (mostly "no codeword"); shared errors are mostly ML (50 → 80% ML-certain). Union / ML-select
  = 0.80 / 0.61 / 0.51 / 0.39× the beam FER at 3.0–4.5 dB (1.22× OSD-4 at 4.5 dB) at 3.0 / 5.1 / 7.2 / 5.0× the beam
  effort; the effort-triggered union (aSCED-48 only if the beam used > 200 BP it) = 0.81 / 0.63 / 0.57 / 0.57× at
  1.68 / 1.68 / 1.41 / 1.08× effort (**threshold picked on the same frames — needs confirmation on independent frames**).
  The fallback beam → aSCED-48 is identical to the beam (the beam always returns a codeword). The aSCED-48 in this test
  is behind a BP-5 gate, weaker than the BP-32 gate of the [GATED] references.
- C7 (discussion / outlook). Explore-then-complete (no pruning + decimation) as the "spend more to approach ML"
  variant: with S1 ranking its exploration (R10, keep 128) EC reaches 1.40–1.56× OSD-4 at 3.0–4.0 dB, 1.3–2.0× better than
  the S1 beam but at 8–22× its BP iterations (e.g. 1938 vs 114 at 3.0 dB, 32 vs 3.9 at 4.5 dB) [ECPS, HC]; a
  cheaper EC (keep 32) is dominated by the beam on both axes. EC vs aSCED-48 complementarity as before (§4.6).

---

## 2. The final beam decoder (precise)

Implementation: `Beam_Search_Decoder` in channel-code-lib2 (`src/Decoder/Ensemble/Beam_Search/
Beam_Search_Decoder.cpp`, `Score_Policy.cpp`, `Split_Policy.cpp`; option reference
`/home/pj9034/channel-code-lib2/.claude/worktrees/beam-prune-stats/BEAM_OPTIONS.md`). Pseudocode verified
against the code at d691277 (`decode()` loop, `freeze_converged()`, `prune_stage()`, `split_path_k()`).

**Final configuration** ("acu · max_unsat · S1 · esD5K5", plain H; [PS] rows 0005–0008): `architecture=beam`,
`beam_width` W = 64, `first_prune_width` W0 = **128**, `prune_timing=after_chunk`, **`prune_score=linear`,
`prune_score_weights` = {bethe_msg: 1, pm_ch: 2} (= S1), `prune_score_stages=all`**, `score_policy=unsat_checks`
(with `prune_score` set it only ranks frozen codewords / the failure output), `split_policy=max_unsat`,
`split_top_k=1`, `eligible_vns=[]` (all VNs incl. punctured state VNs), `iters_per_round` I = 5,
`beam_initial_iters=0` (root chunk = 5), `max_iterations` T = 1000 (latency budget = 200 rounds),
`warm_start=true`, `clamp_llr` = 30, BP = NMSA (MSA, norm 0.75), flooding, early stopping on syndrome;
`target_converged=64`, `target_converged_distinct=true` (never binding), `stop_extra_rounds` K = 5,
`accept_max_discrepancy` τ = 5·L_c. Lib `feature/prune-scores` @2b0c7a3 (docs 8c49aa0; default options
bit-identical to d691277). Equivalent alternative: S2 (`prune_score_weights` pm_ch 0.641, bethe_msg 0.292,
unsat_min 0.097) at W0 = 64 (peak 128) [PS 0017–0020]. **Old headline** (kept as the "old score needs a huge
first prune" comparison point): same decoder with `prune_score=""` (prune by unsat_checks) and W0 = 1024
[FPW 0017–0020] (page leaderboard: W0 256 [TC 0057–0060]).

```
input : channel LLRs L_ch (length n of the decoder PCM; punctured VNs: ±1e-10), H (m×n)
P ← {root BP state from L_ch, no clamps};  F ← ∅ (frozen codewords);  t ← 0;  E ← 0;  r ← 0;  r1 ← ⊥
first_prune_done ← false;  accept ← false
while t < T:
    r ← r + 1;  c ← min(I, T − t)                       # round 1 uses beam_initial_iters if > 0
    for p in P: run ≤ c flooding NMSA iterations, warm (resumes p's messages);
                p stops inside the chunk as soon as H·x̂_p = 0;  E ← E + (iterations p actually ran)
    t ← t + c                                            # latency counts the FULL chunk
    for p in P with H·x̂_p = 0:                           # freeze: leaves the beam, never split/pruned
        move p to F;  r1 ← r if r1 = ⊥
        D(p) ← Σ_{i : x̂_p,i ≠ sign L_ch,i} |L_ch,i|      # channel discrepancy (pristine L_ch)
        if D(p) ≤ τ: accept ← true
    if #distinct(F) ≥ tc  or  accept  or  (K > 0 and r1 ≠ ⊥ and r ≥ r1 + K): break
    for p in P: s(p) ← U(x̂_p)·2^e + D(x̂_p)             # U = #unsatisfied checks; 2^e > Σ|L_ch| (U dominates)
                ρ(p) ← B(p) + 2·PM_ch(p)                 # S1 prune score; old decoder (prune_score=""): ρ = s
    if t ≥ T: break
    Wcur ← (first_prune_done ? W : max(W0, W))
    if |P| > Wcur: keep the W (not Wcur) lowest ρ(p);  first_prune_done ← true   # nth_element, ties arbitrary
    for p in P:                                          # every unconverged path splits every round
        v* ← argmax_{v unclamped} #{checks of v unsatisfied under x̂_p}; ties → smaller |L_tot,v|, then index
        child q ← copy of p's live BP messages (warm start)
        prior of v*: p ← +clamp_llr (bit 0), q ← −clamp_llr (bit 1)   # replaces the channel prior; BP may override
        P ← P ∪ {q}
output: argmin_{p∈F} D(p)  (= ML among the found codewords);  if F = ∅: argmin_{p∈P} s(p), declared failure
```

S1 terms (all on p's post-chunk BP state, `BEAM_OPTIONS.md` §7 of the prune-scores worktree):
- B(p) = `bethe_msg` = −log Z_Bethe from the messages = −[Σ_c log Z_c + Σ_v log Z_v − Σ_(v,c) log Z_vc], priors =
  channel LLRs with ±clamp_llr on the clamped VNs.
- PM_ch(p) = `pm_ch` = Σ_{j ∈ clamps(p)} ln(1 + exp(−(1−2u_j)·L_ch,j)): SCL-style path metric of the lineage
  clamps u_j, evaluated with the channel LLR of the clamped VN (= ln 2 for a punctured VN).
- Rationale [PS README]: the ±30 clamp prior absorbs the clamped bits' channel likelihood into the normalised
  Bethe factors, so −log P(y, x_J = u_J) ≈ B + PM_ch (weight 1); the free 2-feature conditional-logit fit on
  MSA messages gives the ratio pm_ch / bethe_msg = 0.586 / 0.310 = 1.9 [PS `offline_pooled.json` → clogit_2];
  2 is used. One fitted scalar, no other training.
- Cost: the features (Bethe terms over all edges) cost ≈ one BP iteration per candidate per prune; this is
  **not** included in the effort E below (wall time +~20% at 3.0 dB in a bw16 W0 64 quick check [PS README]).
  No extra BP iterations, no extra memory. Decoding is otherwise identical (the chunk runs iteration by
  iteration to record `unsat_it1..5`, same result).

Notes for the text:
- With after_chunk the prune at round r acts on the children created at round r−1 **after** they ran one
  chunk; the beam therefore runs up to 2·W0 paths in the round before the first prune and 2·W per round
  afterwards. The first prune cuts 2·W0 → W (not to W0). Without W0 the beam is unpruned for log2(W)
  split rounds (W = 64: 1, 2, …, 64, first prune 128 → 64 at split round 7).
- "BP gate": the root path is exactly plain NMSA BP for 5 iterations; the frame enters the tree only if
  it has not converged by then.
- The early stop never alters the trajectory before it fires (so offline replays are exact, [ES]).
- D/L_c normalisation: the sweep passes τ = t·L_c with L_c = 2·10^(Eb/N0/10) (= 4R·Eb/N0 at R = 1/2;
  `sweeps/generate_beamtc_manifest.py`). Since L_ch,i = L_c·y_i, the rule is Σ_{flipped i} |y_i| ≤ t in BPSK
  amplitude units (SNR-free). For other rates use L_c = 4R·Eb/N0.
- Clamp: `clamp_vn` writes ±30 into the VN's prior (replaces L_ch,i for BP; scores always use the pristine
  L_ch). Under min-sum this is not a hard clamp (even 1e6 is not; MSA is scale-invariant).

**Effort and latency (as counted in the lib):**
- Effort E = BP iterations summed over every path that ran in the frame (pruned paths included; a path
  that converges inside a chunk counts only the iterations it ran); reported as the frame average
  `average_beam_search_effort` = Σ_frames E / frames. Same definition for EC (initial BP + exploration +
  completion + retries) and aSCED-48 (sum over ensemble members).
- Latency = `iterations_used` = Σ_rounds c, i.e. sequential BP depth assuming all paths of a round run in
  parallel; reported as frame average. **Caveat:** the beam counts the full chunk even when all paths
  converged early (e.g. 5.17 at 4.5 dB though effort is 4.04; `beam_initial_iters=20` gives latency 20.0
  at effort 3.5 [BR 0036]), whereas EC counts the actual max iterations per stage (EC latency 3.6 at
  4.5 dB [ECS 0009]). Either fix the accounting or state it.
- Peak parallelism (oracle `prune_stats.peak_active_paths_*`, lib d691277): max #paths that ran one chunk.

---

## 3. Setup

| Item | Setting | Source |
|---|---|---|
| Main code | 5G NR BG2, Zc = 11: H 88×154, VNs 0–21 = punctured state VNs, k = 66, n_tx = 132, R = 1/2 (`build_ir_vn_code(num_ad_blocks=2)['H']`) | [OSD], [PAGE] |
| H_ext (ablation only) | 110×176 = H + 22 punctured degree-1 IR VNs; **not** used by the final decoder (plain H) | [PAGE] |
| CCSDS | (128,64) and (256,128), no puncturing, plain H | [BS] 0081–0104, [CS1] |
| Channel | BPSK over AWGN, random codewords (beam/EC); σ² = 1/(2R·Eb/N0), R = k/n_tx | [OSD], [PAGE] |
| FER definition | error if any of the decoder's n positions is wrong (incl. punctured) → can only overestimate info-bit FER | [PAGE] |
| FE policy | target 300 FE/point; all beam_rules/scan/tc/fpw/ec_split points have 300–478 FE; older oracle runs 257–369 FE; plain-BP fresh run 229–237 FE | result.json |
| BP everywhere | NMSA 0.75, flooding, early stop | runners |

**Baselines (5G, 3.0 / 3.5 / 4.0 / 4.5 dB):**

| Decoder | FER (FE) | Effort (BP it/frame) | Source |
|---|---|---|---|
| Plain BP, NMSA 0.75, 32 it | 2.10e-2 (229) / 4.37e-3 (237) / 8.60e-4 (231) / 1.14e-4 (1507, TCOM run) | 6.21 / 4.82 / 4.01 / 3.48 | [REF] `beam_search_ir_vn_waterfall/nmsa_fresh`; 4.5 dB `/home/pj9034/aSCED/RESULTS/fig_x_zc11_r4n=132/nmsa` |
| aSCED-48 (fixed_sequential, mpg16, tc6), ungated, pooled — **FER reference**; its ungated effort is never used for effort comparisons (use the gated rows) | 3.74e-3 (794) / 4.67e-4 (725) / 4.33e-5 (970) / 2.99e-6 (353) | 875 / 859 / 853 / 849 (latency ≈ 39 / 38 / 37 / 36) | [REF] phase3 0078–0080 + fallback 0023–0025 + cross_test 0003–0011 |
| aSCED-48 behind BP-32, ensemble iff BP fails | ≈ ungated (not measured to 200 FE) | 36.8 / 11.4 / 5.14 / 3.64 | [GATED] mean_bp_iters + ens_effort_bpfail/frames |
| aSCED-48 behind BP-32, ensemble iff BP fails or > 8 it (EC's gate) | ≈ ungated; 2/0/1/3 quick-wrong frames | 160 / 56.5 / 16.9 / 5.87 | [GATED] gated_cost |
| EC best (plain H, R8, gate > 8 it, settle 10, geometric 2×1.5, normal-only α 0.5 extrinsic, max_unsat split) | – / 5.18e-5 (336) / 5.65e-6 (308) / 6.31e-7 (302) | – / 557 / 140 / 28.1 | [ECS] 0007–0009 |
| EC (H_ext, min-|L| split; only EC with a 3.0 dB point) | 6.17e-4 (396) / 6.64e-5 / 5.45e-6 / 6.48e-7 | 1845 / 633 / 164 / 33.7 | [PAGE] leaderboard, [SUM] §2c |
| OSD-4 (≈ ML; exact order 4) | 2.245e-4 (301) / 2.855e-5 (300) / 2.957e-6 (300) / 3.580e-7 (300) | – | [OSD] |
| ML lower bound (OSD output more likely than sent) | 1.954e-4 / 2.636e-5 / 2.839e-6 / 3.473e-7 | – | [OSD] |

CCSDS baselines (EC R8 + gate, aSCED-31, AED-16, ML from a TikZ figure with 50 FE/point) are in [SUM] §2b and
[PAGE] "CCSDS"; the (128,64) aSCED-31 is *constructed* (no published ensemble exists, [SUM] §2b) and ungated, i.e. a
weak reference (§8). New in [CS1]: OSD-4 for (128,64) (near ML: ML-certain share 64–84% of its FE) and OSD-3 /
OSD-4 for (256,128), which are **not** ML references there (ML-certain 0/1282 and 1/622 FE); gated aSCED-31
(TCOM ensemble) effort for (256,128) from [GATED] `ccsds/asced31_b0`.

---

## 4. Results by storyline point

### 4.0 Headline (Fig. 1 of the paper)

**Recommended ISIT configuration** = plain H, W 64, **W0 128, prune score S1 at every prune**, acu + max_unsat
+ esD5K5 [PS 0005–0008] (§2) — training-free up to one scalar. Alternatives: S2 at W0 64 [PS 0017–0020] (peak 128;
fitted 3-feature score; S2 W0 64 / S1 W0 128 = 1.14 / 0.87 / 0.95 / 1.13, a tie at ±8–10%) and S1 at W0 64
[PS 0001–0004] (peak 128, 1.10–1.36× the old W0 1024). Comparison point = **old headline**, unsat_checks pruning at
W0 1024 [FPW 0017–0020] ("the old score needs a huge first prune"). Bound = genie at every prune, W0 64 [PS 0029–0032].

FER (FE) · effort (BP it/frame) [PS `tables.md` / `prune_scores.json`; old W0 1024 = FPW rows copied in
`prune_scores.json` → `baseline_points`; OSD-4 = [OSD] `snr*/result.json`]:

| Eb/N0 | **S1, W0 128** (peak 256) | S2, W0 64 (peak 128) | S1, W0 64 (peak 128) | old: unsat, W0 1024 (peak 2048) | genie every prune, W0 64 (peak 128) | OSD-4 |
|---|---|---|---|---|---|---|
| 3.0 | 4.44e-4 (432) · 114 | 5.07e-4 (407) · 105 | 4.89e-4 (423) · 104 | 4.25e-4 (422) · 205 | 3.09e-4 (437) · 104 | 2.245e-4 (301) |
| 3.5 | 7.28e-5 (447) · 29.1 | 6.34e-5 (403) · 27.1 | 7.70e-5 (459) · 27.1 | 5.84e-5 (378) · 43.6 | 4.87e-5 (319) · 27.1 | 2.855e-5 (300) |
| 4.0 | 9.43e-6 (319) · 7.84 | 8.95e-6 (314) · 7.63 | 1.12e-5 (321) · 7.62 | 8.22e-6 (309) · 9.44 | 7.78e-6 (302) · 7.62 | 2.957e-6 (300) |
| 4.5 | 1.06e-6 (300) · 3.94 | 1.20e-6 (301) · 3.92 | 1.12e-6 (301) · 3.92 | 1.02e-6 (305) · 4.04 | 1.09e-6 (302) · 3.91 | 3.580e-7 (300) |

Peak = `peak_active_max` (max #paths running one chunk; = 2·W0, reached only on frames that reach the first
prune: 1.2e-2 / 2.1e-3 / 2.4e-4 / 1.8e-5 of frames at W0 128 vs 2.3e-3 … 1.6e-6 at W0 1024, `frac_trials_pruned`).
Average #active paths per round is 10.2 / 3.2 / 1.4 / 1.06 (W0 128) vs 20.8 / 4.9 / 1.6 / 1.07 (W0 1024)
(`peak_active_avg`). Latency (full-chunk counting, §2) is 10.3 / 6.95 / 5.62 / 5.17 for all of them.

Ratios [HC from the FER/FE above, ±1σ Poisson; aSCED-48 = pooled §3 values; EC best = [ECS 0007–0009];
gated aSCED-48 efforts from [GATED] (BP-fail gate 36.8 / 11.4 / 5.14 / 3.64, 8-it gate 160 / 56.5 / 16.9 / 5.87)]:

| Eb/N0 | S1 W0 128 / aSCED-48 | S1 W0 128 / OSD-4 | S1 W0 128 / EC best | S1 W0 128 / old W0 1024 | S2 W0 64 / OSD-4 | old W0 1024 / OSD-4 | genie W0 64 / old W0 1024 | eff. S1 W0 128 / gated aSCED-48 (BP-fail ; 8-it) |
|---|---|---|---|---|---|---|---|---|
| 3.0 | 0.119 ± 0.007 | 1.98 ± 0.15 | – | 1.05 ± 0.07 | 2.26 ± 0.17 | 1.89 ± 0.14 | 0.73 ± 0.05 | 3.09 ; 0.71 |
| 3.5 | 0.156 ± 0.009 | 2.55 ± 0.19 | 1.41 ± 0.10 | 1.25 ± 0.09 | 2.22 ± 0.17 | 2.05 ± 0.16 | 0.83 ± 0.06 | 2.55 ; 0.51 |
| 4.0 | 0.218 ± 0.014 | 3.19 ± 0.26 | 1.67 ± 0.13 | 1.15 ± 0.09 | 3.03 ± 0.24 | 2.78 ± 0.23 | 0.95 ± 0.08 | 1.53 ; 0.47 |
| 4.5 | 0.353 ± 0.028 | 2.95 ± 0.24 | 1.67 ± 0.14 | 1.03 ± 0.08 | 3.35 ± 0.27 | 2.85 ± 0.23 | 1.07 ± 0.09 | 1.08 ; 0.67 |

S2 W0 64 / old W0 1024 = 1.19 / 1.08 / 1.09 / 1.18 (±0.08–0.10); S1 W0 64 / old = 1.15 / 1.32 / 1.36 / 1.10 [HC].
SNR gain over aSCED-48 (log-FER interpolation as in `sweeps/beamfpw_collect.py` `snr_gain`, with that file's
aSCED-48 values, see §8.1) [HC]: S1 W0 128 0.41 / 0.29 dB at FER 1e-4 / 1e-5; S2 W0 64 0.44 / 0.30; S1 W0 64
0.40 / 0.25; old W0 1024 0.46 / 0.33 (= FPW README); genie W0 64 0.52 / 0.34. Gap to OSD-4 at the same FERs:
0.22 / 0.25 dB (S1 W0 128), 0.19 / 0.24 (S2), 0.17 / 0.22 (old W0 1024), 0.11 / 0.20 (genie) [HC].
EC best is 1.81 / 1.91 / 1.76× OSD-4 at 3.5–4.5 dB ([ECG README] reference rows; [REL] has 1.82 / 1.91 / 1.76).

**Genie-bound argument (pruning quality, not width, is the bottleneck).** With the correct path kept at every
prune, W0 64 (peak 128) is 0.73 / 0.83 / 0.95 / 1.07× the old score at W0 1024 (peak 2048); widening W0 under
the old score is therefore a workaround for bad ranking. Genie at the *first* prune only (G1) is 1.51–1.78×
the old W0 1024 at W0 64 and 1.31–1.60× at W0 128 [PS 0021–0028; HC]: at small W0 the later prunes matter as
much as the first. S1 / S2 close 56–95% / 55–83% of the log-FER gap between the old score and the genie at
W0 64 [HC]. Under the genie no error is PRUNED; the remaining non-ML errors are SURVIVED_NOT_FOUND (186 / 167 /
188 / 203 of 437 / 319 / 302 / 302 FE, [PS] GA `oracle_outcomes`; the rest are ML errors), i.e. the residual
1.4–3.1× gap of genie W0 64 to OSD-4 is mostly the early-stop rule (correct path alive, not found before the stop),
not pruning.
**Figure:** FER vs Eb/N0 with plain BP, aSCED-48, default beam (std · min|L| · bw16, [BR] 0001–0004), old
beam (W0 1024, dashed), S1 W0 128 (and/or S2 W0 64), genie W0 64 (dotted bound), EC best, OSD-4; effort panel
with the two gated aSCED-48 lines (never the ungated ensemble). Existing plot: `RESULTS/prune_scores/fer_vs_ebn0.png`.
**Caveat:** the gain over aSCED-48 shrinks with SNR (0.12 → 0.35); at 4.0–4.5 dB the PRUNED share of S1 W0 128
errors is 25% / 10% and SURVIVED_NOT_FOUND is 136 / 183 of 319 / 300 FE [PS 0007–0008 `oracle_outcomes`], and
at 4.5 dB tc8 is still 0.66× the early-stop FER (§4.5): the stop rule, not the search, limits the high-SNR end.

### 4.1 BP as gate (beam = plain BP until the first split)

Claim: the beam is plain BP on most frames, so its average effort sits next to plain BP at high SNR; how
long the root BP runs before the first split barely matters for FER.
- Fraction of frames that ever split (root not converged after 5 it), W 64 W0 256: 0.398 / 0.215 / 0.092 /
  0.031 at 3.0–4.5 dB [HC: `oracle.trials_with_round0 / trials`, BS 0021–0024; identical in FPW 0017–0020].
  Compare BP-32 failure rate 2.0e-2 / 4.4e-3 / 7.6e-4 / 1.1e-4 [GATED]: the 5-iteration gate sends 20–280×
  more frames into the tree than BP-32 would fail; most of them converge within a few rounds.
- Average effort of the headline beam (S1, W0 128): 114 / 29.1 / 7.84 / 3.94 (old W0 1024: 205 / 43.6 / 9.44 /
  4.04) vs plain BP 6.21 / 4.82 / 4.01 / 3.48. The split fraction above does not depend on W0 or on the prune
  score (the trajectory is identical until the first prune).
- Longer root BP, `beam_initial_iters` 20 vs 5 (acu · min|L|, bw16): FER ratio 0.95±0.06 / 0.92±0.06 /
  1.07±0.08 / 1.02±0.08 (H) and 1.03 / 1.05 / 0.92 / 0.90 (±0.06–0.07, H_ext), effort ×0.84–0.98
  [BR 0033–36 vs 0017–20, 0081–84 vs 0057–60; HC ratios, match PAGE]. Latency rises to ~20 (accounting caveat §2).
- Caveat / gap: the gate was varied only for acu · min|L| at bw16; never with max_unsat + W0 + early
  stop, and never as a 32-iteration BP stage shared with the gated aSCED baseline ("gated beam", §6).
- Figure: none needed; one sentence + the split-fraction numbers. Optional: bar of split fraction vs SNR.

### 4.2 Where to split (unsatisfied checks vs |LLR|)

Claim: splitting on the VN with the most unsatisfied checks (`max_unsat`) beats the QEC-style min |LLR|
rule under both pruning schemes, and punctured state VNs are good split candidates.

bw16, tc1, T 1000; ratio vs std · min|L| · all VNs on the same PCM, 3.0 / 3.5 / 4.0 / 4.5 dB [BR; HC ratios = PAGE]:

| Variant (H, plain) | FER ratio | eff × | Source rows |
|---|---|---|---|
| std · max_unsat | 0.68 / 0.63 / 0.52 / 0.53 (±0.04–0.05) | 0.44 / 0.50 / 0.69 / 0.94 | BR 0009–12 vs 0001–04 |
| acu · min|L| | 0.44 / 0.45 / 0.40 / 0.49 | 0.14 / 0.28 / 0.61 / 0.92 | BR 0017–20 |
| acu · max_unsat | 0.27 / 0.23 / 0.21 / 0.36 (±0.01–0.03) | 0.10 / 0.23 / 0.57 / 0.92 | BR 0025–28 |
| acu · max_unsat vs acu · min|L| | 0.62 / 0.50 / 0.52 / 0.73 | 0.73–0.99 | BR 0025–28 vs 0017–20 |
| H_ext: std · max_unsat | 0.65 / 0.49 / 0.52 / 0.41 | 0.39–0.91 | BR 0049–52 vs 0041–44 |
| H_ext: acu · max_unsat | 0.22 / 0.19 / 0.19 / 0.23 | 0.09–0.89 | BR 0065–68 |

Absolute FER, H, std · min|L| → acu · max_unsat: 1.03e-2 → 2.83e-3, 1.91e-3 → 4.34e-4, 2.75e-4 → 5.74e-5,
2.70e-5 → 9.72e-6 (FE 311–472). The two gains roughly multiply ([PAGE]: product of single ratios
0.30 / 0.29 / 0.21 / 0.26 on H).
- State VNs: max_unsat puts 38% (H, acu, 3.5 dB) of its splits on the 22 state VNs (14% of VNs), min|L|
  12–15%; with W 64 W0 1024 + early stop 53% [HC: `split_counts_by_vn_type`, BR 0018/0026, FPW 0018].
  Forbidding them (normal-only mask) costs 1.35 / 1.61 / 1.80 / 1.29× under acu · max_unsat [BR 0029–32 vs 0025–28].
- |LLR| percentile instead of the minimum: q ≤ 0.05 ties q = 0; q = 0.2 is 1.2–1.4× worse on CCSDS beam,
  flat on 5G beam [SUM §2c, `RESULTS/split_pct`, job 589092]. Smallest-|L| VN is wrong w.p. 0.47–0.50.
- `max_unsat_ratio` (÷ degree): smoke run only (100k frames, 109–299 FE), 2.45e-3 vs 2.07e-3 for min|L|
  at 3.5 dB, H [PAGE "Smoke run"] — mention only as "not better".
- Same direction on CCSDS (tc1): acu · max_unsat bw16 / std · min|L| bw16 = 0.49 / 0.38 / 0.25 / 0.21
  ((256,128), 2.5–4.0 dB) and 0.54 / 0.48 / 0.41 / 0.45 ((128,64), 3.0–4.5 dB) [BS 0081–0100; PAGE].
- Figure: grouped bars (FER ratio vs std · min|L|) at 3.5 and 4.0 dB for {std, acu} × {min|L|, max_unsat}
  on H; data [BR] 0001–0028.
- Mechanistic remark for the text: with split_time + channel_llr, splitting a punctured VN gives two
  siblings whose scores differ by |L_ch| = 1e-10, so the prune is decided by the parent's hard decision
  [BEAM_OPTIONS.md §0] — part of why the old rule is a coin flip.

### 4.3 When to start pruning (first_prune_width; split_time vs after_chunk)

Claim A (timing): pruning the children *after* they ran one BP chunk is better than pruning right after
the split, and makes unsat_checks a usable score. Oracle-trace runs, tc1, min|L|, H_ext, 2.5 / 3.0 / 3.5 / 4.0 dB [OR, OPT; HC ratios]:

| Comparison | bw16 FER ratio (eff×) | bw64 FER ratio (eff×) |
|---|---|---|
| after_chunk + channel_llr / split_time + channel_llr | 0.76 / 0.79 / 0.89 / 0.65 (1.07–1.47) | 0.82 / 0.77 / 0.76 / 0.82 (1.13–1.28) |
| after_chunk + unsat_checks / after_chunk + channel_llr | 0.60 / 0.52 / 0.46 / 0.47 (0.08–0.50) | 0.65 / 0.58 / 0.55 / 0.66 (0.06–0.43) |

(σ ≈ ±0.05–0.07 each; OPT 0001–0024, OR 0001–0008.) split_time + total_llr is 9.3× (3.0 dB) to 134× (4.0 dB) worse than
channel_llr (tc6 runs) [PAGE, RESULTS/diversity]; unsat_checks was never run at split_time.

Claim B (pruning is the bottleneck, and the first prune is near random). Errors with the correct path
pruned (PRUNED share of FE) under split_time + channel_llr: 0.93–0.98 (bw16), 0.79–0.93 (bw64) [OR]. Loss
hazard at the first full prune (2W → W, uniform random = 0.5) over all frames whose correct path is alive
before that split round [HC from `loss_round_hist.*.prune` / `round_alive_before_split` at the first loss
round]. **Exact for split_time; for after_chunk rows it is a lower bound** (the denominator includes frames
whose correct path converged in the chunk between split and prune and never faced it). The last row uses
the exact lib counter `prune_stats.first_prune_cons_faced` (d691277) and its own random baseline:

| Config | hazard at first prune, 2.5 / 3.0 / 3.5 / 4.0 dB |
|---|---|
| split_time + channel_llr, bw16 / bw64 (exact) | 0.51 / 0.50 / 0.45 / 0.47 ; 0.50 / 0.44 / 0.40 / 0.35 |
| after_chunk + channel_llr, bw16 / bw64 (lower bound) | ≥ 0.41 / 0.35 / 0.32 / 0.27 ; ≥ 0.33 / 0.34 / 0.28 / 0.23 |
| after_chunk + unsat_checks, bw16 / bw64 (lower bound) | ≥ 0.28 / 0.27 / 0.27 / 0.26 ; ≥ 0.26 / 0.26 / 0.27 / 0.24 |
| acu + max_unsat, W 16 = W0, 3.0–4.5 dB (lib prune_stats, FPW 0021–24) | 0.25 / 0.24 / 0.28 / 0.30 (random 0.38–0.40) |

Conditioned on frames that end in error the hazard is 0.46–0.66 under every score [HC].
**Qualifier for any "coin flip" wording** (the [SUM] §4.2 phrase): it is literally true only (a) for
split_time + channel_llr (exact hazard 0.35–0.51 vs random 0.5) and (b) for the hazard conditioned on error
frames. For the decoder's own after_chunk + unsat_checks the unconditional first-prune hazard is 0.22–0.30 vs
random 0.38–0.46 (FPW lib counters above; offline 227/1046 = 0.22, 114/466 = 0.24, 44/171 = 0.26 at F64 bw64,
3.0 / 3.5 / 4.0 dB [PS tables.md]) — better than random but weak (within-stage AUC 0.63–0.72). The after-chunk
scores that *rank* near chance are channel_llr (AUC 0.51–0.70) and the SCL path metric pm_tot (0.46–0.61;
0.48 at F64, 3.0 dB) [PS tables.md]. Safe wording: "the standard scores rank the correct path barely better
than chance". The prune-score study (§4.4) supersedes the need to rerun the old configs for a hazard figure:
`RESULTS/prune_scores/recall_vs_fpw.png` (offline first-prune loss vs F per score) is that figure.

Claim C (first_prune_width): FER falls monotonically with W0 at every SNR; the steady-state width W hardly
matters once W0 is large. Plain H, acu · max_unsat, esD5K5 [FPW; README tables, numbers re-checked]:

| W / W0 | 3.0 | 3.5 | 4.0 | 4.5 dB | effort 3.0 / 4.5 dB |
|---|---|---|---|---|---|
| 16 / 16 | 2.18e-3 (429) | 3.75e-4 (416) | 5.18e-5 (334) | 5.77e-6 (313) | 62.8 / 3.85 |
| 16 / 256 | 7.10e-4 (415) | 1.06e-4 (361) | 1.30e-5 (329) | 1.29e-6 (300) | 131 / 3.96 |
| 64 / 64 | 9.21e-4 (435) | 1.37e-4 (419) | 1.78e-5 (337) | 1.93e-6 (303) | 104 / 3.92 |
| 64 / 256 | 6.32e-4 (445) | 8.70e-5 (457) | 1.12e-5 (321) | 1.35e-6 (302) | 136 / 3.97 |
| 64 / 1024 | 4.25e-4 (422) | 5.84e-5 (378) | 8.22e-6 (309) | 1.02e-6 (305) | 205 / 4.04 |

- W 64: W0 64 → 1024 gives 0.46 / 0.43 / 0.46 / 0.53× FER at 1.97 / 1.60 / 1.24 / 1.03× effort [HC].
- W 16 W0 256 vs W 64 W0 256: 1.12 / 1.22 / 1.16 / 0.96 (±0.08–0.09) at equal effort [HC] — "W0, not W".
- P(correct path pruned) is dominated by the first prune from W0 ≥ 4W on; the later-prune part falls
  2–4× per W0 doubling. At 4.0/4.5 dB W0 saturates at 512 (PRUNED share of errors 14% / 5% at 1024); at
  3.0/3.5 dB 1024 still helps (PRUNED 30% / 28%) [FPW README].
- **With a better prune score the large W0 is unnecessary** (§4.4): S1 at W0 128 is within 3–25% of the old
  score at W0 1024, S2 at W0 64 within 8–19% [PS; HC].
- Without early stop (tc1) W0 is irrelevant (3.5 dB: 2.7e-4 → 2.5e-4; PRUNED ≤ 12%): errors are wrong
  first-frozen codewords, so W0 and the stop rule must be designed together [FPW README, FPW 0041–0046].
- tc1 width scan (beam_scan, W0 = W or 4W, W 16…256): gain saturates around W 64 W0 256 (0.53–0.67× of W 16)
  [PAGE "Next"; BS 0001–0080]; W 128/256 add little.
- Figures (existing): `RESULTS/beam_fpw/fer_vs_fpw.png`, `p_elim_vs_fpw.png` (FER and P(correct path pruned),
  split first/later prune, vs W0 for W 16/64 × 4 SNRs — the best single figure for this point),
  `effort_vs_fpw.png`. Data `RESULTS/beam_fpw/fpw_scan.json`.

### 4.4 How to prune: prune score from the BP state (prune-score study) [PS]

Claim: the large W0 of §4.3 is a workaround for a weak ranking score; a principled score computed from the BP
state of each candidate (Bethe free energy of the messages + channel path metric of the clamped bits) removes it.

Background (old scores, unchanged):
- Scores tried before: channel_llr (D of the hard decision), total_llr (same with posterior |LLR|), unsat_checks
  (U lexicographic, D tie-break). Ranking at after_chunk: unsat_checks < channel_llr < total_llr (§4.3 table A;
  total_llr / channel_llr = 1.06–1.43 [OPT 0009–16 vs 0001–08]).
- Under unsat_checks the correct path is lost at the first prune (2·W0 → W) with hazard 0.22–0.27 (W0 = 64,
  random 0.45), 0.63–0.67 (W0 = 256, random 0.87), 0.53–0.89 (W0 = 1024, random 0.97) for W 64 [HC:
  `prune_stats.prune_loss_first_stage / first_prune_cons_faced`, random = 1 − W/avg candidates; FPW 0001–0020].
  The FER gain from W0 comes from frames converging before the first prune, not from good ranking at it.
- Cost of that workaround: 2·W0 paths in one round (2048 at W0 1024) and ≈ 1.01e4 BP iterations on each frame
  that reaches the first prune (590 at W0 64, 1227 at W0 128, `first_prune_round_effort_per_pruned_frame` [PS
  `prune_scores.json`]); only 2.3e-3 / 3.0e-4 / 2.8e-5 / 1.6e-6 of frames reach it at W0 1024 [FPW README].

**Study setup** [PS README]: same decoder as [FPW] (plain H, acu · max_unsat, esD5K5, W 64 / 16). Lib
channel-code-lib2 `feature/prune-scores` @2b0c7a3 (code) + 8c49aa0 (docs), local branch off
`feature/beam-prune-stats` @d691277, worktree `/home/pj9034/channel-code-lib2/.claude/worktrees/prune-scores`,
venv `.venv-psc`; defaults bit-identical to d691277 (decode_batch outputs, 4 esD5K5 configs × 4000 frames, with
and without the dump). New options (lib `BEAM_OPTIONS.md` §7): `prune_score` (`""` = rank by score_policy;
a feature name; or `linear` + `prune_score_weights`), `prune_score_stages` (`first` / `all`), `prune_genie`
(oracle bound: keep every correct-path candidate first), `prune_dump_max_records` / `prune_dump_all_stages`.
Jobs 594148 (offline dumps), 594159 (offline analysis), 594161 (FER, 38 tasks, all ≥ 300 FE, none capped).

**Offline method (exact replay).** With W0 = 1024 nothing is pruned before the first prune, so one unpruned run
contains the first-prune candidate set of every W0 = F ≤ 1024. Per candidate the lib dumps 26 post-chunk features
+ the oracle label (all lineage clamps agree with the sent codeword); 600k / 2M / 6M frames at 3.0 / 3.5 / 4.0 dB,
plus a real bw64 W0 64 run at 3.0 dB (300k frames) dumping every prune. Event = frame reaches the first prune
with the correct path active and the sent codeword not yet found; loss = correct path not in the kept top-W
(same quantity as the lib hazard above, up to the event definition; the baseline reproduces the FPW
"P(elim) first" column within noise). Learned scores are 2-fold cross-fitted by frame on the pooled dumps
(conditional logit = softmax over each stage's candidates); deployed linear weights are the full-data fits
[PS `offline_pooled.json` → `clogit_weights`].

**Scores** (lower = better; definitions §2 and lib §7): unsat_checks (baseline), channel_llr, total_llr;
`pm_tot` / `pm_ch` (SCL path metric of the lineage clamps with the total / channel LLR of the split VN at split
time), `pm_ext`; soft syndromes `ss_minabs`, `soft_syn`, `ss_v2c` (−Σ_c log Z_c from v2c messages); `bethe`
(belief form), `bethe_msg` (−log Z_Bethe from the messages); unsat trend (`unsat_min`, unsat − unsat right after
the split, slope it5 − it3). **S1 = bethe_msg + 2·pm_ch** (one fitted scalar); **S2** = clogit_3 = 0.641·pm_ch +
0.292·bethe_msg + 0.097·unsat_min; **S3** = clogit on 24 features. **GBT** (gradient-boosted trees) and **MLP**
(32-16) on features + within-stage relative features are **offline-only upper references** ("what the features
can still do"); they were not implemented in C++ and are not part of any decoder.

Offline: correct path lost at the first prune, lost / events (within-stage AUC) [PS `tables.md`]:

| score | 3.0 dB F16 bw16 | 3.0 dB F64 bw64 | 3.0 dB F128 bw64 | 3.0 dB F1024 bw64 | AUC F64, 3.0 / 3.5 / 4.0 dB |
|---|---|---|---|---|---|
| unsat_checks (baseline) | 677/2946 | 227/1046 | 266/616 | 98/117 | 0.719 / 0.697 / 0.673 |
| channel_llr | 1451 | 497 | 419 | 110 | 0.538 / 0.541 / 0.574 |
| pm_tot (plain SCL PM) | 1646 | 559 | 469 | 112 | 0.480 / 0.499 / 0.546 |
| pm_ch | 894 | 264 | 273 | 91 | 0.687 / 0.710 / 0.768 |
| ss_v2c (soft syndrome) | 504 | 159 | 208 | 83 | 0.787 / 0.751 / 0.715 |
| bethe_msg | 473 | 146 | 173 | 65 | 0.808 / 0.772 / 0.721 |
| **S1** bethe_msg + 2 pm_ch | 283 | 59 | 106 | 45 | 0.883 / 0.865 / 0.844 |
| S2 clogit_3 | 261 | 42 | 65 | 37 | 0.898 / 0.887 / 0.877 |
| S3 clogit (24 feat.) | 190 | 27 | 51 | 41 | 0.916 / 0.901 / 0.893 |
| GBT (offline only) | 151 | 23 | 52 | 35 | 0.933 / 0.913 / 0.921 |
| MLP (offline only) | 152 | 25 | 50 | 35 | 0.927 / 0.921 / 0.928 |
| genie | 0 | 0 | 0 | 0 | 1 |
| *qbeam* (Ye et al. Alg. 3) [QB] | 597 | 173 | 280 | 107 | 0.725 / 0.699 / 0.692ᵃ |
| *mean_abs* (mean \|LLR\| of unclamped VNs, last iteration) [QB] | 548 | 169 | 243 | 104 | 0.745 / 0.715 / 0.702ᵃ |

ᵃ [QB] `offline_new.json`: 3.0 / 3.5 dB on the same frames as [PS] (its unsat_checks / S1 counts reproduce [PS]
exactly); 4.0 dB from a new 12M-frame dump (the [PS] 4.0 dB dump has 6M frames), so the 4.0 dB AUC is not on the
same frames as the rows above (unsat_checks / S1 on the 12M dump: 0.684 / 0.848).

Same ordering at 3.5 / 4.0 dB (`tables.md`). Later prunes (real bw64 W0 64 run, 3.0 dB, 300k frames), lost /
events at first | later prunes: unsat_checks 106/506 | 104/304, S1 26 | 11, S2 16 | 11, S3 12 | 11, GBT 7 | 5,
MLP 7 | 7 [PS tables.md]. S1 cuts first-prune losses 227 → 59 (4×) and later-prune losses 104 → 11 (9×), so it
is applied at every prune.

FER [PS `tables.md`, `<task>/result.json`; baseline = [FPW]; all points 300–459 FE; ±11% at 95% per point]:

| config | 3.0 | 3.5 | 4.0 | 4.5 dB | = old-score W0 (3.0/3.5/4.0/4.5) | peak | effort 3.0 / 4.5 |
|---|---|---|---|---|---|---|---|
| old: unsat, bw64 W0 64 | 9.21e-4 | 1.37e-4 | 1.78e-5 | 1.93e-6 | 64 | 128 | 104 / 3.9 |
| old: unsat, bw64 W0 256 | 6.32e-4 | 8.70e-5 | 1.12e-5 | 1.35e-6 | 256 | 512 | 136 / 4.0 |
| old: unsat, bw64 W0 1024 | 4.25e-4 | 5.84e-5 | 8.22e-6 | 1.02e-6 | 1024 | 2048 | 205 / 4.0 |
| **S1 bw64 W0 64** | 4.89e-4 | 7.70e-5 | 1.12e-5 | 1.12e-6 | 498 / 463 / 259 / 433 | 128 | 104 / 3.9 |
| **S1 bw64 W0 128** | 4.44e-4 | 7.28e-5 | 9.43e-6 | 1.06e-6 | 807 / 565 / 398 / 540 | 256 | 114 / 3.9 |
| S2 bw64 W0 64 | 5.07e-4 | 6.34e-5 | 8.95e-6 | 1.20e-6 | 454 / 823 / 455 / 357 | 128 | 105 / 3.9 |
| S1 bw64 W0 64, first prune only (S1F) | 7.01e-4 | 9.44e-5 | – | – | 129 / 209 | 128 | 105 / – |
| genie first prune, bw64 W0 64 (G1) | 7.58e-4 | 9.80e-5 | 1.40e-5 | 1.54e-6 | 105 / 191 / 127 / 123 | 128 | 104 / 3.9 |
| genie first prune, bw64 W0 128 (G1) | 6.81e-4 | 8.52e-5 | 1.12e-5 | 1.33e-6 | 156 / 283 / 253 / 266 | 256 | 116 / 3.9 |
| **genie every prune, bw64 W0 64 (GA)** | 3.09e-4 | 4.87e-5 | 7.78e-6 | 1.09e-6 | ≥ 1024 (4.5: 466) | 128 | 104 / 3.9 |
| old: unsat, bw16 W0 16 | 2.18e-3 | 3.75e-4 | 5.18e-5 | 5.77e-6 | – | 32 | 62.8 / 3.85 |
| S1 bw16 W0 16 | 1.14e-3 | 1.68e-4 | 2.25e-5 | 2.14e-6 | (≤ 64) | 32 | 62 / 3.8 |
| S3 clogit-24 bw16 W0 16 | 1.06e-3 | 1.66e-4 | 2.08e-5 | 1.98e-6 | (≤ 64) | 32 | 61 / 3.8 |
| S1 bw16 W0 64 | 9.34e-4 | 1.14e-4 | 1.50e-5 | 1.73e-6 | ≤ 64 / 130 / 105 / 87 | 128 | 83 / 3.9 |
| OSD-4 (≈ ML) | 2.25e-4 | 2.86e-5 | 2.96e-6 | 3.58e-7 | | | |

("= old-score W0" = bw64 W0 of the unsat_checks decoder with the same FER, log-log interpolation, [PS].)
FE: S1 W0 128 432 / 447 / 319 / 300; S2 W0 64 407 / 403 / 314 / 301; GA 437 / 319 / 302 / 302 (`tables.md`).

Findings:
- S1 at W0 64 is 1.6–1.9× below the old score at the same W0 (= old score at W0 ≈ 260–500); S1 at W0 128 is within
  3–25% of the old W0 1024 (1.05 / 1.25 / 1.15 / 1.03×) at 1/8 of its peak (256 vs 2048) and 0.56 / 0.67 / 0.83 /
  0.97× its effort; S2 at W0 64 is within 8–19% (1.19 / 1.08 / 1.09 / 1.18×, within ~1σ at 3.5–4.0 dB) at 1/16 of
  the peak [HC ratios].
- bw16 W0 16 (peak 32) halves its FER with S1 (1.9 / 2.2 / 2.3 / 2.7×) and beats the old bw16 W0 64.
- PRUNED share of errors: S1 W0 128 0.42 / 0.36 / 0.25 / 0.10, old W0 1024 0.30 / 0.28 / 0.14 / 0.05, old W0 64
  0.74 / 0.72 / 0.60 / 0.43 (`pruned_share_of_errors`).
- Effort is unchanged by the score (trajectory identical until a prune; S1 / old at equal W0 differ ≤ 1.5%); the
  effort saving vs the old headline comes entirely from the smaller W0.
- Genie-bound argument: see §4.0 (GA W0 64 = 0.73–1.07× the old W0 1024; G1 < S1 at every prune; the residual
  is SURVIVED_NOT_FOUND = stop rule).
- Learned scores: S3 in the decoder (bw16 W0 16) is 0.93 / 0.99 / 0.92 / 0.93× S1 (within the ±11% noise).
  GBT/MLP reach ~2× fewer offline losses than S1 (F64 bw64, 3.0 dB: 23 / 25 vs 59), but the FER headroom is
  bounded by the genie: GA W0 64 / S2 W0 64 = 0.61 / 0.77 / 0.87 / 0.91 [HC] — worth at most ~0.05–0.1 dB.

Negatives (for the discussion):
- Plain SCL path metric (`pm_tot`): AUC 0.46–0.61 (0.48 at F64, 3.0 dB), worse than #unsat: the split VNs are the
  least reliable ones, L_j ≈ 0 after 5 iterations, so the PM is ≈ ln 2 per clamp. The channel-LLR version
  `pm_ch` is useful only in combination with the Bethe term.
- channel_llr: AUC 0.51–0.70; total_llr: AUC 0.29–0.40 (worse than chance); unsat trend features weak (`unsat_min` enters S2 with weight 0.097 only).
- Hard-decision dedup ("diversity": skip candidates whose hard decision equals a kept one): a no-op — candidates
  differ in their clamped bits, identical hard decisions never occur (`lost_dedup == lost` everywhere).
- S1 at the first prune only (S1F): 7.01e-4 / 9.44e-5 at 3.0 / 3.5 dB ≈ genie-first-only; later prunes must be scored.
- One-chunk look-ahead before the first prune: not run (costs the same peak/effort as doubling W0).

Caveats:
- **Scoring cost is not in the effort metric**: ≈ 1 BP-iteration-equivalent per candidate per prune (Bethe terms
  over all edges); ~+20% wall time at 3.0 dB in a bw16 W0 64 quick check [PS README]. The FER sweep's
  `wall_seconds` per frame of S1 W0 64 are 1.42 / 1.62 / 1.40 / 1.17× those of the old W0 64 tasks of job 593950
  [HC], but those are different jobs/nodes, not a controlled timing.
- **(TO BE INCLUDED in the paper — author's decision 2026-12-04): no timing results.** State instead that, in
  our simulation, computing the S1 score of one candidate has a complexity similar to one BP iteration (Bethe
  terms over all edges + clamp path metric), and that it is evaluated once per candidate per prune. Do not quote
  the wall-time ratios above in the paper.
- The weight 2 in S1 and all S2/S3 weights were fitted on dumps of this code at 3.0–4.0 dB (4.5 dB is outside
  the fitting range; the FER runs use fresh frames, so no train/test overlap in the FER numbers). CCSDS test with
  these weights unchanged: §4.4b [CS1] (holds on (128,64), partial on (256,128)).
- The four `RESULTS/prune_scores/dump_*.npz` files (197 + 491 + 893 + 161 MB ≈ 1.7 GB) must stay out of git.
- Figures: `RESULTS/prune_scores/recall_vs_fpw.png` (offline first-prune loss vs F per score — the figure for C1/C4),
  `fer_vs_fpw.png`, `fer_vs_ebn0.png`.

### 4.4a Named comparison: the quantum beam-search prune score [QB]

Question: does the path score of the quantum-LDPC beam-search decoder of Y. Ye, D. Wecker, N. Delfosse, "Beam
search decoder for quantum LDPC codes", arXiv:2512.07057 (v2, Sec. II and App. B Alg. 3, l. 22/27) work as our
prune score? Score per path = Σ over unclamped VNs j of |Σ_t Λ_j(t)| / iters, Λ_j(t) = posterior LLR of VN j after
iteration t of the path's current round (here: its 5-iteration chunk), iters = iterations actually run; higher =
keep. Only the prune score changes (split = max_unsat, output = min-D among frozen codewords, esD5K5, W 64; the
paper's own split rule and min-weight output are not adopted). **Classification: it is a "BP confidence /
convergence" score of the same family as unsat_checks, not an estimate of the branch posterior** (it sees neither
the clamped bits' channel evidence nor a free energy).

Lib channel-code-lib2 `feature/prune-score-qbeam` @b673d77 (local, not pushed; off `feature/prune-scores` @8c49aa0;
worktree `.claude/worktrees/prune-score-qbeam`), venv `.venv-qb`, option `prune_score = "qbeam"` (lib feature =
−score). Bit-identical to `.venv-psc` for the defaults, with the dump on, and for S1 (24k frames, 4 esD5K5 configs;
job 595275). All 12 FER points ≥ 300 FE (301–449), none capped [QB README].

Offline (first prune, lost / events; within-stage AUC) — rows *qbeam* and *mean_abs* added to the §4.4 table. At
3.0 dB W0 64 → W 64: unsat_checks 227/1046 (0.719), **qbeam 173 (0.725)**, mean_abs 169 (0.745), S1 59 (0.883).
AUC at W0 64, 3.0 / 3.5 / 4.0 dB: qbeam 0.725 / 0.699 / 0.692, unsat_checks 0.719 / 0.697 / 0.684, S1 0.883 / 0.865 /
0.848 [QB `offline_new.json`]. Later prunes (real W0 64 run, 3.0 dB), first | later: unsat 106/506 | 104/304, S1
26 | 11, mean_abs 69 | 98, **qbeam 80 | 108**. The number of unclamped VNs never differs between the candidates of a
prune, so the paper's sum and a mean rank identically (`sum_abs` = `mean_abs` everywhere).

FER, W 64, esD5K5 [QB `prune_qbeam.json`; unsat_checks = [FPW], S1 = [PS]; ratios [HC] ±1σ]:

| W0 | qbeam 3.0 / 3.5 / 4.0 / 4.5 dB (FE) | qbeam / unsat_checks | qbeam / S1 | effort 3.0 / 4.5 | peak |
|---|---|---|---|---|---|
| 64 | 8.66e-4 (427) / 1.39e-4 (422) / 1.92e-5 (314) / 1.94e-6 (303) | 0.94 / 1.01 / 1.08 / 1.01 (±0.06–0.09) | 1.77 / 1.80 / 1.72 / 1.73 (±0.12–0.14) | 104.6 / 3.92 | 128 |
| 128 | 7.50e-4 (441) / 1.25e-4 (414) / 1.42e-5 (322) / 1.59e-6 (305) | 1.07 / 1.09 / 1.01 / 1.05 (±0.07–0.09) | 1.69 / 1.72 / 1.50 / 1.51 (±0.11–0.12) | 115.5 / 3.94 | 256 |
| 1024 | 4.52e-4 (449) / 5.83e-5 (373) / 8.70e-6 (313) / 1.04e-6 (301) | 1.06 / 1.00 / 1.06 / 1.02 (±0.07–0.09) | (no S1 run at W0 1024) | 208.5 / 4.04 | 2048 |

- qbeam is within −6…+9% of unsat_checks at every W0 and SNR (inside ~1–2σ) and 1.5–1.8× worse than S1 at W0 64 / 128.
  P(correct path pruned) per frame at W0 64, 3.0 dB, first / later prune: unsat 4.1e-4 / 3.3e-4, S1 1.0e-4 / 1.3e-4,
  qbeam 2.9e-4 / 4.1e-4 [QB README] — slightly better than unsat at the first prune, worse at later prunes.
- Averaging the posterior over the chunk's iterations does not help: it is slightly worse than mean |LLR| at the last
  iteration (169 vs 173 first-prune losses at W0 64, 3.0 dB; 69 vs 80 at the real first prune).
- Paper use: cite it as the closest published prune rule; one sentence "the QEC beam-search score, transplanted, ranks
  like #unsat (AUC ≈ 0.7) because it measures BP confidence, not the branch posterior; S1 adds the clamped bits'
  channel evidence and the Bethe free energy" (the "because" is our interpretation, see §8 and the report §5).

### 4.4b Generality: S1 and early stop on CCSDS [CS1]

Decoder = best CCSDS beam row of [BS] (acu · max_unsat · all VNs, MSA 0.75 flooding, 5 it/round, T = 1000, warm
start, clamp 30, plain H), W 64, + esD5K5 (L_c = 4R·Eb/N0, R = 1/2). **S1 weights fixed from 5G (no refit).**
Configs: A = S1 W0 128, B = S1 W0 64, C = old unsat_checks W0 1024, D = old W0 128, E = old W0 256. Lib
`feature/prune-scores` @2b0c7a3 (+ docs 8c49aa0), `.venv-psc`; with tc1 options bit-identical to [BS] 0089 / 0102
(.venv-bsr). Target 300 FE, cap 1e10 never binding (all points 300–495 FE). Effort excludes the S1 feature cost.

FER (FE) · effort [CS1 `summary.json` → `beam`, re-checked against `result.json`]:

| CCSDS(128,64) | 3.0 | 3.5 | 4.0 | 4.5 | 5.0 dB | peak max |
|---|---|---|---|---|---|---|
| A: S1 W0 128 | 3.29e-3 (474) · 520 | 3.82e-4 (399) · 86.5 | 2.98e-5 (357) · 12.3 | 1.46e-6 (305) · 2.72 | 4.12e-8 (300) · 1.63 | 256 |
| B: S1 W0 64 | 3.43e-3 (363) · 492 | 4.66e-4 (391) · 89.5 | 3.21e-5 (363) · 11.7 | 1.62e-6 (307) · 2.67 | 4.67e-8 (300) · 1.62 | 128 |
| C: old W0 1024 | 3.74e-3 (409) · 813 | 4.92e-4 (430) · 159 | 3.54e-5 (358) · 21.3 | 1.70e-6 (305) · 3.37 | 4.48e-8 (301) · 1.65 | 2048 |
| D: old W0 128 | 7.59e-3 (413) · 598 | 1.20e-3 (414) · 109 | 1.09e-4 (447) · 15.1 | 7.08e-6 (315) · 2.95 | 2.54e-7 (300) · 1.64 | 256 |
| E: old W0 256 | 6.09e-3 (426) · 578 | 8.18e-4 (398) · 107 | 8.34e-5 (462) · 15.5 | 4.92e-6 (305) · 2.96 | 1.61e-7 (300) · 1.64 | 512 |
| aSCED-31 (constructed, ungated) | 2.34e-2 (486) | 4.45e-3 (446) | 6.61e-4 (439) | 6.02e-5 (385) | 4.05e-6 (310) | – |
| OSD-4 (near ML) | 1.43e-4 (301) | 1.13e-5 (300) | 5.79e-7 (300) | 2.74e-8 (300) | – (cancelled) | – |

| CCSDS(256,128) | 2.5 | 3.0 | 3.5 | 4.0 dB | peak max |
|---|---|---|---|---|---|
| A: S1 W0 128 | 1.57e-2 (356) · 2540 | 1.33e-3 (362) · 307 | 5.25e-5 (379) · 28.4 | 8.18e-7 (302) · 4.25 | 256 |
| B: S1 W0 64 | 1.68e-2 (356) · 2600 | 1.32e-3 (375) · 292 | 5.80e-5 (396) · 27.7 | 9.41e-7 (301) · 4.20 | 128 |
| C: old W0 1024 | 1.17e-2 (435) · 3090 | 9.82e-4 (425) · 431 | 3.35e-5 (351) · 38.9 | 4.58e-7 (302) · 4.74 | 2048 |
| D: old W0 128 | 2.06e-2 (365) · 3090 | 1.80e-3 (366) · 356 | 8.31e-5 (495) · 31.9 | 1.55e-6 (303) · 4.34 | 256 |
| E: old W0 256 | 1.75e-2 (371) · 2850 | 1.65e-3 (410) · 372 | 7.30e-5 (446) · 33.7 | 1.09e-6 (304) · 4.42 | 512 |
| aSCED-31 (TCOM, FER ungated) | 4.44e-2 (452) | 6.62e-3 (441) | 6.01e-4 (417) | 2.76e-5 (352) | – |
| aSCED-31 gated effort, BP-fail / 8-it gate | 105 / 205 | 25.5 / 64.5 | 6.47 / 16.4 | 3.01 / 4.46 | – |
| OSD-3 / OSD-4 (NOT ML here) | 2.00e-2 / 3.88e-3 | 3.80e-3 / 5.25e-4 | 6.89e-4 / – | 6.48e-5 / – | – |

Ratios (FER ±1σ, [effort ratio]) [CS1 README, re-derived from `summary.json`]:

| ratio | CCSDS(128,64) 3.0 / 3.5 / 4.0 / 4.5 / 5.0 dB | CCSDS(256,128) 2.5 / 3.0 / 3.5 / 4.0 dB |
|---|---|---|
| A / C (S1 W0 128 vs old W0 1024) | 0.88 / 0.78 / 0.84 / 0.86 / 0.92 (±0.05–0.08) [0.64 / 0.54 / 0.58 / 0.81 / 0.98] | **1.34 / 1.35 / 1.56 / 1.79** (±0.10–0.15) [0.82 / 0.71 / 0.73 / 0.90] |
| B / C (S1 W0 64 vs old W0 1024) | 0.92 / 0.95 / 0.91 / 0.95 / 1.04 | 1.44 / 1.34 / 1.73 / 2.05 |
| A / D (score only, W0 128) | 0.43 / 0.32 / 0.27 / 0.21 / 0.16 | 0.76 / 0.74 / 0.63 / 0.53 |
| A / aSCED-31 | 0.14 / 0.09 / 0.05 / 0.02 / 0.01 (constructed, ungated reference) | 0.35 / 0.20 / 0.09 / 0.03 |
| A effort / gated aSCED-31 effort, 8-it ; BP-fail gate | (no gated run for this code) | 12.4 / 4.8 / 1.7 / 0.95 ; 24 / 12 / 4.4 / 1.4 |
| A / OSD-4 | 23 / 34 / 51 / 53 (OSD-4 near ML) | 4.0 / 2.5 / – / – (OSD-4 not ML) |
| E / tc1 [BS] (esD5K5 vs first codeword, old W0 256) | 0.95 / 1.02 / 1.01 / 0.95 / – [1.48 / 1.97 / 1.88 / 1.25] | 1.10 / 1.06 / 1.11 / 0.99 [1.36 / 1.68 / 2.47 / 1.47] |

Findings:
- **(128,64): the 5G result reproduces.** S1 at W0 128 = 0.78–0.92× the old W0 1024 at 1/8 of its peak and 0.54–0.98× its
  effort; S1 at W0 64 = 0.91–1.04× (1/16 of the peak). But A is still 23–53× above OSD-4 (≈ ML), i.e. far from ML,
  and the only aSCED-31 reference for this code is a constructed, ungated ensemble — a weak baseline; "0.01–0.14×
  aSCED-31" must not be sold as a strong result.
- **(256,128): partial non-transfer.** S1 still helps at equal W0 (A/D 0.53–0.76), but A stays 1.34–1.79× above the old
  W0 1024 (B 1.34–2.05×) and the gap grows with SNR: a large first prune still buys something on the longer code.
  Against the gated TCOM aSCED-31, A has 0.03–0.35× its FER at 12.4 / 4.8 / 1.7 / 0.95× (8-it gate) and 24 / 12 / 4.4 /
  1.4× (BP-fail gate) its effort, i.e. it pays for the FER gain with more effort except at 4.0 dB under the 8-it gate.
  No ML reference exists: OSD-3 is worse than A from 3.0 dB and OSD-4 (2.5 / 3.0 dB only) has 1 ML-certain FE in 622.
- Nearly all CCSDS errors are PRUNED (share 0.87–1.00 over A–E and all SNRs; 1.00 for every (256,128) point), unlike 5G.
- **Early stop on CCSDS (paired replay vs tc1 on identical frames, `earlystop/`):** 0 frames lost in every config/SNR,
  0–15 rescued per point (36 of 4869 tc1 errors pooled = 0.7%; at most 7 of 79 at one point); the D ≤ 5 L_c accept fires on the first frozen codeword in 63–98% of tree frames
  on (128,64) but only 19–70% on (256,128) (D grows with n), so those frames run the full K = 5 rounds. FER E/tc1 =
  0.95–1.11 at 1.25–2.47× tc1 effort (FER runs). esD5K5 is harmless but useless on CCSDS; keep it for 5G.
- ~~Conjectures for the (256,128) shortfall (untested)~~ — tested in the follow-up below [CS1F]: the weights are not the
  cause; the later-prune ranking of S1 on the longer code is.
**Follow-up on CCSDS(256,128): why S1 W0 128 does not remove the large first prune [CS1F]** (§6 items 2a / 2b, done).
Same decoder as A–E; lib `feature/prune-score-qbeam` @b673d77, `.venv-qb` (bit-identical to `.venv-psc` for defaults /
S1 / dump). Dumps (seed 7373; 300k frames at 3.0 dB, 3M at 3.5 dB): unpruned to W0 1024 (exact first-prune replay for
every W0 ≤ 1024, as [PS]) and real runs dumping every prune (S1 W0 64 = B, S1 W0 128 = A, old W0 64). Dump-run FER
reproduce [CS1] (old W0 1024 1.00e-3 / 3.3e-5, S1 W0 128 1.36e-3 / 5.0e-5). Event = frame reaches the prune with the
consistent path active and the sent codeword not found; lost = consistent path not in the kept 64.

FER (FE) · effort, S1 at larger W0 [CS1F `fer_summary.json`, `<task>/result.json`; A, C copied from [CS1]]:

| CCSDS(256,128) | 2.5 | 3.0 | 3.5 | 4.0 dB | peak max |
|---|---|---|---|---|---|
| A: S1 W0 128 [CS1] | 1.57e-2 (356) · 2540 | 1.33e-3 (362) · 307 | 5.25e-5 (379) · 28.4 | 8.18e-7 (302) · 4.25 | 256 |
| F: S1 W0 256 | 1.45e-2 (349) · 2560 | 1.17e-3 (399) · 318 | 4.07e-5 (387) · 29.8 | 6.24e-7 (302) · 4.37 | 512 |
| G: S1 W0 1024 | 1.02e-2 (399) · 2960 | 8.52e-4 (412) · 422 | 2.56e-5 (337) · 38.6 | 3.59e-7 (300) · 4.73 | 2048 |
| C: old W0 1024 [CS1] | 1.17e-2 (435) · 3090 | 9.82e-4 (425) · 431 | 3.35e-5 (351) · 38.9 | 4.58e-7 (302) · 4.74 | 2048 |
| F / C [effort] | 1.24±0.09 [0.83] | 1.19±0.08 [0.74] | 1.21±0.09 [0.77] | 1.36±0.11 [0.92] | |
| G / C [effort] | 0.87±0.06 [0.96] | 0.87±0.06 [0.98] | 0.76±0.06 [0.99] | 0.78±0.06 [1.00] | |
| G / A | 0.65±0.05 | 0.64±0.05 | 0.49±0.04 | 0.44±0.04 | |

All points 300–412 FE, none capped. A genie row (H: consistent path kept at every prune, W0 128) gave **0 FE in 1.0e10
frames at 4.0 dB** (row 0012); the 2.5–3.5 dB genie rows (0009–0011) were cancelled after 2.6 days (no counters). **The
0-FE genie point is treated as a probable genie / accounting artifact and NOT used as a bound** (§8 caveats).

Offline, first prune, lost / events (within-stage AUC), 3.0 dB | 3.5 dB [CS1F README, `offline.json`]:

| score | F64 | F128 | F1024 |
|---|---|---|---|
| events | 1459 \| 856 | 1075 \| 556 | 411 \| 141 |
| unsat_checks (old) | 475 (0.64) \| 271 (0.65) | 590 (0.64) \| 280 (0.67) | 342 (0.65) \| 119 (0.63) |
| S1 | 101 (0.86) \| 54 (0.87) | 173 (0.88) \| 69 (0.90) | 185 (0.92) \| 65 (0.92) |
| S2 (5G weights) | 88 (0.87) \| 54 (0.88) | 163 (0.89) \| 66 (0.90) | 188 \| 64 |

Real runs, where the errors come from (exact replay of each run's own ranking):

| run | FE 3.0 / 3.5 dB | lost at first prune | lost at a later prune | later share | S1 AUC first \| later (3.0 ; 3.5 dB) |
|---|---|---|---|---|---|
| S1 W0 64 (B) | 440 / 171 | 95 / 48 | 345 / 123 | 78 / 72% | 0.86 \| 0.80 ; 0.87 \| 0.83 |
| S1 W0 128 (A) | 407 / 150 | 164 / 65 | 243 / 85 | 60 / 57% | 0.88 \| 0.79 ; 0.90 \| 0.81 |
| old W0 64 | 658 / 282 | 367 / 175 | 291 / 107 | 44 / 38% [HC] | (S1 on that trajectory 0.86 \| 0.88 ; 0.87 \| 0.90) |

Findings [CS1F]:
- **Not the weights.** Plain conditional logit is unstable on CCSDS256 (bethe_msg outliers; one fold sends its weight to
  ~0). The robust refit (within-stage centred, winsorized) gives pm_ch / bethe_msg = **2.06** (folds 1.94 / 2.17) vs
  **1.89** on 5G; S2 form ratio 2.54 (5G 2.20). The ratio scan bethe_msg + r·pm_ch is flat for r = 1.5–3 at the first
  prune; no refit or ratio is ≥ 15% below S1 (in-sample best ≤ 6% at the first prune, ≤ 8–9% at later prunes: 229 vs 249,
  82 vs 90; cross-fitted −5…+7%), so refit FER runs were not run.
- **Not candidate generation.** The consistent path is among the candidates at every first prune (0 absent, all F, both
  SNRs); every later absence follows a prune loss in the same frame; 100% of FE are oracle PRUNED.
- **The first prune is already fixed by S1**: at F128 S1 loses 173 per 300k frames vs 342 for the old score at F1024
  (3.0 dB; 69 vs 119 per 3M at 3.5 dB). W0 1024 works by letting frames find the codeword before any prune (frames facing
  the prune with the codeword not found 3.6e-3 at F128 vs 1.4e-3 at F1024, 3.0 dB).
- **The gap is a later-prune score problem**: on CCSDS256 frames pass many more prunes, 57–78% of S1's errors come from
  later prunes, and S1's later-prune AUC on its own trajectory drops to 0.79–0.83 (first 0.86–0.90; 0.88–0.90 on the old
  score's trajectory, so a later-prune check on the baseline trajectory, as on 5G, overstates S1 here). With W0 1024 S1
  is again below the old score (G/C 0.76–0.87) — the width S1 saves on this code is < 4× (F = W0 256 is still 1.19–1.36×).
- Paper wording: "S1 reduces the first-prune width needed; on the longer CCSDS code the residual loss is at the later
  prunes, where a branch score for long codes remains open" (§6).

- OSD tooling: `sweeps/osd/osd.cpp` gained an `OSD_W` compile define (64·W bits max; default 3 = 192, `-DOSD_W=4` for
  n = 256; binary `sweeps/osd/osd_w4`, build line in `sweeps/osd/osd_ccsds_array.sbatch`). CCSDS(128,64) OSD-4 at 5.0 dB
  was cancelled (9 FE in 5.05e9 frames; ~1800 core-h for 300 FE); partial counters in `osd/cancelled_ccsds128_osd4_snr5.0/`.

### 4.5 When to stop (early stop on channel discrepancy vs collecting more codewords)

Claim: with tc1 most errors at W 64 are "correct path still alive when the first (wrong) codeword froze";
collecting more codewords fixes them but is very expensive; accepting by discrepancy is nearly free.

Plain H, W 64, W0 256, acu · max_unsat [TC; BS for tc1; HC ratios]:

| Rule | 3.0 | 3.5 | 4.0 | 4.5 dB | Effort 3.0 / 3.5 / 4.0 / 4.5 |
|---|---|---|---|---|---|
| tc1 (first codeword) [BS 0021–24] | 1.33e-3 (419) | 2.72e-4 (451) | 4.23e-5 (401) | 6.23e-6 (307) | 18.1 / 7.63 / 4.70 / 3.65 |
| tc8 distinct [TC 0021–24] | 6.02e-4 (449) | 8.68e-5 (436) | 9.11e-6 (321) | 8.96e-7 (304) | 2799 / 1555 / 697 / 245 |
| esD5K5 [TC 0057–60] | 6.16e-4 (412) | 9.17e-5 (449) | 1.06e-5 (329) | 1.36e-6 (301) | 137 / 32.9 / 8.30 / 3.97 |
| tc8 / tc1 | 0.45±0.03 | 0.32±0.02 | 0.22±0.02 | 0.14±0.01 | ×154 / 204 / 148 / 67 |
| esD5K5 / tc8 | 1.02±0.07 | 1.06±0.07 | 1.16±0.09 | 1.52±0.12 | ×0.05 / 0.02 / 0.01 / 0.02 |
| esD5K5 / tc1 | 0.46±0.03 | 0.34±0.02 | 0.25±0.02 | 0.22±0.02 | ×7.6 / 4.3 / 1.8 / 1.1 |

- Oracle outcomes (tc1, W 64 plain H): SURVIVED_NOT_FOUND = 79–95% of FE (mostly "alive at convergence
  stop"), PRUNED 0–8%; tc8 converts them into PRUNED and ML_ERROR [TC README, BS 0021–24 outcome counts].
  At W 16 PRUNED is already 9–50% of tc1 errors, so tc > 1 gains less (tc8/tc1 = 0.37–0.67) [PAGE].
- Feature AUC for "first codeword is wrong" (400–489 wrong first selections per column) [ES]: D/L_c
  0.983–0.991, D/Σ|L| 0.984–0.993, effort to first freeze 0.974–0.983, round/depth/#active 0.916–0.960,
  posterior min/mean |LLR| 0.22–0.43 (weak), rounds_since_split 0.500 (always 1). Median D/L_c ≈ 3.3–3.7
  (correct) vs ≈ 9–10 (wrong). The Taipale–Pursley ML certificate never fires (~10 flips in the first codeword).
- Offline replay (exact): "K extra rounds" alone reaches the tc8 gain with K = 5 at 7.5–12× tc1 effort;
  adding the D test cuts this to 1.1–1.8× [ES rule table]. Lib run of D/L_c ≤ 5, K = 5 on 20k frames
  reproduced the replay exactly (28 FE, effort 84.7) [ES].
- Threshold 6 vs 5 (H_ext W 64): FER 1.04 / 1.01 / 1.02 / 1.18× at 0.62 / 0.54 / 0.69 / 0.94× effort [TC 0061–64 vs 0053–56].
- H_ext W 64 tc8 at 4.5 dB (job 593702_48, completed 2026-12-04): 8.87e-7 (300 FE), effort 574 [TC 0048]; esD5K5 /
  tc8 = 1.46±0.12 (esD6K5: 1.73±0.14) at 4.4 / 574 effort [TC 0056, 0064] — the same 4.5 dB shortfall as plain H (1.52×).
- Caveat: at 4.5 dB the fixed threshold accepts the first codeword almost always (effort 1.09× tc1) and
  leaves 1.52× on the table vs tc8 → an SNR-scaled / rate-aware threshold (or a test calibrated on
  D/Σ|L|) is open. On 5G it ran on plain H W 16/64 (FPW 0001–0040) and H_ext (TC). On CCSDS [CS1, §4.4b] it is
  FER-neutral vs tc1 (0.95–1.11×, 0 lost frames in the paired replay) at 1.25–2.47× tc1 effort: CCSDS errors are
  pruning errors, not stop errors.
- Figure: FER vs effort at fixed SNR (3.5 and 4.0 dB): tc1 → tc2 → tc4 → tc8 line + esD star per config
  ([TC] 0001–0064 + [BS] tc1); second panel: histograms of D/L_c for correct/wrong first codewords from
  `RESULTS/beam_earlystop/diag_*_K10.npz` (no plot exists yet).

### 4.6 Improvements: completion phase (EC) and complementarity with aSCED

EC = explore-then-complete (Ziv's architecture): 32-iteration initial BP; if not converged (or converged
after > 8 iterations: the "gate"), R = 8 unpruned split rounds (2^8 leaves, 5 BP it per round, max_unsat
split), then each leaf is completed by BP-guided hard decimation (settle 10 it, geometric step sizes
2, 3, 4.5, …, normal VNs only, degree-normalised ranking |L_ch + E/d^0.5|, 5 BP it per step), ML selection
among all codewords (min D), up to 2 doubling retries. I.e. **no pruning; decimation replaces the
remaining search** [SUM §3, `sweeps/generate_ecgate_manifest.py` BASE dict = ecsplit rows 7–9].

- EC vs headline beam (5G): S1 W0 128 / EC = 1.41 / 1.67 / 1.67 (±0.10–0.14) at 3.5–4.5 dB, EC using 19.2 / 17.9 /
  7.1× the beam's average effort [HC: PS 0006–08 vs ECS 0007–09]; old W0 1024 beam / EC = 1.13 / 1.45 / 1.62 at
  12.8 / 14.8 / 7.0× [HC: FPW 0018–20]. CCSDS (W 64 W0 256, tc1 only): beam / EC R8 + gate
  = 2.4 / 3.0 / 3.3 / 4.7 ((256,128), 2.5–4.0 dB) and 2.9 / 3.2 / 5.2 / 8.9 ((128,64), 3.0–4.5 dB) at
  0.07–0.46× EC's effort; beam / aSCED-31 = 0.36 / 0.24 / 0.12 and 0.27 / 0.18 / 0.13 / 0.09 [BS 0089–0104,
  EC/aSCED values from SUM §2b; ratios re-checked]. (128,64) beam is still ~49× / 80× above ML at 3.0 / 3.5 dB
  (ML from TikZ, 50 FE). Note: on CCSDS **all** beam errors are PRUNED (oracle), unlike 5G (mostly SNF).
  With S1 W0 128 + esD5K5 [CS1, §4.4b] the (128,64) beam is 23 / 34 / 51 / 53× OSD-4 (near ML) at 3.0–4.5 dB; EC was
  not re-compared with the S1 beam.
- EC error budget (best EC, 300 FE/pt): ML errors 45 / 51 / 49% of FE at 3.5 / 4.0 / 4.5 dB; wrong
  decimation clamp on the correct leaf 48 / 30 / 12%; initial BP converged wrong and accepted 7 / 19 / 38% [REL];
  the same split from the [ECG README] oracle counts of the reference rows: 160 / 25 / 150 (336 FE), 91 / 60 / 156
  (308), 37 / 116 / 149 (302) (+1 / 1 / 0 other). **EC is close to ML-limited**: its ML-error rate alone
  (FER × ML share = 2.3e-5 / 2.9e-6 / 3.1e-7) is 0.81 / 0.97 / 0.87× OSD-4 [HC], i.e. its 1.8–1.9× distance to
  OSD-4 is the non-ML half of its errors, and the class the gate can address (accepted wrong initial
  codeword) is a sizeable part of it only at 4.5 dB.
- Gate improvement predicted offline (TODO 3 Check B): "iters > 8 OR Dnorm > 6" → 0.96 / 0.89 / 0.75× FER
  at 1.22 / 1.20 / 1.14× effort; "Dnorm > 5.5" alone → 0.98 / 0.94 / 0.89× at 1.14 / 1.03 / 0.84× [REL]; FER test below.
- Complementarity **EC vs aSCED-48** (shared noise, cross-test, 4.0 / 4.5 dB): EC (settle + geometric, R6)
  decodes 306/383 (80%) and 285/353 (81%) of aSCED-48's failures; aSCED-48 decodes 75/78 and 125/126 of EC's
  "initial BP converged wrong" frames [CT `decode_ec_s10_geo_f2_g1.5/summary.json`, `decode/summary.json`].
  Fallback aSCED-48 → EC R8 (EC only if aSCED-48 finds no codeword): 7.27e-4 (407) / 8.22e-5 (487) /
  6.55e-6 (355) / 6.43e-7 (315) [FB pooled seeds, HC] = 0.19 / 0.18 / 0.15 / 0.21× aSCED-48 at ≈ 930 / 866 / 853 /
  849 it/frame [SUM §2].
- ~~Complementarity beam vs aSCED: NOT done.~~ Done 2026-12-07 [BAX], see below.

**EC with S1-ranked exploration pruning [ECPS]** (§6 item: "S1 inside EC"). Where EC ranks: nowhere — the reference EC
never prunes during exploration (every path splits each round; all 2^8 = 256 leaves at R8 are completed; output = min-D
codeword among all found, already ML among the found ones), so `prune_score` played no role in EC. New lib option
`ec_explore_width` W_e (channel-code-lib2 `feature/ec-prune-score` @d19b0b0, local, not pushed; venv `.venv-ecps`; off
`feature/prune-score-qbeam` @b673d77): each exploration round with > W_e paths keeps the W_e best (by `prune_score`, S1, or
`score_policy` without it) after its BP chunk and before its split; ≤ 2·W_e leaves are completed. Bit-identical to b673d77
at defaults (job 595434: best EC at 3.0 / 3.5 / 4.0 dB × 8000 frames + S1 beam 8000 frames: codewords, converged flag,
oracle outcome, per-frame effort and latency; W_e = 128 at R8 identical to unpruned). FER job 595437, 301–457 FE per point,
cap never binding. Base = best EC (ECS 0007–0009 config; 3.0 dB reference = new row 0001). Variants: R10_W128_S1 (R10,
explore pruned to 128 by S1 in rounds 9–10 → 256 leaves, same leaf budget, two levels deeper), R8_W32_S1 (→ 64 leaves),
R8_W32_acu (same, ranked by `unsat_checks`).

| variant | Eb/N0 | FER (FE) | × ref EC | × OSD-4 | effort (× ref) | latency | decim-wrong / init-BP-wrong / ML / pruned (+other) |
|---|---|---|---|---|---|---|---|
| ref EC R8 unpruned | 3.0 | 3.96e-4 (457) | 1 | 1.76±0.13 | 1669 | 16.85 | 251 / 6 / 196 / 0 (+4) |
| ref EC R8 unpruned | 3.5 | 5.18e-5 (336) | 1 | 1.81±0.14 | 557 | 8.39 | 160 / 25 / 150 / 0 (+1) |
| ref EC R8 unpruned | 4.0 | 5.65e-6 (308) | 1 | 1.91±0.15 | 140 | 4.90 | 91 / 60 / 156 / 0 (+1) |
| ref EC R8 unpruned | 4.5 | 6.31e-7 (302) | 1 | 1.76±0.14 | 28.1 | 3.64 | 37 / 116 / 149 / 0 |
| R10_W128_S1 | 3.0 | 3.36e-4 (425) | 0.85±0.06 | 1.50±0.11 | 1938 (1.16) | 17.86 | 81 / 3 / 272 / 68 (+1) |
| R10_W128_S1 | 3.5 | 4.01e-5 (382) | 0.77±0.06 | 1.40±0.11 | 649 (1.16) | 8.75 | 53 / 29 / 217 / 80 (+3) |
| R10_W128_S1 | 4.0 | 4.62e-6 (310) | 0.82±0.07 | 1.56±0.13 | 162 (1.16) | 4.99 | 19 / 68 / 186 / 37 |
| R10_W128_S1 | 4.5 | 6.51e-7 (303) | 1.03±0.08 | 1.82±0.15 | 32.2 (1.15) | 3.66 | 7 / 145 / 143 / 8 |
| R8_W32_S1 | 3.0 | 7.00e-4 (396) | 1.77±0.12 | 3.12±0.24 | 491 (0.29) | 16.91 | 95 / 2 / 127 / 171 (+1) |
| R8_W32_S1 | 3.5 | 7.84e-5 (457) | 1.52±0.11 | 2.75±0.20 | 163 (0.29) | 8.38 | 62 / 14 / 130 / 249 (+2) |
| R8_W32_S1 | 4.0 | 1.03e-5 (326) | 1.83±0.15 | 3.50±0.28 | 42.0 (0.30) | 4.90 | 56 / 39 / 95 / 135 (+1) |
| R8_W32_S1 | 4.5 | 1.06e-6 (302) | 1.67±0.14 | 2.95±0.24 | 10.2 (0.36) | 3.64 | 40 / 75 / 104 / 83 |
| R8_W32_acu | 3.0 | 1.26e-3 (424) | 3.19±0.21 | 5.61±0.42 | 465 (0.28) | 16.83 | 37 / 1 / 63 / 323 |
| R8_W32_acu | 3.5 | 1.95e-4 (434) | 3.76±0.27 | 6.82±0.51 | 154 (0.28) | 8.39 | 23 / 6 / 47 / 356 (+2) |
| R8_W32_acu | 4.0 | 2.33e-5 (305) | 4.12±0.33 | 7.87±0.64 | 39.6 (0.28) | 4.90 | 22 / 17 / 31 / 235 |
| R8_W32_acu | 4.5 | 2.59e-6 (301) | 4.11±0.34 | 7.25±0.59 | 9.6 (0.34) | 3.64 | 17 / 31 / 43 / 210 |

[ECPS README; FER / FE / effort / latency re-checked in the 13 `result.json` + [ECS] 0007–0009.] EC latency is
actual-iteration counting (§5), not comparable with the beam's full-chunk latency.
- **Deeper exploration at the same leaf budget (R10 keep 128, S1)**: 0.85 / 0.77 / 0.82 / 1.03× the reference EC at
  1.15–1.16× effort; EC moves from 1.8–1.9× to 1.40–1.56× OSD-4 at 3.0–4.0 dB; no gain at 4.5 dB (residual = accepted wrong
  initial-BP codewords, the gate class, plus ML errors). It removes most wrong-decimation errors (251 → 81, 160 → 53,
  91 → 19, 37 → 7) at the price of some pruned-consistent-leaf errors.
- **Smaller exploration (R8 keep 32, S1)**: 0.29–0.36× effort (−64…−71%) but 1.5–1.8× FER (pruned-consistent-leaf errors
  83–249): pruning does not buy EC's effort for free.
- **S1 vs unsat_checks inside EC (keep 32)**: S1 / acu FER = 0.56 / 0.40 / 0.44 / 0.41 at equal effort (pruned errors
  2.0–2.5× fewer): S1 is also the better exploration ranking in EC.
- **Framing for the paper: the beam is the efficient decoder, EC the "spend more to approach ML" variant** [HC, beam =
  PS 0005–0008 S1 W 64 W0 128 esD5K5]. Beam / best EC (R10 keep 128) = 1.32±0.09 / 1.81±0.13 / 2.04±0.16 / 1.62±0.13 at
  3.0–4.5 dB (beam / ref EC 1.12 / 1.41 / 1.67 / 1.67), while EC costs 17.0 / 22.3 / 20.7 / 8.2× (R10) and 14.7 / 19.2 /
  17.9 / 7.1× (ref) the beam's BP iterations (1938 or 1669 vs 114 at 3.0 dB; 32.2 or 28.1 vs 3.94 at 4.5 dB). EC keep 32 is
  **dominated by the beam on both axes**: beam / EC-keep-32 FER = 0.64±0.04 / 0.93±0.06 / 0.91±0.07 / 1.00±0.08 at 0.23 /
  0.18 / 0.19 / 0.39× its effort.

**Complementarity beam vs aSCED-48 on identical noise [BAX]** (§6 item 1, done). Beam = headline S1 W 64 W0 128 esD5K5
(PS 0005–0008 config, lib b673d77, `.venv-qb`); aSCED-48 = the §3 reference ensemble (fixed_sequential, mpg 16, tc 6),
captured exactly as `sweeps/cross_decoders.build_asced_spec`. Same H, puncturing, LLRs (random codewords). **Gate: aSCED-48
runs behind a BP-5 gate** (the beam's root chunk = 5 NMSA iterations: aSCED-48 decodes every split frame, every frame
whose BP-5 word is wrong, and a 1e-3 sanity sample of the rest: 0 wrong of 624 / 5817 / 57526 / 710362 sampled) — a
**weaker gate than the BP-32 gate of the [GATED] references**. OSD-4 on every frame where either decoder errs; ML-certain
= the beam, aSCED-48 or OSD-4 finds a valid word more likely than the one sent. Stop: every combination ≥ its error target
(≥ 320 union errors per SNR), no frame cap. Jobs 595450 (FER, 8 tasks), 595458 (validation); 4 / 11 / 41 / 285 core-h.
Validation: aSCED-48 in `.venv-qb` reproduces the earlier cross-test dumps bit for bit (3159/3159 at 4.0 dB, 2598/2598 at
4.5 dB); beam FER 4.34e-4 / 7.23e-5 / 9.75e-6 / 1.12e-6 vs [PS] 4.44e-4 / 7.28e-5 / 9.43e-6 / 1.06e-6, aSCED-48
3.75e-3 / 4.95e-4 / 4.49e-5 / 2.89e-6 vs pooled 3.74e-3 / 4.67e-4 / 4.33e-5 / 2.99e-6 (all within 1.4σ).

Overlap (counts) [BAX `tables.md`, `summary.json`; shares HC]:

| Eb/N0 | frames | beam FE | aSCED-48 FE | both | beam-only | aSCED-only | aSCED-48 fixes / beam errors | beam fixes / aSCED errors | both: ML-certain |
|---|---|---|---|---|---|---|---|---|---|
| 3.0 | 1.0e6 | 434 | 3746 | 336 | 98 | 3410 | 23% | 91% | 169 (50%) |
| 3.5 | 7.4e6 | 535 | 3661 | 312 | 223 | 3349 | 42% | 91% | 189 (61%) |
| 4.0 | 6.4e7 | 624 | 2876 | 299 | 325 | 2577 | 52% | 90% | 195 (65%) |
| 4.5 | 7.302e8 | 820 | 2110 | 287 | 533 | 1823 | 65% | 86% | 231 (80%) |

Beam-only errors are mostly SURVIVED_NOT_FOUND / PRUNED (beam oracle, 3.0 → 4.5 dB: SNF 45 / 121 / 218 / 457, PRUNED
46 / 96 / 103 / 72, ML 7 / 6 / 4 / 4); aSCED-only errors are 95–98% "no codeword" ([BAX README]).

Combinations, FER (FE) · effort (BP it/frame; S1 scoring not added) [BAX; ratios ±1σ, HC]:

| Eb/N0 | beam | aSCED-48 (BP-5 gated) | union / ML-select | triggered union (aSCED-48 if beam > 200 it) | fallback aSCED → beam | OSD-4 | union / beam | trig. / beam [effort] | union / OSD-4 |
|---|---|---|---|---|---|---|---|---|---|
| 3.0 | 4.34e-4 (434) · 116 | 3.75e-3 (3746) · 238 | 3.48e-4 (348) · 350 | 3.51e-4 (351) · 195 | 4.21e-4 (421) · 255 | 2.25e-4 (301) | 0.80±0.06 | 0.81±0.06 [1.68] | 1.55±0.12 |
| 3.5 | 7.23e-5 (535) · 29.1 | 4.95e-4 (3662) · 122 | 4.39e-5 (325) · 147 | 4.55e-5 (337) · 48.9 | 5.38e-5 (398) · 124 | 2.85e-5 (300) | 0.61±0.04 | 0.63±0.04 [1.68] | 1.54±0.12 |
| 4.0 | 9.75e-6 (624) · 7.85 | 4.50e-5 (2877) · 52.8 | 5.00e-6 (320) · 56.8 | 5.53e-6 (354) · 11.1 | 5.88e-6 (376) · 52.9 | 2.96e-6 (300) | 0.51±0.04 | 0.57±0.04 [1.41] | 1.69±0.14 |
| 4.5 | 1.12e-6 (820) · 3.94 | 2.90e-6 (2116) · 19.3 | 4.38e-7 (320) · 19.8 | 6.44e-7 (470) · 4.27 | 5.23e-7 (382) · 19.3 | 3.58e-7 (300) | 0.39±0.03 | 0.57±0.03 [1.08] | 1.22±0.10 |

- **The two decoders fail on different frames, increasingly so with SNR**; the shared errors are mostly ML (the
  ML-certain FER over all frames, 3.53e-7 at 4.5 dB, matches the OSD-4 ML lower bound 3.47e-7). The union's errors are
  52 / 62 / 67 / 81% ML-certain.
- **Union / ML-select** = 0.80 / 0.61 / 0.51 / 0.39× the beam (1.55 / 1.54 / 1.69 / 1.22× OSD-4) at 3.0 / 5.1 / 7.2 / 5.0×
  the beam's effort [HC] (the effort is dominated by aSCED-48 on the ~3% split frames).
- **Fallback beam → aSCED-48 = the beam** (the esD5K5 beam returns a codeword on every frame, `frac_beam_no_codeword` = 0),
  so a "no codeword" trigger never fires. Fallback aSCED-48 → beam = 0.97 / 0.74 / 0.60 / 0.47× the beam at aSCED's
  effort.
- **Effort-triggered union** (aSCED-48 only on split frames where the beam spent > 200 BP it; 11% / 3.0% / 0.51% / 0.053%
  of frames): 0.81 / 0.63 / 0.57 / 0.57× the beam at 1.68 / 1.68 / 1.41 / 1.08× its effort (+8% at 4.5 dB, +41% at 4.0 dB).
  **X = 200 was picked post hoc on the same frames — needs confirmation on independent frames** (§6). X = 50 gives
  6.37e-7 (465) at 4.5 dB; X ≥ 1000 loses most of the gain (9.09e-7 (664)).
- Against EC (different frames; [HC] with [ECPS]): union / best EC (R10 keep 128) = 1.04 / 1.10 / 1.08 / 0.67 at 0.18 /
  0.23 / 0.35 / 0.62× EC's effort; triggered union / best EC = 1.04 / 1.14 / 1.20 / 0.99 at 0.07–0.13× EC's effort. I.e.
  beam + aSCED-48 reaches the best EC FER (and beats it at 4.5 dB) at a fraction of EC's BP iterations.
- Union semantics are gated: frames where BP-5 converged to a wrong word stay wrong (0 / 2 / 5 / 18 frames; ungated
  aSCED-48 would fix 0 / 1 / 1 / 6). With the BP-32 gate of [GATED] (36.8 / 11.4 / 5.14 / 3.64 it/frame for aSCED-48)
  the union and aSCED-first efforts would be lower — not run (§6).
- aSCED-48 effort here = `decode_batch` clipped (emulated-stopping) ensemble effort, ≈ 520–585 per split frame
  (465–520 ungated-equivalent), i.e. the [GATED] `ens.decoding_effort` quantity, NOT the physical 849–875 of §3.

**EC gate FER test** [ECG] (secondary point; modest effect). Lib channel-code-lib2 `feature/ec-initial-gate-or`
@04f3137 (local, not pushed) = `feature/reliability-diag` @75dd2c4 + `ec_initial_gate2` / `ec_initial_gate2_threshold`:
explore the converged initial BP codeword iff stat1 > thr1 **OR** stat2 > thr2 (`""`/`"none"` = off); bit-identical
to 75dd2c4 at defaults and with gate2 = none, nd5.5 bit-identical to the old build, gi8_or_nd6 explores exactly
the predicted frames (decode_batch equivalence, 20k frames at 2.5 dB + 100k at 3.5 dB). Statistic
`norm_discrepancy` = D·n / Σ|L_ch,i| (n = 154). venv `.venv-ecg`, job 594152, 300–354 FE per point; reference =
best EC [ECS 0007–0009] (gate: iterations > 8).

| gate | 3.5 dB FER (FE) · eff | 4.0 dB | 4.5 dB | FER × ref (offline pred.) | effort × ref | × OSD-4 |
|---|---|---|---|---|---|---|
| ref: it > 8 | 5.18e-5 (336) · 557 | 5.65e-6 (308) · 140 | 6.31e-7 (302) · 28.1 | 1 | 1 | 1.81 / 1.91 / 1.76 |
| nd > 5.5 | 5.51e-5 (354) · 633 | 5.54e-6 (304) · 143 | 6.36e-7 (301) · 23.7 | 1.06 / 0.98 / 1.01 (0.98 / 0.94 / 0.89) | 1.14 / 1.02 / 0.84 | 1.93 / 1.87 / 1.78 |
| it > 8 OR nd > 6 | 4.87e-5 (316) · 679 | 4.99e-6 (304) · 168 | 6.32e-7 (300) · 32.0 | 0.94 / 0.88 / 1.00 (0.96 / 0.89 / 0.75) | 1.22 / 1.20 / 1.14 | 1.70 / 1.69 / 1.77 |

(±0.07–0.08 on each FER ratio; FER/FE/effort re-checked in the six `result.json`.) Oracle error classes, wrong
decimation clamp / initial BP converged wrong and accepted / ML (+ other):

| Eb/N0 | ref | nd5.5 | it8 OR nd6 |
|---|---|---|---|
| 3.5 | 160 / 25 / 150 (+1) | 163 / 9 / 177 (+5) | 141 / 9 / 162 (+4) |
| 4.0 | 91 / 60 / 156 (+1) | 103 / 47 / 149 (+5) | 112 / 20 / 169 (+3) |
| 4.5 | 37 / 116 / 149 | 43 / 104 / 153 (+1) | 39 / 68 / 192 (+1) |

- Effort and explored fraction match the offline prediction exactly (1.14 / 1.02 / 0.84 and 1.22 / 1.20 / 1.14).
- nd5.5 alone is FER-neutral (all within 1σ) at 1.14 / 1.02 / 0.84× effort: a cheaper gate at high SNR, no FER gain.
- it8 OR nd6 removes the targeted class as predicted (accepted wrong initial codewords 116 → 68 at 4.5 dB, 60 → 20
  at 4.0 dB; non-ML error rate 0.83 / 0.80 / 0.71×) and matches the prediction at 3.5 / 4.0 dB (0.94 / 0.88 vs
  0.96 / 0.89). At 4.5 dB the FER stays 1.00× because of an ML-error excess (192 vs 149 ref / 153 nd5.5; 125 of
  the 192 are ML-type wrong initial codewords that the gate cannot affect, ≈ +2.4σ channel noise). With the ML
  rate pooled over the three runs per SNR: 0.91 / 0.90 / 0.86× [ECG README]. Resolving 0.75 vs 0.9 at 4.5 dB needs
  ~1000 FE (open item).
- Net: best EC stays ~1.7–1.9× OSD-4. For the paper at most one sentence ("a discrepancy test on the initial BP
  codeword removes 40–70% of the accepted-wrong errors at +14–22% effort; the FER effect is ≤ 10–15% because EC
  is close to ML-limited").


---

## 5. Complexity

Effort (BP iterations per frame, average) at 3.0 / 3.5 / 4.0 / 4.5 dB:

| Decoder | Effort | Latency (avg, BP it) | Peak parallel BP paths |
|---|---|---|---|
| Plain BP-32 | 6.21 / 4.82 / 4.01 / 3.48 | = effort | 1 |
| **Headline beam: S1, W 64, W0 128, esD5K5** [PS 0005–08] | 114 / 29.1 / 7.84 / 3.94 (+ S1 scoring ≈ 1 BP-it-equiv. per candidate per prune, not counted) | 10.3 / 6.95 / 5.62 / 5.17 (full-chunk counting) | 256 (= 2·W0) on 1.2e-2…1.8e-5 of frames; then 128 |
| S2, W 64, W0 64, esD5K5 [PS 0017–20] | 105 / 27.1 / 7.63 / 3.92 (+ scoring, not counted) | 10.3 / 6.96 / 5.62 / 5.17 | 128 |
| Old best beam: unsat_checks, W 64, W0 1024, esD5K5 [FPW 0017–20] | 205 / 43.6 / 9.44 / 4.04 | 10.3 / 6.96 / 5.62 / 5.17 (full-chunk counting) | 2048 (= 2·W0) on 2.3e-3…1.6e-6 of frames; then 128 |
| Beam W 64, W0 256, esD5K5 [TC 0057–60] | 137 / 32.9 / 8.30 / 3.97 | 10.3 / 6.96 / 5.62 / 5.17 | 512 |
| aSCED-48 ungated [REF] — **not used for effort comparisons** | 875 / 859 / 853 / 849 | ≈ 39 / 38 / 37 / 36 | 16 (fixed_sequential, groups of mpg = 16) |
| aSCED-48, BP-fail gate [GATED] (= `mean_bp_iters + ens_effort_bpfail / frames`) | 36.8 / 11.4 / 5.14 / 3.64 | – | – |
| aSCED-48, 8-it gate [GATED] (= `gated_cost`) | 160 / 56.5 / 16.9 / 5.87 | – | – |
| EC best [ECS 0007–09; 3.0 dB = ECPS 0001] | 1669 / 557 / 140 / 28.1 | 16.9 / 8.4 / 4.9 / 3.6 (actual-iteration counting) | 2^8 = 256 leaves (retries more) |
| EC R10, explore keep 128 by S1 [ECPS 0002–05] | 1938 / 649 / 162 / 32.2 (+ S1 scoring, not counted) | 17.9 / 8.75 / 4.99 / 3.66 (actual) | 256 leaves (exploration ≤ 256 paths) |
| EC R8, explore keep 32 by S1 [ECPS 0006–09] | 491 / 163 / 42.0 / 10.2 | 16.9 / 8.38 / 4.90 / 3.64 (actual) | 64 leaves |
| aSCED-48 behind BP-5 gate [BAX] | 238 / 122 / 52.8 / 19.3 | – | 16 |
| Union beam + aSCED-48 (BP-5 gated), ML-select [BAX] | 350 / 147 / 56.8 / 19.8 | – (both decoders in sequence) | 256 (beam) |
| Effort-triggered union (aSCED-48 if beam > 200 it) [BAX] | 195 / 48.9 / 11.1 / 4.27 | – | 256 (beam) |

- Fair-effort argument: the beam (and EC) have a plain-BP first stage; ungated aSCED-48 runs its ensemble on
  every frame, so **compare only with the measured gated aSCED-48 efforts** (never the ungated 849–875).
  Headline beam (S1 W0 128) = 3.09 / 2.55 / 1.53 / 1.08× the BP-fail-gated and 0.71 / 0.51 / 0.47 / 0.67× the
  8-it-gated aSCED-48 [HC]; S2 W0 64: 2.85 / 2.38 / 1.48 / 1.08× and 0.65 / 0.48 / 0.45 / 0.67×; old W0 1024 beam:
  5.6 / 3.8 / 1.8 / 1.1× and 1.28 / 0.77 / 0.56 / 0.69×; W0 256 beam: 3.7 / 2.9 / 1.6 / 1.1× and
  0.86 / 0.58 / 0.49 / 0.68× [PAGE, re-checked]. The S1 scoring cost (not in these numbers) would add at most
  ~20% to the beam's effort in rounds that prune (one equivalent iteration per 5-iteration chunk per candidate)
  [estimate].
- Per BP-failed frame the beam is far more expensive than aSCED-48: (beam effort − BP effort) / BP failure
  rate ≈ 5300 / 5600 / 5000 / 3900 extra iterations for S1 W0 128, 4900 / 5100 / 4700 / 3900 for S2 W0 64,
  9800 / 8900 / 7100 / 5100 for the old W0 1024 (estimate, [HC] with `mean_bp_iters`, `bp_fer_est` of [GATED]) vs
  ≈ 1360–1390 iterations per gated frame (1460–1510 per BP-failed frame) for the aSCED-48 ensemble (measured
  `mean_ens_effort_given_gate`, `ens_effort_bpfail / bp_fail`). The beam is cheap on average only because it is
  BP on almost every frame. Say this explicitly.
- **EC vs beam effort [ECPS, HC]**: the best EC costs 8–22× the headline beam's BP iterations (R10 keep 128: 17.0 / 22.3 /
  20.7 / 8.2×; ref EC: 14.7 / 19.2 / 17.9 / 7.1×) for 1.3–2.0× lower FER (beam / R10 EC 1.32 / 1.81 / 2.04 / 1.62). EC keep 32
  (2.6–5.6× the beam's effort) has an equal or higher FER than the beam: dominated.
- **Union effort [BAX]**: union = 3.0 / 5.1 / 7.2 / 5.0× the beam's effort (aSCED-48 on the 3% split frames, ≈ 520–585 it
  each, dominates); the effort-triggered union = 1.68 / 1.68 / 1.41 / 1.08×. Both would drop with the BP-32 gate of
  [GATED] (not run); S1 scoring cost not added. Against EC the union costs 0.18–0.62× and the triggered union 0.07–0.13×
  the R10 EC's iterations at 0.67–1.20× its FER (different frames).
- Gated-aSCED caveats: FER of the gated runs was not measured to 200 FE (each run stops after 5024 gated
  frames); under the 8-it gate BP converged to a wrong codeword in 2 / 0 / 1 / 3 frames (rate 1.1e-6 at
  4.5 dB vs aSCED-48 FER 3.0e-6) — the "FER ≈ ungated" assumption is weakest at 4.5 dB [PAGE "How effort is counted"].
- Latency definitions differ and must be stated: beam latency = Σ_rounds (full chunk c) = number of rounds × 5
  (+ root chunk), counted even when every path converged early inside the chunk; EC latency = Σ_stages (actual max
  #iterations of any path in that stage) (`average_beam_search_latency` in both, different code paths; §2).
- Worst case: latency budget 1000 iterations (200 rounds); frames that find no codeword run to it. The
  latency *distribution* (p99, max) is not recorded — TODO if the paper claims latency.
- Memory/hardware: the first-prune round of the headline (W0 = 128) runs 256 BP decoders (S2 W0 64: 128),
  vs 2048 for the old W0 = 1024 decoder; average #active paths per round 10.2 / 3.2 / 1.4 / 1.06 (W0 128).

---

## 6. Open items before submission

Done since the first version of this handoff: small-W0 pruning (prune-score study, §4.4), the EC gate sweep (§4.6),
the quantum beam-search score as a named comparison (§4.4a), prune score / W0 / early stop on CCSDS (§4.4b), and
(2026-12-07) the CCSDS256 follow-up [CS1F], S1 inside EC [ECPS] and the beam vs aSCED-48 complementarity test [BAX].

1. ~~**Complementarity beam vs aSCED**~~ — **done** [BAX, §4.6]: complementary (aSCED-48 fixes 23–65% of beam errors,
   beam fixes 86–91% of aSCED-48's); union 0.39–0.80× beam FER. Follow-ups: items 1a–1b.
   1a. **Confirm the effort-triggered union threshold on independent frames** (X = 200 BP it, fixed in advance) at
   4.0 / 4.5 dB, ≥ 300 FE; it was picked post hoc on the [BAX] frames.
   1b. **Union with the BP-32 gate** (aSCED-48 behind the [GATED] 32-it BP stage instead of BP-5) to get the union /
   triggered-union effort with the same gate as the gated references.
2. **CCSDS(256,128) follow-ups** (CCSDS early stop / W0 / prune score itself is done, §4.4b):
   2a. ~~Refit / check the S1 weights on CCSDS256 offline~~ — **done** [CS1F, §4.4b]: robust refit ratio 2.06 (5G 1.89),
   refits gain ≤ 8–9% offline; S1 first-prune AUC 0.86–0.92, later-prune AUC 0.79–0.83 on its own trajectory.
   2b. ~~S1 at larger W0 on CCSDS256~~ — **done** [CS1F]: S1 W0 256 / 1024 = 1.19–1.36× / 0.76–0.87× the old W0 1024.
   2d. **Better later-prune score for long codes (CCSDS256)**: 57–78% of S1's errors are later-prune losses there (AUC
   0.79–0.83); candidates: refit on later-prune dumps of an S1 trajectory, depth-dependent weights, or a feature that
   tracks the accumulated clamp evidence.
   2e. **Investigate the genie 0-FE artifact** ([CS1F] row 0012: 0 FE in 1.0e10 frames at 4.0 dB, W0 128). On 5G the genie
   had ~1e-6 FER from ML errors, and CCSDS256 should have ML errors at 4.0 dB; check the genie / oracle accounting (e.g.
   whether the genie also forces the output to the sent codeword) before any genie number on CCSDS is used.
   2c. **ML reference for CCSDS256**: OSD-3/4 are far from ML (ML-certain 0/1282, 1/622). Needs a higher-order /
   box-and-match OSD, a literature ML / ML-bound curve, or genie-aided ML lower bounds; until then claim no "gap to ML"
   for (256,128).
   (Also open, lower priority: a gated aSCED-31 run for CCSDS(128,64) — its only reference is a constructed, ungated
   ensemble.)
3. **Gated beam**: run the beam behind the same 32-it BP stage as the gated aSCED-48 so both share the first
   stage; and run gated aSCED-48 to ≥ 200 FE at 4.0–4.5 dB [PAGE "Next"].
4. **Latency (future TODO, after the final decoders for the plot are agreed)**: record the latency distribution
   (p99, max) of the final decoders (beam vs gated aSCED) and unify / state the beam (full chunk) vs EC (actual
   iterations) counting. Not to be run before the decoder set is fixed (author's decision 2026-12-04).
5. **SNR-scaled acceptance threshold** for the early stop (4.5 dB loses 1.52× vs tc8). More important now: with
   S1 the dominant non-ML error at 4.0–4.5 dB is SURVIVED_NOT_FOUND (183 of 300 FE at 4.5 dB, S1 W0 128), and the
   genie-pruning bound shows the residual gap to OSD-4 is the stop rule.
6. **EC gate at 4.5 dB to ~1000 FE** (it8 OR nd6) to resolve 0.75 vs 0.9× — only if the EC gate is shown.
7. (Optional) **NN / GBT prune score in the decoder**: offline ~2× fewer correct-path losses than S1, but the
   FER headroom is bounded by the genie (GA W0 64 / S2 W0 64 = 0.61–0.91) — at most ~0.05–0.1 dB.
8. (Optional) Controlled timing of the S1 feature cost (same node, same frames) if the paper quotes wall time.
9. **aSCED-48 reference values**: use the pooled values of §3 everywhere (see §8.1).
10. **Literature**: placeholder only — the literature agent supplies QEC beam search, BP with decimation /
    guessing (e.g. BP-OSD, BPGD, "information set"/list BP for classical codes), AED/aSCED, OSD-4 reference
    curves (`sweeps/fig3_literature_data.tex` already has a literature OSD-4 curve for 1.0–3.0 dB [OSD]).
11. Statistical: the two independent runs of acu · max_unsat bw16 on plain H ([BS] 0001–04 vs [BR] 0025–28,
    same config and lib) differ by 0.84±0.06 at 3.0 dB and 1.25±0.09 at 4.0 dB (2.7σ each) — check seeds /
    hidden config differences before pooling or quoting either as "the" bw16 result.
12. Reproducibility hygiene (§7): nothing is committed — RESULTS/ is gitignored, most sweep scripts are untracked,
    lib feature branches are local only.
13. **Push `feature/ec-prune-score`** (channel-code-lib2 @d19b0b0, local only, worktree off `feature/prune-score-qbeam`
    @b673d77) before quoting [ECPS] (`ec_explore_width` is documented in that worktree's `BEAM_OPTIONS.md` §4).

**What did not work** (for the discussion; source in brackets):

| Idea | Outcome |
|---|---|
| target_converged 6 at bw16 (old rules) | ×1.02 / 1.00 / 0.91 of tc1 at 35–127× effort [PAGE, 3 pooled runs] |
| keep-alive (converged paths stay in beam), R split rounds | R = 3: 4.19×, R = 5: 1.44× worse; R ≥ 10 back to tc1 FER at 2.5–35× effort [PAGE, RESULTS/diversity] |
| hard clamp 1e6 instead of 30 | 0.93 / 1.33× (3.0/4.0 dB, tc6) — no help [PAGE] |
| total_llr score | 1.06–1.43× worse than channel_llr after the chunk; 9–134× worse at split time [OPT, PAGE] |
| cold restart of children (no warm start) | "16–58× worse FER" — text only, 1000-trial check, no files [PAGE "Text-only"] |
| splitting 2 VNs at once (split_top_k 2) | 1.57× (2.0 dB) – 2.89× (4.0 dB) worse, bw32 up to 3.45× [PAGE] |
| IR VNs (H_ext) under old rules | plain H 0.69–0.86× of H_ext [PAGE, RESULTS/noir]; neutral under acu · max_unsat (H/H_ext 0.89–1.23) |
| IR-first splitting (+20 initial it) | 1.14–1.39× worse than all VNs with min|L|; 1.9–2.6× worse than acu · max_unsat [BR 0073–80] |
| forbidding state VNs as split candidates | 1.03–1.80× worse [BR] |
| |LLR| percentile q > 0.05 | up to 1.4× worse (beam) [SUM §2c] |
| more BP before the first split (20 it) | no change [BR] |
| plain SCL path metric as prune score (pm_tot) | AUC 0.46–0.61, worse than #unsat [PS] |
| hard-decision dedup of prune candidates | no-op (candidates never share a hard decision) [PS] |
| prune score at the first prune only | 7.0e-4 vs 4.9e-4 (every prune) at 3.0 dB, ≈ genie-first-only [PS] |
| EC gate nd > 5.5 alone | FER-neutral (0.98–1.06×) [ECG] |
| max_iterations 32 cap | 1.01–1.23× (bw16), 1.55–1.63× (bw32/48) worse at 4.0 dB [PAGE] |
| wider beam beyond 64 (tc1) | W 128/256 add little over W 64 W0 256 [PAGE, BS] |
| posterior |LLR| / "fast convergence after a split" as stop features | AUC 0.22–0.43 / undefined (always 1 round) [ES] |
| Taipale–Pursley ML certificate | never fires [ES] |
| (EC) better decimation reliability features | no gain; calibrated ranking FER-tested without gain [REL] |
| quantum beam-search score (Ye–Wecker–Delfosse Alg. 3) as prune score | ≈ unsat_checks: FER 0.94–1.09× unsat, 1.5–1.8× S1; AUC 0.69–0.73 at W0 64 [QB] |
| iteration-averaged vs last-iteration mean \|LLR\| | averaging slightly worse (173 vs 169 first-prune losses) [QB] |
| early stop esD5K5 on CCSDS | FER-neutral vs tc1 (0.95–1.11×) at 1.25–2.47× effort [CS1] |
| S1 (5G weights) at W0 128 on CCSDS(256,128) | still 1.34–1.79× the old W0 1024 (partial; works on (128,64)) [CS1]; cause = later-prune ranking [CS1F] |
| refitting the S1 weights on CCSDS256 | ratio 2.06 vs 1.89 (5G); ≤ 8–9% fewer offline losses, no FER run [CS1F] |
| S1 W0 256 on CCSDS256 | still 1.19–1.36× the old W0 1024 [CS1F] |
| cheaper EC: exploration pruned to 32 by S1 (R8) | −64…−71% effort but 1.5–1.8× FER; dominated by the S1 beam [ECPS] |
| fallback beam → aSCED-48 ("no codeword" trigger) | identical to the beam: the beam always returns a codeword [BAX] |

---

14. **Beam-width cap (author decision 2026-12-07):** in the paper, "beam width" B = the maximum number of decoders
   run at once. Today the round before the first prune runs 2·W0 children (peak 256 for W0 128). Change the lib so
   that no more than B = 128 decoders run at any time (limit children before the first-prune round instead of
   pruning after it), then rerun the headline points (5G S1 W0 128, 3.0–4.5 dB; CCSDS headline rows). Until then the
   headline numbers are "peak 256, to be rerun with cap 128".
15. **Fine-tuning sweep** (author, 2026-12-07): other beam widths and iterations per chunk around the headline.
16. **Second-rate 5G code** (author, 2026-12-07): simulate the beam for a second 5G rate.
17. **Effort plots** (author, 2026-12-07): dashed = BP iterations only; solid = BP iterations + 1 BP-iteration
   equivalent per scored candidate per prune (needs the number of scored candidates per frame).

## 7. Reproducibility

**Lib (channel-code-lib2, `/home/pj9034/channel-code-lib2`, worktrees under `.claude/worktrees/`).** Chain:
`feature/beam-split-rules` @5bfd6e1 (max_unsat, split masks, beam_initial_iters, first_prune_width)
→ `feature/beam-tc-earlystop` @435ac87 (target_converged_distinct, stop_extra_rounds,
accept_max_discrepancy, freeze dump) → @2d1379e (Taipale–Pursley sums in the dump)
→ `feature/beam-prune-stats` @d691277 (oracle prune_stats; decoding bit-identical to 2d1379e)
→ `feature/prune-scores` @2b0c7a3 (code: prune features, `prune_score`, `prune_score_weights`, `prune_score_stages`,
`prune_genie`, prune dump) + @8c49aa0 (docs: `BEAM_OPTIONS.md` §7); worktree `.claude/worktrees/prune-scores`;
defaults bit-identical to d691277. **Headline decoder = 2b0c7a3.**
→ `feature/prune-score-qbeam` @b673d77 (off 8c49aa0; adds prune feature `qbeam` = −Σ_unclamped |Σ_t Λ_j(t)| / iters;
worktree `.claude/worktrees/prune-score-qbeam`; bit-identical to 8c49aa0 for defaults / dump / S1) [QB]; also the
build of [CS1F] and [BAX].
→ `feature/ec-prune-score` @d19b0b0 (off b673d77; adds `Beam_Search_config.ec_explore_width` = S1/score-ranked
exploration pruning in EC; worktree `.claude/worktrees/ec-prune-score`; bit-identical to b673d77 at defaults, job 595434;
**local, not pushed**) [ECPS].
Older: oracle runs 5e84be4, oracle_prune_timing 97a2dd8 (adds after_chunk, unsat_checks), EC split 5bfd6e1,
reliability diag `feature/reliability-diag` @75dd2c4 (local); EC gate `feature/ec-initial-gate-or` @04f3137
(= 75dd2c4 + `ec_initial_gate2` / `ec_initial_gate2_threshold`, committed locally; worktree
`.claude/worktrees/ec-initial-gate-or`). **Only `origin/beam_search` exists on the remote; none of these feature
branches is pushed.**

**Venvs** (aSCED beam_search worktree; not `uv run`): `.venv-bsr` (5bfd6e1), `.venv-tce` (435ac87),
`.venv-tce2` (2d1379e), `.venv-fps` (d691277), `.venv-rel` (75dd2c4), `.venv-ecg` (04f3137), `.venv-psc` (2b0c7a3),
`.venv-qb` (b673d77), `.venv-ecps` (d19b0b0).

| Result | Runner / manifest / sbatch (in `sweeps/`) | Venv | Job |
|---|---|---|---|
| beam_rules | beamrules_task_runner.py, generate_beamrules_manifest.py, beamrules_manifest.csv, beamrules_array.sbatch (88 tasks) | .venv-bsr | 593156 |
| beam_scan | beamscan_task_runner.py, generate_beamscan_manifest.py, beamscan_manifest.csv, beamscan_array.sbatch (104) | .venv-bsr | 593562 |
| beam_tc | beamtc_task_runner.py, generate_beamtc_manifest.py, beamtc_manifest.csv, beamtc_array.sbatch, beamtc_collect.py | .venv-tce | 593702 (rows 1–48), 593760 (49–64) |
| beam_earlystop | beam_earlystop_diag.py / .sbatch, beam_earlystop_analyze.py | .venv-tce2 | 593756 |
| beam_fpw | beamfpw_task_runner.py, generate_beamfpw_manifest.py, beamfpw_manifest.csv, beamfpw_array.sbatch (46), beamfpw_collect.py | .venv-fps | 593950 |
| osd4_5g | osd/{osd.cpp, export_code.py, validate_5g.py, osd4_array.sbatch, validate.sbatch, collect.py} | .venv-tce (export) | 593996, 594005 |
| ec_split | ecsplit_task_runner.py, ecsplit_manifest.csv, ecsplit_array.sbatch (24) | .venv-bsr | 593666 |
| reliability_diag | reliability_diag.py / _analyze.py / _plot.py / .sbatch | .venv-rel | 593997 |
| ec_gate | ecgate_task_runner.py, generate_ecgate_manifest.py, ecgate_manifest.csv, ecgate_array.sbatch (6) | .venv-ecg | 594152 |
| prune_scores | prunescore_{common,equiv,dump,analyze,quick,task_runner,collect}.py, generate_prunescore_manifest.py, prunescore_{dump,analyze,array}.sbatch, prunescore_manifest.csv (38) | .venv-psc | 594148 (dumps), 594159 (offline), 594161 (FER) |
| prune_qbeam | qbeam_{equiv,dump,offline,collect}.py, generate_qbeam_manifest.py, qbeam_{equiv,dump,offline,array}.sbatch, qbeam_manifest.csv; FER rows via prunescore_task_runner.py | .venv-qb | 595275 (bit identity), 595277 (dumps), 595282 / 595344 (offline), 595285 (FER) |
| ccsds_S1 | generate_ccsdsS1_manifest.py, ccsdsS1_task_runner.py, ccsdsS1_array.sbatch, ccsdsS1_earlystop_diag.py (+ .sbatch), ccsdsS1_collect.py; osd/{export_ccsds.py, osd_ccsds_array.sbatch, osd.cpp with `-DOSD_W=4` → osd_w4} | .venv-psc | 595302 (FER), 595303 (OSD), 595343 (early-stop replay) [job ids from sweeps/logs] |
| ccsds_S1_followup | ccsdsS1fu_dump.py (+ .sbatch), ccsdsS1fu_analyze.py (+ .sbatch), ccsdsS1fu_refit.py (+ .sbatch), generate: ccsdsS1fu_generate_manifest.py → ccsdsS1fu_manifest.csv, ccsdsS1fu_array.sbatch (FER via ccsdsS1_task_runner.py) | .venv-qb | 595414 (dumps), 595470 (offline), 597510 (refit), 595422 (FER) |
| ec_prune_score | ecps_equiv.py (+ .sbatch), generate_ecps_manifest.py, ecps_manifest.csv, ecps_task_runner.py, ecps_array.sbatch, ecps_collect.py | .venv-ecps | 595434 (bit identity), 595437 (FER) |
| beam_asced_cross | bacross_common.py, bacross_run.py, bacross_array.sbatch, bacross_manifest.csv, bacross_collect.py, bacross_validate.py (+ .sbatch), bacross_osd.cpp (`g++ -O3 -mpopcnt -fopenmp -std=c++17 -I sweeps -o sweeps/bacross_osd sweeps/bacross_osd.cpp`) | .venv-qb | 595450 (FER, 8 tasks), 595458 (validation) |
| oracle / oracle_prune_timing | oracle_task_runner.py, oracle_array.sbatch / oracle_prune_timing_{manifest.csv,array.sbatch} | (old) | 575652 / 575781 |
| aSCED-48 refs | phase3, fallback, cross_test (pooled in sweeps/plot_data/beam_results.json) | – | phase3, 576561 (cross-test), 576846/576996 (fallback) |
| gated aSCED-48 / -31 | hungry-benz-b765c0 worktree, branch soft_asced_hamming, RESULTS/soft_asced_gated | – | (see that worktree) |

All runs: `--target-errors 300 --max-transmissions 10000000000`, 32 CPUs per task. Beam runner defaults
(`beamrules_task_runner.py` docstring): MSA 0.75, flooding, early stopping, max_iterations 1000,
iters_per_round 5, warm start, target_converged 1, clamp_llr 30, oracle_trace on.

**Hygiene warnings (no action taken, docs-only task):**
- **Commit state (2026-12-04).** aSCED branch `beam_search`: commits 0780733, dbafbd8, a3ec888 and later hold the
  sweep scripts, handoff, report, page sources and summary-level results (`RESULTS/` is gitignored, so results are
  force-added). Raw dumps stay local only: `*.npz` (prune_scores ≈ 1.7 GB, prune_qbeam ≈ 0.6 GB, beam_earlystop,
  reliability_diag, `ccsds_S1_followup/dump_*.npz` ≈ 8.4 GB, `beam_asced_cross/raw/*.npz` and `osd_snr*.npz`),
  `oracle_trace.json` (≈ 2.3 GB), per-frame `*.bin`, and the compiled OSD binaries. The aSCED
  branch is not pushed. channel-code-lib2: the 13 feature branches of this study are pushed to origin (2026-12-04).
- The Beam Search Study page source now also exists in `sweeps/beam_page/` (`build_page.py`, `template.html`,
  `build_md.py`, `build_beam_inventory.py`; untracked); the original is in a session scratchpad
  (`/tmp/claude-246141/-home-pj9034-aSCED--claude-worktrees-sim-orchestrator-6e0478/0163943c-e55c-4373-
  a2ee-a365a4d28256/scratchpad/beam/`), which can be wiped. The page sources (v9, not yet published) contain the prune-score, EC-gate,
  quantum beam-search score [QB], CCSDS S1 [CS1] results and (2026-12-07) the CCSDS256 W0 rows [CS1F], "EC with S1"
  [ECPS] and "Beam + aSCED complementarity" [BAX].
- `RESULTS/beam_tc/0048_Hext_bw64_acu_maxunsat_fpw256_tc8d_snr4.5` completed (job 593702_48, 300 FE); all 64 [TC] tasks
  are done and collected in [TC README] (`sweeps/beamtc_collect.py`, 2026-12-04).

---

## 8. Inconsistencies found between sources, and data caveats

1. **aSCED-48 reference values differ between files.** Used in this handoff: the pooled values of §3,
   3.74e-3 (794 FE) / 4.67e-4 (725) / 4.33e-5 (970) / 2.99e-6 (353) [HC: all phase3 + fallback + cross_test runs of
   the identical config listed in [REF] `references`, pooled by FE / frames] — chosen because they use every
   available run (most FE) and no file holds a better single value. Other files: `sweeps/beamfpw_collect.py:26`
   `ASCED48` (also `prune_scores.json` → `asced48_fer`, the FPW and PS READMEs and plots) = 3.74e-3 / 4.65e-4 /
   4.38e-5 / 2.99e-6, a hybrid of pooled (3.0, 4.5 dB) and single phase3 runs (3.5, 4.0 dB) — ≤ 1.2% from the
   pooled values, irrelevant for every ratio and dB number here (the first version of this handoff wrongly said
   FPW uses the pooled values); [TC README] header 4.0e-3 / 4.65e-4 / 4.38e-5 / 2.99e-6 (3.0 dB = single phase3
   run 0078, 317 FE, 7% above pooled); [SUM] 3.6e-3 / 4.7e-4 / 4.8e-5 / 3.0e-6 (single fallback runs); [OSD]
   column 3.620e-3 / 4.911e-4 / 4.433e-5 / 2.966e-6 (source not stated; matches no single file I found).
2. ~~[TC README] marks H bw16 and H_ext bw16 tc8d at 4.5 dB as "(running)"~~ — fixed 2026-12-04: [TC README]
   regenerated with all 64 tasks (TC 0012 2.56e-6, 308 FE, eff 772; TC 0036 2.76e-6, 302 FE, eff 1293; TC 0048
   8.87e-7, 300 FE, eff 574), the esD rows of job 593760 labelled, and the pooled aSCED-48 reference of §3.
3. "Best beam" has changed twice: [PAGE] leaderboard = W 64 W0 256 + esD5K5; [FPW] = W0 1024 (1.3–1.5× better at
   3.0–3.5 dB); now [PS] = S1 W0 128 (or S2 W0 64), within 3–25% of W0 1024 at 1/8–1/16 of the peak. The [OSD
   README] "beam best" column is the W0 256 [TC] decoder. Use §4.0 for the paper.
4. Two runs of the same config (acu · max_unsat bw16 plain H: [BS] 0001–04 vs [BR] 0025–28) differ by
   2.7σ at 3.0 and 4.0 dB (0.84±0.06, 1.25±0.09); [PAGE] treats them as repeats. (H_ext pair: 1.13 / 0.88 / 0.99 /
   1.01, fine.) Unresolved (seeds / hidden config difference not checked).
5. "Coin flip" ([SUM] §4.2, loss hazard 0.45–0.5) holds for split_time + channel_llr and for error-conditioned
   hazards only; for after_chunk + unsat_checks the exact first-prune hazard is 0.22–0.30 vs random 0.38–0.46
   (AUC 0.63–0.72), and the near-chance rankers are channel_llr / the SCL path metric (AUC 0.46–0.70) [§4.3 qualifier, PS].
6. Latency semantics differ: beam = Σ_rounds full chunk (rounds × 5), EC = Σ_stages actual max iterations (§2, §5).
7. ~~[SUM] is stale for beam search~~ — fixed 2026-12-04: its beam-search parts were rewritten to the current
   state and point to this handoff (the old text said beam "plateaus ~7× above aSCED-48 at 4.0 dB").
8. BEAM_OPTIONS.md header says "Branch `feature/beam-split-rules`" in both the beam-prune-stats (d691277) and the
   prune-scores (8c49aa0) worktrees, although the files cover all later branches (§7 = prune scores) — cosmetic.
9. EC-best × OSD-4: [REL] 1.82 / 1.91 / 1.76, [ECG README] 1.81 / 1.91 / 1.76 (rounding).
10. [QB README] "Interpretation" quotes AUC "0.69–0.75 vs 0.67–0.76, S1 0.83–0.91"; the full ranges over all cells of
    `offline_new.json` (W0 16–1024, W 16/64, 3.0–4.0 dB) are qbeam 0.649–0.749, unsat_checks 0.652–0.761, S1 0.835–0.946.
    This handoff quotes the W0 64 → W 64 cells (qbeam 0.69–0.73, unsat 0.68–0.72, S1 0.85–0.88). Also: the [QB] 4.0 dB
    dump has 12M frames, the [PS] one 6M, so 4.0 dB offline counts differ between the two (e.g. unsat F64 bw64 81/332 vs
    44/171) — same protocol, more frames, not a contradiction.
11. [CS1 README] says the D ≤ 5 L_c accept "misses 5–81% of first codewords"; the `earlystop` table gives a K-cap +
    later-accept share of 1.8–2.2% at (128,64) 5.0 dB, so the full range is 2–81% (the README range omits 5.0 dB).
    The same README says esD5K5 rescues "0–2.4% of tc1 errors"; per point the `earlystop` table gives up to 7 / 79 = 8.9%
    ((128,64) A 3.5 dB; 1 / 2 at 4.5 dB), pooled 36 / 4869 = 0.7%. Use the counts.
12. CCSDS(256,128) aSCED-31 FER: [CS1] uses hungry-benz `RESULTS/soft_asced_ccsds/asced31_b0` (Simulation_Env; 4.44e-2 /
    6.62e-3 / 6.01e-4 / 2.76e-5 at 2.5–4.0 dB, 352–452 FE), [PAGE] / [SUM] the older main-checkout
    `RESULTS/fig_4_random_cw/aSCED31` (4.44e-2 / 6.58e-3 / 5.52e-4 at 2.5–3.5 dB, 1653–1775 FE, no 4.0 dB point): equal
    at 2.5 / 3.0 dB, 9% apart at 3.5 dB (~1.5σ). The A/aSCED-31 ratios here use the [CS1] values.

13. [BAX] beam FER (4.34e-4 / 7.23e-5 / 9.75e-6 / 1.12e-6, effort 116 / 29.1 / 7.85 / 3.94) is an independent run of the
    [PS] headline (4.44e-4 / 7.28e-5 / 9.43e-6 / 1.06e-6, effort 114 / 29.1 / 7.84 / 3.94), within 1.4σ. Ratios inside
    [BAX] (overlap, union / beam) use the [BAX] beam; EC-vs-beam ratios ([ECPS], §4.6) use the [PS] beam.
14. [BAX README] says the beam decodes "91–86%" of aSCED-48's failures; per SNR 91.0 / 91.5 / 89.6 / 86.4% (3410/3746,
    3349/3661, 2577/2876, 1823/2110), i.e. 86–91%; on the independent cross-test frames 89% / 88% ([BAX] validation).
    The union costs 3.0 / 5.1 / 7.2 / 5.0× the beam (not uniformly "~5×"); the triggered union +8% at 4.5 dB, +41% at
    4.0 dB, +68% at 3.0–3.5 dB.
15. [CS1F README] "refits ≤ 8% below S1 at later prunes": in-sample best at S1 W0 128, 3.5 dB later = 82 vs 90 (−8.9%);
    3.0 dB 229 vs 249 (−8.0%). Quoted here as ≤ 8–9%.
16. [CS1F README] conclusion 2 cites the genie (0 FE in 1e10 at 4.0 dB) as support; this handoff does not (caveat below).
17. EC vs beam effort: with the reference EC the ratio is 14.7 / 19.2 / 17.9 / 7.1×, with R10 keep 128 17.0 / 22.3 / 20.7 /
    8.2× (3.0–4.5 dB): "8–22×" covers the R10 EC that gives the 1.3–2.0× FER gap; "7–19×" (§1) the reference EC.

### Data caveats (cannot be fixed by editing this handoff)

- aSCED-48 reference values are inconsistent across READMEs / collectors (item 1); a single pooled reference
  should be written into `sweeps/beamfpw_collect.py`, `sweeps/prunescore_collect.py`, [TC README], [OSD README],
  [SUM] and the plots before figures are regenerated.
- beam_scan vs beam_rules repeats disagree by ~2.7σ (item 4); not explained.
- Latency is counted differently in beam (rounds × chunk) and EC (actual iterations) (item 6); no latency
  distribution recorded. Fix in the lib or state both definitions in the paper.
- Stale documents: BEAM_OPTIONS.md header (item 8; lib worktrees, not this repo), [PAGE] / [OSD README] "best beam"
  (item 3). (`RESULTS/beam_tc/README.md` and `sweeps/SUMMARY.md` were updated 2026-12-04, items 2 and 7.)
- Prune-score feature cost (≈ 1 BP-it-equiv. per candidate per prune, ~+20% wall) is not in the effort metric;
  no controlled timing exists.
- Gated aSCED-48 FER not measured to 200 FE (§5); "gated FER ≈ ungated" is an assumption, weakest at 4.5 dB.
- EC gate at 4.5 dB unresolved at 300 FE (0.75 vs ~0.86–1.0×).
- **CCSDS(128,64) aSCED-31 is a weak reference**: a constructed ensemble (no published one exists), measured ungated only
  (no gated effort for this code), and 7–98× worse than the S1 beam — do not present "beam ≪ aSCED-31" on (128,64) as a
  strong result; OSD-4 (near ML) is the meaningful reference there (A = 23–53× OSD-4).
- **No ML reference for CCSDS(256,128)**: OSD-3 / OSD-4 have 0/1282 and 1/622 ML-certain FE and OSD-3 is worse than the S1
  beam from 3.0 dB; OSD FER is only an upper bound on ML FER. No "gap to ML" statement is possible for this code.
- The (256,128) shortfall (§4.4b) is explained by later-prune ranking [CS1F] (offline at 3.0 / 3.5 dB only, 2-fold
  cross-fitted refits; no refit FER run because no refit gained ≥ 15% offline).
- **[CS1F] genie row 0012 (CCSDS256, W0 128, 4.0 dB): 0 FE in 1.0e10 frames — suspicious, probable genie / accounting
  artifact; do NOT use as a bound.** On 5G the genie still had ~1e-6 FER from ML errors, and CCSDS256 should have ML
  errors at 4.0 dB. Genie rows 0009–0011 (2.5–3.5 dB) were cancelled after 2.6 days with no counters (incomplete). §6 2e.
- [BAX] aSCED-48 runs behind a BP-5 gate (weaker than the BP-32 gate of [GATED]); union / fallback efforts are for that gate.
  The effort-triggered union threshold X = 200 was chosen on the same frames (post hoc) — needs independent confirmation.
  [BAX] raw per-frame `raw/*.npz` and `osd_snr*.npz` are not committed. 4.5 dB used 285 core-h (above the ~200 core-h
  guideline).
- [ECPS] lib branch `feature/ec-prune-score` @d19b0b0 is local only (not pushed); EC latency (actual-iteration counting) is
  not comparable with the beam's (full-chunk).
- **Reproducibility risk: nothing is committed** — RESULTS/ gitignored, sweep scripts untracked, lib branches
  `feature/beam-split-rules` @5bfd6e1, `feature/beam-tc-earlystop` @435ac87 / 2d1379e, `feature/beam-prune-stats`
  @d691277, `feature/prune-scores` @2b0c7a3 (+ 8c49aa0), `feature/reliability-diag` @75dd2c4,
  `feature/ec-initial-gate-or` @04f3137, `feature/prune-score-qbeam` @b673d77, `feature/ec-prune-score` @d19b0b0 are
  local only; venvs `.venv-{bsr,tce,tce2,fps,rel,ecg,psc,qb,ecps}` (§7).
