# Transfer vs dedicated calibration study — task spec (from the author, 2026-12-15, verbatim)

Status: phase 0 (inspection) — see STATUS.md in this directory once created. Manuscript and shared package stay unchanged.

---

# Simulation task for the ISIT beam-search paper

Measure the cost of transferring the frozen 5G NR BG2 (132,66) Beam-256 settings to each of three codes. How much FER or effort does dedicated calibration recover on each one? Run the study in your writable simulation worktree. Read the current ISIT handoff and theory package, especially §§0, 4, 6.3 and 6.5, TABLES.md and FIGURES_zc6.md. Use the existing Zc6 and CCSDS runners, PCMs, rate matching, seeds infrastructure and counters. Keep earlier results intact and use a separate study directory. Report the worktree and decoder library commits.

## Comparisons

For each target, compare the following on identical received frames.

1. **Transfer.** Freeze the exact (132,66) configuration. Reproduce the relevant published-draft curves with fresh seeds as a sanity check.
2. **Dedicated.** Jointly calibrate the four parameter groups below separately for each code. Select one setting per code across SNRs. Keep the transferred configuration in the candidate set.
3. **Attribution.** For the selected setting, restore each parameter group in turn to its transfer value. For (78,60), include the transfer configuration with only the stopping threshold tuned. Use the same validation streams. Confirm the important differences on held-out frames.

Use the following starting grids in dB. Refine them during calibration to bracket target FER crossings.

| Target | Initial calibration points | Primary FER |
|---|---|---|
| 5G NR BG2, Zc=6, (78,60), 12 punctured state VNs | 4.875, 5.125, 5.375 | 1e-3 |
| CCSDS (128,64) | 3.0, 3.5, 4.0 | 1e-4 |
| CCSDS (256,128) | 2.5, 3.0, 3.5 | 1e-4 |

Use BPSK over AWGN, random full words and the paper's frame-error definition including state VNs. Recompute Lc = 4 R 10^(Eb/N0[dB]/10) using the target's transmitted rate R = k/n. Preserve the state-node initialization. Keep W0=128, W=64, nominal peak B=256, I=5, warm starts, max_unsat with all VNs, finite split priors ±30, and pruning after child BP. Keep the root syndrome gate, K=5, the limit of 64 distinct words and minimum-D selection. Exclude completion, union, width and clamp sweeps.

## Calibration

Treat the following grids as pilot proposals. Record the actual parameter values reaching the decoder and check that the transferred settings reproduce the original decisions on a fixed sample.

| Group | Frozen setting | Coarse candidates |
|---|---|---|
| α in S1 = −log Z_Bethe + α PM_ch, every prune | 2 | 0, 1, 1.5, 2, 2.5, 3, 4 |
| β in D ≤ β Lc, after branching | 5 | 0, 1, 2, 3, 4, 5, 6, 8 |
| T, total BP iterations along each path including the root | 155 | 25, 55, 85, 105, 130, 155 |
| NOMS check update, shared by root and descendants | flooding min-sum with normalization 0.75 and zero offset | scale 0.6, 0.7, 0.75, 0.8, 0.9, 1.0 and offset 0, 0.1, 0.25, 0.5 in LLR units |

Inspect the library first. The current NMSA runner uses msa and norm_factor=0.75. Document the actual NOMS formula, including whether the scale multiplies the offset. Use separate names for scale and offset to avoid confusion with α and β. Verify that zero offset recovers NMSA. Compare a tuned zero-offset NMSA setting with full NOMS, so the effect of introducing an offset is identifiable. If the runner exposes only NMSA, check the library and expose or implement normalized offset min-sum in the simulation worktree. For a new implementation use magnitude scale × max(minimum incoming magnitude excluding the destination − offset, 0), with the usual check sign. Test the update on known inputs and confirm exact agreement with the baseline at offset zero. If a library constraint prevents this, report the blocker and mark full NOMS calibration pending while completing the scale sweep. The affine syndrome offset is unrelated. Preserve the score convention and clipping across candidates.

Start with a small paired pilot and estimate core-hours before scaling up. Use a staged search with joint refinement of promising combinations. Avoid an exhaustive product of the grids. Include interactions of α with the BP update and β with T. Refine locally in steps down to 0.25 for α and β, 0.025 for scale, 0.05 for offset and one BP chunk for T where the data support it. If T=155 binds, test a longer budget separately as a sensitivity study. Keep the primary comparison within the original worst-case budget.

On (78,60), prioritize β and the BP update first. Previously the transferred Beam-256 never pruned at the tested points. Check again after changing the other parameters. Report how many frames reach a prune and how often α changes survivors. If no decisions depend on α, keep 2 and report it as unidentifiable. Check for similarly inactive β or T on either CCSDS code. Record wrong root outputs separately because the post-split threshold cannot change them. On CCSDS, distinguish actual budget exhaustion from loss of the transmitted path before the budget expires.

## Selection and independent evaluation

Use disjoint search, validation and final test seeds. Pair variants by codeword and noise realization within each code and SNR, independent of how much work a decoder does. Verify the pairing with frame identifiers. Use identical frame counts for compared variants at a point. Choose final sample sizes from the pilot before opening test results, targeting at least 300 frame errors for the better decoder per point. Flag limited precision, report zero-error bounds, and record any cost-limited points.

On validation, minimize the geometric mean of the per-SNR FER ratios to transfer, subject to mean effort no greater than transfer at each calibration point and T ≤ 155. Include transfer itself as the fallback. For statistically indistinguishable candidates prefer lower effort, then smaller T. Also retain a separately labeled lowest-FER candidate under the same T cap with its measured extra effort. Freeze choices and SNR grids before testing. Report actual test effort ratios even if the validation constraint fails to generalize.

Estimate required Eb/N0 by log-FER interpolation only across bracketing points. Report the gain as transferred minus dedicated required Eb/N0, with paired 95% confidence intervals. At common SNRs report tuned/transfer FER and effort ratios with paired uncertainty and counts of frames corrected and newly lost. Include both 1e-3 and 1e-4 crossings wherever supported. Compare mean work at equal SNR and at the target FER separately.

## Deliverables

Return a reproducible manifest, seeds, frame/error counts, raw aggregate counters, selected settings, search ranges, runtime cost and a short explanation of each selection. Include BP iterations over all paths, candidates scored at every prune, mean effort including one iteration per scored candidate, p99.9 BP work, peak decoders observed, and per-path iterations. Report split fraction, prune reach, first/later pruning losses, wrong root outputs, stop-rule errors and no-codeword outcomes, stating overlaps. Use oracle information for diagnostics only.

Prepare a compact table per code for transfer versus dedicated calibration, paired FER and work curves on common grids, and a short handoff with source paths for each quoted number. Preserve the original transfer curves and label any extra-effort result. Explain which parameters matter and whether improvements survive the effort constraint. List unsupported claims, unresolved implementation details and unfinished points. Leave the manuscript and shared package unchanged pending author review.
