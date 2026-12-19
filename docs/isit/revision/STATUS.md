# ISIT revision simulations — status (started 2026-12-17)

Request: writing agent's "Simulation request for the ISIT revision" (items 1–7), pasted by the author 2026-12-17
(verbatim copy: `REQUEST.md`). Results land in `RESULTS/isit_revision/`; scripts `sweeps/isit_rev_*`, `sweeps/isit_gasced5_run.py`.

## Author decisions (2026-12-17)
- Budget option A: all approved runs (~890 core-h est.) + an aSCED-384 5-it-gate **pilot**; full aSCED-384 sized from the
  pilot and asked again before submission.
- **300 FE per point is sufficient** (also for the Table I paired comparisons; the 3000-FE target is not run — cost of
  3000 FE for all curves is reported as an estimate only: ~14,200 core-h fresh / ~12,900 top-up).
- Off-by-one BP iteration counter: fix (lib commit 387bed1) cherry-picked onto 452b949 in a NEW lib worktree + build;
  existing worktrees untouched. Union (beam + aSCED-48) needs the same fix on the beam lib base (06e3651) → separate new
  worktree, same fix.
- 5-it gate: initial BP **stops at the gate** (BP cap 5; converged → BP output; else ensemble, members/caps unchanged).
  Effort = BP it. performed (≤ 5) + member it. (each ≤ 32), no double counting.

## Inventory findings (2026-12-17, read-only)
- T = 1000 beam runs are bit-identical to T = 155 when no frame passes latency 155 (lib: chunk = min(5, T − used); stop
  test before budget break; P0 replay check 611384). Verified 0 frames past 155 for all Fig. 1(a) #unsat / qbeam / genie
  points and S1 B128/B256; Fig. 2 B256 3.0–4.5 dB (beam_cap 3.5 dB: 1 error frame at latency 160 → FE ∈ [435, 436]);
  union 3.5–4.5 dB. Not exact: S1 B32 (21 | 18 error frames past 155), S1 B64 (6 | 1) → rerun.
- Old gated aSCED (job 607673 / 607768, sweeps/isit_gasced_run.py, lib 452b949): BP-32 runs to the end, gate applied
  afterwards (`it > 8`), BP it. 9–33 counted on gated frames; non-converged BP and members count cap + 1 (33).
  NMSA-155 (bp155) counters already corrected in the runner; beam chunks (`run_chunk`) clean.
- Gate activation (exact, BP histograms) 2.0…4.5 dB: 8-it 0.455/0.255/0.112/0.038/0.0094/0.00174; 5-it
  0.784/0.609/0.399/0.216/0.092/0.0306.
- Union effort stored = BP-only; scoring not recorded per frame → rerun.
- Item 7: 5 dB total converged within 5 it. known (55,963,003 / 56,399,326, bp155 job 607680, cap-155 histogram);
  incorrect-converged count needs a run (~1.5e9 frames).
- Table I scoring units (S0/S2 only): changes qbeam 0.997/0.999 → 0.955/0.988, channel LLR 1.043/1.005 → 0.994/0.993,
  SCL PM 1.019/1.001 → 0.975/0.989 (effort ratio vs headline, 3/4 dB); no rerun.

## Progress
- 12-17: runners/manifests being prepared (no jobs submitted yet).
- 12-17 item 5 (CCSDS): CCSDS128 2.0 dB done locally — beam B256 (T155, seed 2026121720, 8 thr) 325 FE / 4606 fr, FER
  7.06e-2, effort 2465 BP / 2811 incl. scoring; NMSA-155 1570 FE / 5000 fr, FER 0.314 (RESULTS/isit_revision/ccsds/).
  Submitted: B2048 T155 (256,128) 2.5–4.0 dB = job 617177 [2-5] (64G, est. 70–120 core-h); EC 4.0 dB top-up +100 FE
  = job 617178 (est. ~165 core-h). Collect: sweeps/isit_rev_ccsds_collect.py.
