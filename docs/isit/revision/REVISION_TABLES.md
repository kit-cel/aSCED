# ISIT revision: generated numbers (make_revision_numbers.py) -- do not edit

Rules: Eb/N0 at a target FER only where two neighbouring points bracket it; log10 FER linear in dB; gain = Eb/N0(reference) − Eb/N0(proposed), subtracted unrounded, then rounded to 2 decimals (positive = proposed better). `*` = the interpolation interval uses a flagged point (older gate / counter, square in the figure). `–` = not bracketed.

## 5G (132,66)

### Required Eb/N0 (dB)

| curve | .dat | FER 1e-3 | 1e-4 | 1e-5 |
|---|---|---|---|---|
| Beam B 256 (proposed) | `fig5g_beam256` | 2.782 | 3.381 | 4.002 |
| Beam B 64 | `fig5g_beam64` | 2.904 | 3.487 | 4.073 |
| Beam256 + aSCED-48 union (journal cand.) | `fig5g_union` | 2.728 | 3.293 | 3.849 |
| aSCED-48, 5-it. gate | `fig5g_asced48g5` | 3.317 | 3.837 | 4.268 |
| aSCED-384, 5-it. gate (8-it. fallback where *) | `fig5g_asced384g5` | 3.011* | 3.498* | 3.965* |
| aSCED-48, 8-it. gate (superseded) | `fig5g_asced48g` | 3.330 | 3.834 | 4.270 |
| aSCED-384, 8-it. gate (superseded) | `fig5g_asced384g` | 2.987 | 3.498 | 3.965 |
| Ye et al. (as-is) | `fig5g_ye` | 3.237 | 3.879 | 4.448 |
| AED-11 (author) | `fig5g_aed11` | 3.688 | 4.243 | 4.763 |
| NMSA-155 | `fig5g_bp155` | 3.736 | 4.321 | 4.860 |
| OSD-4 (lit. <= 3.0 dB + own) | `fig5g_osd4` | 2.630 | 3.212 | 3.731 |

### Horizontal gains (dB) of the proposed curves

| proposed | vs reference | FER 1e-3 | 1e-4 | 1e-5 |
|---|---|---|---|---|
| Beam B 256 (proposed) | Beam B 64 | +0.12 | +0.11 | +0.07 |
| Beam B 256 (proposed) | Beam256 + aSCED-48 union (journal cand.) | -0.05 | -0.09 | -0.15 |
| Beam B 256 (proposed) | aSCED-48, 5-it. gate | +0.53 | +0.46 | +0.27 |
| Beam B 256 (proposed) | aSCED-384, 5-it. gate (8-it. fallback where *) | +0.23* | +0.12* | -0.04* |
| Beam B 256 (proposed) | aSCED-48, 8-it. gate (superseded) | +0.55 | +0.45 | +0.27 |
| Beam B 256 (proposed) | aSCED-384, 8-it. gate (superseded) | +0.21 | +0.12 | -0.04 |
| Beam B 256 (proposed) | Ye et al. (as-is) | +0.46 | +0.50 | +0.45 |
| Beam B 256 (proposed) | AED-11 (author) | +0.91 | +0.86 | +0.76 |
| Beam B 256 (proposed) | NMSA-155 | +0.95 | +0.94 | +0.86 |
| Beam B 256 (proposed) | OSD-4 (lit. <= 3.0 dB + own) | -0.15 | -0.17 | -0.27 |
| Beam B 64 | Beam B 256 (proposed) | -0.12 | -0.11 | -0.07 |
| Beam B 64 | Beam256 + aSCED-48 union (journal cand.) | -0.18 | -0.19 | -0.22 |
| Beam B 64 | aSCED-48, 5-it. gate | +0.41 | +0.35 | +0.19 |
| Beam B 64 | aSCED-384, 5-it. gate (8-it. fallback where *) | +0.11* | +0.01* | -0.11* |
| Beam B 64 | aSCED-48, 8-it. gate (superseded) | +0.43 | +0.35 | +0.20 |
| Beam B 64 | aSCED-384, 8-it. gate (superseded) | +0.08 | +0.01 | -0.11 |
| Beam B 64 | Ye et al. (as-is) | +0.33 | +0.39 | +0.37 |
| Beam B 64 | AED-11 (author) | +0.78 | +0.76 | +0.69 |
| Beam B 64 | NMSA-155 | +0.83 | +0.83 | +0.79 |
| Beam B 64 | OSD-4 (lit. <= 3.0 dB + own) | -0.27 | -0.28 | -0.34 |
| Beam256 + aSCED-48 union (journal cand.) | Beam B 256 (proposed) | +0.05 | +0.09 | +0.15 |
| Beam256 + aSCED-48 union (journal cand.) | Beam B 64 | +0.18 | +0.19 | +0.22 |
| Beam256 + aSCED-48 union (journal cand.) | aSCED-48, 5-it. gate | +0.59 | +0.54 | +0.42 |
| Beam256 + aSCED-48 union (journal cand.) | aSCED-384, 5-it. gate (8-it. fallback where *) | +0.28* | +0.21* | +0.12* |
| Beam256 + aSCED-48 union (journal cand.) | aSCED-48, 8-it. gate (superseded) | +0.60 | +0.54 | +0.42 |
| Beam256 + aSCED-48 union (journal cand.) | aSCED-384, 8-it. gate (superseded) | +0.26 | +0.21 | +0.12 |
| Beam256 + aSCED-48 union (journal cand.) | Ye et al. (as-is) | +0.51 | +0.59 | +0.60 |
| Beam256 + aSCED-48 union (journal cand.) | AED-11 (author) | +0.96 | +0.95 | +0.91 |
| Beam256 + aSCED-48 union (journal cand.) | NMSA-155 | +1.01 | +1.03 | +1.01 |
| Beam256 + aSCED-48 union (journal cand.) | OSD-4 (lit. <= 3.0 dB + own) | -0.10 | -0.08 | -0.12 |

