# Hard vs soft split assignments in BSD (review 1): A / B / C

> **Submitted 2026-12-23: job 619757** (array 1-25 = rows 1-19 as designed + Cnk rows 20-25, i.e. C without
> kill_infeasible at 3.0 dB and 4.0 dB, added to separate the kill rule from hard BP; ~41 core-h total). Lib
> feature/bsd-hard-assign @fb93f00 (overlay build/ha/pkg, .so md5 85657d55fe69d96cd5c5c8bc7316356c). Not refit
> (alpha = 2 for A/B/C). Collect: `.venv-isit/bin/python sweeps/bsd_hard_assign_collect.py`.

Status (2026-12-24): **done.** Job 619757 complete (25/25 tasks), collected into `RESULTS/bsd_hard_assign/summary.json`
(`sweeps/bsd_hard_assign_collect.py`). Results and recommendation: §7 and §8.

## 1. Question and configurations

At a split, BSD assigns a value a_j to a VN j. The current decoder (A) does this softly: `clamp_vn` *replaces*
the BP prior of VN j by (1−2a_j)·L_split, where L_split = 30 (the channel LLR λ_j is no longer part of BP's prior
at j), and BP may overturn the assignment. The Bethe VN term of the prune score (`bethe_msg`, f10) instead *adds*
the channel LLR: its prior at j is λ_j + (1−2a_j)·L_split. The reviewer asks whether the soft treatment matters.
We separate two effects:

| cfg | BP at assigned VNs | Bethe VN prior in the prune score | score |
|---|---|---|---|
| **A** (current) | soft prior (1−2a_j)·30, replacing λ_j (`clamp_vn`) | λ_j + (1−2a_j)·30 (`bethe_msg`, f10) | f10 + 2·pm_ch |
| **B** | identical to A | exact indicator q_j(b) = 1{b = a_j} (`bethe_msg_ind`, f28) | f28 + 2·pm_ch |
| **C** | hard: ±∞ in every later iteration, sign-only NMSA, posterior fixed (`assign_mode="hard"`) | indicator (f28) | f28 + 2·pm_ch |
| C9 | C with ±1e9 instead of ±∞ | indicator | equivalence check only |

- C also drops GF(2)-infeasible children at split time (`kill_infeasible`, §3.3). This is its contradiction handling.
- The rest of the configuration is the unchanged headline: 5G BG2 (132,66), Z_c = 11, W0 128, W 64, B 256,
  I_round 5, T 155, NMSA 0.75.
- Splitting and pruning: split rule max_unsat including state VNs, prune after every BP round.
- α = 2 is kept and not refitted for B or C. Stop rule β5 / K5 / M64.

The two comparisons isolate different things:
- **A vs B: the score only.** BP is the same, so the two runs are identical up to the first prune stage whose
  kept set differs. That stage is located per frame from the stage hash chains.
- **B vs C: BP only.** The score has the same form, but the BP state differs from the first split onwards.

## 2. Library implementation

- Branch: channel-code-lib2 `feature/bsd-hard-assign` @ **fb93f00**, based on 3543000 (feature/bethe-clamp-prior).
- Worktree: `/home/pj9034/channel-code-lib2/.claude/worktrees/hard-assign`.
- Overlay: `build/ha/pkg`, .so md5 `85657d55fe69d96cd5c5c8bc7316356c`.
- Build flags are identical to the bethe-cp overlay `build/bcp-cp313`, so the CMake caches match.
- Every new option defaults off.

| option | effect |
|---|---|
| prune feature 28 `bethe_msg_ind` | the Bethe term with the indicator prior at assigned VNs (§3.1) |
| `assign_mode` "soft" / "hard", `hard_assign_llr` (+inf) | hard assignments through `BP_Decoder::freeze_vn`, with an inf-aware flooding VN update (§3.2) |
| `kill_infeasible` | incremental GF(2) feasibility of the assignment set; infeasible children are dropped (§3.3) |
| `bsd_diag`, `prune_shadow_weights` | 28 per-frame counters and per-stage kept/candidate hash chains; observational only (§4) |

Unit tests are in `tests/test_bsd_hard_assign.cpp`. All 17 ctest suites pass. The new tests check:
- hard BP against an independent sign-only NMSA reference, with exact message equality including the
  implied-bit ±∞ messages and the conflict counts;
