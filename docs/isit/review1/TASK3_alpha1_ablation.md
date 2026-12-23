# Review 1, task 3: the α = 1 row of Table I (S_1 vs S_2)

Date: 2026-12-23. Status (updated 12-23: runs done, results in §6): **analysis done, P_rank done offline, run prepared and smoke-tested; cluster job awaits
author approval.** No commits, no existing file edited, no lib worktree touched.

**Notation.** Paper: S_α = −log Ẑ_B + α·PM_ch. Repo / lib: `prune_score='linear'`, `prune_weights`
`bethe_msg:1;pm_ch:α`. The headline "S1" in the repo and handoff = `bethe_msg + 2·pm_ch` = **paper S_2**. The
reviewer row is **S_1 = `bethe_msg:1;pm_ch:1`**. Bethe VN prior = the implemented one (lib feature 10 `bethe_msg`:
λ_j + clamp at assigned VNs). `docs/isit/BETHE_PRIOR_CHECK.md` shows it is decision-equivalent to L^BP_j.

## 1. Can existing results be reused as the Table I row? No.

| source | has α = 1? | why it is not the Table I row |
|---|---|---|
| `RESULTS/bethe_cp` (job 617157, `sweeps/bethe_cp_fer.py`) | **yes**: `cur_a1` = implemented prior, α 1, headline config (TRANSFER: T 155, β 5, NMSA 0.75, clamp 30, W 64 / W0 128) | (i) **frames**: stream role "sanity" (4), 6e5 / 3.2e7 frames. This is neither the Table I ablation noise (Simulation_Env seeds 2026121030/40) nor the revision role-5 frames of the paired headline. So it cannot be paired with any Table I headline, only with its own `cur_a2`. (ii) **FE**: 244 at 3.0 dB, below the 300-FE claim of the caption (the generator refuses < 300). (iii) **counters**: stores only per-frame error and BP effort (uint16). There are no scored-candidate counts, so "effort incl. scoring" (D3) cannot be computed, and there are no oracle classes. (iv) **lib**: the uncommitted `feature/bethe-clamp-prior` overlay (base 06e3651; bit-identical when f27 has weight 0, verified there, but not a commit). The prior variant and T are right. |
| `RESULTS/isit_ablation` (607703 / 609032 / 610093) | no | rows v00–v12 only, all at α 2 |
| `RESULTS/isit_revision/beam` (617202/3) | no | α = 2 asserted in `build_config` |
| `RESULTS/prune_scores` FER rows | no | S1 (α 2), clogit S2/S3, genie; **offline dumps contain everything needed for P_rank** (§2) |
| `RESULTS/bethe_select` | only as an *output-selection* rule (`bethe_msg+pm_ch` picks the output codeword) | not pruning |
| `RESULTS/isit_transfer/alpha_check` | no | α 1.9 vs 2 only (paired: identical within 4 / 3 discordant frames) |
| `RESULTS/alpha` | no | the "a" there is an EC/IR parameter, not the prune α |

"Counter fix": the BP-count off-by-one fix (387bed1, union-bpfix) changes `BP_Flooding::decode` only. The beam
uses `init_decode` / `run_chunk`, so beam effort is unaffected. The scored-candidate counters exist since 2961076,
so every 06e3651 run has them. Only `bethe_cp_fer.py` does not save them.

**bethe_cp is still useful as independent corroboration** (other frames, same decoder):

| Eb/N0 | frames | FE α1 / α2 | b (only α1 wrong) / c (only α2 wrong) | z | ratio α1/α2 |
|---|---|---|---|---|---|
| 3.0 | 6.0e5 | 244 / 236 | 19 / 11 | 1.46 | 1.034 |
| 4.0 | 3.2e7 | 309 / 295 | 25 / 11 | 2.33 | 1.047 |

BP effort ratio α1/α2 is 1.0004 / 1.0000.

## 2. P_rank (α = 1) offline, zero new simulation: **0.879** (α = 2: 0.890)

