# Sec. IV-C CCSDS (128,64) studies: shared plan and conventions (main session, 2026-12-31)

Task text (verbatim): `TASK.md` in this folder. Task 1 = retuned BSD-2048 (ISIT priority) in `rt2048/`.
Task 2 = simple BSD with completion (journal priority) in `bsdc/`. Each runs in its own subagent, in parallel.
The design choices below are the main session's. Neither the author nor the main session has approved deviations
from them yet; if a study needs to deviate, it logs the reason in its `STATUS.md`.

## 1. Shared conventions (both tasks)

**Repo and files**
- Worktree `/home/pj9034/aSCED/.claude/worktrees/beam_search` (branch `beam_search`). Both studies work here and
  touch only their own new files:
  - Task 1: `sweeps/sec4c_rt2048_*`, `RESULTS/sec4c_rt2048/`, `docs/isit/sec4c_ccsds128/rt2048/`.
  - Task 2: `sweeps/sec4c_bsdc_*`, `RESULTS/sec4c_bsdc/`, `docs/isit/sec4c_ccsds128/bsdc/`.
- Do not edit any existing file. That includes `isit_transfer_common.py`, `make_isit_figure_data.py`,
  `docs/isit/figures/**`, `RESULTS/isit_*` and the EC128 report. Import or extend existing code only from your own
  new modules (monkeypatching inside your own process is fine).
- **No git commits** from the subagents; the main session commits both studies at the end.
- Raw `*.npz` / dumps are never committed. `RESULTS/` is gitignored; the main session force-adds small
  summaries (`summary.json`, `selection.json`, a few KB each).
- The manuscript is not touched. Never touch the `sequential` branch of either repo.

**Python and lib**
- Never use `uv run` or `uv sync`. Use `.venv-isit/bin/python` with `PYTHONPATH=<overlay pkg>`, as in
  `sweeps/isit_ec128_bigB_array.sbatch`, which also shows the conda `asced` activation used in sbatch scripts.
- Task 1 uses the existing overlay of channel-code-lib2 `feature/isit-transfer-noms` @06e3651
  (`itc.require_overlay()`, .so md5 26032045a3a0721e2de570a79ba45a33).
- Task 2 builds its own lib branch; see §3.

**Frames**
- All frames come from `itc.frames(code, G, snr, role, batch_idx, num)` (`sweeps/isit_transfer_common.py`).
- Role IDs 0–8 are taken. New roles are registered in-process with `itc.ROLE_ID.setdefault(name, id)` plus a
  uniqueness assert, the pattern of `isit_iround_run.py:48-51`.

| role | id | task |
|---|---|---|
| `rt2048_search` | 9 | Task 1 search |
| `rt2048_valid` | 10 | Task 1 validation |
| `bsdc_screen` | 11 | Task 2 screening |
| `bsdc_valid` | 12 | Task 2 confirmation (optional) |
| `test` | 3 | final test for both tasks |

- Final test uses the existing common TEST frames: role `test`, batch size 20000, the paired plan
  `sweeps/isit_ec128_bigB_batches.json` (= the batches EC / BSD-256 / retuned BSD-256 / BSD-1024 / BSD-2048
  decoded). Extension batches beyond the paired set are allowed for more statistics. Comparisons with a decoder
  are restricted to the batches both decoded, and every paired table asserts `llr_sha1` equality.

**Existing references (read only)**

| decoder | source |
|---|---|
| EC, `bsd256` (5G parameters), `bsd256rt` (a1_s0.675 b5 T130) | `RESULTS/isit_ec128/raw/main/...`, `RESULTS/isit_ec128/summary.json` |
| `bsd1024`, `bsd2048` | `RESULTS/isit_ec128_bigB/raw/{b1024,b2048}/...`, `.../summary.json` |
| horizontal values (compare.json) | `RESULTS/isit_ec128/compare.json` |
| literature: NBP-D, BP-MBS, NN-MBS | `docs/isit/ec128/ccsds128_references.csv` |
| ML (database to 3.5 dB, OSD-4 at 4.0 / 4.5 dB) | `docs/isit/figures/data/figccsds128_*.dat` (see EC128_REPORT §5 and `isit_ec128_compare.py`) |

**Statistics**
- FER CI: Clopper–Pearson.
- Paired tests: exact McNemar.
- Horizontal value: log10 FER interpolated linearly in dB between bracketing points, reported only where both
  curves bracket the target (rule of `isit_ec128_compare.py`).
- Gain CIs for our own decoders: report the **paired** CI (resample frames or batches jointly on the common frames)
  and also the independent Poisson bootstrap (20000 draws), as EC128_REPORT §1 does. Literature curves get no CI.
- At least 300 FE per test point, for every decoder whose curve is quoted.

