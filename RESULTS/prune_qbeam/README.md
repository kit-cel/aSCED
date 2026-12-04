# Beam search: the quantum beam-search path score (Ye, Wecker, Delfosse) as prune score

Question: does the beam-pruning score of the quantum-LDPC beam-search decoder of Y. Ye, D. Wecker, N. Delfosse,
"Beam search decoder for quantum LDPC codes", arXiv:2512.07057 (v2, Sec. II and Appendix B Alg. 3, verified
against the html) help as the prune score of our classical beam-search BP decoder (5G BG2 Zc=11, plain H 88x154,
acu_maxunsat esD5K5 decoder, exactly as RESULTS/prune_scores)? Only the prune score is changed; split rule
(max_unsat) and output selection are untouched (the paper branches on argmin |summed LLR| and outputs the
min-weight valid solution; neither is adopted here, so the comparison isolates the score).

## Score

Paper (Alg. 3 l. 22/27): per path, score = sum over unmasked (= unclamped) VNs j of |sum_t Lambda_j(t)| / iters,
Lambda_j(t) = posterior LLR of VN j after BP iteration t of the path's current round, iters = iterations actually
run in that round (early stop counted). Higher = more reliable = keep (top beam_width by largest score).
Ours: round = the path's 5-iteration chunk, Lambda = LLR_total (channel + c2v sum). Lib feature `qbeam` =
-score (lower = keep, like every other prune feature); `prune_score = "qbeam"`, `prune_score_stages = "all"`.
Also evaluated offline (existing dumps): `mean_abs` = mean |LLR_total| over unclamped VNs at the LAST iteration of
the chunk only, and `sum_abs` = (n - n_clamps) * mean_abs (the paper's form without iteration averaging).
The number of unclamped VNs NEVER differs between the candidates of a prune (0 of 7012 / 3464 / 2533 event groups
at 3.0 / 3.5 / 4.0 dB, first and later prunes; one split per path per round, so all candidates have the same
lineage depth): sum_abs and mean_abs rank identically.

Lib: channel-code-lib2 `feature/prune-score-qbeam` @b673d77 (local, not pushed; off feature/prune-scores
@8c49aa0; worktree `.claude/worktrees/prune-score-qbeam`), venv `.venv-qb`. Bit-identical to `.venv-psc` (8c49aa0):
decode_batch codewords / converged / oracle outcome / effort / latency on 4 esD5K5 configs x 6000 frames (24k
frames; bw64 fpw256 3.0 dB, bw16 fpw64 3.0 dB, bw64 fpw64 3.5 dB, bw64 fpw1024 2.5 dB) for the defaults, with the
prune dump on, and for S1 (`linear`, 26 weights): ALL IDENTICAL (sweeps/qbeam_equiv.py, job 595275,
equiv_{psc,qb}.npz). The new dumps (same seed) also reproduce the old dumps' unsat_checks / S1 / mean_abs
losses exactly.

Jobs: 595275 (bit identity), 595277 (dumps, 4 tasks), 595282 / 595344 (offline, old / new dumps), 595285 (FER,
12 tasks, all >= 300 FE, max_transmissions 1e10, none capped). Scripts: sweeps/qbeam_{equiv,dump,offline,collect}.py,
sweeps/generate_qbeam_manifest.py, sweeps/qbeam_{equiv,dump,offline,array}.sbatch, sweeps/qbeam_manifest.csv; the FER
rows use sweeps/prunescore_task_runner.py. Numbers: offline_old.json, offline_new.json, prune_qbeam.json.
Dumps RESULTS/prune_qbeam/dump_*.npz (column subset, 0.6 GB): same seed / batches as RESULTS/prune_scores, i.e. the
same frames (4.0 dB extended from 6M to 12M frames).

## Offline: consistent path lost at the prune, lost/events (within-stage AUC)

Protocol and code of sweeps/prunescore_analyze.py (first-prune events per fpw F / bw, later prunes from the real
bw64 fpw64 3.0 dB run). S2 = clogit_3 with the deployed weights (on the 3.0 / 3.5 dB and 4.0 dB-6M frames the
cross-fitted S2 of prune_scores gives the same counts within +-3).

| SNR | score | F16 bw16 | F64 bw16 | F64 bw64 | F128 bw64 | F1024 bw64 |
|---|---|---|---|---|---|---|
| 3.0 dB (600k fr.) | unsat_checks | 677/2946 (0.712) | 633/1046 (0.719) | 227/1046 (0.719) | 266/616 (0.718) | 98/117 (0.721) |
| | S1 | 283 (0.839) | 299 (0.883) | 59 (0.883) | 106 (0.890) | 45 (0.908) |
| | S2 | 264 (0.850) | 271 (0.899) | 42 (0.899) | 67 (0.912) | 36 (0.940) |
| | mean_abs = sum_abs | 548 (0.738) | 646 (0.745) | 169 (0.745) | 243 (0.736) | 104 (0.751) |
| | **qbeam** | 597 (0.712) | 714 (0.725) | 173 (0.725) | 280 (0.716) | 107 (0.749) |
| 3.5 dB (2M) | unsat_checks | 412/1609 (0.698) | 293/466 (0.697) | 114/466 (0.697) | 130/263 (0.669) | 34/38 (0.674) |
| | S1 | 167 (0.844) | 149 (0.865) | 35 (0.865) | 46 (0.874) | 13 (0.946) |
| | S2 | 151 (0.857) | 126 (0.887) | 28 (0.887) | 34 (0.901) | 12 (0.959) |
| | mean_abs = sum_abs | 335 (0.722) | 310 (0.715) | 93 (0.715) | 125 (0.709) | 38 (0.655) |
| | **qbeam** | 373 (0.697) | 350 (0.699) | 90 (0.699) | 140 (0.694) | 38 (0.649) |
| 4.0 dB (12M) | unsat_checks | 325/1257 (0.687) | 216/332 (0.684) | 81/332 (0.684) | 87/171 (0.676) | 19/21 (0.761) |
| | S1 | 140 (0.835) | 110 (0.848) | 31 (0.848) | 40 (0.862) | 9 (0.906) |
| | S2 | 106 (0.859) | 98 (0.881) | 24 (0.881) | 20 (0.903) | 7 (0.930) |
| | mean_abs = sum_abs | 282 (0.707) | 228 (0.702) | 66 (0.702) | 90 (0.694) | 21 (0.752) |
| | **qbeam** | 295 (0.688) | 241 (0.692) | 65 (0.692) | 93 (0.684) | 20 (0.747) |

Later prunes (real bw64 fpw64 run, 3.0 dB, 300k frames), lost/events first | later: unsat_checks 106/506 |
104/304, S1 26 | 11, S2 16 | 11, mean_abs 69 | 98, **qbeam 80 | 108**.
(Old 4.0 dB dump, 6M frames, F64 bw64: unsat 44/171, S1 17, S2 14, mean_abs 38; all in offline_old.json.)

## FER (Simulation_Env, bw64, every prune, >= 300 FE per point, +-1 sigma Poisson = FER/sqrt(FE))

unsat_checks = RESULTS/beam_fpw (job 593950), S1 = RESULTS/prune_scores (job 594161). Effort = BP iterations summed
over paths per frame; peak = max #paths running one chunk; wall = seconds on 32 CPUs (different nodes, indicative).

| W0 | score | 3.0 dB | 3.5 dB | 4.0 dB | 4.5 dB | effort 3.0/4.5 | peak | wall 3.0/4.5 dB |
|---|---|---|---|---|---|---|---|---|
| 64 | unsat_checks | 9.21e-4 ± 4.4e-5 | 1.37e-4 ± 6.7e-6 | 1.78e-5 ± 9.7e-7 | 1.93e-6 ± 1.1e-7 | 104.0/3.92 | 128 | 40/501 |
| 64 | S1 | 4.89e-4 ± 2.4e-5 | 7.70e-5 ± 3.6e-6 | 1.12e-5 ± 6.2e-7 | 1.12e-6 ± 6.5e-8 | 104.0/3.92 | 128 | 104/998 |
| 64 | **qbeam** | 8.66e-4 ± 4.2e-5 | 1.39e-4 ± 6.8e-6 | 1.92e-5 ± 1.1e-6 | 1.94e-6 ± 1.1e-7 | 104.6/3.92 | 128 | 64/678 |
| 128 | unsat_checks | 7.02e-4 ± 3.4e-5 | 1.15e-4 ± 5.9e-6 | 1.40e-5 ± 7.9e-7 | 1.52e-6 ± 8.7e-8 | 115.5/3.94 | 256 | 57/734 |
| 128 | S1 | 4.44e-4 ± 2.1e-5 | 7.28e-5 ± 3.4e-6 | 9.43e-6 ± 5.3e-7 | 1.06e-6 ± 6.1e-8 | 113.9/3.94 | 256 | 152/1048 |
| 128 | **qbeam** | 7.50e-4 ± 3.6e-5 | 1.25e-4 ± 6.2e-6 | 1.42e-5 ± 7.9e-7 | 1.59e-6 ± 9.1e-8 | 115.5/3.94 | 256 | 102/871 |
| 1024 | unsat_checks | 4.25e-4 ± 2.1e-5 | 5.84e-5 ± 3.0e-6 | 8.22e-6 ± 4.7e-7 | 1.02e-6 ± 5.8e-8 | 205.1/4.04 | 2048 | 227/1202 |
| 1024 | **qbeam** | 4.52e-4 ± 2.1e-5 | 5.83e-5 ± 3.0e-6 | 8.70e-6 ± 4.9e-7 | 1.04e-6 ± 6.0e-8 | 208.5/4.04 | 2048 | 292/1246 |

FE: qbeam 427/422/314/303 (W0 64), 441/414/322/305 (128), 449/373/313/301 (1024). P(consistent path pruned) per
frame, first / later prune, 3.0 dB W0 64: unsat 4.1e-4 / 3.3e-4, S1 1.0e-4 / 1.3e-4, qbeam 2.9e-4 / 4.1e-4.
(No S1 run exists at W0 1024.)

## Interpretation

* qbeam ranks like the baseline unsat_checks (AUC 0.69-0.75 vs 0.67-0.76, S1 0.83-0.91): FER within -6 % / +9 %
  of unsat_checks at every W0 and SNR (mostly inside 1-2 sigma), i.e. 1.7-1.8x (W0 64) and 1.5-1.7x (W0 128) worse than S1.
* Averaging the posterior over the chunk's iterations does not help; it is slightly worse than |LLR| at the last
  iteration (mean_abs, 169 vs 173 losses at F64 bw64 3.0 dB, 69 vs 80 at the real first prune), and both are
  far from S1 (59) because they ignore the channel likelihood of the clamped bits that S1's pm_ch term carries.
* For the paper's sum-over-unmasked-nodes form, the normalization question is moot here: all candidates of a prune
  have the same number of clamps, so sum and mean are the same ranking.
