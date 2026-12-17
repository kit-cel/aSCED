# Root discrepancy-gate diagnostic, ZC6 (78,60)

Date: 2026-12-16. This is a local diagnostic: one search stream, transfer config. It is not for quoting without a re-run.

**Question (author).** Would it help to accept the root codeword only if D ≤ β_root·Lc, and otherwise branch as if the root had not converged?

**Data and method**

- Script: `sweeps/isit_transfer_root_gate_diag.py`. Lib: channel-code-lib2 @06e3651, overlay build. aSCED @902b18e plus the uncommitted `sweeps/isit_transfer_*`.
- Frames: the P1 search-stream frames, batches 0.. of 20 000 frames each. These are identical to P1's transfer run `a2_s0.75`:
  - 4.875 dB: all 13 batches;
  - 5.375 dB: all 39 batches;
  - 5.875 dB: all 121 batches;
  - 6.375 dB: the first 200 of 401 batches.
- Raw output: `RESULTS/isit_transfer/root_gate_diag/{summary.json, snr*.npz}`. The `.npz` files are git-ignored.
- Root output = a frame with no split (the root BP converged in its 5-iteration chunk, so it is frozen and output).
- D/Lc = Σ_{i: x̂_i ≠ hard(y_i)} |L_ch,i| / Lc, where the punctured state VNs contribute 0.
- ML-certain wrong root (oracle, diagnostic only): D(x̂) < D(transmitted). The decoded word is then more likely than the transmitted one, so no gate can fix it.
- Effort cost = false alarms × the mean BP effort of a split frame at that SNR. This is rough: a false-alarmed correct root may branch more cheaply.

## (a) Wrong roots and ML certainty

| Eb/N0 | Frames | FE | Wrong roots (% of FE) | ML-certain wrong roots | Wrong roots not ML-certain (% of FE) |
|---|---|---|---|---|---|
| 4.875 | 260 000 | 641 | 219 (34 %) | 165 (75 %) | 54 (8.4 %) |
| 5.375 | 780 000 | 625 | 308 (49 %) | 200 (65 %) | 108 (17 %) |
| 5.875 | 2 420 000 | 610 | 367 (60 %) | 245 (67 %) | 122 (20 %) |
| 6.375 | 4 000 000 | 280 | 199 (71 %) | 114 (57 %) | 85 (30 %) |

- Most wrong roots (57–75 %) are ML-certain, so even an ML decoder would output them.
- The gateable part, wrong roots that are not ML-certain, grows with SNR: from 8 % to 30 % of all FE.

## (b) D/Lc of root outputs

Quantiles (1 %, 10 %, 50 %, 90 %, 99 %):

| Eb/N0 | Wrong roots | Wrong roots, not ML-certain | Correct roots |
|---|---|---|---|
| 4.875 | .02 / .13 / .43 / .91 / 1.28 | .25 / .39 / .72 / 1.14 / 1.35 | 0 / 0 / .09 / .44 / .77 |
| 5.375 | .01 / .15 / .43 / .95 / 1.60 | .20 / .38 / .79 / 1.21 / 1.68 | 0 / 0 / .03 / .35 / .68 |
| 5.875 | .02 / .12 / .43 / .94 / 1.35 | .25 / .36 / .72 / 1.14 / 1.49 | 0 / 0 / 0 / .26 / .57 |
| 6.375 | 0 / .14 / .40 / .95 / 1.62 | .22 / .34 / .74 / 1.14 / 1.63 | 0 / 0 / 0 / .17 / .46 |

- **Every root output has D/Lc < 2.** A gate with β_root ∈ {2, …, 6} catches nothing and raises no false alarms at any point. The proposed grid {1, …, 6} is therefore effectively only β_root = 1, so the table below uses a finer grid.
- The same fact explains why the post-split β ≥ 3 was inactive at (78,60) in P1: the beam's candidate words are this close to the hard decision.

Detection / false-alarm trade-off (det = fraction of wrong roots caught; FA = correct roots gated, as a count and as a rate):

