# J3: split prior L_split × prune weight α (5G NR BG2 (132,66), BSD-256)

Job **619904** (63 tasks, all COMPLETED). Runner `sweeps/jext_lsplit_run.py` (wrapper around
`sweeps/bsd_hard_assign_run.py`); collect with `.venv-isit/bin/python sweeps/jext_lsplit_collect.py` →
`RESULTS/jext_lsplit/summary.json`. Lib: channel-code-lib2 `feature/bsd-hard-assign` @fb93f00, overlay `build/ha/pkg`,
.so md5 `85657d55…` (the same lib and .so for every shard).

- **Variant `L<L>_a<α>`:** the headline (config A of `docs/isit/review1/HARD_ASSIGN.md`) with two changes:
  - `clamp_llr = L`: the BP prior at an assigned VN is (1−2a)·L, and the Bethe VN term uses λ + (1−2a)·L.
  - The prune score is `bethe_msg + α·pm_ch`.
  - Everything else is unchanged: W0 128, W 64, B 256, I_round 5, T 155, NMSA 0.75, β 5 / K 5 / M 64.
- **Frames:** isit_transfer_common stream "sanity", batch size 20 000. Every cell decodes the **same frames**, so all
  comparisons below are paired.
  - 3.0 dB: batches [0, 50) = 1e6 frames, α ∈ {1, 2, 4}.
  - 4.0 dB: batches [0, 2400) = 4.8e7 frames in 6 shards, α = 2 only.
- **Reference:** L30_a2, the ISIT headline.
- **Statistics:**
  - FER ratio = FER_X / FER_ref = (s+b)/(s+c), with an exact conditional (Clopper–Pearson) 95 % CI. Here b = frames
    where only X errs, c = frames where only the reference errs, and s = frames where both err.
  - p = exact McNemar test (two-sided binomial on b given b+c).
  - Effort = mean BP iterations. "Incl. scoring" adds scored_candidates[0]+[1]. Effort ratios are paired ratios of
    means, with a delta-method CI (all CIs are narrower than ±0.004).
- **FE:** every point has ≥ 200 FE. The minimum is 242 (L10_a2 at 4 dB). No point is flagged.

## 1. Reproduction check: L30_a2 ≡ config A (job 619757)

The runner states L30_a2 == A bit for bit: same frames, same lib, same config. The only difference is that A also
ran with `prune_shadow_weights`, which is observational. The check passes exactly on all shared frames.

| SNR | shared frames | FE L30_a2 / A | effort L30_a2 / A | effort incl. scoring | per-frame identical |
|---|---|---|---|---|---|
| 3.0 | 1e6 (batches 0–49) | 412 / 412 | 116.371941 / 116.371941 | 121.466438 / 121.466438 | yes |
| 4.0 | 4e7 (batches 0–1999) | 356 / 356 | 7.84268675 / 7.84268675 | 7.930212425 / 7.930212425 | yes |

- **Fields compared, all identical:** per frame err, eff, scored, outcome, conv and latency; the per-stage kept and
  candidate hash chains; the sparse bsd_diag rows; the per-shard diag column sums; the .so md5; the lib commit.
- **Shadow columns:** the three shadow-ranking columns (`shadow_diff_stages`, `shadow_diff_paths`,
  `cons_lost_shadow`) are excluded from the comparison. Only A computes them, and they are all zero in L30_a2.
- **4 dB frame count:** this grid extends 4 dB by one shard (batches 2000–2399, 8e6 frames, 67 FE). So the 4 dB
  reference here has 423 FE over 4.8e7 frames, against 356 over 4e7 for A.

## 2. Grid at 3.0 dB (1e6 frames per cell)

FE (FER ratio vs L30_a2 [95 % CI]; b/c; p):

