# WP F2A status: Fig. 2(a) width grid at 3 dB (resumable)

Scope: the Fig. 2(a) bullet of TASK §2 plus TASK §3 measurements. The data are `fig1a_*_snr30.dat`. The setup is
5G BG2 (132,66) at 3.0 dB with B ∈ {32, 64, 128, 256, 512, 1024, 2048}, W0 = B/2 and W = min(W0, 64). The four
curves are unsat (wt(s)), qbeam (S_Ye), S1 (paper S_2) and the genie. No new OSD-4 runs. The W = W0 study belongs
to W5G.

**Write location (deviation, PLAN rule):** the permission system refused the Write tool in the beam_search worktree,
so every F2A file lives in the **mirror tree**
`/home/pj9034/aSCED/.claude/worktrees/sim-orchestrator-6e0478/width_round/`, using the same relative layout
(`sweeps/isit_f2a_*`, `RESULTS/isit_f2a/`, `docs/isit/width_round/f2a/`). I briefly created, and then removed, two
empty directories in beam_search. Nothing in beam_search was changed. `figdata_md5_before.txt`: 67/67 OK at launch.

## Stage

**Complete (2027-01-01 10:30 CET).** Phase 1 was verified and launched at 10:07. In phase 2, all 24 tasks of job
623422 COMPLETED with no resubmissions and no top-ups (every point has ≥ 396 FE). The full bit-identity check
passed, the W5G overlap is identical, and the collection is done. Results are in **`REPORT.md`**. The committable
list is in `files_to_commit.txt`. Cost: 66.6 core-h (sacct CPUTimeRAW).

Nothing is pending for F2A. To rebuild the summary, run from the mirror root:
`/home/pj9034/aSCED/.claude/worktrees/beam_search/.venv-isit/bin/python sweeps/isit_f2a_collect.py`

## Design (why all 28 points are run on one frame set)

- The plotted points come from several samples. S1 B 32/64/256 come from the revision decode_batch runs on stream
  role 5 (batches [0,50) × 20000 at 3.0 dB), which can be regenerated bit for bit. The unsat, qbeam, S1 B 128 and
  genie B 128 points come from T 1000 `Simulation_Env` runs (default seed, 32 threads, stop at ≥ 300 FE, no
  per-frame records). Genie B 256 comes from the Table I ablation (simulate, seed 2026121030). The simulate samples
  cannot be regenerated frame by frame through the decode_batch path.
- **Therefore all four scores × seven widths run on the role-5 frames**: batches [0,75) × 20000 = 1.5e6 frames,
  the same for every point. Shard 0 = [0,50) = exactly the frames of the plotted S1 B 32/64/256 points and of the
  Fig. 3 headline at 3 dB. Shard 1 = [50,75) extends the same stream. The existing simulate-sample points keep their
  values and get matched controls on these frames. They serve as cross-checks, and their CIs are compared in the
  report.
- At B = 256 the candidate Fig. 2(a) uses the Table I ablation values, as the author asked. The role-5 B 256 runs
  are matched controls that keep the common-frame grid complete.
