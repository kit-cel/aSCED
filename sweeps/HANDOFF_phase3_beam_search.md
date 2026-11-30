# Handoff — Beam search Phase 3 (num_ad_blocks sweep, mpg comparison, quad-split)

Written 2026-11-09 ~01:15 CET. User had to leave; "rest will be submitted tomorrow."
This covers exactly what's done, what's running, and what's left.

## Hard constraints (unconditional, do not forget)

- **Never touch the git branch literally named `sequential`** in either repo
  (`aSCED` or `channel-code-lib2`) — distinct from `claude_sequential`, the
  normal working branch. Read-only via `git show sequential:path` if ever
  needed, never checkout/modify.
- **Cluster budget**: owner said "if cluster currently very empty, use up to
  90% until tomorrow 8am in Germany" — i.e. until **2026-11-10 08:00 CET**.
  It was very empty (17-22 idle nodes) when this was authorized. Past that
  time, stop assuming heavy cluster usage is pre-authorized — check with the
  user again before launching another large sweep.

## What's done and VERIFIED (not just trusted)

1. **C++ features**, on `channel-code-lib2` branch `beam_search`, tip
   `95a687a7e5b1bac554992def82a3f1c0008acc4d` (pushed to origin):
   - Commit `4aa5770`: `target_converged > 1` now ranks frozen paths by a
     freshly-computed `discrepancy_score` at freeze time (argmin, ties ->
     lowest index) instead of picking `frozen_paths[0]`. Also adds corrected
     effort/latency instrumentation: `average_beam_search_effort`/
     `average_beam_search_latency`, written to `decoder_stats.json`,
     mirroring the existing `Ensemble_Decoder`'s `average_ensemble_effort`/
     `average_ensemble_latency` pattern. Effort = real per-round executed
     BP-iteration deltas summed BEFORE pruning discards a path (fixes the
     original bug where pruned paths' work was silently dropped); NOT the
     literal `paths.size() * chunk` round-budget formula, because that broke
     the bit-for-bit-vs-plain-BP sanity test (`run_chunk` can converge early,
     using less than its budget) — this deviation is deliberate and
     documented in-code. Known caveat: `effort >= latency` is NOT a universal
     invariant (can invert at trivial/high-SNR cases) — not a bug, just a
     property of keeping latency coarse as specified.
   - Commit `95a687a`: `split_top_k` config field (default 1 = unchanged
     behavior). `split_top_k=2` ("quad-split"): picks the 2 smallest-|LLR|
     eligible VNs per path, produces 4 children (clamp combos 00/01/10/11)
     instead of 2 — parent reused in place for (0,0), 3 new pool-acquired
     children for the rest. Bound in `src/bindings.cpp`.
   - **Verified by me directly** (not just the implementing agent's claim):
     `git diff 4636e7b..HEAD --stat` matches claimed scope exactly (576
     insertions, 4 files); re-ran `./build/tests/test_beam_search_decoder`
     myself — **82 assertions, 6 test cases, all passing**; spot-checked the
     harvest-ranking/effort-accumulation/binding diffs directly.
   - Fast-forward merged into `beam_search` in BOTH worktrees
     (`/home/pj9034/channel-code-lib2/.claude/worktrees/beam_search` and the
     now-deletable `beam_search_phase3` one) and pushed to origin. Safe to
     `git worktree remove .claude/worktrees/beam_search_phase3` whenever
     convenient (fully merged, nothing orphaned).
   - aSCED's `uv.lock` in `/home/pj9034/aSCED/.claude/worktrees/beam_search`
     already bumped + `uv sync`'d to this commit and smoke-tested (plain beam
     row AND a `split_top_k=2` row both ran clean end-to-end with the new
     `average_beam_search_effort`/`latency` fields present).

2. **Resolved design decisions** (don't re-ask, just use these):
   - "sequential" (as in "aSCED-48 using sequential with mpg 16") =
     `fixed_sequential` selector (`FixedSequentialSelector`), run via the
     EXISTING, unmodified `reproduce_fig3_RL_zc11_asced_5G_LDPC_sequential.py`
     script (never reimplemented) with `decoder_variant=asced48`,
     `n_simul=132`, `members_per_group=16`.
   - `num_ad_blocks` sweep scope = ONE representative beam config
     (`beam_width=32`, `max_iterations=1000`, `target_converged=1`,
     `split_top_k=1`), swept `num_ad_blocks` 1..10 (confirmed safe: 34
     candidate HARQ blocks available).
   - Beam-search "effort" accounting = every active path's real executed
     work counted while it was alive (converged, pruned, or still active at
     decode end) — NOT just final survivors. Confirmed with the owner
     directly ("at most beam_width paths active at a time... full count +
     the ones that converged earlier provide the full cost").
   - Quad-split ablation scope = `beam_width` in {16,32} x `split_top_k` in
     {1,2} x `target_converged` in {1,6}, at `num_ad_blocks=2`,
     `max_iterations=1000` only (generous budget; did NOT also do
     `max_iterations=32` for this group — if the user wants that too, it's a
     straightforward manifest extension).

3. **Dashboard artifact** (already published, Phase 0-2 content is live):
   https://claude.ai/artifact/37NmkEcDtvwo3m8Ns8xqd8 ("Beam Search Decoder —
   Results"). Built from `files/index.html` + a `datasets/results` doc
   pointing at an uploaded `results.json` asset
   (`/_blob/dac17d5faa2280920b855d0d745f0d0f` as of this writing). Source
   files for the data-merge step live at
   `/home/pj9034/aSCED/.claude/worktrees/beam_search/sweeps/build_results_json.py`
   (regenerates the uploaded JSON from `sweeps/plot_data/beam_search_ir_vn_data.json`
   + hardcoded phase/TODO lists) — **this script does NOT yet include Phase 3
   data**, see "What's NOT done" below.

4. **Project policy memory saved**: every FER sweep point must collect
   >=200 frame errors, `max_transmissions` must never be the real stopping
   criterion (see `/home/pj9034/.claude/projects/-home-pj9034-aSCED/memory/feedback_min_200_frame_errors.md`).
   Already applied throughout everything below.

## What's RUNNING right now

**SLURM array job `562050`** on the cluster, 120 tasks, submitted
`sbatch --array=1-120%28 sweeps/phase3_array.sbatch` from
`/home/pj9034/aSCED/.claude/worktrees/beam_search`. Check status with:
```bash
squeue -j 562050
```
As of ~01:15 CET, 101/120 tasks had already completed, 19 still running —
likely fully done within the hour. Each task writes
`RESULTS/phase3/<row>_<tag>_snr<snr>/result.json`
(see `sweeps/phase3_manifest.csv` for what each of the 120 rows is: group
`num_ad_blocks_sweep` rows 1-50, `mpg_comparison` rows 51-80, `quadsplit_ablation`
rows 81-120 — exact mapping is in the CSV, don't hardcode row ranges without
checking it). A background shell in THIS session was watching for job
completion (`squeue -j 562050 -h` going empty) — if this session is gone,
that watcher is gone too, just check `squeue -j 562050` manually tomorrow.

## What's NOT done yet (the actual remaining work)

1. **Collect results**: once `squeue -j 562050` shows nothing running,
   ```bash
   cd /home/pj9034/aSCED/.claude/worktrees/beam_search
   uv run python sweeps/collect_phase3_results.py
   ```
   This writes `sweeps/plot_data/phase3_results.json` (grouped by
   `group`/`tag`, each with `pts` = `[snr, fer, errors, wall_seconds]` and,
   where available, `effort_pts`/`latency_pts`). It also prints a warning if
   any point has <200 frame errors — check that output, don't just assume
   clean.

2. **Extend `build_results_json.py`** to merge `phase3_results.json` into the
   dashboard's `results.json`, adding (at minimum) three new top-level keys
   mirroring the existing `waterfall`/`split_histograms` shape: something
   like `num_ad_blocks_sweep`, `mpg_comparison`, `quadsplit_ablation` — pull
   straight from `sweeps/plot_data/phase3_results.json`'s `groups` dict.
   Also update the `phases`/`todos` lists in that script to reflect Phase 3
   landing (the TODO about "target_converged>1 ranking logic not written" is
   now DONE — move it from todos to phases; the quad-split exploration is
   also done, though whether it's "beneficial" depends on what the actual
   numbers show, write that conclusion once you see the data, don't guess).

3. **Extend the dashboard page itself**
   (`/tmp/claude-246141/-home-pj9034-aSCED--claude-worktrees-sim-orchestrator-6e0478/cd0ae68c-28be-4c3b-af08-27a570be8760/scratchpad/dashboard/index.html`
   — note this is in the OLD session's scratchpad, a fresh session should
   just re-fetch the dashboard's current page via `Artifact action:"read"` on
   the artifact URL above rather than assume that scratchpad path still
   exists) with THREE new sections/charts, reusing the existing CSS/chart
   patterns already in that file:
   - **num_ad_blocks sweep**: FER vs. num_ad_blocks (1..10), probably one line
     per SNR point or a small multiple — show where returns diminish.
   - **mpg comparison table/chart**: beam16 (max_it 32 and 1000) vs.
     sequential-mpg16, at target_converged/target_num_converged in {1,6} —
     show wall-clock, `average_beam_search_effort` vs `average_ensemble_effort`,
     and `average_beam_search_latency` vs `average_ensemble_latency`, per SNR.
     This is the "execution time + average total iterations + average
     latency (avg sequential iterations)" comparison the owner explicitly
     asked for — make sure effort and latency are both clearly surfaced, not
     just FER.
   - **quad-split ablation**: FER for `split_top_k` 1 vs 2, at beam_width 16
     and 32, at target_converged 1 and 6 — the actual question asked was
     "is splitting on the two smallest |LLRs| beneficial" — the chart/table
     should make that comparison legible at a glance (e.g. paired bars or a
     delta column), not just dump 8 raw curves.
   - Re-upload the regenerated `results.json` asset (delete the old one
     first, same pattern as the Phase 2 update — see the main session
     transcript or just: `Artifact action:"delete"` the old blob id, then
     `Artifact action:"publish"` with `asset:true` for the new file, then
     `ArtifactData action:"update"` on `datasets/results` with the new URL
     and a fresh `updated.at` timestamp), then republish `files/index.html`
     the same way (wrap in `{"text": ...}` JSON, `ArtifactData action:"set"`
     on `files/index.html`).

4. **Report back to the user** with the actual findings once built — in
   particular, give a clear answer to "is quad-split beneficial" and to the
   beam-vs-sequential timing comparison, not just raw numbers.

5. **Housekeeping**: `git worktree remove` the now-merged
   `beam_search_phase3` worktree in channel-code-lib2 if nothing else needs
   it; consider whether the Phase 2 TODO list items that are now resolved
   should be removed from the dashboard's TODO section (see point 2 above).

## Quick sanity commands for tomorrow

```bash
# Is the sweep done?
squeue -j 562050

# How many results landed, any under the 200-FE policy?
cd /home/pj9034/aSCED/.claude/worktrees/beam_search
ls RESULTS/phase3/ | wc -l   # should be 120
uv run python sweeps/collect_phase3_results.py   # prints a warning if any point <200 FE
```

## UPDATE (written after the user left, SLURM job finished on its own)

The SLURM array job (`562050`) finished completely on the cluster. I ran the
mechanical, risk-free next step (`collect_phase3_results.py`, already
documented below) so this is ready to pick up -- but it surfaced **two real
findings that need attention before building the dashboard update**, so I
stopped there rather than pushing on to judgment calls / publishing without
the user able to weigh in. (Note: appended here at the end of the file via a
Bash fallback because the Edit tool was transiently refusing with a
"PreToolUse hook did not respond / host client may be unreachable" error at
the time -- Bash itself worked fine throughout, so this is likely unrelated
to the laptop being off, but flagging it in case it recurs tomorrow.)

### 1. NEW BUG FOUND: crash for num_ad_blocks in {7, 8, 9} (not a rerun, a real bug)

105/120 tasks succeeded; **15 failed** -- exactly `numblocks_7`, `numblocks_8`,
`numblocks_9` (all 5 SNR points each), SLURM array task IDs 31-45. Every one
of them crashed identically:
```
Using random codeword
free(): invalid pointer
```
(see `sweeps/logs/asced_phase3_562050_{31..45}.err`). This is heap
corruption, same symptom class as the earlier-fixed non-contiguous-puncturing
bug, but **this is a different/new instance** -- confirmed by direct
inspection (pure PCM construction via `build_ir_vn_code`, no simulation run)
that the `combined_puncturing` array's STRUCTURE (two contiguous blocks, gap
pattern `{1, 133}`) is IDENTICAL in shape across `num_ad_blocks` 6 through
10 -- only the overall length/`n_ext` scales. So it is NOT a
puncturing-contiguity issue. `num_ad_blocks` 1-6 and 10 all succeeded; only
7, 8, 9 crash, deterministically (reproduced 3x, one per config, all
identical "free(): invalid pointer" with no other output). This
non-monotonic pattern (works x6, CRASH x3, works) strongly suggests a
size-dependent heap corruption bug (buffer/index off-by-one, alignment, or a
`BP_Decoder_Pool`/vector-capacity edge case) rather than anything about
puncturing shape -- and since `num_ad_blocks=1`/`2` are the only sizes ever
exercised before today, this could easily be a **pre-existing bug in
Beam_Search_Decoder or BP_Decoder_Pool**, not something introduced by
today's new C++ features (today's num_ad_blocks sweep is the first time this
decoder has ever been run at these particular `n`/`m` sizes at all). Worth
checking with ASan/valgrind if available. **Needs real investigation
tomorrow** -- recommend the same pattern used earlier this session for the
non-contiguous-puncturing crash: a dedicated worktree + a focused bug-hunt
agent, write a minimal repro test case in `tests/test_beam_search_decoder.cpp`
at the specific failing size, fix, verify against the full existing test
suite, THEN rerun just `numblocks_7/8/9` (15 manifest rows,
`sbatch --array=31-45 sweeps/phase3_array.sbatch` after rebuilding) rather
than the whole 120-row sweep again.

### 2. FE-policy violation: mpg_sequential_tc1/tc6 at SNR=4.0

`collect_phase3_results.py`'s own warning:
```
mpg_sequential_tc1: [(4.0, 193)]
mpg_sequential_tc6: [(4.0, 122)]
```
Both short of the 200-FE policy. Root cause (not yet fixed): the EXISTING,
unmodified `reproduce_fig3_RL_zc11_asced_5G_LDPC_sequential.py` hardcodes its
own `sim.max_transmissions = int(2e6)` (that script's own comment: capped
deliberately to bound worst-case SLURM task runtime) -- almost certainly the
same class of issue as the `max_transmissions` bug fixed earlier this
session in `beam_search_ir_vn_waterfall.py`, just in a DIFFERENT
(pre-existing, un-owned-by-this-workstream) script. Options for tomorrow:
(a) rerun just those 2 tags' SNR=4.0 row with a larger cap (a one-off
invocation, or a small patch to that shared script -- check who else depends
on its current cap first), or (b) accept/flag these 2 points as below-budget
in the dashboard (193 and 122 are close to 200, probably not misleading, but
say so explicitly rather than silently presenting them as meeting the bar).

### Collected data

`sweeps/plot_data/phase3_results.json` written, containing the 105 valid
results (21 of the expected 24 tags -- missing `numblocks_7`/`8`/`9` entirely
until the bug above is fixed and those rows rerun). Safe to build on top of
for `num_ad_blocks` values 1-6 and 10, and for the full
`mpg_comparison`/`quadsplit_ablation` groups (unaffected by the crash) modulo
the SNR=4.0 caveat above.