| L \ α | 1 | 2 | 4 |
|---|---|---|---|
| 2  | 814 (1.976 [1.82, 2.14]; 560/158; 1e-53) | 842 (2.044 [1.89, 2.21]; 579/149; 1e-60) | 880 (2.136 [1.97, 2.30]; 614/146; 5e-69) |
| 5  | **308 (0.748 [0.685, 0.819]; 89/193; 6e-10)** | 325 (0.789 [0.724, 0.863]; 94/181; 2e-7) | 359 (0.871 [0.797, 0.954]; 125/178; 0.003) |
| 10 | **308 (0.748 [0.700, 0.805]; 48/152; 9e-14)** | **308 (0.748 [0.704, 0.801]; 40/144; 6e-15)** | 365 (0.886 [0.822, 0.958]; 90/137; 0.002) |
| 15 | 345 (0.837 [0.802, 0.882]; 24/91; 2e-10) | 341 (0.828 [0.810, 0.858]; 7/78; 3e-16) | 398 (0.966 [0.909, 1.027]; 68/82; 0.29) |
| 20 | 380 (0.922 [0.884, 0.968]; 28/60; 9e-4) | 370 (0.898 [0.898, 0.914]; 0/42; 5e-13) | 427 (1.036 [0.980, 1.094]; 73/58; 0.22) |
| 30 | 422 (1.024 [0.990, 1.057]; 28/18; 0.18) | **412 (ref)** | 472 (1.146 [1.098, 1.186]; 81/21; 2e-9) |
| 60 | 423 (1.027 [0.992, 1.059]; 29/18; 0.14) | 413 (1.002 [0.998, 1.002]; 1/0; 1) | 474 (1.150 [1.103, 1.190]; 82/20; 4e-10) |

Effort ratio vs L30_a2 (incl. scoring), with the absolute value in parentheses (reference 121.47 incl. / 116.37 excl.):

| L \ α | 1 | 2 | 4 |
|---|---|---|---|
| 2  | 0.820 (99.54) | 0.824 (100.10) | 0.832 (101.06) |
| 5  | **0.717 (87.07)** | **0.719 (87.33)** | 0.721 (87.61) |
| 10 | 0.851 (103.40) | 0.852 (103.46) | 0.853 (103.60) |
| 15 | 0.943 (114.56) | 0.944 (114.63) | 0.945 (114.80) |
| 20 | 0.984 (119.55) | 0.985 (119.61) | 0.986 (119.81) |
| 30 | 0.9995 (121.40) | 1 (121.47) | 1.002 (121.67) |
| 60 | 1.001 (121.63) | 1.002 (121.69) | 1.004 (121.90) |

- **Effort excluding scoring:** the ratios are within 0.016 of the values above. For example, L5 ≈ 0.704–0.708 and
  L10 ≈ 0.846–0.848.
- **Latency:** the runner's per-frame `latency` field has mean 10.31 at L30 and 8.60 / 8.92 / 9.69 / 10.14 / 10.29
  at L = 2 / 5 / 10 / 15 / 20. The 99th percentile is 50 everywhere except L2 (55).
- **Peak memory:** not logged by this runner.
- **Wrong-root counts:** not logged by this runner. The oracle outcome classes are in the summary.

## 3. Grid at 4.0 dB (α = 2, 4.8e7 frames per cell)

| L | FE | FER | FER ratio vs L30_a2 [95 % CI] | b / c | McNemar p | effort incl. scoring (ratio) | errors: ML / pruned / survived-not-found |
|---|---|---|---|---|---|---|---|
| 2  | 1239 | 2.58e-5 | 2.929 [2.70, 3.17] | 1007 / 191 | 3e-134 | 6.418 (0.810) | 101 / 653 / 485 |
| 5  | 316 | 6.58e-6 | 0.747 [0.677, 0.827] | 124 / 231 | 1e-8 | **5.923 (0.747)** | 113 / 25 / 178 |
| 10 | **242** | **5.04e-6** | **0.572 [0.535, 0.619]** | 35 / 216 | 5e-33 | 6.528 (0.824) | 117 / 13 / 112 |
| 15 | 262 | 5.46e-6 | 0.619 [0.596, 0.654] | 14 / 175 | 1e-36 | 7.170 (0.905) | 119 / 25 / 118 |
| 20 | 305 | 6.35e-6 | 0.721 [0.706, 0.749] | 6 / 124 | 9e-30 | 7.608 (0.960) | 119 / 50 / 136 |
| 30 (ref) | 423 | 8.81e-6 | 1 | – | – | 7.927 (1) | 119 / 110 / 194 |
| 60 | 564 | 1.175e-5 | 1.333 [1.306, 1.343] | 143 / 2 | 5e-40 | 7.981 (1.007) | 119 / 211 / 234 |

