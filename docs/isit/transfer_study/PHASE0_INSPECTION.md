# Transfer-vs-dedicated calibration: phase 0 inspection and design

Date: 2026-12-15. Scope: inspection and design only, with local runs of at most about 3 minutes on one core. No cluster jobs were submitted.

- aSCED worktree: `beam_search` @ 902b18e. New files are uncommitted.
- Library: `/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation` (branch `feature/isit-ablation` @ 38c9c66) plus an uncommitted NOMS diff.
  - The library path in the brief does not exist; this is the actual worktree.
  - The `.venv-isit` `.so` is md5-identical to `build/cp313-cp313-linux_x86_64`, so the published runs used that commit.

New files:

- `sweeps/isit_transfer_common.py`: frozen transfer config, code registry, manifest-row builder, config readback, paired frame generator and a `decode_batch` wrapper.
- `sweeps/isit_transfer_repro_check.py`: decision-reproduction check (orig manifest row vs transfer row, per frame).
- `sweeps/isit_transfer_replay.py`: exact β/T replay from one β=0 dump run, validated against direct decodes.

## 1. Runners, manifests and plumbing

| Result | Manifest (rows) | Runner chain | sbatch |
|---|---|---|---|
| (132,66) BG2 Beam-256 headline + ablations | `sweeps/isit_abl_manifest.csv` (26 rows), `sweeps/isit_ext_manifest.csv` (15 rows: headline/peak64/peak32 at 2.0/2.5 dB, ye_asis, CCSDS A_S1/G_S1) | `isit_task_runner.py` → `budgetcap_task_runner.py` (T) → `beamcap`/`ccsdsS1`/`beamfpw`/`beamrules` option installers → `noir_task_runner.py` (`make_config`, Simulation_Env) | `isit_array.sbatch` (32 cpus, 32G, partition all) |
| Zc6 (78,60) and (180,…) | `sweeps/isit_zc6_manifest.csv` (94 rows) | `isit_zc6_task_runner.py` (ZC6 PCMs with punctured state VNs) → `isit_task_runner.py` → same chain | `isit_zc6_array.sbatch` |
| CCSDS (128,64)/(256,128) | `sweeps/budgetcap_manifest.csv` (T105/T155 rows; data rows 14 and 24 are the T155 S1 rows used here) and `isit_ext` A_S1/G_S1 rows | `budgetcap_task_runner.py` → `ccsdsS1_task_runner.py` (`row_config`) → `noir_task_runner.py` | `budgetcap_array.sbatch` |

Parameter plumbing (into `Beam_Search_config`, which inherits `BP_config`):

