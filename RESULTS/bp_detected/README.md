# Plain BP: detected vs undetected frame errors (ISIT introduction claim check)

Claim checked: "for BP decoding of LDPC codes, especially at short block length, most frame errors are
detected (BP does not converge to a codeword) and rarely undetected (BP converges to a wrong codeword)".

## Setup
- Scripts: `sweeps/bpdet_run.py` (one code/SNR point, both caps on the same noise), `sweeps/bpdet_array.sbatch`,
  `sweeps/bpdet_manifest.csv`, `sweeps/bpdet_collect.py` (-> `tables.md`, `summary.json`). Python =
  `/home/pj9034/aSCED/.claude/worktrees/beam_search/.venv-qb/bin/python` (channel-code-lib2 `decode_batch`), not `uv run`.
- SLURM: 597527 (first submission; tasks 1, 2, 4, 7, 16, 17, 19, 20 finished with the first runner version, the rest
  were cancelled and resubmitted as 597549 with per-cap stopping, 6 h wall cap and checkpointing). Same counting.
- BP = initial BP of the beam decoder: NMSA (norm 0.75), flooding, syndrome early stop, `ccl.BP_config`.
  Iteration caps 32 and 1000.
- Channel: BPSK-AWGN, all-zero codeword (NMSA and the channel are symmetric), R = k/n_tx = 1/2,
  sigma^2 = 1/(2R Eb/N0), punctured VNs LLR +-1e-10.
- Classification (own syndrome check with H; the lib `converged` flag agreed on every error frame):
  detected = H x != 0 at stop; undetected = H x = 0, x != 0. An undetected error is "ML" if
  sum_{i in supp x} L_ch,i < 0 (the wrong codeword is more likely than the sent one, so ML fails too).
  "und weight" = Hamming weight of the wrong codeword over all n columns of H (incl. punctured columns).
- Stop per cap: 200 detected FE (target), else the 6 h wall cap / frame cap (column `stop`: max_wall /
  max_frames). Undetected counts are reported with exact 95% Poisson (Garwood) CIs.

## Codes
| label | construction | H | n_tx, k |
|---|---|---|---|
| 5G BG2 Z11 | aSCED-48 / beam code (asserted equal) | 88x154, 2Z punctured | 132, 66 |
| 5G BG2 Z32 | `generate_5G_LDPC(2, 256, 512)`, K_b 8 | 320x576 | 512, 256 |
| 5G BG2 Z64 | K_b 8 | 640x1152 | 1024, 512 |
| 5G BG2 Z104 | K_b 10 | 1248x2288 | 2080, 1040 |
| 5G BG1 Z96 | K_b 22, 24 base rows | 2304x4416 | 4224, 2112 |
| CCSDS (128,64), (256,128) | `Codes/CCSDS` alists | 64x128, 128x256 | 128/256, 64/128 |

All 5G codes are rate 1/2 = the first K_b+2 base rows (2Z punctured systematic columns). CCSDS (512,256) is not in
the repo (not run). Sanity: 5G Z11, cap 32, 4.0 dB FER 8.07e-4 vs the earlier NMSA-32 reference 8.60e-4.

## Results
See `tables.md` (generated; FER, detected / undetected FE, undetected share with 95% CI, ML share, weights).

## Verdict
- **Holds** in the sense "most errors are detected": the detected share is >= 89% at every point (both caps).
- **Rarely undetected is code-dependent, not length-dependent.** CCSDS (128,64) / (256,128): 0 undetected in
  ~12k FE (upper 95% bound 0.1-5% per point). Every 5G NR BG2 code (n = 132, 512, 1024, 2080) has undetected
  errors, with low-weight wrong codewords (weight 12-30 incl. punctured columns): 0.3-1.5% of FE at 32 it in the
  waterfall, rising with SNR (floor region) to 2-6% at 32 it and 4-11% at 1000 it. Larger n does not remove them
  (n = 2080 at 2.1 dB / 1000 it: 24 of 224 FE). BG1 n = 4224: 0 undetected (but few FE at the highest SNRs).
- **Iteration cap:** 1000 iterations convert many detected failures into successes (FER 2-50x lower) but not the
  undetected ones, so the undetected share grows 2-5x relative to 32 iterations.
- ML share of undetected errors: mixed, from 0/13 (n = 132, 5 dB) to 18/24 (n = 2080, 2.1 dB): many undetected errors
  are not ML errors, i.e. BP converged to a less likely codeword.
- Points marked `running` / `max_frames` / `max_wall` are below 200 detected FE (wall/frame cap); their counts are
  final once tasks 597549_14/15 end (rerun `sweeps/bpdet_collect.py`).
