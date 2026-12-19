<!-- verbatim copy of the writing agent's request, pasted by the author 2026-12-18 -->
# Simulation request for ISIT — tune the BP round length and path budget

Please move the joint study of $I_{\mathrm{round}}$ and $T$ into the conference work. Start from the decoder and data at share commit `092cee2`. Work in the simulation worktree. Return a recommendation before replacing any existing curves.

## Primary experiment

- Optimize BSD-256 on 5G NR BG2 (132,66). Keep $W_0=128$, $W=64$, the splitting and pruning rules, $S_2$ (simulation S1), $\alpha=2$, $\beta=5$, $K=5$, $M=64$, NMSA scale 0.75, split magnitude 30 and warm starts fixed. Preserve the current simulation prior and full-word error criterion. Reproduce the baseline $(I_{\mathrm{round}},T)=(5,155)$ first.
- As in Algorithm 1, use the same iteration limit at the root and on every child. Include the root in $T$. Verify the last round is truncated to the remaining budget. Report the implemented limits if a runner rounds them. Keep immediate acceptance at root convergence and the post-branch stopping rule.
- Suggested pilot at 3 and 4 dB with round lengths 4, 5, 6, 7, 8 and 10 and path budgets 55, 80, 105, 130 and 155. Start with a sweep at 155, then refine $T$ for promising settings and the baseline. Verify shorter-budget replay against explicit runs, including the final partial round, before reusing traces. Keep the $5,105$ control. Estimate cost before scaling up.
- For each round length report the best FER and the least effort at comparable FER. Identify which settings improve FER without raising mean effort at either SNR relative to $(5,155)$. Also show the best FER at higher effort. Prefer a single setting across SNRs. Keep the baseline as a candidate. If the tradeoff is unresolved, report it before choosing.

## Separate the effects

The old RESULTS/finetune_chunk sweep held the root at five, set $T=1000$ and counted five rounds after the first codeword. Increasing the child limit from five to eight therefore also increased that allowance from 25 to 40 iterations.

For the strongest alternative and the baseline, compare a fixed five-iteration root with the common root/child limit. With the root fixed, compare $K=5$ with a fixed 25-iteration allowance after the first codeword, preserving the discrepancy test. Label these controls separately. Report root exits, wrong root outputs, prunes, termination causes and paths reaching the budget. A different root changes the frames entering the search.

## Validation and return

- Collect the same frames for each comparison. Decode each codeword and noise realization with every relevant variant. Use separate search, validation and final test streams. On fresh frames count errors unique to each rule and common errors, and give uncertainty for the differences. Report BP iterations alone and with one unit per Bethe evaluation, peak concurrency, latency and effort tails. Compare mean work at equal SNR.
- Validate finalists at 3.5 and 4.5 dB as well, and check low-SNR effort at 2 and 2.5 dB. Freeze the selected 5G setting and test transfer to CCSDS (128,64) and (256,128) without refitting. Use existing grid points bracketing FER $10^{-3}$ and $10^{-4}$. Keep dedicated tuning separate. Flag any case where a shorter budget loses frames. For final curves target 300 errors per point, minimum 200. Estimate horizontal gains only when both curves bracket the target, interpolating log FER in dB.
- Return a compact comparison, simulation commit, seeds, source paths and a list of affected figures/tables. If settings change, flag the first-prune statistics, fit of $\alpha$, width/score comparisons, stopping ablations, round distribution, root statistics, complexity bounds and CCSDS comparisons that need updating. Never relabel old runs. Preserve the original data.
- Separately, if still outstanding, please refresh the eight-iteration aSCED-48/384 reference effort with the corrected counter over 2–4.5 dB. Stop initial BP by iteration eight, keep 32 iterations per member and count actual iterations once. Retain the five-iteration comparison and check whether the FERs agree with the old eight-iteration runs.