- The latency mean is 5.52–5.62 across all L, and the 99th percentile is 10.
- At 3 dB the errors at L30_a2 split as ML / pruned / survived-not-found 170 / 169 / 73. At L10_a2 they are
  173 / 91 / 44, and at L5_a2 165 / 108 / 52.

## 4. Best cells, and whether anything beats L30/α2

- **3.0 dB:**
  - **Lowest FE:** L5_a1, L10_a1 and L10_a2 tie at 308 FE (0.748×), each with p < 1e-9.
  - **Lowest effort:** L5_a1 has the lowest effort of the grid (0.717× incl. scoring).
  - **Strongest paired separation:** L10_a2, with b/c 40/144 at 0.852× effort.
  - Every cell with L ∈ {5, 10, 15} and α ∈ {1, 2}, and L20 with α ∈ {1, 2}, has significantly lower FER than L30_a2
    at lower effort. L15_a2 and L20_a2 are almost one-sided: 7/78 and 0/42.
- **4.0 dB:**
  - **Lowest FE:** L10_a2, 0.572× [0.535, 0.619] at 0.824× effort.
  - **Lowest effort:** L5_a2, 0.747× FER at 0.747× effort.
  - L15 and L20 are also significantly better, at 0.905× and 0.960× effort.
- **Significantly worse at both SNRs:** L2, which raises FER 2–3× and has many "pruned" errors (BP overturn rate of
  assigned bits 0.24–0.31). Also L60 at 4 dB, 1.33× (143/2); it ties at 3 dB (1/0).
- **α:**
  - α = 4 has more FE than α = 2 at every L at 3 dB (vs L30_a2 it is significant for L ≥ 30), with the extra errors mostly "pruned". For example, L30_a4 is
    1.15× (81/21).
  - α = 1 vs α = 2, paired at 3 dB (α1-only / α2-only errors, exact p): L2 100/128 (0.07), L5 19/36 (0.03,
    unadjusted for 7 tests), L10 21/21 (1.0), L15 25/21 (0.66), L20 33/23 (0.23), L30 and L60 28/18 (0.18). So α = 1
    is nominally better at small L (L5) and nominally worse at L ≥ 20. Neither difference survives a multiplicity
    correction.
  - α was not refit per L; 4 dB has α = 2 only.
- **ML floor at 4 dB:** the ML-error count is essentially constant over L ≥ 5 (113–119). The gain at small L comes
  from fewer "pruned" and "survived-not-found" errors. At L10_a2, 117 of 242 errors are ML errors.

## 5. Verdict

L_split = 30 is not the best value. Several cells beat L30_a2 significantly at lower effort, all on identical frames:

- **L10_a2:** 0.748× FER at 0.852× effort at 3 dB, and 0.572× FER at 0.824× effort at 4 dB.
- **L5:** about 0.75–0.79× FER at about 0.72–0.75× effort at both SNRs.

L_split ≤ 2 collapses (2–3× FER). L60 is worse than L30 at 4 dB (1.33×), which continues the hard-assignment
trend (∞: 1.40× in HARD_ASSIGN.md). α = 4 has more FE than α = 2 at every L at 3 dB. α = 1 and α = 2 are statistically indistinguishable after multiplicity correction (L5: 19/36, p 0.03 unadjusted). L30_a2 reproduces
config A of job 619757 bit for bit on all 1e6 / 4e7 shared frames.

## 6. Author decision (2026-12-27)
ISIT keeps L_split = 30 (headline, all ISIT figures and tables unchanged). The smaller-L_split result above is for the
journal extension only.