**Effort and latency**
- Effort = BP iterations over all paths per frame, excluding scoring.
- "incl. scoring" adds one per scored candidate.
- Latency = BP iterations on the critical path, reported as mean, max and p99.9.
- Peak = maximum number of concurrent paths.

**Cluster use**
- The cluster is idle (≈2500 cores).
- Each study keeps at most ≈ 30 concurrent 32-cpu array tasks (`%30`) so the other study has room.
- Log the measured core-h of every job (`sacct CPUTimeRAW`).
- Soft budget is ≈ 1500 core-h per study. If a stage would push a study above that, stop and report to the main
  session first.
- sbatch is approved by the author for these two studies.

**Waiting for jobs**
- A study waits only for its **own** job IDs, using foreground `sleep`/`squeue -j <ids>` loops of ≤ 10 min per
  Bash call.
- No Monitor, cron, ScheduleWakeup or leftover background watchers. Never touch other jobs.

**Durability**
- Every stage (design, smoke, job IDs, costs, decisions, results) is appended to the study's `STATUS.md`
  immediately, so that work survives a context reset.

**Figures**
- New standalone previews and their data live **inside the study folder** (`<study>/figures/`).
- They may `\input` the style files of `docs/isit/figures/` (read only).
- `docs/isit/sec4c_ccsds128/figdata_md5_before.txt` holds the md5 of every existing published figure data file.
  Re-check it at the end; it must be unchanged.

## 2. Task 1: retuned BSD-2048 (fixed architecture)

**Decoder**
- Built exactly as `isit_ec128_bigB_run.config_wide("bsd2048")`: the bsd256 row with W0 1024, W 64.
- Only (α, ms_scale, β, T) vary in the main study. W varies only in the separate W study.
- Configurations:

| name | α | scale | β | T | note |
|---|---|---|---|---|---|
| (1) transfer | 2 | 0.75 | 5 | 155 | |
| (2) B256-tuned | 1 | 0.675 | 5 | 130 | |
| (3) retuned | | | | | selected here |

**Search** (role 9)
- SNRs 3.0 / 3.5 / 4.0 dB, the transfer study's CCSDS (128,64) calibration points.
- Re-use the dump-and-replay machinery of the transfer study (`isit_transfer_dump.py`; the β=0 / T=155 dump gives
  exact β / T replay). **Re-verify replay exactness at B = 2048** on a sample (direct decodes at several β / T)
  before relying on it.
- Suggested staging; adapt as the data warrant:
  - S1, at 3.0 / 3.5 dB:
    - α ∈ {0.5, 1, 1.5, 2, 2.5} at scale 0.675;
    - scale ∈ {0.6, 0.625, 0.65, 0.7, 0.725, 0.75} at α 1;
    - plus the transfer (a2_s0.75).
  - S2: joint refinement around the leaders (α step 0.25, scale step 0.025), with 4.0 dB added for the leaders and
    the two references.
- Frames per point: transfer expects ≥ 300 FE.

**Validation** (role 10, 3.0 / 3.5 / 4.0 dB)
- Candidates: transfer, B256-tuned, and the top search candidates (each with its replay-optimal β / T).
- Use ≥ 300 FE for transfer per point, and more where the leaders are within noise.
- **Selection rule** (as `docs/isit/transfer_study/selection.json` `_rule`):
  - minimize the geometric-mean FE ratio vs transfer, subject to mean BP effort ≤ transfer at every validation SNR;
  - β 0..8 in steps of 0.25 and T 25..155 in steps of 5, by exact replay;
  - statistically indistinguishable candidates: prefer lower effort, then smaller T;
  - transfer is the fallback.
- Also report, separately labelled, the **unconstrained** lowest-FER candidate (T ≤ 155) and its effort penalty.
  If T binds, add a T > 155 sensitivity, also separately labelled.
- **Freeze** the selection (written `selection.json` with a timestamp) before any test job starts.

**Test** (role `test`, 2.0–4.0 dB)
- Decode retuned and B256-tuned BSD-2048 on the paired batches.
- Transferred BSD-2048 already exists on the paired batches. Reuse it, after re-decoding one stored batch under the
  new runner to prove bit identity.
- More statistics around 1e-3 and 1e-4: at 3.0 / 3.5 / 4.0 dB, decode the three BSD-2048 configurations on
  extension TEST batches until each has ≈ 1000 FE. Choose the final count from pilot cost.
  - Optionally include `bsd256` / `bsd256rt` (cheap).
  - EC is not extended; EC comparisons use the paired batches.

**Horizontal gains** at 1e-2 / 1e-3 / 1e-4
- Retuned BSD-2048 vs transfer BSD-2048, B256-tuned BSD-2048, BSD-256, retuned BSD-256 and EC: paired CIs.
- vs ML, NBP-D, BP-MBS and NN-MBS: unpaired.
- Primary question: the remaining gap from retuned BSD-2048 to NN-MBS, at 1e-2 and 1e-3; NN-MBS has no 1e-4 point.

