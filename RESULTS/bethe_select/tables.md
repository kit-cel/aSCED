
## 3 dB: 5e+05 frames (199799 split), tau = 5 L_c = 19.95; >= 2 distinct codewords in the list (headline stop): 20018 frames (4.00e-02)

Validation vs lib (first 20000 frames, 8047 split): effort / latency / #splits / correct / converged / D_out identical in 1.0000 / 1.0000 / 1.0000 / 1.0000 / 1.0000 / 1.0000 of the split frames.

Theory check, every frozen path: dev = (bethe_msg + pm_ch) - C(y) - D, C(y) = sum_i softplus(-|L_i|)
- no_override: n = 278561, dev 1/10/50/90/99% = [-10.97, -4.28, 0.05, 1.99, 7.19], mean |dev| = 1.88
- override>=1: n = 46534, dev 1/10/50/90/99% = [24.71, 27.95, 31.24, 37.03, 42.65], mean |dev| = 32.00
- corr(D, bethe_msg + pm_ch - C) = 0.539; corr(D, S1 - C) = 0.727; frozen paths with >= 1 overridden clamp: 0.143

| selection (headline stop rule) | FE | FER | agreement with argmin D (multi-codeword frames) | fixed / broken vs D |
|---|---|---|---|---|
| D (headline) | 221 | 4.420e-04 | 1.0000 | 0 / 0 |
| S1 | 294 | 5.880e-04 | 0.9923 | 21 / 94 |
| bethe_msg | 1132 | 2.264e-03 | 0.9490 | 17 / 928 |
| bethe_msg+pm_ch | 624 | 1.248e-03 | 0.9741 | 22 / 425 |

| accept rule / selection | FE | FER | effort | latency | fixed / broken vs headline |
|---|---|---|---|---|---|
| D <= 5Lc (headline); select D | 221 | 4.420e-04 | 114.440 | 10.291 | 0 / 0 |
| D <= 5Lc (headline); select S1 | 294 | 5.880e-04 | 114.440 | 10.291 | 21 / 94 |
| (bethe_msg+pm_ch) - C <= 5Lc; select D | 225 | 4.500e-04 | 115.657 | 10.436 | 1 / 5 |
| (bethe_msg+pm_ch) - C <= 5Lc; select S1 | 293 | 5.860e-04 | 115.657 | 10.436 | 20 / 92 |
| S1 - C <= 5Lc; select D | 221 | 4.420e-04 | 145.971 | 11.960 | 0 / 0 |
| S1 - C <= 5Lc; select S1 | 296 | 5.920e-04 | 145.971 | 11.960 | 21 / 96 |
| S1 <= theta (theta = 51.0, matched effort); select D | 223 | 4.460e-04 | 114.439 | 9.903 | 1 / 3 |
| S1 <= theta (theta = 51.0, matched effort); select S1 | 297 | 5.940e-04 | 114.439 | 9.903 | 21 / 97 |

## 3.5 dB: 3e+06 frames (648037 split), tau = 5 L_c = 22.39; >= 2 distinct codewords in the list (headline stop): 30594 frames (1.02e-02)

Validation vs lib (first 20000 frames, 4365 split): effort / latency / #splits / correct / converged / D_out identical in 1.0000 / 1.0000 / 1.0000 / 1.0000 / 1.0000 / 1.0000 of the split frames.

Theory check, every frozen path: dev = (bethe_msg + pm_ch) - C(y) - D, C(y) = sum_i softplus(-|L_i|)
- no_override: n = 873612, dev 1/10/50/90/99% = [-11.79, -4.58, 0.02, 1.78, 7.73], mean |dev| = 1.92
- override>=1: n = 236313, dev 1/10/50/90/99% = [24.23, 27.53, 31.14, 37.51, 43.91], mean |dev| = 32.00
- corr(D, bethe_msg + pm_ch - C) = 0.484; corr(D, S1 - C) = 0.679; frozen paths with >= 1 overridden clamp: 0.213

| selection (headline stop rule) | FE | FER | agreement with argmin D (multi-codeword frames) | fixed / broken vs D |
|---|---|---|---|---|
| D (headline) | 219 | 7.300e-05 | 1.0000 | 0 / 0 |
| S1 | 275 | 9.167e-05 | 0.9961 | 12 / 68 |
| bethe_msg | 1166 | 3.887e-04 | 0.9660 | 18 / 965 |
| bethe_msg+pm_ch | 607 | 2.023e-04 | 0.9846 | 16 / 404 |

