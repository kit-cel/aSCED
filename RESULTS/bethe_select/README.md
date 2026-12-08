# bethe_select: can "ML in the list" (min channel discrepancy D) be replaced by the Bethe free energy / S1? (ISIT Q2)

**Answer: no - keep D.** Selecting the output by S1 costs +26-36% FER (bethe_msg alone ×5), with no cost saving.
An S1-based early-stop threshold can match the D rule only after calibration and buys nothing.
Tables: `tables.md`, numbers: `summary.json` (`.venv-cap/bin/python sweeps/bethesel_collect.py`).

## Theory (lib prune_features(), Beam_Search_Decoder.cpp @2961076 l. 974-1110)
bethe_msg = -(sum_c log Z_c + sum_v log Z_v - sum_e log Z_vc) with normalised factors: f_v = channel likelihood
x clamp prior (prior LLR = L_ch + -30 on clamped VNs), messages = the path's live NMSA messages. Suppose a path has
converged to codeword x and its messages are saturated and consistent with x. Then Z_c, Z_vc -> 1, Z_v -> f_v(x_v), and
- bethe_msg -> sum_v softplus(-x~_v Lprior_v) = C(y) + D(x) - (channel terms of the clamped bits) + ~30·(# overridden clamps),
  with C(y) = sum_i softplus(-|L_i|), a constant per frame;
- **bethe_msg + pm_ch -> C(y) + D(x) + ~30·#overridden**: so the ranking is ML exactly when no clamp is overridden;
- **S1 = bethe_msg + 2 pm_ch -> C(y) + D(x) + pm_ch + ~30·#overridden**. This counts the clamped bits' channel
  energy twice. That term depends on the path's lineage (which VNs were clamped), not only on x.
At a real freeze the messages are NOT saturated. NMSA stops at the first iteration whose hard decision has syndrome 0,
and min-sum messages scaled by 0.75 are not a BP fixed point. So the identity holds only up to soft-belief terms that
depend on how saturated the messages are. Measured on 0.3-3.5 M frozen paths per SNR, dev = (bethe_msg + pm_ch) - C - D:
- no overridden clamp: median ≈ 0, 10-90% = [-4.3…-5.0, +1.6…+2.0], 1-99% = [-11…-13, +7…+8.4] (D gaps between
  competing codewords are often this small);
- ≥ 1 overridden clamp (14% / 21% / 30% of frozen paths at 3.0 / 3.5 / 4.0 dB): dev ≈ +31 (+24…+45);
- corr(D, bethe_msg + pm_ch - C) = 0.54 / 0.48 / 0.45, corr(D, S1 - C) = 0.73 / 0.68 / 0.65.

## Method
The lib never computes S1 for frozen paths, because they leave the beam before the prune. No dump has D and Bethe
for the same frozen codeword, and messages are not dumped. So `sweeps/bethesel_replay.py` is a numpy
re-implementation of the headline beam that evaluates the lib's bethe_msg / pm_ch / S1 formulas on every frozen
path's state. It runs with the D-accept disabled. The stop rule never changes the trajectory before it fires, so
`bethesel_collect.py` emulates every accept/selection rule exactly. **Validated frame by frame against the lib**
(decode_batch, first 20k frames of each SNR, 1857-8047 split frames): effort, latency, # splits, correctness,
converged and output D are identical on 100% of frames. The replayed headline FER (4.42e-4 / 7.30e-5 / 8.95e-6)
matches beam_cap (4.44e-4 / 6.96e-5 / 9.67e-6). Job 598253 tasks 4-10 (seed 20261208): 5e5 / 3e6 / 2e7 frames,
221 / 219 / 179 headline FE.

## Results (same frames, paired; fixed / broken = beam wrong→right / right→wrong vs the headline)

| Eb/N0 | frames with ≥ 2 distinct codewords | selection | FE | FER / headline | agreement with argmin D on those frames | fixed / broken |
|---|---|---|---|---|---|---|
| 3.0 | 20018 (4.0e-2) | D (headline) / S1 / bethe_msg / bethe_msg+pm_ch | 221 / 294 / 1132 / 624 | 1 / 1.33 / 5.1 / 2.8 | – / 0.9923 / 0.949 / 0.974 | – / 21-94 / 17-928 / 22-425 |
| 3.5 | 30594 (1.0e-2) | same | 219 / 275 / 1166 / 607 | 1 / 1.26 / 5.3 / 2.8 | – / 0.9961 / 0.966 / 0.985 | – / 12-68 / 18-965 / 16-404 |
| 4.0 | 34103 (1.7e-3) | same | 179 / 243 / 929 / 525 | 1 / 1.36 / 5.2 / 2.9 | – / 0.9971 / 0.976 / 0.989 | – / 10-74 / 13-763 / 7-353 |

The "fixed" frames are ML-in-list errors (the wrong codeword had a smaller D than the transmitted one), corrected by
chance. Exact ties in D have probability 0, so S1 as a tie-break never changes anything.

Early-stop acceptance (FE / effort; selection by D):

| Eb/N0 | D ≤ 5 L_c (headline) | (bethe_msg+pm_ch) - C ≤ 5 L_c | S1 - C ≤ 5 L_c | S1 ≤ θ, θ tuned to the headline effort |
|---|---|---|---|---|
| 3.0 | 221 / 114.4 | 225 / 115.7 | 221 / 146.0 | 223 / 114.4 (θ 51.0) |
| 3.5 | 219 / 29.14 | 220 / 29.65 | 215 / 41.47 | 217 / 29.14 (θ 52.0) |
| 4.0 | 179 / 7.849 | 188 / 8.059 | 173 / 10.99 | 184 / 7.849 (θ 53.5) |

The S1 accept can be made equivalent: a raw θ ≈ 51-54 gives the same FER at the same effort. S1 - C with the D
threshold is 27-40% more expensive, and the Bethe estimate of D is 1-3% more expensive with equal FER. Combining
S1 accept with S1 selection inherits the +26-36% FER of S1 selection.

## Cost
D needs only the frozen hard decision: n compares plus a masked sum of |y| (the lib already computes it at every
freeze). S1 on a frozen path is ≈ 1 BP iteration of log/tanh work (O(E)). It is not available for reuse: the last
S1 a path received was on its parent's pre-chunk state, and frozen paths are never scored again. An S1 threshold also
needs C(y) (O(n)) or a calibrated θ. Freezes are few (≈1.0-1.07 per frame on average), so the cost is small either way,
but it favours D. Recommendation: keep D for both selection and acceptance. Present S1 as the prune score only, and
mention the saturation identity (bethe_msg + pm_ch ≈ C + D) as the reason the two are related.