| Param | Name in manifest / config | Where it flows | Manifest-settable? |
|---|---|---|---|
| α (prune weight on pm_ch) | `prune_weights="bethe_msg:1;pm_ch:α"` → `cfg.prune_weights` (linear S1 = bethe_msg + α·pm_ch, applied at every prune) | prunescore/beamcap option installer → Beam_Search_Decoder prune_stage | yes |
| β (accept threshold) | `accept_max_discrepancy` = β·Lc in **absolute** LLR units (−1 = off) | beamcap stop options → esD5K5 accept test D ≤ thr | yes, but only as β·Lc: the manifest stores the product rounded to 6 decimals |
| T (latency budget) | `max_iterations` → `cfg.max_iterations` (budgetcap wrapper overrides noir's 1000) | `while iterations_used < T`; the budget break comes before `prune_stage` | yes |
| check update | `cn_update_type="msa"`, `norm_factor=0.75` | **hard-coded** in `noir_task_runner.make_config` (lines 155–158) | **no**. The new `isit_transfer_common.config_from_row` adds `ms_scale` and `ms_offset` columns |

The frozen transfer config is confirmed by readback (`readback(cfg)` after building the real config):

- α=2 (`bethe_msg:1;pm_ch:2`), accept = 5·Lc, T=155, msa with scale 0.75 and offset 0.
- Structure: W=64, W0=128 (peak 256), split max_unsat with top-k 1, clamp ±30, root chunk of 5 iterations, warm start, early stopping, target_converged 64 distinct, K=5 extra rounds, score_policy unsat_checks.
- Published manifests use β=5 at every code. 15.848932 = 5·Lc(2.0 dB, R=1/2) and 19.952623 = 5·Lc(3.0 dB).

Lc and rate:

- Simulation_Env uses σ² = 1/(2R·Eb/N0) and L_c = 2/σ² = 4R·10^(snr/10), with R = k/(n − |punct|) = k/n_tx.
  - Checked: BG2 2.0 dB gives L_c = 3.16979 and ZC6 5.125 dB gives 10.0142 (R = 60/78).
- `isit_transfer_common.lc()` reproduces this formula exactly.

(78,60) state VNs:

- The state VNs are punctured and receive LLR ±1e-10 with a random sign.
- The frame-error mask is `"all"`, so a frame error counts mismatches over all n positions, **including the punctured state VNs**.
  - This matches the published Zc6 runs. Note it in the paper if the convention is not already stated.

## 2. NOMS (check-node update)

- Existing formula (`BP_MSA.cpp`): |c2v| = norm_factor · min_{excl. dest}|v2c|, with sign = XOR of the other signs.
  - Degree-1 checks give a saturated `norm_factor·PHI_UPPER_LIMIT`.
  - A commented-out offset line (`offset_factor·L_c`, unscaled) existed but was not wired in.
- **Implemented (uncommitted, library worktree only):** `ms_offset` (double, default 0) on `BP_config` and `BP_Decoder`.
  - Formula: |c2v| = `norm_factor · max(min_excl − ms_offset, 0)`. The scale does not multiply the offset, and the offset is absolute (in LLR units, not scaled by L_c).
  - `init` rejects `ms_offset < 0` and rejects a nonzero offset with any `cn_update_type` other than msa. `clone` and `reconfigure_from` copy it.
  - A pybind `def_readwrite` binding is added.
  - The code path is untouched when the offset is 0.
- Files: `include/.../BP_Decoder.h`, `src/Decoder/BP/BP_Decoder.cpp`, `src/Decoder/BP/BP_CN_Processing/BP_MSA.cpp`, `src/bindings.cpp`, `tests/CMakeLists.txt`, new `tests/test_bp_msa_offset.cpp`.
- Build: out-of-tree `build/noms-cp313`, built with the conda `asced` cmake/gcc, the existing pybind11 3.1.0 from the uv cache (read only) and FETCHCONTENT disconnected. No `uv` was used.
  - Compile flags are identical to the original build.
  - The overlay package is `build/noms-cp313/pkg`, used via `PYTHONPATH=.../build/noms-cp313/pkg`. `.venv-isit` was not modified.
- Tests:
  - New Catch2 test: 332k assertions pass. It covers hand-computed outputs for (scale, offset) ∈ {(0.75,0), (0.75,0.25), (1,0.5), (0.5,1), (0.75,2)}; `memcmp` bit-identity with the old expression on a random 40×120 H at scales 0.6–1.0; and rejection of spa+offset and of a negative offset.
  - The existing degree-1 and beam_search suites still pass (4.18M assertions).
- End-to-end bit-exactness at offset 0, new `.so` vs published `.so`:
  - Per-frame `decode_batch` outputs (codewords, conv, oracle outcome, effort, latency, scored counters) are identical in 5 cases across all 4 codes.
  - A Simulation_Env `result.json` comparison is identical (188 keys, 0 diffs).
  - A nonzero offset changes decoding, as expected.

## 3. Decision-reproduction check (`isit_transfer_repro_check.py`)

Method:

- Each case is decoded twice on identical frames:
  - (a) the published manifest row via the original runner config on the published `.so`;
  - (b) `make_row(transfer)` via `config_from_row` on the NOMS `.so`.
- Params are passed explicitly and read back from the config object.

| Case | Frames | FE (a)/(b) | Mean effort (a)/(b) | Per-frame decisions | s/frame (1 core) |
|---|---|---|---|---|---|
| BG2 2.0 dB (ext row 7) | 1000 | 9 / 9 | 775.96 / 775.96 | identical | 0.0168 |
| BG2 3.0 dB (abl row 1) | 2000 | 2 / 2 | 118.60 / 118.60 | identical | 0.00226 |
| ZC6 n78 5.125 dB | 20000 | 28 / 28 | 2.718 / 2.718 | identical | 1.7e-5 |
| CCSDS128 3.0 dB (budgetcap row 14) | 1000 | 3 / 3 | 229.31 / 229.31 | identical | 0.0056 |
| CCSDS256 3.0 dB (budgetcap row 24) | 500 | 0 / 0 | 192.42 / 192.42 | identical | 0.0098 |

- Values reaching the decoder for the transfer rows: alpha 2.0, bethe weight 1.0, accept 5·Lc at full precision, T 155, ms_scale 0.75, ms_offset 0.0, cn msa.
- The published (orig) rows read back ms_offset = None because the old `.so` has no such attribute.
- The 6-decimal rounding of accept in the published manifests did not change any decision in these cases.

## 4. Cost model and pilot design

### 4.1 Per-frame cost

- Wall time is proportional to BP effort (decoder-iterations summed over paths) plus scoring. Correctly decoded frames mostly converge at the root (effort ≈ 5–30).
- Error frames, and frames that split, run until the stop rule or the budget. At T=155 with peak B=256, an error frame costs far more than a root-converged frame (compare 776 vs 119 mean effort at 2.0 vs 3.0 dB).
- Local single-core s/frame values are in the table above; cluster runs at 32 cores per task scale roughly linearly.
- Cost per variant for 100 FE per point (cluster numbers from `isit_cost_estimate.json`, `isit_zc6_cost_estimate.json` and `RESULTS/budget_cap`):
  - CCSDS128 ≈ 0.87 core-h for 3 SNR points.
  - CCSDS256 ≈ 1.39 core-h.
  - BG2 at the headline points: use `isit_cost_estimate.json`.
  - ZC6 n78 is negligible (about 1e-5 s/frame, because the beam almost never prunes there).
- Scaling with T: error frames run to T (CCSDS errors at T155 are almost all PRUNED), so cost is about linear in T for error frames and flat for correct frames.
  - See `RESULTS/budget_cap/*/result.json` (T105 vs T155) for the measured per-point ratio. It was not re-derived here.
- Scaling with branching (W, W0): about linear in peak paths for split frames. α and β change only the pruning and stopping decisions, not the per-path cost.
  - A lower β means a later stop. At n78 (local smoke, 4.875 dB, not for quoting), β ≤ 1 gives 3.5× effort (12.0 vs 3.4) and FE 56 → 34. β ≥ 3 is inactive there.

### 4.2 β/T replay

- One run at β=0 with full freeze and round dumps (`freeze_dump_max_records = 1<<40`) determines the output and BP effort exactly for every β ≥ 0 and every T' ≤ 155.
- Replay rule: stop round = min(first accept round, first freeze + 5, first round with ≥ 64 distinct, T'/5, last round). The output is the first minimum-D freeze up to that round.
- `isit_transfer_replay.py` validated this exactly (per-frame word and effort) against direct decodes on CCSDS128 and ZC6.
- A dump run costs about 1.3× a normal run. Every α/scale/offset variant therefore needs one run, and the β×T grid comes free.
- Caveat: Round_Event has no `cum_scored`, so replayed effort excludes scoring (see 4.5).

### 4.3 Seeds and paired streams

- `rng = np.random.default_rng([MASTER_SEED=20261215, CODE_ID, round(1000·snr), ROLE_ID, batch])`, with roles repro/search/valid/test/sanity.
- Frame id = (role, batch, index). Every variant at a given (code, snr, role) sees identical frames, so variants are paired by frame id.
- Search, validation and test streams are disjoint by ROLE_ID.
- Each run stores an LLR hash per batch so that pairing can be audited.
- This requires a `decode_batch`-based runner with fixed frame counts. Simulation_Env pairing is not exact, because `max_transmissions` is not a hard cap (4000 requested, 15777 trials run).

### 4.4 Staged pilot and full-study estimate (core-h, ≥ 200 FE per reported point, target 300)

| Stage | Content | core-h |
|---|---|---|
| P0 smoke | All 4 codes, 1 SNR each: transfer + 2 variants. Checks pairing, dumps, replay and readback on the cluster. | ~2 |
| P1 one-factor search | Per code, on the search stream with β=0 dumps (full β×T grid per run): transfer; scale {0.6, 0.7, 0.8, 0.9, 1.0}; offset {0.1, 0.25, 0.5}; α {0, 1, 1.5, 2.5, 3, 4}, with α only where prune reach > 0 (so not n78). | ~45 |
| P2 joint refinement | Around the P1 best per code | ~60 |
| Validation | Best dedicated config vs transfer, on the validation stream | ~80 |
| Test | Final paired FER/effort curves on the test stream | ~70 |
| Sanity | Reproduce published curves on fresh seeds | ~9 |
| T > 155 sensitivity | Optional | ~15 |
| **Total** | | **≈ 280 (plan for 300–450)** |

### 4.5 Counters

Available per frame from `decode_batch(return_info=True)`:

- BP effort and latency (per-path iterations), so exact percentiles such as p99.9 can be computed.
- Scored candidates (5 columns: scored post/pre, post/pre prune stages, pre-prune candidates), giving effort including scoring.
- Peak active paths, split VN types, `conv` (codeword found), and the oracle outcome (SUCCESS / ML_ERROR / FOUND_NOT_SELECTED / PRUNED / SURVIVED_NOT_FOUND).

Derived from these:

- Split fraction, prune reach (`scored[:,2] > 0`), wrong root output (no split and wrong), and no-codeword frames.

Available only as aggregates (Simulation_Env oracle prune_stats): first-stage prune loss, loss causes, and survived subcauses.

**Missing per frame, needs small lib additions:**

- (i) the round of the first vs later prune loss;
- (ii) the SURVIVED_NOT_FOUND subcause: stop-rule error vs budget exhaustion (max_iter) vs path loss;
- (iii) `cum_scored` in Round_Event, so that the replay can include scoring cost.

"α changes survivors" can be measured without new code, using paired per-frame diffs plus the existing prune_dump features (bethe_msg, pm_ch) to re-rank the first prunes offline.

## 5. Discrepancies and notes

1. The library path in the brief is wrong. The actual path is `/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation`.
2. `accept_max_discrepancy` is stored as β·Lc rounded to 6 decimals in the published manifests. No decision changed in the tested cases. The new rows store full precision.
3. `norm_factor` and `cn_update_type` are hard-coded in `noir_task_runner.make_config`, so they cannot be set from a manifest without the new wrapper.
   - The CCSDS `result.json` files record norm_factor 0.75 as a hard-coded field; this affects the record only, not decoding.
4. Simulation_Env does not give exactly paired frame counts across variants (`max_transmissions` is not strict). Use the `decode_batch` runner for paired comparisons.
5. The original commented-out offset was `offset_factor·L_c`, i.e. SNR-scaled. The new `ms_offset` is absolute. If the author wants an Lc-proportional offset, the grid should be expressed as offset = c·Lc at the row level.
6. The no-codeword fallback ranks by unsat_checks, not by S1. This does not affect FER (those frames are errors either way).
7. At n78, β ∈ [3, 8] is inactive: no decision changes. The transfer beam never prunes at n78, so α is irrelevant there.
8. Frame errors at (78,60) count the punctured state VNs (mask "all").
9. `docs/isit/SESSION_STATE.md` has uncommitted edits from another session. They were left untouched.

## 6. Open questions for the author

1. Should the study adopt the `decode_batch` paired runner plus the β/T replay instead of Simulation_Env?
2. May we add the three per-frame diagnostics in 4.5 to the library?
3. Should NOMS become permanent (commit on a lib branch)? Should it be deployed via the overlay `PYTHONPATH` or a new venv, given that `uv sync` is off limits?
4. n78: refine β in [0, 3]? β < 3 costs about 3.5× effort. Does the effort constraint make it infeasible?
5. Should the effort constraint count scoring (the scored-candidate counters) or BP iterations only?
6. Should the n78 FER target extend to 1e-4 crossings? This needs about 2–3M frames per point, which is still cheap.
7. Offset in absolute LLR units or proportional to Lc?
8. Go-ahead for the P0 and then P1 sbatch submissions.