The Table I "AUC" column is P_rank. Definition (`sweeps/prunescore_analyze.py` `evaluate`): it is evaluated at the
first prune of a W0 = 128 decoder (key `F128_bw64`, the 256 candidates after 7 unpruned splits). Events are frames
where a consistent path is present and the oracle codeword has not been found yet (616 events at 3.0 dB). For each
event the value is 1 − (#candidates scored strictly below the best consistent one + ½·ties)/(n − 1), and P_rank is
the mean over events. The source is the unpruned dump `RESULTS/prune_scores/dump_fpw1024_snr3.npz` (600k frames;
lib `feature/prune-scores`, implemented λ + clamp prior). **The α = 1 value already exists**:
`offline_pooled.json` → `dumps.dump_fpw1024_snr3.scores["bethe_msg+pm_ch"].F128_bw64.auc = 0.8789`. I recomputed it
locally from the dump (`sweeps/isit_abl_alpha1_prank.py`), and α = 2 reproduces the table value 0.89008 exactly.

| α | 0 (Bethe only) | 0.5 | **1** | 1.5 | 1.9 | **2** | 2.5 | 3 |
|---|---|---|---|---|---|---|---|---|
| P_rank, F128, 3.0 dB | 0.810 | 0.854 | **0.879** | 0.889 | 0.890 | **0.890** | 0.887 | 0.882 |
| consistent path lost at that prune (top 64), of 616 | 173 | 130 | 102 | 96 | 103 | 106 | 104 | 107 |

- Paired bootstrap over events (5000 resamples): P_rank(2) − P_rank(1) = **+0.011 [0.005, 0.018]**. α 2 ranks
  the consistent path higher in 45 % of events, α 1 in 27 %. At F64 (§6.2 key) the numbers are 0.870 vs 0.883,
  +0.013 [0.008, 0.017].
- Caveat for the text: at this one prune the actual top-64 loss count is **not** better for α = 2 (102 vs 106, noise).
  P_rank is a whole-list ranking measure, and the FER effect has to come from the run.

## 3. Dedicated run (prepared; needs approval)

**Design: (B) paired, main; (A) Table I convention, optional.**

- **(B)** `sweeps/isit_abl_alpha1_run.py` is a thin wrapper that imports the unchanged `sweeps/isit_rev_beam_run.py`.
  It adds variant `B256_a1` = v00 row with `prune_weights` `bethe_msg:1;pm_ch:1`. Its `build_config` is a copy whose
  readback asserts α = the variant's α (the original hard-codes 2.0) plus `prune_score == linear`, mask all and
  β = 5 L_c. It uses the same lib build (isit-ablation 06e3651 noms overlay, md5 26032045…, checked by `check_lib`),
  the same stream (role 5, master seed 20261215) and **the same batches as the revision headline B256** (3.0 dB:
  50 × 20000 = 1e6 frames; 4.0 dB: 200 × 200000 = 4e7 frames). The α = 1 run therefore decodes exactly the frames
  of `RESULTS/isit_revision/beam/raw/snr{3,4}/B256__shard0` (444 / 404 FE; effort incl. scoring 120.88 / 7.968),
  and gives exact discordant counts.
  `sweeps/isit_abl_alpha1_collect.py` reuses `isit_rev_beam_collect.Point/pair/ratio_ci` unchanged. It asserts equal
  LLR sha1 chains, equal split-frame sets and equal builds, and outputs b, c, z = (b − c)/√(b + c), the exact McNemar p,
  the FER ratio (n11 + b)/(n11 + c) with the exact conditional 95 % CI (Clopper–Pearson on b | b + c, the same
  method as the existing paired footnote), and the paired effort ratio (BP only and incl. scoring) with a CI.
  It also prints P_rank.
- **(A)** `sweeps/isit_abl_alpha1_tableI_manifest.csv` = the two v00 rows of `isit_abl_manifest.csv`, with a
  diff-verified change in `prune_weights` only (variant/tag/config labels aside). It keeps the seeds
  2026121030/40 and 32 threads and is run by the existing `isit_task_runner.py` + `isit_array.sbatch` with the same
  `.venv-isit` build as 607703 (`.so` built 12-10 19:18, before the first ablation result). It gives the cell in the
  Table I convention: same noise up to the shorter per-thread run, unpaired ±1σ. There are no per-frame records, so
  it cannot give discordant counts.
- Optional extension rows 3–4 of the (B) manifest run both variants on further batches (3.0 dB +2e6 frames, 4.0 dB
  +4e7). Use them if b + c from rows 1–2 is too small to decide. The collect merges the shards automatically.

**Local smoke (8 threads, login node)**, `.venv-isit` + noms overlay:

| check | 3.0 dB, batches 0–2 (6e4 frames) | 4.0 dB, batches 0–4 (1e6 frames) |
|---|---|---|
| α = 2 through the wrapper vs the stored revision B256 records (run with 32 threads) | **bit-identical**: every per-frame field (ok, conv, outcome, effort, scored, latency, peak, # splits / rounds / prunes), error gids + decisions + LLRs, non-split histogram, per-step candidates | **bit-identical** (same fields) |
| α = 1 runs, readback `pm_ch 1, bethe_msg 1` | FE 23 vs 23 (b/c 2/2); effort incl. 118.992 vs 119.001; effort differs on 191 of 23,925 split frames | FE 12 vs 11 (b/c 1/0); effort incl. 8.0091 vs 8.0092 |
| (A) row runs (`isit_task_runner`, weights vector f4 = f10 = 1) | 53 FE / 122k frames (tiny target), effort 115.1 | – |

The collect script was tested on the smoke outputs.

**Cost** (measured on the same code/frames: revision B256 3.0 dB 1.98 core-h, 4.0 dB 2.49 core-h; ablation v00
0.9 / 1.9 core-h; α changes the effort by < 0.01 %):

| part | tasks | core-h | wall (32 cpus) | expected FE |
|---|---|---|---|---|
| (B) main | 2 | **≈ 4.5** | ≈ 4–6 min each | ≈ 460 / ≈ 425 (bethe_cp ratios × 444 / 404) |
| (A) Table I convention | 2 | ≈ 3 | ≈ 2–4 min each | ≈ 430 / ≈ 325 (target 300, overshoot like v00) |
| (B) extension (optional) | 2 | ≈ 13 | ≈ 15 / 10 min | +≈ 900 / +≈ 420 per variant |

Main recommendation (A) + (B): **≈ 7.5 core-h**, 4 array tasks of 32 cpus. Every point reaches ≥ 300 FE.

**Expected outcome (from bethe_cp, not a result):** FER ratio S_1/S_2 ≈ 1.03–1.05 at equal effort. With b + c ≈ 50
discordant frames, z ≈ 1.5–2.3, so S_1 is likely within noise at 3.0 dB and marginally worse at 4.0 dB. If the author
wants a decisive statement, run the extension rows (pooled b + c ≈ 150 at 3.0 dB). The bethe_cp pairs can also be
added as independent frames (same decoder; sum b and c).

## 4. Commands (author approval required; from `/home/pj9034/aSCED/.claude/worktrees/beam_search`)

Install the new files (they were written to the session scratchpad because this session cannot write into the
beam_search worktree; `cp -n` never overwrites):

```
D=/tmp/claude-246141/-home-pj9034-aSCED--claude-worktrees-sim-orchestrator-6e0478/1bccc94a-edab-407b-8e07-e3bfa0359e8a/scratchpad/deliver
cp -n $D/sweeps/isit_abl_alpha1_* sweeps/ && mkdir -p docs/isit/review1 && cp -n $D/docs/isit/review1/TASK3_alpha1_ablation.md docs/isit/review1/
```

Submit:

```
sbatch --array=1-2 sweeps/isit_abl_alpha1_array.sbatch                                                   # (B) paired, ~4.5 core-h
sbatch --job-name=isit_abl_a1T --time=02:00:00 --array=1-2 sweeps/isit_array.sbatch \
       sweeps/isit_abl_alpha1_tableI_manifest.csv isit_abl_alpha1_tableI/raw                             # (A) Table I convention, ~3 core-h
# optional, only if rows 1-2 are inconclusive:
sbatch --array=3-4 sweeps/isit_abl_alpha1_array.sbatch                                                   # (B) extension, ~13 core-h
```

Collect: `.venv-isit/bin/python sweeps/isit_abl_alpha1_collect.py` → `RESULTS/isit_abl_alpha1/summary.{json,md}`.
(Local alternative, if the author prefers: (B) rows 1–2 run on the login node in about 5 + 12 min with 8 threads.)

## 5. Filling Table I

Proposed row "S_1 (α = 1)":
- **FER ratio**: either the (A) cell with ±1σ unpaired, consistent with the other rows, or the (B) paired ratio
  [95 % CI], footnoted like the existing tc8 / state-VN pairs.
- **Effort ratio**: incl. scoring, one unit per S_1 evaluation like S_2; expected 1.00 / 1.00.
- **P_rank**: 0.879.

Text: report b / c and z per SNR from (B). `make_isit_tables.py` is not changed here. Adding the row means a
`v13_alpha1` entry there, which is the author's call.

## 6. Results (jobs 619717 / 619718, collected 12-23; this section supersedes the "prepared / awaits" status above)

Collector: `.venv-isit/bin/python sweeps/isit_abl_alpha1_collect.py` → `RESULTS/isit_abl_alpha1/summary.{json,md}`.

| | 3.0 dB | 4.0 dB |
|---|---|---|
| **Table I convention** (job 619718, seeds 2026121030/40 as v00) FER α = 1 | 5.161e-4 (427 FE) | 9.911e-6 (318 FE) |
| FER ratio vs v00 (±1σ, unpaired) | 1.03 ± 0.07 | 1.03 ± 0.08 |
| effort ratio (incl. scoring) | 1.00 | 1.00 |
| **Paired** (job 619717, revision headline frames) FE α = 1 / α = 2 | 454 / 444 | 409 / 404 |
| only α = 1 wrong / only α = 2 wrong | 35 / 25 (z 1.29) | 16 / 11 (z 0.96) |
| FER ratio, exact conditional 95 % CI | 1.023 [0.986, 1.058] | 1.012 [0.985, 1.037] |
| McNemar p | 0.245 | 0.442 |
| effort incl. scoring α = 1 / α = 2 | 120.794 / 120.883 | ratio 0.9999 |
| P_rank / AUC (offline, F128_bw64) | 0.879 (α = 2: 0.890) | – |

Table I row added in `docs/isit/tables/table_rules.tex` (generator `make_isit_tables.py`, row `v13_alpha1`,
data `RESULTS/isit_abl_alpha1_tableI/raw`). **Author decision (12-23): keep α = 2 for ISIT**; α = 1 is equivalent
within the statistics, every estimate leans slightly toward α = 2; α = 1 is revisited in the journal together with
the hard-assignment experiment (`HARD_ASSIGN.md`).