- GF(2) feasibility against brute-force codeword enumeration, for zero and nonzero syndrome;
- f28 against an independent indicator-prior Bethe evaluation, on soft (B) and hard (C) states;
- f28 = f10 bit for bit when nothing is assigned, and f28 = +∞ for a violated, fully assigned check;
- that diag and shadow are observational;
- that kill never removes the oracle-consistent path (this would throw) and leaves 0 BP conflicts;
- that 1e9 and ±∞ give the same decisions.

## 3. Derivations

Notation:
- Two-point messages are normalised and written as LLRs: ν_vc (VN→CN) and μ_cv (CN→VN).
- t = tanh(ν/2), σ(x) = 1/(1+e^{−x}), softplus(x) = log(1+e^x), and s_j = 1 − 2a_j.

The message-form Bethe free energy of the BP state, as in the existing `bethe_msg`, is

  −log Z_B = −( Σ_c log Z_c + Σ_v log Z_v − Σ_{(v,c)} log Z_vc ),

with

- Z_c = (1 + (−1)^{syn_c} Π_{v∈c} t_vc)/2,
- Z_v = Σ_b q_v(b) Π_c m_cv(b) = 2cosh((P+S)/2) / (2cosh(P/2) Π_c 2cosh(μ_cv/2)), where P is the prior LLR and S = Σ_c μ_cv,
- Z_vc = (1 + t_vc tanh(μ_cv/2))/2.

### 3.1 Indicator prior (config B; also used by C)

With q_j(b) = 1{b = a_j}:

- The exact VN→CN message of an assigned VN is the indicator, so t_jc = s_j **exactly** in every Z_c.
- log Z_j^VN = Σ_c log m_cj(a_j) = −Σ_c softplus(−s_j μ_cj).
- log Z_jc = Σ_b 1{b=a_j} m_cj(b) = log m_cj(a_j) = −softplus(−s_j μ_cj).

So Z_j^VN = Π_c Z_jc. The VN term and the edge terms of an assigned VN cancel exactly. The implementation skips
them, so no ∞−∞ or log 0 arises. Free VNs and edges keep `bethe_msg`'s numerics term by term, including the
tanh clip at 1−1e−15, so A and B differ only through the assigned VNs. Equivalently, f28 is the limit L → ∞ of
f10's Bethe term with the BP messages held fixed, except that the assigned VN's own outgoing message → s_j·∞.

The hard mode (C) also has infinite messages at free VNs (implied bits). There the exact limits are used:

- a free edge with one infinite message x of sign s: log Z_vc = −softplus(−s·y), where y is the other message;
- a free VN whose infinite inputs all have sign s: log Z_v = −softplus(−s λ) − Σ_finite softplus(−s μ).

**Infeasible paths.** The score is S = +∞ in three cases:

- Z_c = 0: every neighbour of a check is exact (assigned or ±∞) and the parity is violated.
- Z_v = 0: opposite infinite inputs at a free VN.
- Z_vc = 0: opposite infinite messages on one edge. This implies Z_v = 0 at the same VN, so the 0/0 is resolved
  as infeasible.

The path is then ranked last. pm_ch is finite, so a single infeasible candidate never displaces a feasible one.
A NaN score would also be mapped to +∞ and counted (`score_nan`); it is 0 in every test and smoke run.

### 3.2 Hard-assignment BP (config C)

`freeze_vn(j, a_j)` takes effect immediately and in every later iteration:

- ν_jc = s_j·∞ on every edge;
- LLR_total_j = s_j·∞, so the hard decision is fixed.

The two update rules then behave as follows.

- **NMSA check update.** |±∞| is never the minimum, so a hard input contributes its sign only. If every other
  neighbour is hard (assigned or implied), min = ∞ and the check sends ±∞, which is an implied bit.
  0.75·∞ = ∞, so normalisation is harmless.
- **VN update** (`inf_aware`). Let n₊ and n₋ be the numbers of +∞ and −∞ inputs. Both the extrinsic message on
  edge c and the posterior are ±∞ if the infinite inputs excluding c all have one sign. Otherwise they are
  λ + Σ_finite. Opposite infinities are a *contradiction*. They are counted (`bp_conflicts`) and the finite part
  is used.

