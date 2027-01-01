# W5G status: fixed-parameter 5G width study (resumable)

Scope: TASK §1 (5G part), §2 Fig. 3 bullet, §3 measurement. Conventions: `../PLAN.md`. Base: beam_search @374b45b.

## Where the files are

The Write tool is confined to the agent's session worktree and refused a write into beam_search. Per PLAN.md, every
W5G file is therefore written with the same relative layout into the mirror tree
`/home/pj9034/aSCED/.claude/worktrees/sim-orchestrator-6e0478/width_round/` (`ROOT` below):
`sweeps/isit_w5g_*`, `sweeps/logs/isit_w5g/`, `RESULTS/isit_w5g/`, `docs/isit/width_round/w5g/`. The scripts import
the existing ISIT modules read-only from the beam_search `sweeps/`; every output path is absolute (ROOT-based).
Nothing in beam_search was modified. (An empty directory `docs/isit/width_round/w5g` created in beam_search by the
write probe was removed again.) To land: copy the paths in `files_to_commit.txt` 1:1 into beam_search.

## Stage

**DONE (2027-01-01 10:40 CET).** Phase 1 (10:08): verified, all points launched. Phase 2 (10:31–10:40): all 57
tasks of 623451 COMPLETED (no failures, no resubmission), every point ≥ 870 FE (no top-up), all three new curves
clear FER 1e-5 at 4.0 dB (95 % upper bound < 1e-5, so no 4.5 / 4.25 dB), F2A bit-identity check passed, collected.
Results: `REPORT.md`; numbers `RESULTS/isit_w5g/summary.json`; provenance `RESULTS/isit_w5g/provenance.json`;
candidate `.dat` in `figures/data/`. Actual cost 177.1 core-h (sacct). Nothing left to run.

## Design

- Code path: `sweeps/isit_w5g_run.py` imports `isit_rev_beam_run.py` (the runner of the published BSD-256 3.0–4.5 dB
  points, jobs 617202/617203) unchanged and only registers the widths: `B256` (W 64, W0 128; = published headline),
  `B256_W128` (W 128, W0 128), `B2048_W64` (W 64, W0 1024), `B2048_W1024` (W 1024, W0 1024). Everything else is
  the `v00_headline` ablation row, asserted on the bound config (NMSA 0.75, S1 α 2, β 5, K 5 / 64 distinct, T 155,
  I 5, L_split 30, max_unsat, inherited messages, prune after the chunk, no completion, no concurrency cap).
- Frames: stream `revision` (role 5) = the frames of the published BSD-256 points at 3.0–4.5 dB. At each SNR every
  variant decodes the same batch range (paired range). Batch sizes as in the revision runs (3.0 dB 20000, 3.5 dB
  50000, 4.0 dB 200000); 2.0 dB 5000, 2.5 dB 20000 (no role-5 runs existed there).
- B256 reuse: on the published batch ranges (3.0 dB [0,50), 3.5 dB [0,104), 4.0 dB [0,200)) the stored
  `RESULTS/isit_revision/beam` B256 results are reused (verified below); B256 is decoded only on the extension
  batches of the paired range.
- **Matched control at 2.0 / 2.5 dB.** The published 2.0 / 2.5 dB BSD-256 points (`RESULTS/isit_extension` 0007 /
  0010) come from the library's internal multi-threaded simulation (sim_seed 2026121220 / 2026121225, target 300 FE);
  their frames cannot be regenerated frame by frame. B256 is therefore decoded on the role-5 paired range at 2.0 /
  2.5 dB as the matched control; the report will give both samples (published = full-curve value; control = paired).
- 4.5 dB: not planned for the new variants. Coverage rule: each new curve stops at the first measured FER ≤ 1e-5;
  4.0 dB is expected to qualify for all three (pilot/prior: B256 W 64 is 1.01e-5 there). If a variant's 4.0 dB FER is
  > 1e-5 (most likely `B256_W128`), phase 2 adds 4.25 dB (or 4.5 dB) for it.
- Overlap with F2A: `B2048_W64` at 3.0 dB batches [0,50) × 20000 of role 5 is presumably F2A's S1 B 2048 / W 64 point
  (same frames if F2A uses the revision stream); a duplicate serves as a bit-identity check.

## Verification (job 623418, cpu-sim01-01, 1.0 core-h; `RESULTS/isit_w5g/verify/verdict.json`) — PASS

- (L) channel-code-lib2 @06e3651 NOMS overlay, clean tree, `.so` md5 26032045a3a0721e2de570a79ba45a33.
- (C) B256 readback and config row at 3.0 / 3.5 / 4.0 / 4.5 dB equal the stored revision readbacks exactly; the
  width variants differ from B256 only in `beam_width` / `first_prune_width` at every SNR 2.0–4.5 dB.