| accept rule / selection | FE | FER | effort | latency | fixed / broken vs headline |
|---|---|---|---|---|---|
| D <= 5Lc (headline); select D | 219 | 7.300e-05 | 29.142 | 6.964 | 0 / 0 |
| D <= 5Lc (headline); select S1 | 275 | 9.167e-05 | 29.142 | 6.964 | 12 / 68 |
| (bethe_msg+pm_ch) - C <= 5Lc; select D | 220 | 7.333e-05 | 29.649 | 7.010 | 1 / 2 |
| (bethe_msg+pm_ch) - C <= 5Lc; select S1 | 275 | 9.167e-05 | 29.649 | 7.010 | 12 / 68 |
| S1 - C <= 5Lc; select D | 215 | 7.167e-05 | 41.471 | 7.662 | 4 / 0 |
| S1 - C <= 5Lc; select S1 | 282 | 9.400e-05 | 41.471 | 7.662 | 18 / 81 |
| S1 <= theta (theta = 52.0, matched effort); select D | 217 | 7.233e-05 | 29.141 | 6.845 | 3 / 1 |
| S1 <= theta (theta = 52.0, matched effort); select S1 | 278 | 9.267e-05 | 29.141 | 6.845 | 17 / 76 |

## 4 dB: 2e+07 frames (1847721 split), tau = 5 L_c = 25.12; >= 2 distinct codewords in the list (headline stop): 34103 frames (1.71e-03)

Validation vs lib (first 20000 frames, 1857 split): effort / latency / #splits / correct / converged / D_out identical in 1.0000 / 1.0000 / 1.0000 / 1.0000 / 1.0000 / 1.0000 of the split frames.

Theory check, every frozen path: dev = (bethe_msg + pm_ch) - C(y) - D, C(y) = sum_i softplus(-|L_i|)
- no_override: n = 2439383, dev 1/10/50/90/99% = [-12.76, -4.96, 0.0, 1.63, 8.4], mean |dev| = 2.02
- override>=1: n = 1019366, dev 1/10/50/90/99% = [23.48, 27.01, 30.76, 37.74, 44.93], mean |dev| = 31.81
- corr(D, bethe_msg + pm_ch - C) = 0.452; corr(D, S1 - C) = 0.649; frozen paths with >= 1 overridden clamp: 0.295

| selection (headline stop rule) | FE | FER | agreement with argmin D (multi-codeword frames) | fixed / broken vs D |
|---|---|---|---|---|
| D (headline) | 179 | 8.950e-06 | 1.0000 | 0 / 0 |
| S1 | 243 | 1.215e-05 | 0.9971 | 10 / 74 |
| bethe_msg | 929 | 4.645e-05 | 0.9763 | 13 / 763 |
| bethe_msg+pm_ch | 525 | 2.625e-05 | 0.9887 | 7 / 353 |

| accept rule / selection | FE | FER | effort | latency | fixed / broken vs headline |
|---|---|---|---|---|---|
| D <= 5Lc (headline); select D | 179 | 8.950e-06 | 7.849 | 5.618 | 0 / 0 |
| D <= 5Lc (headline); select S1 | 243 | 1.215e-05 | 7.849 | 5.618 | 10 / 74 |
| (bethe_msg+pm_ch) - C <= 5Lc; select D | 188 | 9.400e-06 | 8.059 | 5.629 | 2 / 11 |
| (bethe_msg+pm_ch) - C <= 5Lc; select S1 | 242 | 1.210e-05 | 8.059 | 5.629 | 10 / 73 |
| S1 - C <= 5Lc; select D | 173 | 8.650e-06 | 10.990 | 5.812 | 7 / 1 |
| S1 - C <= 5Lc; select S1 | 247 | 1.235e-05 | 10.990 | 5.812 | 18 / 86 |
| S1 <= theta (theta = 53.5, matched effort); select D | 184 | 9.200e-06 | 7.849 | 5.597 | 3 / 8 |
| S1 <= theta (theta = 53.5, matched effort); select S1 | 247 | 1.235e-05 | 7.849 | 5.597 | 12 / 80 |
