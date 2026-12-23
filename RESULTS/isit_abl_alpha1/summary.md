# Table I alpha = 1 row (sweeps/isit_abl_alpha1_collect.py)

## (B) paired vs headline (alpha 2), same frames (revision role 5)

| Eb/N0 | frames | FE a1 / a2 | b (only a1) / c (only a2) | z | FER ratio a1/a2 [95% CI] | McNemar p | effort incl. a1 / a2 | effort ratio [95% CI] |
|---|---|---|---|---|---|---|---|---|
| 3 dB | 1e+06 | 454 / 444 | 35 / 25 | 1.29 | 1.023 [0.986, 1.058] | 0.245 | 120.794 / 120.883 | 0.9993 [0.9989, 0.9996] |
| 4 dB | 4e+07 | 409 / 404 | 16 / 11 | 0.96 | 1.012 [0.985, 1.037] | 0.442 | 7.967 / 7.968 | 0.9999 [0.9998, 1.0000] |

## (A) Table I convention (same seed as v00, unpaired sigma)

| Eb/N0 | FER (FE) | ratio +- 1 sigma | effort incl. ratio |
|---|---|---|---|
| 3 dB | 5.161e-04 (427) | 1.03 +- 0.07 | 1.000 |
| 4 dB | 9.911e-06 (318) | 1.03 +- 0.08 | 1.000 |

P_rank (AUC, F128_bw64, 3.0 dB, 616 events): alpha 1 0.879, alpha 2 0.890 (RESULTS/prune_scores/offline_pooled.json dumps.dump_fpw1024_snr3.scores.{bethe_msg+pm_ch, bethe_msg+2pm_ch}.F128_bw64.auc)
