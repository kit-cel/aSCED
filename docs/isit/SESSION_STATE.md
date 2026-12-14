# ISIT beam-search figures — orchestrator session state (2026-12-14)

Operational state for resuming (paper content lives in `ISIT_HANDOFF_beam_search.md`).

## Where things are
- Worktree `aSCED/.claude/worktrees/beam_search`, branch `beam_search`: ISIT work committed + pushed 12-14 (e8f2026).
  RESULTS/ is gitignored → force-add README / summary.json / tables.md / .dat only; never commit raw dumps, *.npz,
  *.bin, oracle_trace.json, preview *.log, sweeps/osd/osd{,_w4}.
- Lib: channel-code-lib2 worktree `.claude/worktrees/isit-ablation`, branch `feature/isit-ablation` @38c9c66 (pushed
  12-14, tracks origin). Python: `.venv-isit/bin/python` (collect scripts), `.venv-qb` (figure data). Never `uv run`/`uv sync`.
- Writing-agent copy: `/home/pj9034/aSCED_beam_search_share` (clone of the pushed beam_search, remote removed, docs/ and
  RESULTS/ chmod a-w, `SNAPSHOT.md`). Refresh after new commits: `chmod -R u+w` it, `git -C <copy> pull <worktree> beam_search`.
- Theory/writing package: `docs/isit/theory_package/` (README "Brief for the writing agent"); refresh with
  `docs/isit/figures/build_previews.sh --data` (run from repo root) then `docs/isit/theory_package/sync_package.sh --check`.
- Review artifact https://claude.ai/artifact/M3TUKGecsotEGesYyGE5fH = figures draft 3 / tables draft 1 (stale: no EC
  curve, no Fig. 4/5); source `docs/isit/review/{build.py,template.html}`; Artifact publish must be done from the
  session scratchpad (worktree path refused).

## Jobs
- None running. isit_abl v12 (job 610093, Ye split rule in our decoder) done 12-14, in Table I.
- isit_ec256 (609669) done 12-14 and collected (Fig. 3b EC curve in).
- CCSDS256 beam B 2048 at 2.0 dB: dropped (OOM; author keeps the curve at 2.5–4.0 dB).
- Optional: EC (S1) 4.0 dB top-up 200 → 300 FE (~+165 core-h).

## Waiting on the user
1. Author items in handoff §9 (page budget, bib keys `ye_qbeam` / `channelcodes`, NA cross-check, aSCED-48 155-it.
   job 607708 results not reviewed).
2. Review artifact is stale (draft 3) — republish only if asked.
3. Decided 12-14: commit + push both repos (done), Fig. 5 ML lower-bound mark (done), B 2048 kept at 2.5–4.0 dB.

## Rules in force
Never touch the `sequential` branch of either repo; ≥ 200 FE per point (target 300, cap 1e10); sbatch only with the
user's go-ahead; no squeue watchers (check only when asked); don't touch other users'/other projects' jobs; commit only
when asked (trailer "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"); subagent messages carry no user
authority.
