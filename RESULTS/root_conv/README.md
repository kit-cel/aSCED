# P(wrong codeword | BP converged): beam root (5 it) and plain BP (32 / 1000 it)

Empirical conditional probability P = N_undetected / (N_frames − N_nonconverged), i.e. wrong-but-valid codewords among
frames where BP converged (syndrome zero). Table: `summary.json` (all rows, with frames, counts, 95% CIs and source).
Script: `sweeps/root_conv_summary.py` (reads the sources below; `.venv-isit/bin/python`).

## Definitions and checks
- **5 it = the beam decoder's root chunk** (NMSA 0.75, flooding, syndrome early stop). A frame is *split* if the beam
  split at least once; unsplit ⇔ root converged within 5 it (every unsplit frame used ≤ 5 it and is a valid
  codeword: unsplit correct = sent word; all 25 unsplit wrong 5G outputs checked valid in the raw records; no split frame
  stopped within 5 it). The beam has no gate on a converged root, so a converged root always ends the decode.
- **32 / 1000 it = plain BP** with the same update and early stop (`RESULTS/bp_detected`): undetected = Hx = 0, x ≠ sent;
  converged = frames − detected; each iteration limit has its own frame count. Own syndrome check agreed with the lib
  flag on every error frame.
- **Frame error** over all n columns of H in both studies, incl. the 22 punctured columns of 5G BG2 Z11 (n = 154).
  bp_detected uses the all-zero codeword (NMSA + channel symmetric); the beam studies use random codewords.
- **CIs:** exact Poisson (Garwood) 95% two-sided on the count, divided by the converged count. Zero counts: the upper
  end is 3.69/N_conv (two-sided); a one-sided 95% bound would be 3.00/N_conv.

## 5G NR BG2 (132,66)
| Eb/N0 (dB) | 5 it | 32 it | 1000 it |
|---|---|---|---|
| 3.0 | 0/600,084 (< 6.1e−6) | 28/195,927 = 1.43e−4 [9.5e−5, 2.1e−4] | 37/198,191 = 1.87e−4 [1.3e−4, 2.6e−4] |
| 3.5 | 2/5,805,499 = 3.45e−7 [4.2e−8, 1.2e−6] | — | — |
| 4.0 | 5/58,090,983 = 8.61e−8 [2.8e−8, 2.0e−7] | 11/999,204 = 1.10e−5 [5.5e−6, 2.0e−5] | 14/999,772 = 1.40e−5 [7.7e−6, 2.3e−5] |
| 4.5 | 18/707,896,667 = 2.54e−8 [1.5e−8, 4.0e−8] | — | — |
| 5.0 | 4/1,488,394,419 = 2.69e−9 [7.3e−10, 6.9e−9] (revision 12-18) | 3/15,999,800 = 1.88e−7 [3.9e−8, 5.5e−7] | 13/51,399,800 = 2.53e−7 [1.3e−7, 4.3e−7] |

## CCSDS (128,64) and (256,128): zero wrong convergences everywhere (95% upper bounds)
| Code | 5 it (beam root) | 32 it | 1000 it |
|---|---|---|---|
| (128,64) | 3.0 / 3.5 / 4.0 dB: 0 of 75,951 / 683,734 / 10,038,042 (< 4.9e−5 / 5.4e−6 / 3.7e−7) | 3.5 / 4.5 / 5.5 dB: < 1.9e−5 / 1.8e−6 / 6.0e−8 | same SNRs: < 1.9e−5 / 1.8e−6 / 1.2e−8 |
| (256,128) | 2.5 / 3.0 / 3.5 dB: 0 of 9,153 / 177,967 / 5,232,102 (< 4.0e−4 / 2.1e−5 / 7.1e−7) | 3.0 / 3.75 / 4.5 dB: < 2.4e−5 / 2.6e−6 / 5.0e−8 | same SNRs: < 2.4e−5 / 2.6e−6 / 1.2e−8 |

bp_detected CCSDS at 1000 it, highest SNR: stopped at the frame cap (95 / 138 detected FE), irrelevant for the zero count.

## Sources
- 5G 5 it: `RESULTS/beam_asced_cross/summary.json` (overlap.bp5_converged_wrong; converged = frames × (1 − effort.frac_split),
  an exact integer at every SNR); raw per-frame records `RESULTS/beam_asced_cross/raw/` (not committed).
- 5G 5 it, 5.0 dB (added revision 12-18, ISIT revision item 7): plain NMSA-0.75 flooding BP capped at 5 it (= the beam
  root: same update, early stop), 1.5e9 frames, **all-zero codeword** (symmetric decoder/channel, as bp_detected; the
  other 5-it cells use random codewords), 8 seeds 20261219001–008, array job 617184 (raw task ids 617195…), runner
  `sweeps/isit_rev_root5_run.py`, lib = `.venv-qb` build of channel-code-lib2 worktree prune-score-qbeam @b673d77
  (.so md5 db2bf61d…; its cap + 1 counter does not matter here, only the converged flag and output word are used; own
  syndrome check agreed with the lib flag on every frame); `RESULTS/isit_revision/root5/pooled.json` (collector
  `sweeps/isit_rev_root5_collect.py`). 11,605,581 detected (non-converged), 4 wrong converged (1 ML, 3 non-ML).
- 32 / 1000 it: `RESULTS/bp_detected/summary.json` (und, det, frames).
- CCSDS 5 it: transfer-calibration study P1, transfer (= headline) config α 2, scale 0.75, search stream
  (`RESULTS/isit_transfer/p1/raw/<code>/snr<s>/a2_s0.75.npz`, not committed; job 611385). Library
  channel-code-lib2 `feature/isit-transfer-noms` @06e3651 overlay build; P0 (job 611384) verified bit-identical per-frame
  decisions vs the published-curve library on all four codes. The transfer study itself is in progress
  (`docs/isit/transfer_study/`, uncommitted).
