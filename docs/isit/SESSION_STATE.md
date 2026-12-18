# ISIT beam-search figures — orchestrator session state (2026-12-15)

Operational state for resuming (paper content lives in `ISIT_HANDOFF_beam_search.md`).

## Where things are
- Worktree `aSCED/.claude/worktrees/beam_search`, branch `beam_search`: ISIT work committed + pushed; HEAD 902b18e (12-14: e8f2026 figures/tables/package,
  8276a34 session state, 902b18e Ye split v12 + journal TODO J3). Untracked `sweeps/osd/osd{,_w4}` binaries: leave uncommitted.
  RESULTS/ is gitignored → force-add README / summary.json / tables.md / .dat only; never commit raw dumps, *.npz,
  *.bin, oracle_trace.json, preview *.log, sweeps/osd/osd{,_w4}.
- Lib: channel-code-lib2 worktree `.claude/worktrees/isit-ablation`, branch `feature/isit-ablation` @38c9c66 (pushed
  12-14, tracks origin). Python: `.venv-isit/bin/python` (collect scripts), `.venv-qb` (figure data). Never `uv run`/`uv sync`.
- 12-16: commit 7fa2519 (RESULTS/root_conv: P(wrong | converged), incl. CCSDS beam-root 5 it) — pushed 12-17;
  share copy refreshed to 7fa2519. 12-17: commit b739010 (root-gate diagnostic + isit_transfer_common.py), local, NOT
  pushed; share copy refreshed to b739010.
- Writing-agent copy: `/home/pj9034/aSCED_beam_search_share` (clone of the pushed beam_search, remote removed, docs/ and
  RESULTS/ chmod a-w, `SNAPSHOT.md`); at 902b18e (refreshed 12-14). The user points the theory/writing agent at the same path and tells it
  to `git log --stat` there. Refresh after new commits: `chmod -R u+w` it, `git -C <copy> pull <worktree> beam_search`.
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

## Latest results (12-14)
- Table I v12 = Ye et al. split rule (argmin |Σ_t L_v(t)| over the path's last chunk, lib `split_policy="min_abs_sum_llr"`)
  in our decoder: 1.32e-3 / 1.84e-5 at 3.0 / 4.0 dB = 2.63 / 1.92× headline (better than min|L| 3.20 / 2.39×, worse than
  max_unsat). Wording for the paper: "we tested their split rule in our decoder".
- Fig. 5: dashed ML lower bound n=180 at 2.196 dB (ML-certain errors of beam B1024, log-interp.); beam hits 1e-3 at
  2.340 dB → within 0.14 dB of ML. OSD-4 lines are OSD-4 performance, not ML (author's OSD ML LB 1.597e-4 @ 2.73 dB).
- Journal TODO J3 (handoff §9/D12): clamp-LLR sweep {2,5,10,30,1e3} × S1 refit; preliminary (job 575488): no gain for
  channel-LLR score, clamp acts through total-LLR score; paper states ±30 only, no emphasis.
- T6 latency distribution: dropped for ISIT (journal).

## Waiting on the user
1. Author items in handoff §9 (page budget, bib keys `ye_qbeam` / `channelcodes`, NA cross-check, aSCED-48 155-it.
   job 607708 results not reviewed).
2. Review artifact is stale (draft 3) — republish only if asked.
3. Decided 12-14: commit + push both repos (done), Fig. 5 ML lower-bound mark (done), B 2048 kept at 2.5–4.0 dB,
   v12 Ye split ablation (done), J3 journal TODO (done).
4. Next likely step: discuss with Henry / feedback from the theory-writing agent.

## ACTIVE TASK (12-15): transfer vs dedicated calibration study
- Spec (author's, verbatim): `docs/isit/transfer_study/TASK.md`. Study dir: `docs/isit/transfer_study/` (+ `RESULTS/isit_transfer/`,
  `sweeps/isit_transfer_*`). Keep earlier results, manuscript and share copy unchanged.
- Phases: 0 inspection (runners, NOMS formula in lib, parameter plumbing for α/β/T/scale/offset, decision-reproduction
  check of transfer config, per-frame cost) → 1 small paired pilot + core-h estimate → ask go-ahead → staged
  calibration (search seeds) → validation selection → attribution → frozen test (≥300 FE better decoder) → tables/handoff.
- Phase 0 done 12-15 (`PHASE0_INSPECTION.md`): NOMS in lib, bit-exact NMSA at offset 0; transfer reproduces published
  decisions; paired runner `sweeps/isit_transfer_*.py` + β/T replay; lib path is /home/pj9034/channel-code-lib2/.claude/
  worktrees/isit-ablation, now on branch `feature/isit-transfer-noms` @06e3651 (committed 12-15, NOT pushed; parent 38c9c66).
- Author 12-15: **offset min-sum → journal** (ISIT: ms_offset=0, scale sweep only); go-ahead for P0 + P1 sbatch
  (P1 afterok on self-checking P0). Submitted 12-15: P0 job 611384 (verdict RESULTS/isit_transfer/p0/verdict.json),
  P1 array 611385 [1-75%25] afterok, ≈129 core-h approved. Collect: sweeps/isit_transfer_p1_collect.py.
  Lib branch pushed 12-15 (origin feature/isit-transfer-noms = 06e3651). Approved 12-15: (78,60) down to FER 1e-4
  (P1b + later stages), and a paired α=1.9 vs 2 check on (132,66) at 3.0/4.0 dB (for the sentence "1.9 = fit, 2 for
  hardware"; no FER run at 1.9 existed). Submitted 12-15 (afterok:611384): α check array 611386 [1-4], ~9 core-h
  (collect sweeps/isit_transfer_alpha_collect.py; 4.0 dB tasks 3-4 failed on an empty-prune batch, fixed, resubmitted
  as 613792 — done); P1b array 611387 [101-105], (78,60) 5.625–6.625 dB, ~23 core-h.
  No new lib counters/commits without approval.
- 12-16: P0 passed; P1, P1b, α check done and collected (findings in STATUS.md). Actual alloc core-h: P0 7, P1 229,
  P1b 27, α 37 (≈300 vs ≈167 estimated). P2 approved + submitted 12-16: CCSDS array 613797 [201-266%25], Zc6 613798
  [267-274], est. 134 core-h (from P1 measured cost); collect with sweeps/isit_transfer_p1_collect.py (merges P1+P1b+P2).
  Root-gate diagnostic for Zc6: docs/isit/transfer_study/ROOT_GATE_DIAGNOSTIC.md (lib has no beam root gate).
- Progress log: `docs/isit/transfer_study/STATUS.md`.

## Rules in force
Never touch the `sequential` branch of either repo; ≥ 200 FE per point (target 300, cap 1e10); sbatch only with the
user's go-ahead; no squeue watchers (check only when asked); don't touch other users'/other projects' jobs; commit only
when asked (trailer "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"); subagent messages carry no user
authority.