- 12-17 items 1/2/7 (aSCED): lib worktree channel-code-lib2/.claude/worktrees/bpcount-fix, branch fix/bpcount-on-452b949
  @e756c3e (= 452b949 + cherry-pick 387bed1, local only), overlay build/bpfix-cp312/pkg, .so md5 62754bc853fd6c022a0df0dfb25beb54.
  Small-sample check (scratchpad impl_l/VERIFY_bpfix_summary.json): decisions bit-identical to 452b949 (BP-32, BP-5,
  ensemble, every member); non-converged BP-32/BP-5/member now 32/5/32 (was 33/6/33); old − new ensemble effort =
  #non-converged members exactly (aSCED-48 3.0 dB 20k fr, 2.0 dB 4k fr; aSCED-384 3.0 dB 400 fr). Paper uses asced48_fp.
  Runner sweeps/isit_gasced5_run.py (BP cap 5, stops at the gate). Submitted: aSCED-48 2.0–4.5 dB job 617182 [1-6]
  (est. 25–45 core-h); aSCED-384 pilot job 617183 [1-6] (~12 core-h; projected full run ~640 core-h → ask author);
  item 7 root count BP-5 at 5.0 dB, 1.5e9 frames, job 617184 [1-8] (~27 core-h; collect sweeps/isit_rev_root5_collect.py).
- 12-17 items 2/3/4/6 (beam, decode_batch, stream role 5 "revision", per-frame records for split/error frames):
  runner sweeps/isit_rev_beam_run.py (+ generate_manifest, collect → RESULTS/isit_revision/beam/summary.{json,md}).
  Variants: B256 headline, B256_T105, B64, B32, v02_nostate, v10_tc8, union. Union lib: channel-code-lib2 worktree
  union-bpfix, branch fix/isit-union-bpfix @6fbc291 (= 06e3651 + cherry-pick 387bed1, local), build union-cp313, .so md5
  28856482215c33273c4f908322c1dfb9; beam bit-identical to the abl build, aSCED decisions identical, aSCED effort
  ≤ 48·32 (old − fix 0..48 per frame). Smokes: decode_batch = Simulation_Env replay bit-identical (v00 3 dB, v02 4 dB,
  v10 2 dB); T105 vs T155 2.0 dB 20k fr: 302/302 FE, 0 discordant. Submitted: job 617202 [1-5,8,9,12-19] (32 cpu) +
  617203 [6,7,10,11] (8 cpu), est. 243 core-h total.
- Running total est. ≈ 610 core-h of the approved ~890 (aSCED-384 full run not included; needs author go-ahead).

## Results (collected 2026-12-18; all jobs COMPLETED)
- Bethe paired FER (617157): cur ≡ cp (0/0, 0/0, 0/1 discordant); α 2 ≥ α 1 → BETHE_PRIOR_CHECK.md §5.
- CCSDS (RESULTS/isit_revision/ccsds/summary.json): B2048 T155 (256,128) FER 1.103e-2 / 8.02e-4 / 2.54e-5 / 3.45e-7 at
  2.5–4.0 dB (444/431/335/300 FE), effort incl. scoring 2040 / 342 / 36.7 / 4.71 (T1000: 1.02e-2 / 8.53e-4 / 2.56e-5 /
  3.59e-7, same within noise); EC 4.0 dB pooled 300 FE / 1.616e9 fr = 1.857e-7 (was 1.81e-7 at 200 FE), 623 core-h total.
- aSCED-48 5-it gate, fixed counters (617182): FER 6.52e-2 / 1.95e-2 / 3.57e-3 / 4.80e-4 / 4.68e-5 / 2.63e-6, gate rate
  0.780/0.608/0.399/0.216/0.092/0.0305, mean effort incl. BP 1056 / 805 / 522 / 282 / 122 / 42.4 at 2.0–4.5 dB
  (313/303/358/304/335/311 FE); BP-converged-wrong FE 0 at every point. 8-it gate (old counters): FER 3.50e-3 @3, 4.38e-5 @4,
  effort 665/368/162/56.6/16.8/5.83.