**W study** (separate section)
- At the selected parameters, W ∈ {32, 128, 256}, with W0 1024 and peak 2048 unchanged, on the validation stream.
- Only a meaningful gain goes on to test.

**Diagnostics**
- FE split: no-codeword vs wrong codeword (ML-type).
- PRUNED share.
- Effort tables at equal SNR.

## 3. Task 2: BSD + completion (minimal extension of Algorithm 1)

**Base decoder**
- Ordinary BSD with the 5G parameters: S2 = α 2, NMSA 0.75, β 5, K 5, 64 distinct, I 5, root gate = 5-it. root
  chunk, finite split priors ±30, max_unsat split, W0/W = 128/64 (B 256) or 512/64 (B 1024), T 155.

**Lib**
- New worktree `/home/pj9034/channel-code-lib2/.claude/worktrees/bsd-completion`, branch `feature/bsd-completion`,
  created from 06e3651 (`feature/isit-transfer-noms`).
- Add completion to beam mode, reusing `ec_complete_leaf()` and its config fields: settle, decimation schedule,
  iterations per step, hard decimation, decimation policy.
- New fields stay minimal, e.g. `bsd_completion` ∈ {off, on_failure, after_rounds} and `bsd_completion_rounds`.
- Default off must be **bit-identical** to 06e3651. Verify per frame (decoded word, outcome, effort, latency,
  scored, peak) on thousands of frames, at ≥ 2 SNRs, for both B.
- Out-of-tree overlay build (see `docs/isit/transfer_study/PHASE0_INSPECTION.md`, `build/noms-cp313`). No uv.
- Commit locally on the feature branch (do not push). Record the commit and the .so md5.

**Variants**

| variant | rule |
|---|---|
| A `on_failure` | ordinary BSD; only if it ends with no codeword found, complete its live paths |
| B `after_rounds R` | at the end of splitting round R, if no codeword has been found, complete the surviving paths and stop; a codeword found before R → ordinary BSD continues as usual, with no completion |

Both variants:
- no NMSA-32 initial run;
- no 8-it. acceptance gate;
- no retries;
- no extra unpruned rounds;
- peak ≤ B.

**Must be documented precisely**
- *Which paths enter completion.* With prune timing "after chunk", the deferred prune of the last split's children
  is not yet applied when the budget runs out. Decide whether to apply the regular S2 prune to W first, and justify
  the choice.
- *BP state.* Warm messages are inherited; there is no restart from the channel.
- *Assigned bits.* Split clamps are finite ±30 priors; decimation clamps follow EC's hard freeze.
- *Output rule.* Min-D over every codeword found by BSD or completion; otherwise BSD's existing fallback.
- *Accounting.* Completion iterations enter effort (sum over paths) and latency (max over paths run in parallel).
- *Per-frame counters:* completion triggered, paths completed, codeword found by completion, completion effort and
  latency, output source.

**Screening** (role 11, 3.0 / 3.5 dB, B 256 and 1024)
- Ordinary BSD baselines.
- Variant A.
- Variant B over the exploration depth R.
- Completion parameters:
  - start from EC's (settle 10, geometric first 2 × 1.5, 5 it. per step, hard);
  - then a few simple alternatives.
- **T = 155 matched budget:** choose the BSD budget or R so that the worst-case total latency is ≤ 155.
- Confirm the pick on role 12 before test if many configurations were compared.

**Test** (role `test`, 2.0–4.0 dB, paired plan)
- The most promising simple configuration at B 256 and B 1024, plus its matched-budget version.
- ≥ 300 FE per point.
- Paired with bsd256, bsd1024, bsd2048 and EC.
- Retuned BSD-2048 comes from Task 1. The main session merges it if it is not available when Task 2 ends.

**Answers required** (see TASK.md)
- Recovered no-codeword failures.
- Share of the EC gain retained.
- NN-MBS gap with fewer concurrent decoders.
- Extra mean effort and worst-case latency.
- Two-sentence description.

## 4. Deliverables per study

In its folder:
- `STATUS.md` (log), `REPORT.md` (self-contained), `files_to_commit.txt`;
- manifests, runner and collector scripts;
- `summary.json`;
- standalone figure preview (`.tex` + data + `.pdf`/`.png`).

`REPORT.md` contains:
- configuration readbacks;
- source path for every quoted number;
- job IDs, lib commits and .so md5;
- core-h;
- FER and effort tables;
- horizontal gains with CIs;
- caveats;
- the study's own recommendation for ISIT and for the journal, marked as not approved by the author.
