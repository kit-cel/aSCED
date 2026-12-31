# Sec. IV-C (CCSDS (128,64)): recommendations from Tasks 1 and 2

**These recommendations are Claude's (main session, 2026-12-31). The author has not approved them.** They combine
the two study reports and add nothing that is not in them, except the paired cross-study comparison
(`bsdc/REPORT.md` T8) and the worst-case effort figures below.
- Task 1, retuned BSD-2048: `rt2048/REPORT.md`
- Task 2, BSD + completion: `bsdc/REPORT.md`
- Brief: `TASK.md`; plan: `PLAN.md`

## Results the recommendations rest on (TEST frames, FER 1e-2 / 1e-3 / 1e-4)

| decoder (peak) | Eb/N0 needed [dB] | vs NN-MBS [dB] | mean effort vs BSD-2048 transfer | worst-case latency | worst-case effort / frame |
|---|---|---|---|---|---|
| BSD-2048, 5G parameters (2048) | 2.581 / 3.166 / 3.643 | −0.17 / −0.12 | 1 | 155 | 32,635 |
| **BSD-2048, retuned, W 64** (2048) | 2.521 / 3.112 / 3.594 | −0.11 / −0.06 | 0.91–0.92 | 130 | 29,435 |
| BSD-2048, BSD-256 parameters, W 64 (2048) | 2.522 / 3.115 / 3.595 | −0.11 / −0.07 | 0.91–0.92 | 130 | (= retuned) |
| BSD-1024 + completion, 5G parameters (1024) | 2.536 / 3.115 / 3.605 | −0.13 / −0.07 | 0.97–1.54 | 125 | 81,915 |
| EC, existing (1024) | 2.526 / 3.091 / 3.578 | −0.12 / −0.04 | 2.1–9.0 | 242 | – |
| **BSD-2048, W 1024 = W0** (2048) | 2.211 / 2.862 / 3.359 | **+0.20 / +0.19** | 0.48–1.86 | 130 | 163,835 |
| NN-MBS (literature) | 2.411 / 3.049 / – | 0 | – | – | – |
| ML / OSD-4 | 1.952 / 2.536 / 3.054 | – | – | – | – |

The worst-case effort is the largest per-frame BP-iteration count observed on the TEST frames (excluding scoring);
mean-effort ratios are taken over 2.0–4.0 dB. All own-decoder differences above have paired CIs
(`rt2048/REPORT.md` §7–8, `bsdc/REPORT.md` T5 and T8), with these exceptions:
- Retuned BSD-2048 and BSD-256 parameters differ by ≤ 0.003 dB, which is not significant.
- Retuned BSD-2048 vs EC is not significant at any SNR.
- BSD-1024 + completion vs retuned BSD-2048 is −0.011 / −0.026 / −0.018 dB. That is significant only at 1e-3 and 1e-4,
  and those CIs barely exclude 0.

Literature gaps are unpaired and have no CI. NN-MBS ends at 3.5 dB, so no gap is given at 1e-4.

## ISIT (Sec. IV-C)

1. **Use one CCSDS parameter set for BSD-256 and BSD-2048: NMSA 0.675, α 1, β 5, T 130.**
   - A dedicated BSD-2048 optimisation (α 1.25) adds ≤ 0.003 dB, which is not significant.
   - Sharing the set keeps the message simple: "parameters re-tuned once for CCSDS carry over across widths."
   - At B = 2048 it gains +0.06 / +0.05 / +0.05 dB over the 5G parameters, at 9 % less effort and with worst-case
     latency 130 instead of 155.
2. **The existing EC can leave the ISIT version without a performance loss.** Retuned BSD-2048 without completion
   equals EC within the paired CIs at every SNR, at 0.10–0.45 × its mean effort and about half its worst-case latency.
   This supports moving EC to the journal as already planned.
3. **Primary question, as asked (fixed W 64): retuned BSD-2048 stays 0.11 / 0.06 dB behind NN-MBS** at 1e-2 / 1e-3,
   and about 0.04 dB behind at NN-MBS's last point (3.5 dB). Retuning closes about half of the 5G-parameter gap.
4. **W = W0 = 1024 is the largest effect found, and needs your decision.**
   - **What it gains.** At the same peak (2048) and the same worst-case latency (130), it beats NN-MBS by about
     0.19 dB without completion.
   - **Why not to adopt it for ISIT without more evidence.** My recommendation is not to make it the Sec. IV-C main
     curve yet, but at most one sentence: "keeping W = W0 at the same peak gains a further ≈ 0.25 dB on this code."
     - **Untested on 5G.** It was tested only on CCSDS. The 5G results in the paper all use W 64, so a CCSDS-only W
       invites the question why 5G does not use it.
     - **Effort outside the tuned range.** Its mean effort is 1.4–1.9 × at 2.0–2.5 dB, where the effort constraint
       did not apply.
     - **Worst-case effort.** It is 5.6 × that of W 64 (163,835 vs 29,435 BP iterations per frame).
     - **Wrong-codeword errors.** 56–70 % of its errors are wrong codewords (β 6.5), mostly not ML-type.
     - **α / scale** were not re-optimised for it.
   - **If you do want it in the ISIT figure:** first run a 5G check of W = W0 at B = 2048. That needs your go-ahead and
     a cost estimate. State W explicitly in the figure legend.
5. **Completion (Task 2): leave it out of ISIT, or one outlook sentence at most.**
   - At B = 1024 with 5G parameters, it ties retuned BSD-2048 (within 0.03 dB) with half the concurrent decoders.
   - But it adds a second mechanism, and EC's ISIT role is already covered by item 2.

## Journal

1. **Width study at fixed peak.** Study (W0, W) jointly at fixed peak on 5G and CCSDS, re-optimising NMSA / α / β per
   width.
   - Report both mean effort and worst-case effort against FER, including 2.0–2.5 dB.
   - Report the share of wrong-codeword errors as a function of β.
   - This is now the open question with the largest effect (≈ 0.25–0.3 dB on CCSDS).
2. **Completion Variant B is a good candidate to replace EC**, with one condition: test it on top of the strongest
   beam first.
   - Variant B: R = 10, K = 16 uniform hard-decimation steps of one 5-iteration BP round each, all 2^R leaves before
     the first prune.
   - It takes two sentences on top of Algorithm 1.
   - It keeps 86–93 % of EC's gain, with worst-case latency 125 vs 242.
   - **The condition.** On the same frames it is 0.26–0.32 dB behind BSD-2048 with W = W0. The journal comparison
     should therefore be completion on top of retuned parameters and, where the peak allows, W = W0.
   - Example: BSD-1024 + completion vs BSD-2048, W = W0.
3. **Report Variant A (completion on failure) as a negative result.** At budget exhaustion the transmitted path is on
   no live path, so completion cannot recover it. This motivates completing before the first prune.
4. **Keep the retuned W 64 BSD-2048** (or the shared-parameter equivalent) as the "same architecture" reference
   point.

## Decisions needed from you

- **D1.** BSD-2048 parameters at ISIT: shared CCSDS set (α 1; recommended) or the dedicated selection (α 1.25).
- **D2.** W = W0: one sentence only (recommended), a figure curve after a 5G check, or journal only.
- **D3.** Completion at ISIT: none or one outlook sentence (recommended: one sentence or none).
- **D4.** Journal completion decoder: Variant B, EC, or both, after the width study.