- Code path: `sweeps/isit_f2a_run.py` imports the verified `isit_rev_beam_run.py` unchanged from beam_search. It adds
  the 28 variants, score-specific config asserts for unsat/qbeam/genie, and the unsat prune-step reconstruction
  (the lib's scored counter is 0 there). Lib: isit-ablation @06e3651 noms overlay, .so md5 26032045…
- Scoring charge: S1 and genie get +1 BP-iteration equivalent per Bethe-scored candidate. unsat and qbeam get none,
  as in Table I. For qbeam the "effort_incl" histogram holds effort + ranked candidates, which is not the charged
  effort.

## Pre-launch verification (done)

- `RESULTS/isit_f2a/bitid_smoke.json`: the F2A code path reproduces the stored revision shards **bit for bit** on
  batches [0,2) (40k frames). The check covers S1_B32 vs B32 (38 FE), S1_B64 vs B64 (25 FE) and S1_B256 vs B256
  (16 FE). It compares all 18 arrays: per-frame records of the 16,021 split/failed frames, the non-split effort
  histograms, and the error frames (gid, LLR, sent word, output, class).
- Every unsat / qbeam / genie variant passed its config asserts at B 32 and B 2048. The local exercise run used
  1500 private frames per variant, which no reported run uses. End-to-end `main()` test on a private mini manifest
  (scratchpad): OK.

## Audit of the existing `fig1a_*_snr30` points (config vs the curve definition)

| curve | B | source | W / W0 | match? |
|---|---|---|---|---|
| S1 | 32, 64 | isit_revision B32 / B64 (role 5, T 155) | 16/16, 32/32 | yes |
| S1 | 128 | prune_scores 0001 (T 1000, simulate) | 64/64 | yes (config); other frames |
| S1 | 256 | isit_revision B256 (role 5) = Fig. 3 sample | 64/128 | yes |
| unsat | 128–2048 | beam_fpw 0001/0005/0009/0013/0017 (T 1000) | 64/B/2 | yes (no prune score = v04) |
| unsat | 32 (not plotted) | beam_fpw 0021 bw16 fpw16 (T 1000) | 16/16 | yes, exists but is not plotted |
| qbeam | 128, 256, 2048 | prune_qbeam 0001/0005/0009 (T 1000) | 64/B/2 | yes (= v05) |
| genie | 128 | prune_scores 0029 "GA" | 64/64 | **no**: genie with **unsat** ranking of the other paths (prune_score ''); the curve's B 256 point (v11) ranks them by S1. Rerun as genie_B128 (v11). |
| genie | 256 | isit_ablation 0023 (v11) | 64/128 | yes |

Missing before this round: S1 512/1024/2048, unsat 32 (run exists, unplotted)/64, qbeam 32/64/512/1024, and genie
32/64/512/1024/2048 (plus 128, because of the mismatch above).

B = 256 samples: Table I (ablation v00 / v04 / v05 / v11) used simulate with seed 2026121030, 32 threads, target
300 FE. It gives S1 5.00e-4 (420 FE / 840,386), unsat 7.74e-4 (435 / 561,737), qbeam 8.22e-4 (449 / 546,468) and
genie 2.99e-4 (444 / 1,484,718). The Fig. 3 sample at 3 dB is the revision run on role 5 batches [0,50), giving
S1 4.44e-4 (444 FE / 1e6). The configuration is the same. Ratio 1.13 ≈ 1.8σ, i.e. noise (handoff §5).

## Jobs

| job | tasks | content | est. core-h |
|---|---|---|---|
| **623422** (array 1-24%12, 32 CPU, 2 h limit) | 1-12 | shard 0 = batches [0,50): per score {B32,64,128,256}, {B512,1024}, {B2048}; task order S1 (1-3), unsat (4-6), qbeam (7-9), genie (10-12) | 79.3 |
| | 13-24 | shard 1 = batches [50,75): same grouping | 39.6 |

Estimate: 118.9 core-h of compute (`RESULTS/isit_f2a/cost_estimate.json`). The largest task is 7.8 core-h, about
15 min wall. Expected finish is about 10:45 CET if the queue stays free (12 tasks started at 10:06).

## Phase 2 record

- sacct: 24/24 COMPLETED, 66.56 core-h total. The longest task was task 8 (qbeam B 512 + 1024, shard 0) at
  14.4 min.
- `RESULTS/isit_f2a/bitid_full.json`:
  - S1_B32 / B64 / B256 shard 0 are identical to the revision shards (all JSON aggregates and npz arrays; LLR
    digest e0508f64…).
  - W5G `RESULTS/isit_w5g/raw/revision/snr3/B2048_W64__b000000_000050` is identical to F2A S1_B2048 shard 0 (JSON
    and npz).
  - `…__b000050_000100` has identical error sets on the common batches [50,75).
- Collector: `sweeps/isit_f2a_collect.py` writes `RESULTS/isit_f2a/{summary.json, summary.md, provenance.json}` and
  `figures/data/*_cand_{tableI256,common}.dat`.

## Open questions / flags

These are for the coauthors; no action was taken. See REPORT §8.
- On paired frames, S1 B 256 / wt(s) B 2048 = 1.095 [1.044, 1.145].
- Candidate variant (a) puts the Table I value at B 256, which makes the S1 curve non-monotonic there.
- The published genie B 128 point is a different configuration (wt(s)-ranked genie). It is kept untouched and the
  difference is documented.
