# Width round (2027-01-01): shared plan and conventions

Request: `TASK.md` (verbatim). Base commit: beam_search @374b45b. Written by the main session; the author asked for
launches without a plan review.

## Figure mapping (current paper → simulation data names)

The review-2 manuscript (`/home/pj9034/isit_review2/full.txt`) numbered Fig. 1 pruning … Fig. 6 CCSDS (256,128).
The current paper shifts by one (new Fig. 1; CCSDS (256,128) moved out). Matched by data name:

| current paper | data (docs/isit/figures/data) | provenance |
|---|---|---|
| Fig. 2(a) pruning, FER vs B at 3 dB | `fig1a_{S1,unsat,qbeam,genie,osd4}_snr30.dat` | `figures/data/manifest.json`, `make_isit_figure_data.py` |
| Fig. 2(b) error classes at B = 256 | `fig1b_*.dat` | same |
| Fig. 3 5G (132,66) FER + effort | `fig5g_*.dat` | same |
| Fig. 4 rounds | `figrounds.dat` | same |
| Fig. 5 required Eb/N0 at FER 1e-3 (Z_c 6) | `figzc6_*.dat` | same |
| Fig. 6 CCSDS (128,64) | `figccsds128_*.dat`; Task 1 candidates `docs/isit/sec4c_ccsds128/rt2048/figures/data/rt2048_*.dat` | same + `sec4c_ccsds128/` |

Names: S_2 (paper) = "S1" in the simulation (bethe_msg + 2·pm_ch); syndrome weight wt(s) = "unsat"; S_Ye = "qbeam";
genie = prune_genie.

## Work packages

| WP | owner | scope | outputs (all new, nothing existing overwritten) |
|---|---|---|---|
| W5G | subagent | §1 5G width study: B 256 (W 64 vs 128), B 2048 (W 64 vs 1024), fixed parameters, identical test frames per SNR; priority 3.0 / 4.0 dB, then 2.0–4.5 dB under the coverage rule; effort statistics | `sweeps/isit_w5g_*`, `RESULTS/isit_w5g/`, `docs/isit/width_round/w5g/` |
| F2A | subagent | §2 Fig. 2(a) grid at 3 dB: B 32…2048 for unsat, qbeam, S1, genie with W = min(W0, 64) | `sweeps/isit_f2a_*`, `RESULTS/isit_f2a/`, `docs/isit/width_round/f2a/` |
| WCC | subagent | §1 CCSDS β/W isolation (B 2048, W {64, 1024} × β {5, 6.5}, 3.0 / 3.5 dB, missing controls only) and §2 Fig. 6 completion (4.25 dB and beyond for the three W 64 BSD-2048 configurations; BSD-256* 2.0 dB reuse; audit) | `sweeps/isit_wcc_*`, `RESULTS/isit_wcc/`, `docs/isit/width_round/wcc/` |
| MAIN | main session | audit of Fig. 3 (existing curves), Fig. 4, Fig. 5 brackets; coverage checklist `COVERAGE.md`; status `STATUS.md`; merge, commit, share | `docs/isit/width_round/{STATUS,COVERAGE}.md` |

Overlap: F2A's S1 B = 2048 / W = 64 point at 3 dB and W5G's B = 2048 / W = 64 baseline at 3 dB are the same
configuration. If both use the same frames, the second one may reuse the first after checking identical readback;
a duplicate run is acceptable and then serves as a bit-identity check.

## Rules for every WP

- **Preserve existing results:** never modify existing files under `RESULTS/`, `docs/isit/figures/`, `sweeps/` or
  `docs/`; create new files only in the WP's own paths. `docs/isit/figures/data` must stay unchanged:
  `cd docs/isit/width_round && md5sum -c figdata_md5_before.txt`.
- **No manuscript edits, no plotted-curve replacement.** Candidate `.dat` files go into the WP's own
  `docs/isit/width_round/<wp>/figures/data/`.
- **Commits:** none by subagents (the main session commits). No pushes. Never touch the `sequential` branch of either
  repository.
- **Python:** `/home/pj9034/aSCED/.claude/worktrees/beam_search/.venv-isit/bin/python` with `PYTHONDONTWRITEBYTECODE=1`;
  never `uv run` / `uv sync`. Submit with sbatch from a clean shell
  (`env -i HOME=$HOME PATH=/usr/bin:/bin:/usr/local/bin bash -lc '…'`; conda hooks fail under `set -u`).
- **Library:** reuse an existing verified build (e.g. overlay 06e3651 `isit-transfer-noms`, `.so` md5
  26032045a3a0721e2de570a79ba45a33, used by Task 1), or the build that produced the reused baseline. Before any new
  curve, prove bit identity of your code path against a stored result of the same configuration (as Task 1 §3).
  No library changes.
- **Streams:** existing role IDs 0–12 are taken. New roles if needed: W5G 13–15, F2A 16–17, WCC 18–19. Test frames
  stay test frames; no tuning on them.
- **Measurement (TASK §3):** ≥ 300 FE per new point; keep valid published points with ≥ 200. Record FER (Clopper–
  Pearson 95 %), frames, FE, no-codeword / wrong-codeword, ML-type; effort mean / p99 / p99.9 / max with and without
  scoring (1 BP-iteration equivalent per Bethe score evaluation); peak concurrent decoders; parallel BP iteration
  depth (latency). Observed maxima separately from theoretical bounds. Paired comparisons on common frames:
  discordant counts, exact McNemar, 95 % CIs; label full-curve vs shared-portion estimates; horizontal gains only at
  bracketed FERs; effort at equal SNR.
- **Coverage rule (TASK §2):** from the left axis limit, fill interior points, continue until the right axis limit or
  a measured FER ≤ 1e-5 (a point like 1.08e-5 does not qualify), whichever comes first. A closer intermediate SNR
  (e.g. 4.25 dB) may bracket 1e-5 more economically. Existing points beyond the threshold are kept.
- **Resources:** cluster partition `all` (idle at launch: ~2770 cores). Concurrency caps (32-CPU tasks or the
  equivalent): W5G ≤ 30, F2A ≤ 12, WCC ≤ 18. Soft budgets: W5G 2500, F2A 800, WCC 1000 core-h. Estimate before
  submitting. If an estimate exceeds the budget, run the priorities first and report the rest instead of submitting it.
  Measure actual cost with sacct (CPUTimeRAW).
- **Monitoring:** each WP waits on its own jobs only, resubmits failed shards (same seeds, same batches), and never
  cancels other people's jobs.
- **Status:** each WP keeps a resumable `docs/isit/width_round/<wp>/STATUS.md` (stage, job IDs, what is done, the
  exact next command) and a `files_to_commit.txt` (small files only: scripts, manifests, reports, candidate `.dat`,
  summary / provenance JSON; no raw dumps, no npz, no logs).
- **Write location:** if a write into the beam_search worktree is refused by the permission system, do not work around
  it: write the same relative layout into `/home/pj9034/aSCED/.claude/worktrees/sim-orchestrator-6e0478/width_round/`,
  and say so in STATUS and in the final report.
- **Review priorities:** the five review-2 priorities stay open for the coauthors; do not act on them.