Every ±∞ message has a finite derivation from assigned VNs, because free VNs start finite. So every implied bit
is a GF(2) consequence of the assignment set. A contradiction therefore proves the set is infeasible. With
`kill_infeasible` (§3.3) contradictions cannot occur, and `bp_conflicts = 0` in every test and smoke run.
Messages that stay finite remain bounded: `max_finite_msg` ≤ 59 in the smoke runs.

### 3.3 GF(2) feasibility and the kill rule

Each path carries H row-reduced relative to its assigned set A:

- every row either has a pivot column outside A, or is an "A-only" row whose support lies inside A;
- A extends to a codeword iff every A-only row r satisfies ⟨row_r, a⟩ = rhs_r.

Assigning one more column j changes at most one row, the row whose pivot is j:

- it is re-pivoted on its lowest free column q, and q is eliminated from the other rows;
- or, if it has no free column left, it becomes A-only, and its parity is the new feasibility test.

The structure is copy-on-write and shared by all siblings of a split. Because the parent is feasible, at least
one value of the split VN keeps a child feasible. With `kill_infeasible`, infeasible children are removed
before they run. They cost no BP effort and take no beam slot.

### 3.4 Large-finite approximation of ∞ (C9)

With ±1e9 (the explore_complete `HARD_FREEZE_LLR`):

- A hard message is never the NMSA minimum while a finite neighbour exists, so it contributes its sign only.
- An implied message has magnitude 0.75·1e9 per implication level. This dominates every finite sum, since
  |λ| plus the finite messages is O(10²), unless an implication chain is deeper than about 50 levels. That does
  not occur at assignment depths ≤ 31.
- Under kill there are no conflicts, which are the only place where ∞−∞ and 1e9−1e9 differ.
- f28 then uses the finite branch, with tanh clipped at 1−1e−15 instead of the exact ±1. The score changes only
  in about the 15th digit.

Hence 1e9 and ∞ give the same decisions. This is verified bit for bit (codewords, effort, latency, scoring,
oracle outcome, stage hashes):

- on the unit-test frames;
- on 20 000 frames of the sanity stream at 3.0 dB;
- in the cluster run on 1e6 frames at 3.0 dB: C ≡ C9 on every per-frame output (err, effort, scored, outcome, latency,
  prune-stage hashes).

## 4. Measurements and their sources

| item | source |
|---|---|
| FER, FE (≥300 per config and SNR) | per-frame `err` |
| mean effort excluding / including scoring | `eff` (BP iterations); including = `eff + scored_candidates[0] + [1]` |
| paired discordants A–B, A–C, B–C | b, c, z = (b−c)/√(b+c); Clopper–Pearson CI for p = b/(b+c), mapped to the FER ratio (s+b)/(s+c) conditional on s (both err) and n = b+c, and to the discordant odds b/c |
| BP overturns of assigned bits (A, B) | intermediate hard decisions at chunk ends: `ov_bits/ov_obs`, `ov_pathchunks/pathchunks`; converged codewords: `conv_ov_bits`, `conv_ov_paths/conv_paths`, `conv_infeasible` |
| correct frames whose output or a converged candidate violates an assignment on its own path | `win_ov_bits`, `win_infeasible`, `conv_ov_paths` on frames with err = 0 |
| prune-decision changes, consistent-path survival | `shadow_diff_stages/prune_stages` (same candidates ranked by the other score; A↔B only); `cons_stages`, `cons_lost`, `cons_lost_shadow`; A–B first divergent stage from the kept/candidate hash chains; oracle outcome of the errors (pruned / found-not-selected / ML / survived-not-found) |
| numerics, infeasible assignments | `score_inf`, `score_nan`, `bp_conflicts`, `inf_direct`, `inf_gf2`, `killed`, `max_finite_msg` |

## 5. Verification done (login node)

- **Defaults are bit-identical to the base.** The ha overlay with default options was compared with the
  bethe-cp overlay (3543000), headline configuration, sanity batch 0, 20 000 frames each at 3.0 and 4.0 dB.
  All decode_batch outputs are identical: codewords, converged, oracle outcome, effort, latency,
  scored_candidates, peak, split types and ec_* stats.
- **A reproduces the stored bethe_cp `cur_α2` results**, per-frame `err` and `eff` bit for bit:
  - 3.0 dB, batches 0–29: 6e5 frames, FE 236, effort 116.207. This is the full bethe_cp 3 dB set.
  - 4.0 dB, batches 0–99: 2e6 frames, FE 17.
  - The cluster run re-checked all shared frames: identical at 3 dB (6e5 frames, FE 236) and 4 dB (3.2e7 frames,
    FE 295).