- (F) LLR hash chain over the full published B256 batch range equals the stored one: 3.0 dB [0,50) × 20000, 3.5 dB
  [0,104) × 50000, 4.0 dB [0,200) × 200000.
- (I) Bit identity: this code path re-decodes B256 and reproduces the stored per-frame records (ok, conv, outcome,
  effort, scored, latency, peak, # splits / rounds / prunes, per-step candidates), non-split effort histograms and
  error frames (LLR, word, output, class) exactly: 3.0 dB batches 0–2 (23 FE, 23925 split frames), 3.5 dB batches
  0–1, 4.0 dB batches 0 and 1 (first batches with a frame error), 4.5 dB batch 2.
- A local smoke run (100 frames) and the pilot ran all four variants through every runner assert (prune-step
  reconstruction vs the library's scored-candidate counters, peak ≤ 2·W0).

## Cost pilot (stream `w5g_pilot`, role 13, same job; `RESULTS/isit_w5g/verify/pilot.json`; never reported)

| variant | 2.0 dB core-ms/frame (effort incl. scoring) | 3.0 dB | 4.0 dB |
|---|---|---|---|
| B256 | 38.2 (1002) | 4.02 (121) | 0.298 (7.6) |
| B256_W128 | 53.4 (1322) | 4.50 (140) | 0.330 (7.8) |
| B2048_W64 | 120.8 (2438) | 7.96 (212) | 0.438 (8.6) |
| B2048_W1024 | 167.6 (3725) | 11.30 (245) | 0.565 (9.1) |

## Theoretical worst case per frame (T 155 = root + 30 child rounds of I 5; every path splits, none converges)

| variant | BP it. | scored candidates | incl. scoring | peak | latency |
|---|---|---|---|---|---|
| B256 (W 64, W0 128) | 16,635 | 2,944 | 19,579 | 256 | 155 |
| B256_W128 | 30,715 | 5,632 | 36,347 | 256 | 155 |
| B2048_W64 | 32,635 | 4,352 | 36,987 | 2048 | 155 |
| B2048_W1024 | 215,035 | 38,912 | 253,947 | 2048 | 155 |

## Jobs

| job | what | rows | est. core-h (×1.5 safety) | state |
|---|---|---|---|---|
| 623418 | verification + cost pilot | – | 1.0 (actual) | COMPLETED, pass |
| 623451 | production array, `%30` | P1 3.0 dB: 2–12; P1 4.0 dB: 14–28; P2 2.0 dB: 29–36; P2 2.5 dB: 37–44; P2 3.5 dB: 46–60 | est. P1 130.0, P2 86.4 (total 216); **actual 176.2** (P1 107.9, P2 68.2) | 57 / 57 COMPLETED 10:07–10:31 CET |

Paired ranges (role 5): 2.0 dB [0,20) × 5000 = 100k; 2.5 dB [0,20) × 20000 = 400k; 3.0 dB [0,150) × 20000 = 3M;
3.5 dB [0,400) × 50000 = 20M; 4.0 dB [0,750) × 200000 = 150M frames. Sized so that the strongest variant
(B2048_W1024) expects ≥ ~500 FE (prior FER ≈ 1.2e-2 / 2e-3 / 2.5e-4 / 3e-5 / 4e-6). Manifest:
`sweeps/isit_w5g_manifest.csv` (generator `sweeps/isit_w5g_make_manifest.py`; rows append-only). Task ids 1 / 13 /
45 are the reused stored B256 ranges (no job).

## Reproduce / rerun

1. Production (resumable; finished (variant, range) outputs are skipped; same seeds / batches):
   `env -i HOME=$HOME PATH=/usr/bin:/bin:/usr/local/bin bash -lc 'cd ROOT && sbatch --array=<rows>%30 sweeps/isit_w5g_array.sbatch'`
2. Collect (about 1 min, reads the stored B256 shards of beam_search `RESULTS/isit_revision/beam` read-only):
   `env -i HOME=$HOME PATH=/usr/bin:/bin:/usr/local/bin PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation/build/noms-cp313/pkg /home/pj9034/aSCED/.claude/worktrees/beam_search/.venv-isit/bin/python sweeps/isit_w5g_collect.py`
   then `python3 sweeps/isit_w5g_tables.py` (REPORT §9 tables = `RESULTS/isit_w5g/report_tables.md`).
3. Land: copy `files_to_commit.txt` into beam_search; raw shards (`RESULTS/isit_w5g/raw/`, npz) and logs stay
   uncommitted. Published figure data unchanged (`md5sum -c figdata_md5_before.txt` passes, 10:35).
