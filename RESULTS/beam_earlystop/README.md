# Cheap early-stop criteria for the acu_maxunsat beam decoder (Part B)

Lib `feature/beam-tc-earlystop` (channel-code-lib2 worktree `.claude/worktrees/beam-tc-earlystop`, commits
435ac87 + 2d1379e; all new options default-off and bit-identical to 5bfd6e1). New options:
`target_converged_distinct`, `stop_extra_rounds` (K), `accept_max_discrepancy` (D threshold, LLR units),
`freeze_dump_max_records` (diagnostic event dump). Venvs: `.venv-tce` (435ac87, sweeps) / `.venv-tce2` (2d1379e, diag).

## Method
`sweeps/beam_earlystop_diag.py` (sbatch `sweeps/beam_earlystop_diag.sbatch`, job 593756) runs the decoder with
target_converged 64 (distinct) + stop_extra_rounds 10 and dumps every freeze (round, depth, iterations since the
path's last split, min/mean posterior |LLR|, correlation, discrepancy D = sum_{c_i != sign L_ch,i} |L_ch,i|,
#active paths, Taipale-Pursley partial sums, oracle correctness) and the cumulative effort after every round.
Stop rules do not alter the trajectory before they fire, so every rule that stops by round r1+10 (r1 = round of
the first freeze) is replayed **exactly** offline (`sweeps/beam_earlystop_analyze.py`): output = min-D frozen
codeword so far (= ML among them), effort = cumulative BP iterations at the stop round. Checked: the lib rule
(accept D/L_c<=5, K=5) on 20k frames gives the identical FE (28) and effort (84.7) as the offline replay.
D/L_c = sum over flipped positions of |y_i| (SNR-free amplitude units; L_c = 2*10^(SNR/10) here).
"Wrong first selection" = the codeword tc=1 would output (min D among paths frozen in round r1) is not the
transmitted one. Frames that never split (root converges in the 5-iteration first chunk) are identical for all rules.

## Feature separability and rule replays (diag, 400-489 wrong first selections per column)
| feature at first convergence (AUC wrong-vs-correct; 0.5 = useless, <0.5 = lower when wrong) | H_ext bw16 3.5dB | H_ext bw16 4dB | H_ext bw64 4dB | H bw64 4dB |
|---|---|---|---|---|
| disc_over_Lc | 0.991 | 0.989 | 0.987 | 0.983 |
| disc_over_sumabs | 0.993 | 0.990 | 0.989 | 0.984 |
| num_flips | 0.961 | 0.951 | 0.944 | 0.934 |
| effort_r1 | 0.983 | 0.983 | 0.980 | 0.974 |
| r1 | 0.960 | 0.929 | 0.919 | 0.916 |
| depth | 0.960 | 0.929 | 0.919 | 0.916 |
| num_active | 0.959 | 0.929 | 0.919 | 0.916 |
| iters_since_split | 0.747 | 0.819 | 0.830 | 0.815 |
| min_abs_llr_tx | 0.278 | 0.228 | 0.223 | 0.269 |
| min_abs_llr | 0.358 | 0.322 | 0.312 | 0.269 |
| mean_abs_llr | 0.405 | 0.403 | 0.395 | 0.434 |
| ndist_r1 | 0.542 | 0.547 | 0.561 | 0.565 |
| overridden | 0.506 | 0.504 | 0.494 | 0.496 |
| rounds_since_split | 0.500 | 0.500 | 0.500 | 0.500 |

| rule (FER / tc=1, effort / tc=1) | H_ext bw16 3.5dB | H_ext bw16 4dB | H_ext bw64 4dB | H bw64 4dB |
|---|---|---|---|---|
| tc=1 (K=0) | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 |
| K=1 extra rounds | 0.75 / 1.48 | 0.74 / 1.28 | 0.62 / 1.29 | 0.61 / 1.25 |
| K=2 extra rounds | 0.66 / 2.35 | 0.61 / 1.79 | 0.44 / 1.83 | 0.41 / 1.72 |
| K=3 extra rounds | 0.63 / 3.95 | 0.57 / 2.76 | 0.35 / 2.85 | 0.33 / 2.60 |
| K=5 extra rounds | 0.61 / 12.25 | 0.53 / 8.11 | 0.25 / 8.57 | 0.26 / 7.51 |
| K=10 extra rounds | 0.61 / 56.11 | 0.51 / 39.83 | 0.22 / 124.73 | 0.23 / 102.99 |
| tc=2 distinct (cap K=10) | 0.65 / 31.71 | 0.56 / 22.25 | 0.42 / 31.81 | 0.44 / 25.45 |
| tc=4 distinct (cap K=10) | 0.61 / 51.89 | 0.51 / 36.76 | 0.27 / 76.87 | 0.26 / 61.38 |
| tc=8 distinct (cap K=10) | 0.61 / 56.08 | 0.51 / 39.81 | 0.22 / 116.57 | 0.23 / 95.11 |
| tc=2 non-distinct (cap K=10) | 0.65 / 18.78 | 0.56 / 9.49 | 0.42 / 11.65 | 0.44 / 11.04 |
| stop after 2 round(s) w/o new distinct | 0.65 / 2.49 | 0.60 / 1.85 | 0.37 / 2.01 | 0.36 / 1.91 |
| accept if min|LLR| >= q30 else K=5 | 0.80 / 4.63 | 0.74 / 3.29 | 0.60 / 3.52 | 0.54 / 3.19 |
| LIB accept D/L_c<=5 any round, cap K=3 | 0.63 / 1.70 | 0.57 / 1.16 | 0.35 / 1.21 | 0.34 / 1.23 |
| LIB accept D/L_c<=6 any round, cap K=3 | 0.65 / 1.27 | 0.60 / 1.04 | 0.40 / 1.07 | 0.37 / 1.08 |
| LIB accept D/L_c<=5 any round, cap K=5 | 0.61 / 3.03 | 0.53 / 1.49 | 0.26 / 1.71 | 0.28 / 1.76 |
| LIB accept D/L_c<=6 any round, cap K=5 | 0.63 / 1.64 | 0.57 / 1.10 | 0.30 / 1.19 | 0.30 / 1.20 |
| LIB accept D/L_c<=7 any round, cap K=5 | 0.68 / 1.15 | 0.62 / 1.02 | 0.36 / 1.05 | 0.37 / 1.05 |
| (tc=1: FE, FER, effort/frame) | 499, 0.000333, 8.2 | 422, 4.96e-05, 5.2 | 409, 4.31e-05, 5.2 | 403, 3.84e-05, 4.7 |
| (#wrong first selections / frames) | 489 / 1,500,000 | 415 / 8,500,000 | 409 / 9,500,000 | 400 / 10,500,000 |

Reading: the discrepancy of the first converged codeword (D, or D/L_c) separates correct from wrong almost
perfectly (AUC 0.98-0.99; median D/L_c ~3.3-3.7 correct vs ~9-10 wrong). Effort/round/depth to the first
convergence is also strong (AUC 0.92-0.98) but carries the same information. Posterior |LLR| (min / mean) is
weak (AUC 0.22-0.43, i.e. 0.57-0.78 inverted) and "fast convergence after a split" is useless here: every
unconverged path is split every round, so every frozen path converged within the chunk right after its last
split (rounds_since_split == 1 always). The Taipale-Pursley ML certificate never fires (the first codeword has
~10 flips, more than any plausible d_min of this (132,66) code), so it cannot be used.
Plain "keep running K rounds after the first freeze" already gets the full target_converged gain at a tiny
fraction of the effort (tc=8 needs 40-125x tc=1 effort; K=3 needs ~3x), and adding the D accept test
(stop as soon as a frozen codeword has D/L_c <= t, else at r1 + K) cuts the overhead to 1.1-1.8x tc=1.

## Confirmation runs (beamtc rows 49-64, job 593760, 300 FE each; FER/tc1 vs RESULTS/beam_scan, aSCED-48 refs as in beam_tc)
esD{t}K5 = target_converged 64 distinct + stop_extra_rounds 5 + accept_max_discrepancy t*L_c.

| config | rule | SNR | FER | FE / frames | FER/tc1 | FER/aSCED48 | effort | effort/tc1 | ML_ERR | PRUNED | SNF |
|---|---|---|---|---|---|---|---|---|---|---|---|
| H bw64 fpw256 | esD5K5 | 3.0 | 0.000616 | 412 / 668,777 | 0.46 | 0.15 | 137.4 | 7.6 | 110 | 259 | 43 |
| H bw64 fpw256 | esD5K5 | 3.5 | 9.17e-05 | 449 / 4,898,697 | 0.34 | 0.20 | 32.9 | 4.3 | 110 | 249 | 90 |
| H bw64 fpw256 | esD5K5 | 4.0 | 1.06e-05 | 329 / 31,050,212 | 0.25 | 0.24 | 8.3 | 1.8 | 83 | 128 | 118 |
| H bw64 fpw256 | esD5K5 | 4.5 | 1.36e-06 | 301 / 221,306,649 | 0.22 | 0.45 | 4.0 | 1.1 | 69 | 64 | 168 |
| H_ext bw16 fpw64 | esD5K5 | 3.0 | 0.00131 | 468 / 358,525 | 0.74 | 0.33 | 85.7 | 5.2 | 58 | 392 | 18 |
| H_ext bw16 fpw64 | esD5K5 | 3.5 | 0.000197 | 425 / 2,161,305 | 0.62 | 0.42 | 24.6 | 3.0 | 47 | 350 | 28 |
| H_ext bw16 fpw64 | esD5K5 | 4.0 | 2.49e-05 | 322 / 12,919,310 | 0.49 | 0.57 | 7.8 | 1.5 | 33 | 244 | 45 |
| H_ext bw16 fpw64 | esD5K5 | 4.5 | 2.79e-06 | 304 / 108,884,077 | 0.41 | 0.93 | 4.3 | 1.1 | 29 | 211 | 64 |
| H_ext bw64 fpw256 | esD5K5 | 3.0 | 0.000609 | 474 / 778,239 | 0.45 | 0.15 | 140.5 | 7.4 | 148 | 268 | 58 |
| H_ext bw64 fpw256 | esD5K5 | 3.5 | 8.99e-05 | 445 / 4,951,135 | 0.34 | 0.19 | 34.7 | 4.2 | 128 | 232 | 85 |
| H_ext bw64 fpw256 | esD5K5 | 4.0 | 1.27e-05 | 323 / 25,475,196 | 0.30 | 0.29 | 9.0 | 1.7 | 74 | 123 | 126 |
| H_ext bw64 fpw256 | esD5K5 | 4.5 | 1.3e-06 | 301 / 231,739,362 | 0.22 | 0.43 | 4.4 | 1.1 | 77 | 69 | 155 |
| H_ext bw64 fpw256 | esD6K5 | 3.0 | 0.000633 | 425 / 671,636 | 0.46 | 0.16 | 87.4 | 4.6 | 136 | 234 | 55 |
| H_ext bw64 fpw256 | esD6K5 | 3.5 | 9.09e-05 | 460 / 5,061,263 | 0.34 | 0.20 | 18.7 | 2.3 | 132 | 221 | 107 |
| H_ext bw64 fpw256 | esD6K5 | 4.0 | 1.29e-05 | 329 / 25,427,401 | 0.30 | 0.30 | 6.2 | 1.2 | 57 | 120 | 152 |
| H_ext bw64 fpw256 | esD6K5 | 4.5 | 1.54e-06 | 300 / 195,262,250 | 0.25 | 0.51 | 4.1 | 1.0 | 58 | 46 | 196 |