- **`bsd_diag` and shadow are observational.** A with and without them is identical at 3.0 and 4.0 dB.
- **Smoke run, sanity batch 0 at 3.0 dB (20 000 frames):**
  - A: FE 5, effort 111.68 (116.51 including scoring).
  - B: FE 5, effort 111.68. It diverged from A on 0 of 233 frames with a prune stage.
  - C: FE 5, effort 104.24 (108.29 including scoring). It killed 45 children.
  - C9 is identical to C.
- **Smoke run, batch 1 (diag sums over 20 000 frames):**
  - At 3 dB, 39% of frames split but only 1.4% reach a pruning stage. The fraction at 4 dB is 0.02%.
  - So A and B can differ on at most about 1.4% of frames at 3 dB. Few discordants are expected.
  - A at 3 dB: BP overturned 251 of 3.2e6 assigned-bit observations (8e−5).
  - A at 3 dB: 239 of 9381 converged candidates (2.5%) contradict an assignment on their own path, and 177 of
    those have a GF(2)-infeasible assignment set.
  - A at 4 dB: output codewords contradict 12 assignment bits on their own output paths
    (`win_ov_bits` = 12). All of them are on correctly decoded frames.
  - C has 0 overturns, 0 conflicts and 0 NaN scores.

## 6. Cluster runs (job 619757, done; rows 20–25 = Cnk added at submission)

- `sweeps/bsd_hard_assign_array.sbatch` with `sweeps/bsd_hard_assign_manifest.csv`: 19 tasks of 16 CPUs.
- Frames: the sanity stream, so they are paired with bethe_cp.
- 3.0 dB: batches 0–49 (1e6 frames), variants A, B, C and C9. Expected FE for A is about 390.
- 4.0 dB: batches 0–1999 (4e7 frames) in 5 shards × A/B/C. Expected FE for A is about 370.
- Estimated cost is about 31 core-h at bethe_cp cluster speed; local timings suggest about half that.
- After the run, `sweeps/bsd_hard_assign_collect.py` writes the summary and flags any point below 300 FE.
  The remedy is one more 4 dB shard, batches 2000–2399.

## 7. Results (job 619757; 5G (132,66), BSD-256, α = 2 not refit, identical frames for all configs)

| SNR | cfg | frames | FE | FER | effort (BP it.) | effort incl. scoring | core-h |
|---|---|---|---|---|---|---|---|
| 3.0 | A (finite, current) | 1e6 | 412 | 4.12e-4 | 116.37 | 121.47 | 0.98 |
| 3.0 | B (indicator in the score) | 1e6 | 413 | 4.13e-4 | 116.37 | 121.47 | 1.00 |
| 3.0 | C (hard BP + indicator + kill) | 1e6 | 434 | 4.34e-4 | 108.00 | 112.33 | 0.92 |
| 3.0 | C9 (C with ±1e9) | 1e6 | 434 | 4.34e-4 | 108.00 | 112.33 | 0.91 |
| 3.0 | Cnk (C without kill) | 1e6 | 434 | 4.34e-4 | 108.02 | 112.35 | 0.92 |
| 4.0 | A | 4e7 | 356 | 8.90e-6 | 7.843 | 7.930 | 3.58 |
| 4.0 | B | 4e7 | 367 | 9.18e-6 | 7.843 | 7.931 | 3.64 |
| 4.0 | C | 4e7 | 498 | 1.245e-5 | 7.632 | 7.705 | 3.50 |
| 4.0 | Cnk | 4e7 | 498 | 1.245e-5 | 7.633 | 7.706 | 3.24 |

Paired (b = only the first config wrong, c = only the second; FER ratio = second / first, exact conditional 95 % CI):

| SNR | pair | b / c | z | FER ratio [95 % CI] | effort incl. scoring, second / first |
|---|---|---|---|---|---|
| 3.0 | A → B | 0 / 1 | 1.0 | 1.002 [0.998, 1.002] | 1.000 |
| 3.0 | A → C | 167 / 189 | 1.17 | 1.053 [0.963, 1.152] | **0.925** |
| 3.0 | B → C | 168 / 189 | 1.11 | 1.051 [0.961, 1.149] | 0.925 |
| 4.0 | A → B | 0 / 11 | 3.32 | 1.031 [1.013, 1.031] | 1.000 |
| 4.0 | A → C | 147 / 289 | **6.80** | **1.399 [1.270, 1.536]** | 0.972 |
| 4.0 | B → C | 157 / 288 | 6.21 | 1.357 [1.232, 1.491] | 0.972 |