## CCSDS (128,64)

### Required Eb/N0 (dB)

| curve | .dat | FER 1e-3 | 1e-4 | 1e-5 |
|---|---|---|---|---|
| Beam B 256 | `figccsds128_beam256` | 3.280 | 3.764 | 4.180 |
| NMSA-155 | `figccsds128_bp155` | 4.147 | 4.633 | – |
| AED-16 | `figccsds128_aed` | 4.085 | 4.587 | – |
| ML database / OSD-4 | `figccsds128_ml` | 2.536 | 3.054 | 3.504 |

### Horizontal gains (dB) of the proposed curves

| proposed | vs reference | FER 1e-3 | 1e-4 | 1e-5 |
|---|---|---|---|---|
| Beam B 256 | NMSA-155 | +0.87 | +0.87 | – |
| Beam B 256 | AED-16 | +0.80 | +0.82 | – |
| Beam B 256 | ML database / OSD-4 | -0.74 | -0.71 | -0.68 |

## CCSDS (256,128)

### Required Eb/N0 (dB)

| curve | .dat | FER 1e-3 | 1e-4 | 1e-5 |
|---|---|---|---|---|
| Beam B 256 | `figccsds256_beam256` | 3.039 | 3.401 | 3.701 |
| Beam B 2048 (T 155) | `figccsds256_beam2048` | 2.958 | 3.301 | 3.608 |
| EC (S1) (gate 8) | `figccsds256_ec` | 2.878 | 3.238 | 3.554 |
| aSCED-31 (author, ungated) | `figccsds256_asced31` | 3.365 | 3.764 | – |
| AED-32 | `figccsds256_aed` | 3.457 | 3.852 | – |
| NMSA-155 | `figccsds256_bp155` | 3.514 | 3.869 | – |
| OSD-4 (not ML) | `figccsds256_osd4` | 2.839 | 3.343 | – |
| Beam B 2048 (T 1000, superseded) | `figccsds256_beam2048_T1000` | 2.968 | 3.306 | 3.610 |

### Horizontal gains (dB) of the proposed curves