- aSCED-384 pilot (617183): 2.0 dB 3.06e-2 (327 FE, effort 9406), 2.5 dB 6.80e-3 (308 FE, 7328) DONE; 3.0–4.5 dB
  pilot-only (72/12/1/1 FE). Full run to 300 FE at 3.0–4.5: est. ~850 core-h (4.5 dB ~590; up to ~1,400 if FER drops
  to 0.6× the 8-gate value) → author decision.
- Item 7 (617184): BP cap 5, 5.0 dB, 1.5e9 frames: converged 1.4884e9, incorrect converged 4 (2.7e-9, 95% CI
  [7.3e-10, 6.8e-9]), not converged 1.16e7.
- Beam (RESULTS/isit_revision/beam/summary.md): all points ≥ 300 FE. T105 ≡ T155 on identical frames (3.0 dB 1e6 fr:
  444/444, 0/0 discordant; 4.0 dB 4e7 fr: 404/404, 0/0). Table I paired: tc8 vs headline 3.0 dB 321 vs 359 FE
  (only-headline 44 / only-tc8 6, McNemar p 3e-8, headline/tc8 1.118 [1.079, 1.143]); state VNs excluded 4.0 dB 459 vs
  404 (231 / 176, p 0.007, headline/nostate 0.880 [0.802, 0.967]). Union BP-only / incl. scoring effort
  192.3/197.3, 48.5/49.3, 11.07/11.16, 4.258/4.264 at 3.0–4.5 dB; union FER 3.40e-4 / 4.21e-5 / 5.37e-6 / 6.20e-7.
- 12-18 author: aSCED-384 at 200 FE (3.0–4.5 dB) → job 617756 [1-8] (shards: 3.0/3.5 1×200, 4.0 2×100, 4.5 4×50 FE,
  seeds 2026121801–08, est. ~570 core-h; outputs gasced5/asced384_fp/snr*__shard*.json). Package update started now
  (aSCED-384 3.0–4.5 dB stays 8-it gate, flagged, until 617756 is collected).
- 12-18 package update done (uncommitted; share copy NOT refreshed): figure/table generators, .dat, previews, FIGURES.md /
  TABLES.md / handoff / package README (changes tagged [rev 12-18]), `REVISION_RESULTS.md` (+ `REVISION_TABLES.md`,
  `make_revision_numbers.py`), root-conv 5.0 dB row (`RESULTS/root_conv`, package `tables/ROOT_CONV.md`),
  `notes/BETHE_PRIOR_CHECK.md` in the package; snapshots `figures/data_pre_revision/`, `tables/pre_revision/`.
  617756 at update time: 3.0 dB done (270 FE, 1.055e-3, effort 4818 → plotted, unflagged); 3.5–4.5 dB running
  (8-it. points flagged). When it finishes: figures `build_previews.sh --data`, `make_revision_numbers.py`,
  `sync_package.sh --check`, re-word D9.
- 12-18: package update committed ab785cf (local, not pushed); share copy refreshed to ab785cf. Remaining: aSCED-384 3.5–4.5 dB (617756) → rerun build_previews.sh --data, make_revision_numbers.py, sync_package.sh --check, re-word D9, commit, refresh share.
- 12-18: transfer-study files committed (p1/val summary.json not committed: 28.7 / 3.8 MB replay grids; regenerate with sweeps/isit_transfer_p1_collect.py [--out RESULTS/isit_transfer/val]). Pushed beam_search + lib branches fix/bpcount-on-452b949, fix/isit-union-bpfix, feature/bethe-clamp-prior.
- 12-19: 617756 complete (3.5 / 4.0 / 4.5 dB: 200 / 200 / 204 FE, 9.02e-5 / 7.19e-6 / 5.32e-7) → folded into Fig. 2
  (no squares left), tables regenerated; D9 final numbers: FER B256 / aSCED-384 0.46 / 0.42 / 0.42 / 0.70 / 1.40 / 2.09,
  effort 0.104 … 0.0106, +0.23 / +0.10 / −0.07 dB at 1e-3 / 1e-4 / 1e-5 (wording awaits the author). 8-it.-gate refresh
  with the fixed counter (job 617765) added as `fig5g_asced{48,384}g8f.dat` (not plotted; FER = old 8-it. runs, |z| ≤ 1.93).