| β_root | 4.875 det / FA | 5.375 det / FA | 5.875 det / FA | 6.375 det / FA |
|---|---|---|---|---|
| 0.25 | .74 / 63 710 (26 %) | .75 / 131 890 (17 %) | .75 / 249 142 (10 %) | .72 / 224 443 (5.6 %) |
| 0.5 | .43 / 17 115 (6.9 %) | .43 / 29 015 (3.8 %) | .41 / 42 522 (1.8 %) | .39 / 28 886 (0.72 %) |
| 0.6 | .30 / 8 974 (3.6 %) | .33 / 14 182 (1.9 %) | .29 / 18 781 (0.78 %) | .31 / 11 541 (0.29 %) |
| 0.75 | .19 / 2 908 (1.2 %) | .21 / 4 181 (0.55 %) | .19 / 4 902 (0.20 %) | .21 / 2 581 (0.065 %) |
| 1 | .06 / 290 (0.12 %) | .08 / 419 (0.055 %) | .08 / 381 (0.016 %) | .09 / 140 (0.0035 %) |
| 1.25 | .02 / 26 | .03 / 18 | .02 / 17 | .03 / 7 |
| ≥ 2 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |

## (c) Upper bound on the FER gain and rough effort cost

The bound assumes every caught, not-ML-certain wrong root is then decoded correctly by the beam. Effort is BP effort only; the transfer mean effort is 3.35 / 2.34 / 1.84 / 1.53 iterations per frame at the four SNRs.

| β_root | FER gain ≤ (4.875 / 5.375 / 5.875 / 6.375) | Added mean effort, relative (same order) |
|---|---|---|
| 0.5 | 6.4 % / 14 % / 15 % / 21 % | +42 % / +27 % / +14 % / +6.2 % |
| 0.6 | 5.3 % / 13 % / 12 % / 20 % | +22 % / +13 % / +6.3 % / +2.5 % |
| 0.75 | 3.7 % / 9.3 % / 9.3 % / 15 % | +7.1 % / +4.0 % / +1.6 % / +0.56 % |
| 1 | 1.6 % / 4.2 % / 4.3 % / 6.4 % | +0.71 % / +0.40 % / +0.13 % / +0.03 % |

Reading:

- A root D-gate can at best remove the not-ML-certain wrong roots it catches.
- At β_root ≈ 0.75 that is ≤ 4–15 % of FE, at +0.6–7 % effort. The gain grows with SNR, which helps the 1e-4 crossing more than the 1e-3 one.
- These are upper bounds. A caught frame still has to be decoded correctly by the beam, starting from the channel or from the root's state.
- It would also break the "effort ≤ transfer" constraint at the low-SNR points unless β_root is about 1 or higher, where the gain is ≤ 2–6 %.
- A fixed β_root in Lc units gives an SNR-dependent false-alarm rate. Normalised variants of D might do better; none were tested.

## (d) Library support

There is **no root discrepancy gate in the beam architecture** at 06e3651.

- The beam decoder freezes a converged root in round 1, and with a single path the decode stops. `accept_max_discrepancy` (β) only decides when to stop after branching; it never re-opens a frozen root.
- Closest existing mechanisms; neither is what is asked:
  - `architecture="explore_complete"` has `ec_explore_after_initial="gated"`, with `ec_initial_gate="discrepancy"` (absolute LLR units), `"norm_discrepancy"` or `"iterations"`, plus `ec_initial_gate_threshold`. It is exactly this gate, but for the explore-then-complete decoder, which has different exploration and pruning; it is not the beam decoder.
  - Beam `keep_alive_after_convergence=true` keeps every converged path alive for further splitting. It is ungated, applies to all paths, and needs `max_split_rounds`.
- A beam root gate would need a small library change: in round 1, if the root converged and D > β_root·Lc, do not freeze; split it, starting from the channel or the converged state. That needs author approval, and nothing was implemented.
