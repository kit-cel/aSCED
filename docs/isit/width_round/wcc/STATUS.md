# WCC status (resumable) — CCSDS (128,64) β/W isolation + Fig. 6 completion

Owner: WCC subagent of the width round (2027-01-01). Request: `../TASK.md`; conventions: `../PLAN.md`.
Base: beam_search @374b45b (read only). Library overlay 06e3651 (`isit-transfer-noms`), `.so` md5
26032045a3a0721e2de570a79ba45a33; python `.venv-isit` (never `uv run`).

## Where the files are

The Write tool refused writes into the beam_search worktree ("session is isolated in the worktree
sim-orchestrator-6e0478"), so, per PLAN.md, every WCC file is written 1:1 into the mirror tree
`/home/pj9034/aSCED/.claude/worktrees/sim-orchestrator-6e0478/width_round/` (`sweeps/isit_wcc_*`,
`RESULTS/isit_wcc/`, `docs/isit/width_round/wcc/`). The scripts import the Task 1 modules read-only from
`beam_search/sweeps` and read the Task 1 TEST results read-only from `beam_search/RESULTS/sec4c_rt2048/test/raw`.
Nothing in beam_search was modified (an empty `docs/isit/width_round/wcc/` created by a test `mkdir` was removed
again). Jobs are submitted from the mirror root, so `SLURM_SUBMIT_DIR` = mirror root.

## Stage

**DONE (phase 2), 2027-01-01 10:50 CET.** All jobs completed, none failed, no extension needed. Report: `REPORT.md`;
summary `RESULTS/isit_wcc/summary.json`, provenance `RESULTS/isit_wcc/provenance.json`, candidate data
`figures/data/wcc_*.dat`, commit list `files_to_commit.txt`. Next (main session): copy the commit list from the mirror
into beam_search and commit.

| job | what | rows (manifest `sweeps/isit_wcc_manifest.csv`) | result | core-h (sacct) |
|---|---|---|---|---|
| 623419 | verification (`sweeps/isit_wcc_verify.py`) | – | PASS (bit identity on 4 stored Task 1 TEST batches; controls β-only; BSD-256* 2.0 dB reuse) | 1.16 |
| 623420 (array 1–9) | Goal A controls `bsd2048rt_b6.5`, `bsd2048rtW_b5` (+ `bsd2048rt` on the 50 moreW batches) | 1–9 | all four cells ≥ 339 FE on 640k (3.0 dB) / 7.04M (3.5 dB) common frames | 51.04 |
| 623421 (array 101–109) | Goal B `bsd2048`, `bsd2048b256t`, `bsd2048rt` at 4.25 dB | 101–109 | stopped at 132.66M frames: 444 / 307 / 300 FE, FER 3.35e-6 / 2.31e-6 / 2.26e-6 | 186.36 |

Total 238.6 core-h (estimate 345, soft budget 1000). Wall 10:04–10:45 CET.

## Resume commands (from the mirror root, clean shell)

```
cd /home/pj9034/aSCED/.claude/worktrees/sim-orchestrator-6e0478/width_round
squeue -j 623419,623420,623421 ; sacct -j 623419,623420,623421 --format=JobID%20,State,Elapsed,CPUTimeRAW,MaxRSS
cat RESULTS/isit_wcc/verify/verdict.json | python3 -c 'import json,sys; v=json.load(sys.stdin); print(v["ok"])'
# a failed / timed-out task N (same seeds, same batches; resumable per batch):
env -i HOME=$HOME PATH=/usr/bin:/bin:/usr/local/bin bash -lc 'cd /home/pj9034/aSCED/.claude/worktrees/sim-orchestrator-6e0478/width_round && sbatch --array=N --job-name=isit_wcc_A sweeps/isit_wcc_array.sbatch'
# Goal B exhausted (shard json "exhausted": true): raise B1_425 in sweeps/isit_wcc_generate_manifest.py, regenerate,
#   resubmit 101-109 (resume keeps done batches; the batch sha1 check then needs the new n_batches)
# Goal B FER at 4.25 dB still > 1e-5 for a curve: add 4.5 dB rows (same decoders, source range) and submit
```

## Checks done in phase 1

- Local `--skip-decode` verification (`RESULTS/isit_wcc/verify/verdict_nodecode.json`): PASS.
  - New controls: readback = parent except `accept_max_discrepancy` (= β L_c) at 3.0 / 3.5 dB.
  - **BSD-256* 2.0 dB reuse: PASS.** The 2.0 dB point of `rt2048_bsd256rt.dat` (RESULTS/isit_ec128, job 620252_1,
    decoder `bsd256rt`, TEST batch 0, 1077 FE / 20000, no-cw 1009 / wrong-cw 68 (ML-type 18), effort 2067.1 / 2336.8
    incl. scoring) has the configuration of `figccsds128_ded256.dat` (job 617121: readback identical except β L_c at
    every SNR 2.5–4.5 dB; same `.so` md5) and the same TEST stream rule: the regenerated 2.0 dB batch 0 and 2.5 dB
    batches 0 / 1 reproduce the stored llr sha1 of both studies, and the 2.5 dB totals of both studies are identical
    (635 FE / 40000, effort 34,135,928).
- Smoke runs of rows 1, 9, 101 (100 frames, local): OK (outputs deleted).
- Verification job 623419: PASS (`RESULTS/isit_wcc/verify/verdict.json`).
- 4.25 dB TEST stream: no `snr4.25` results exist under beam_search `RESULTS/` (first use).

## Fig. 6 audit (axis 2.0–5.0 dB; coverage rule of TASK §2)

| curve (data) | points | FE | reaches | status |
|---|---|---|---|---|
| NMSA-155 (`figccsds128_bp155`) | 2.0–5.0 | 300–1570 | right axis limit (5.0 dB, 1.46e-5) | ☑ complete |
| BSD-256 (`figccsds128_beam256`) | 2.0–5.0 | 300–452 (2.0 dB: 325 FE, other seed, 4606 fr) | 4.5 dB, 1.50e-6; 5.0 dB kept | ☑ complete |
| BSD-256* (`figccsds128_ded256`) | 2.5–4.5 | 349–635 | 4.5 dB, 1.54e-6 | ☑ complete with the reused 2.0 dB point (verified, 1077 FE) → `wcc_bsd256star.dat` |
| BSD-2048, 5G par. (`figccsds128_beam2048`, paired batches; Task 1 `bsd2048` extended) | 2.0–4.0 | 391–990 / 990–1358 | 4.0 dB 1.44e-5 / 1.39e-5 > 1e-5 | ☑ 4.25 dB: 3.35e-6 (444 FE) → `wcc_bsd2048.dat` |
| BSD-2048, BSD-256* par. (`bsd2048b256t`) | 2.0–4.0 | 805–1093 | 4.0 dB 1.12e-5 | ☑ 4.25 dB: 2.31e-6 (307 FE) → `wcc_bsd2048b256t.dat` |
| BSD-2048, W 64 retune (`bsd2048rt`) | 2.0–4.0 | 818–1083 | 4.0 dB 1.08e-5 (near threshold) | ☑ 4.25 dB: 2.26e-6 (300 FE) → `wcc_bsd2048rt.dat` |
| BSD-2048, W = W0 = 1024, β 6.5, α 1.25 (`bsd2048rtW`) | 2.0–4.0 | 352–426 | 4.0 dB 3.28e-6 | ☑ complete; separate candidate, no new runs → `wcc_bsd2048rtW_W1024_b6.5_a1.25.dat` |
| EC (`figccsds128_ec`) | 2.0–4.0 | 300–776 | 4.0 dB 9.97e-6 (≤ 1e-5 measured, 300 FE; CP upper 1.12e-5) | ☑ audit note only (journal-only per brief) |
| BSD + completion (`bsdc_b1024` / `bsdc_b256` / `bsdc_b256r12`) | 2.0–4.0 | 336–1220 | 4.0 dB 1.16e-5 / 2.69e-5 / 2.53e-5 > 1e-5 | audit note only (journal-only, TASK §2: no runs) |
| ML / OSD-4 (`figccsds128_ml`) | 1.0–4.5 | DB 50 / OSD-4 300 | 4.0 dB OSD-4 5.79e-7 (3.5 dB DB 1.022e-5 does not qualify) | ☑ complete |
| NBP-D, BP-MBS, NN-MBS | literature | – | – | ☑ as reported |

## Deviations / notes so far

- Goal A at 3.5 dB also runs on the 50 Task 1 moreW batches (where only `bsd2048rtW` exists), with `bsd2048rt`
  added there as a third missing control: the W 1024 / β 5 cell is expected at ~290 FE on the 302 common batches
  alone (< 300). The 2×2 is then complete on 7.04M frames at 3.5 dB (302 paired + ext batches, 50 moreW) and on
  640k frames at 3.0 dB (10 paired + 22 ext batches). Batch origins are recorded per batch (`batches_kind`).
- Goal B uses the existing TEST role (id 3) at the new SNR 4.25 dB (seed [20261215, 3, 4250, 3, b]); no new role
  id was needed. All three decoders run on every 4.25 dB frame (common frames); the stop rule waits for the
  lowest-FER decoder, so the two others end with > 300 FE.

## Results in one line each (details: REPORT.md)

- Goal A (shared frames): W effect (W 1024 / W 64) 0.336 / 0.343 at 3.0 dB and 0.286 / 0.295 at 3.5 dB (β 5 / β 6.5);
  β effect (β 6.5 / β 5) 1.004 / 1.022 at 3.0 dB and 1.012 / 1.044 at 3.5 dB (W 64 / W 1024); β 6.5 halves the effort.
- Goal B: Eb/N0 at 1e-5 = 4.058 (transfer), 4.018 (BSD-256* par.), 4.013 (retune), 3.796 (W = W0 = 1024, β 6.5).
- Coverage: every in-house Fig. 6 curve complete (EC, BSD + completion: journal-only audit notes).
