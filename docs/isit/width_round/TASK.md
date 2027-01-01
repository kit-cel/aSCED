# Author's request, 2027-01-01 (verbatim)

# ISIT simulation handoff for the next round

Start the simulations now and let them run while I am away. Use the existing beam_search worktree, starting from 374b45b or newer. You may parallelize independent tasks. Check available resources and use the existing cluster allocation, scheduling rules and cost controls. Launch useful jobs immediately, then monitor and recover failed shards. Do not wait for me to review a plan.

This is a simulation request only. Preserve the existing results and published figure data. Write new runs, summaries and candidate plotting data separately. Do not edit the manuscript or replace any plotted curve.

The paper focuses on low average decoding effort. Keep the current 5G BSD-256 as our primary configuration. It is already within 0.3 dB of OSD-4 from FER 1e-3 to 1e-5. We want to know what retaining more paths buys at the same peak and what it costs. We will likely replace the CCSDS BSD-2048 curve later. The exact choice remains open.

Read docs/isit/ISIT_HANDOFF_beam_search.md and docs/isit/sec4c_ccsds128/{RECOMMENDATIONS.md,rt2048/REPORT.md,bsdc/REPORT.md}. Figure numbers below are those of the current paper. Match by data name in the simulation repository.

## 1. Start the fixed-parameter 5G width study

Use the 5G BG2 (132,66) code, Zc=11, and the current BSD settings. Keep the NMSA scale 0.75, alpha=2 (paper S_2, simulation S1), beta=5, K=5, M=64, T=155 including the root, five BP iterations per round including the gate, L_split=30, max_unsat splitting, inherited messages, post-round pruning and no completion.

Run these comparisons on identical test frames within each SNR. B is peak concurrency, W0=B/2, and W is the number retained after pruning.

| B | W0 | Baseline W | Alternative W |
|---|---|---|---|
| 256 | 128 | 64 | 128 |
| 2048 | 1024 | 64 | 1024 |

Prioritize 3.0 and 4.0 dB for both comparisons. Queue the remaining points to complete the curves under the coverage rule below. Reuse verified baseline frames and decisions where possible. If different seeds prevent a frame-by-frame comparison, run the missing matched control.

Keep beta fixed for the primary comparison. The new CCSDS result changed W and beta together. If resources permit, also isolate that effect on CCSDS (128,64) at 3.0 and 3.5 dB with W=64 and 1024 crossed with beta=5 and 6.5 at B=2048, NMSA scale 0.675, alpha=1.25, T=130. Reuse the two existing test configurations and run only missing controls. These are diagnostic points. Do not retune on test frames.

## 2. Complete the curves

Audit every in-house FER curve shown in the paper or proposed for Fig. 6. Start at the left axis limit, fill missing interior points, then continue to the right axis limit or until a measured FER at or below 1e-5, whichever comes first. Use the existing SNR grids. A near-threshold point such as 1.08e-5 does not qualify. Use a closer intermediate point if it can bracket 1e-5 more economically. Do not extrapolate or spend substantial compute on a 5 dB point if the curve already reaches 1e-5. Preserve existing points beyond the threshold. Leave external literature curves at the reported samples.

- **Fig. 3, 5G (132,66)** uses 2.0–4.5 dB in 0.5 dB steps. Existing curves appear complete. Verify and reuse them. Record effort at every simulated SNR for the new BSD variants.
- **Fig. 6, CCSDS (128,64)** uses 2.0–5.0 dB in 0.5 dB steps. Check the original BSD-256, BSD-256* and the BSD-2048 alternatives. For BSD-256*, check and reuse the 2.0 dB point in `rt2048_bsd256rt.dat` (1077 FEs). The new BSD-2048 transfer control, BSD-256* parameter transfer and dedicated W=64 retune still exceed 1e-5 at 4.0 dB. Try 4.25 dB next, extending further if needed. The W=W0=1024 selection already reaches 3.28e-6 at 4.0 dB. Keep it as a separate candidate, explicitly labeled with W, beta and alpha. Keep the original and expanded test streams identifiable.
- **Fig. 2(a), pruning at 3 dB** has beam width on the x-axis. Complete the width grid B=32,64,128,256,512,1024,2048 for syndrome weight, S_Ye, S_2 and the genie, using W=min(W0,64) throughout. The S_Ye curve changes only the pruning score. Keep the W=W0 study distinct. Reuse the Table I ablation values at B=256 for both panels, with a record of the different Fig. 3 sample. No new OSD-4 runs per width are needed.
- Fig. 4 is a round distribution and Fig. 5 reports required SNR at a fixed FER. Check the latter has measured brackets at 1e-3. No extra high-SNR sweeps for these figures or journal-only completion variants.

## 3. Measurement and handoff

Use the existing test protocol. Target at least 300 frame errors for new curve points and retain valid published points with at least 200. Preserve independent validation and test streams. Use common frames for comparisons and report discordant counts and 95% confidence intervals on the shared portion. Distinguish those estimates from full-curve estimates if extensions use more frames. Compare horizontal gains only at bracketed FERs and effort at equal SNR.

Record FER, frames, errors, no-codeword versus wrong-codeword outcomes and ML-type errors. Report mean, p99, p99.9 and maximum observed effort with and without scoring, plus peak concurrent decoders and parallel BP iteration depth. Charge one BP iteration equivalent per Bethe score evaluation. Distinguish observed maxima from theoretical bounds. Flag the SNRs at which W=W0 costs more, particularly below 3 dB. Use OSD-4 as the 5G reference and keep it distinct from ML.

Provide a short launch status with job IDs, estimated core-hours and expected completion. Keep a coverage checklist and resumable status file. When finished, commit the reports, candidate .dat files, provenance and summary JSONs to the simulation branch and refresh the read-only share. Include the commit and paths in the handoff. No raw dumps in the share. Keep all five manuscript review priorities open for discussion with the coauthors.
