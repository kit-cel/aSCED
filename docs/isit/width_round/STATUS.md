# Width round: status (resumable)

Started 2027-01-01 by the main session from beam_search @374b45b. Request: `TASK.md`. Plan: `PLAN.md`. Coverage:
`COVERAGE.md`. Published figure data checksum: `md5sum -c figdata_md5_before.txt` (run in this folder).

| WP | scope | status file | stage |
|---|---|---|---|
| W5G | 5G width study | `w5g/{STATUS,REPORT}.md` | **done** (623418 + 623451, 57/57 tasks, 177.1 core-h); main-session recount of all 20 points (incl. reused published BSD-256 batches) matches `summary.json`; identical batch sets across the 4 variants per SNR |
| F2A | Fig. 2(a) grid at 3 dB | `f2a/{STATUS,REPORT}.md` | **done** (job 623422, 24/24 tasks, 66.6 core-h); main-session recount of all 28 points from raw shards matches; same 75 batches / LLR digests for all 28 |
| WCC | CCSDS β/W isolation + Fig. 6 completion | `wcc/{STATUS,REPORT}.md` | **done** (623419–623421, 238.6 core-h); main-session recount of the new controls and 4.25 dB points matches; all 8 β/W ratios recomputed from raw counts |
| MAIN | Fig. 3 / 4 / 5 audit | this file, `COVERAGE.md` | done: Fig. 3 complete, Fig. 5 bracketed, Fig. 4 no runs |

Resume: read each WP's `STATUS.md` (job IDs and the exact next command). After all WPs finish: spot-check against
raw outputs, check figure-data md5, copy any mirror-tree outputs into beam_search, commit the WPs'
`files_to_commit.txt` entries (force-add small RESULTS summaries only), refresh `/home/pj9034/aSCED_beam_search_share`
(`chmod -R u+w docs RESULTS; git pull --ff-only <worktree> beam_search; chmod -R a-w docs RESULTS`), write the handoff.
The five review-2 priorities stay open for the coauthors.

Notes:
- All three WPs write into the mirror tree; all launched by 10:10 CET 01-01; total estimate ≈ 580 core-h.
- W5G: published BSD-256 results reused at 3.0–4.0 dB (same role-5 frames); at 2.0 / 2.5 dB the published points came from the library's multi-threaded simulate, so BSD-256 W 64 is re-run as a matched control on new frames.
- F2A writes into the mirror tree (beam_search writes were refused by the permission system), as PLAN.md allows; the main session copies it into beam_search at commit time.
- F2A: only the S1 B 32 / 64 / 256 points can be regenerated frame for frame (revision runs, role 5); the other plotted points come from T = 1000 runs without per-frame records, so all 28 points get matched controls on the same frames. The plotted genie B 128 point ranks the other survivors by unsat, the B 256 genie (Table I) by S1; the new runs use the S1 ranking at every B.

**Round complete (2027-01-01).** All WPs done; 482.3 core-h in total. Files copied from the mirror tree into beam_search; handoff in `HANDOFF.md`.