| proposed | vs reference | FER 1e-3 | 1e-4 | 1e-5 |
|---|---|---|---|---|
| Beam B 256 | Beam B 2048 (T 155) | -0.08 | -0.10 | -0.09 |
| Beam B 256 | EC (S1) (gate 8) | -0.16 | -0.16 | -0.15 |
| Beam B 256 | aSCED-31 (author, ungated) | +0.33 | +0.36 | – |
| Beam B 256 | AED-32 | +0.42 | +0.45 | – |
| Beam B 256 | NMSA-155 | +0.47 | +0.47 | – |
| Beam B 256 | OSD-4 (not ML) | -0.20 | -0.06 | – |
| Beam B 2048 (T 155) | Beam B 256 | +0.08 | +0.10 | +0.09 |
| Beam B 2048 (T 155) | EC (S1) (gate 8) | -0.08 | -0.06 | -0.05 |
| Beam B 2048 (T 155) | aSCED-31 (author, ungated) | +0.41 | +0.46 | – |
| Beam B 2048 (T 155) | AED-32 | +0.50 | +0.55 | – |
| Beam B 2048 (T 155) | NMSA-155 | +0.56 | +0.57 | – |
| Beam B 2048 (T 155) | OSD-4 (not ML) | -0.12 | +0.04 | – |
| Beam B 2048 (T 155) | Beam B 2048 (T 1000, superseded) | +0.01 | +0.00 | +0.00 |

## 5G (132,66): effort at equal Eb/N0 (mean BP iterations per frame)

Beam: BP only / incl. one unit per S1-scored candidate. aSCED: incl. the initial BP (5-it. gate, BP stops at the gate, fixed counter). aSCED-384 at SNRs where job 617756 is not finished: effort of the 5-it.-gate **pilot** (job 617183; 6.8e4–1.0e6 frames, FE too low for its FER) — marked `p`. Union: beam + aSCED-48 (BP only / incl. scoring; 2.0/2.5 dB old aSCED counter, BP only).

| Eb/N0 | Beam 256 BP / +scor. | Beam 64 BP / +scor. | union BP / +scor. | aSCED-48 5-it | aSCED-384 5-it | NMSA-155 | aSCED-48 8-it (old) | aSCED-384 8-it (old) |
|---|---|---|---|---|---|---|---|---|
| 2 | 908.3 / 980.3 | 542.7 / 601 | 1355 / – | 1056 | 9406 | 30.5 | 665.1 | 5593 |
| 2.5 | 360.4 / 381.9 | 231.2 / 251.4 | 581.1 / – | 805.3 | 7328 | 15.3 | 368 | 3152 |
| 3 | 115.8 / 120.9 | 80.62 / 86.12 | 192.3 / 197.3 | 522.2 | 4818 | 8.08 | 162 | 1389 |
| 3.5 | 29.15 / 29.96 | 22.64 / 23.67 | 48.51 / 49.32 | 281.7 | 2624 p | 5.2 | 56.56 | 470.5 |
| 4 | 7.878 / 7.968 | 7.065 / 7.196 | 11.07 / 11.16 | 122.2 | 1122 p | 4.06 | 16.79 | 120.7 |
| 4.5 | 3.936 / 3.942 | 3.876 / 3.886 | 4.258 / 4.264 | 42.42 | 373.7 p | 3.48 | 5.834 | 25.09 |

### Ratios at equal Eb/N0 (beam incl. scoring / reference; FER ratio proposed / reference)

| Eb/N0 | FER B256/aSCED-48₅ | effort B256/aSCED-48₅ | FER B256/aSCED-384 | effort B256/aSCED-384₅ | FER B64/aSCED-384 | effort B64/aSCED-384₅ | FER union/B256 | effort union/B256 (+scor.) | FER B256/OSD-4 | FER B256/NMSA-155 |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 0.217 | 0.928 | 0.462 | 0.1042 | 0.606 | 0.0639 | 0.961 | 1.492 (BP only) | 1.43 | 0.106 |
| 2.5 | 0.146 | 0.474 | 0.420 | 0.0521 | 0.619 | 0.0343 | 0.865 | 1.612 (BP only) | 1.76 | 0.059 |
| 3 | 0.124 | 0.232 | 0.421 | 0.0251 | 0.673 | 0.0179 | 0.766 | 1.632 | 1.77 | 0.033 |
| 3.5 | 0.131 | 0.106 | 0.632* | 0.0114p | 0.956* | 0.0090p | 0.672 | 1.647 | 2.20 | 0.025 |
| 4 | 0.216 | 0.065 | 1.201* | 0.0071p | 1.657* | 0.0064p | 0.532 | 1.401 | 3.42 | 0.029 |
| 4.5 | 0.424 | 0.093 | 1.388* | 0.0105p | 1.806* | 0.0104p | 0.557 | 1.082 | 3.11 | 0.022 |

`*` aSCED-384 FER is the OLD 8-it.-gate point at that SNR (job 617756 not finished there; flagged in the figure); `p` effort from the 5-it. pilot.