**Separating metric-only from BP-trajectory effects.**
- *Metric only (A → B, identical BP):* B changes the ranking at 0.24 % (3 dB) / 3.1 % (4 dB) of prune stages (shadow
  ranking of the same candidates). It is never better on a single frame; it is worse on 1 (3 dB) and 11 (4 dB)
  frames (all "pruned" except one), i.e. FER × 1.00 / 1.03. The exact indicator does not improve the score.
- *Kill rule (C vs Cnk):* identical FE and outcomes at both SNRs; the kill only saves the BP work of the
  1,857 / 4,851 infeasible children (effort −0.01 %). It has no FER effect.
- *Hard BP (B → C):* the entire A → C effect. 3 dB: 1.05× FER (n.s.) at 7.5 % less effort. 4 dB: **1.36× FER, z 6.2**,
  at 2.8 % less effort.

**Why hard assignments lose: the finite prior lets BP overturn a wrong assignment.**
| | 3.0 dB A | 4.0 dB A | C (both SNRs) |
|---|---|---|---|
| frames that split | 398,681 | 3,692,676 | same |
| assigned-bit overturns, intermediate hard decisions (per observation) | 8.1e-5 | 7.4e-4 | 0 |
| path-chunks with ≥ 1 overturn | 0.055 % | 0.38 % | 0 |
| converged candidates that contradict an assignment on their own path | 2.4 % | 2.6 % | 0 |
| … of those with a GF(2)-infeasible assignment set | 8,775 | 10,174 | 0 (killed) |
| **correctly decoded frames whose output contradicts an assignment on its own path** | **71** | **27,115** | 0 |
| correct frames where some converged candidate contradicts its assignments | 11,351 | 100,530 | 0 |
| error frames whose output contradicts its assignments | 0 | 0 | 0 |
| consistent path lost at a prune stage (fraction of stages where it was present) | 11.2 % | 15.5 % | 11.7 % / 19.6 % |

Under A, a child carrying a wrong assignment can still converge to the transmitted codeword by overriding the ±30
prior (27,115 correctly decoded frames at 4 dB do exactly this; none of the A errors does). With hard assignments that
child is stuck on the wrong side, so everything hinges on the consistent child surviving the prune; it is lost more
often (19.6 % vs 15.5 % of stages at 4 dB), and the error classes shift accordingly (4 dB: pruned 90 → 189,
survived-not-found 161 → 207, ML 105 → 102).

**Numerics.** No NaN score, no BP conflict (opposite ±∞ inputs) in any config. Largest finite message in C: 62
(3 dB) / 81 (4 dB). Infinite scores: B 732 / 967 and Cnk 127 / 151 candidates (indicator violated, i.e. pruned first
— intended); C has none (killed before scoring). C ≡ C9 bit for bit at 3 dB; A ≡ bethe_cp `cur_α2` on all shared
frames (6e5 at 3 dB, 3.2e7 at 4 dB).

## 8. Recommendation

1. **Keep config A (finite L_split = 30) for ISIT. No reruns are needed**; every published BSD result stays valid.
2. Hard assignments (C) are not "more exact" in a useful sense: they cost 1.40× FER at 4 dB [1.27, 1.54] for 3 %
   less effort, and are neutral within noise at 3 dB (1.05×, 7.5 % less effort). The kill rule is irrelevant to FER.
   The exact indicator in the score alone (B) gives no gain (1.00× / 1.03×).
3. Suggested manuscript sentence: the split prior is deliberately *soft*: with ±L_split BP can still overturn a
   wrong assignment, and at 4.0 dB about 27 k of 4e7 frames are decoded correctly only through such an overturn;
   enforcing the assignment as a hard constraint raises the FER by 1.4× (paired, same frames).
4. **Journal (J3 addendum):** L_split = 30 does *not* behave like ∞ — it is better. This strengthens the case for
   sweeping smaller L_split (e.g. 5, 10, 15, 20) for the journal.
5. A CCSDS sweep is not needed for this decision; suggest skipping it for ISIT.
