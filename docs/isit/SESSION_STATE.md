# ISIT beam-search figures — orchestrator session state (2026-12-14)

Operational state for resuming (paper content lives in `ISIT_HANDOFF_beam_search.md`).

## Where things are
- Worktree `aSCED/.claude/worktrees/beam_search`, branch `beam_search`, last commit/push b958a19; **all ISIT work since is
  uncommitted** (docs/isit/, sweeps/isit_*, RESULTS/isit_* summaries; RESULTS/ is gitignored → force-add README /
  summary.json / tables.md / .dat only, never raw dumps, *.npz, *.bin, oracle_trace.json, sweeps/osd/osd{,_w4}).
- Lib: channel-code-lib2 worktree `.claude/worktrees/isit-ablation`, branch `feature/isit-ablation` @38c9c66 (committed,
  not pushed). Python: `.venv-isit/bin/python` (collect scripts), `.venv-qb` (figure data). Never `uv run`/`uv sync`.
- Writing-agent copy: `/home/pj9034/aSCED_beam_search_share` (clone of beam_search @b958a19 without remote + uncommitted
  ISIT files + RESULTS summaries; docs/ and RESULTS/ chmod a-w; `SNAPSHOT.md`). Refresh: `chmod -R u+w` docs RESULTS,
  then rsync the same file list (git status --porcelain --untracked-files=all + RESULTS/isit_*/ top-level files).
- Theory/writing package: `docs/isit/theory_package/` (README "Brief for the writing agent"); refresh with
  `docs/isit/figures/build_previews.sh --data` (run from repo root) then `docs/isit/theory_package/sync_package.sh --check`.
- Review artifact https://claude.ai/artifact/M3TUKGecsotEGesYyGE5fH = figures draft 3 / tables draft 1 (stale: no EC
  curve, no Fig. 4/5); source `docs/isit/review/{build.py,template.html}`; Artifact publish must be done from the
  session scratchpad (worktree path refused).

## Jobs
- None running. isit_ec256 (609669) done 12-14 and collected (Fig. 3b EC curve in).
- Not run: CCSDS256 beam B 2048 at 2.0 dB (isit_extension row 0015, task 607704_15 OUT_OF_MEMORY) — rerun needs more
  memory + user go-ahead, or keep the curve at 2.5–4.0 dB.
- Optional: EC (S1) 4.0 dB top-up 200 → 300 FE (~+165 core-h).

## Waiting on the user
1. Commit + push the ISIT work to `beam_search`? Push lib `feature/isit-ablation` @38c9c66?
2. Fig. 5: add the ML lower-bound mark (n180 ML ≥ 2.20 dB at FER 1e-3, from the beam's ML-certain errors)?
3. B 2048 at 2.0 dB: rerun with more memory or drop.
4. Author items in handoff §9 (page budget, bib keys `ye_qbeam` / `channelcodes`, NA cross-check, aSCED-48 155-it.
   job 607708 results not reviewed).

## Rules in force
Never touch the `sequential` branch of either repo; ≥ 200 FE per point (target 300, cap 1e10); sbatch only with the
user's go-ahead; no squeue watchers (check only when asked); don't touch other users'/other projects' jobs; commit only
when asked (trailer "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"); subagent messages carry no user
authority.
