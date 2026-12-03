# Decimation-score calibration for explore-then-complete (EC)

**Question:** the EC decoder ranks decimation candidates by `|L_ch + E / d^alpha|` ("extrinsic",
alpha = 0.5, a guess). `E` is the sum of incoming check messages (`LLR_total - L_ch`) and `d` is the
VN degree. What should the score be for each VN class, and do IR VNs deserve priority?

**Data:** current best config `{H,Hext}_ec_R8_sg_gi8_normonly_a0.5_extr`
(sweeps/noir_manifest.csv), 3.5 and 4.0 dB, on H (88x154) and H_ext (110x176). Collected with the
lib's oracle-only decimation event dump (channel-code-lib2 `feature/decim-calibration` @ 67ae334) in
SLURM job 592841 (32 CPUs, 2 h 44 min). The decoder's own decimation stays `normal_only`. The dump
covers the consistent leaf of every completion stage, at every decimation step up to and including
the first wrong clamp. At each of those steps it records **every** not-yet-clamped VN of all classes.

| point | frames | FE | EC entered | frames with events | records | outcome: cons. decimation wrong / ML error / initial BP wrong |
|---|---|---|---|---|---|---|
| H_ext 3.5 dB | 4.25 M | 357 | 181 k | 2517 | 1.87 M | 209 / 133 / 14 |
| H_ext 4.0 dB | 23.6 M | 147 | 263 k | 1823 | 1.20 M | 53 / 68 / 26 |
| H 3.5 dB | 6.30 M | 433 | 237 k | 2509 | 1.41 M | 255 / 150 / 27 |
| H 4.0 dB | 31.65 M | 220 | 297 k | 1612 | 0.98 M | 95 / 88 / 37 |

Every class has at least 21 k wrong-hard-decision records (most have 36 k to 150 k). Counts are in
`tables.md`. A replicate set (seed 7, about 2 min x 8 threads per point, ~600 event frames) is in
`events_local/` and `replicate_local/`. Its numbers agree with the main fit within the CIs.

## Model

For each class c (normal VNs by degree, state VNs by degree, IR VNs), fit a logistic model of the
true bit on the calibrated LLR `lambda = a_c L_ch + b_c E`. Features are signed relative to the true
bit, there is no intercept, and records with `|L_total| > 1e3` are excluded. Those records are
saturated next to hard-frozen VNs; there are 5-6 k of them and none is wrong. State and IR VNs are
punctured, so only `b_c` is identifiable for them. CIs come from a frame-cluster bootstrap with 200
reps. Every comparison below is out of sample, using 2-fold cross-fitting by frame.

## Fitted weights (pooled over 3.5 + 4.0 dB; 95% CI in `tables.md`)

| class | H: a_c | H: b_c | H: b/a | H_ext: a_c | H_ext: b_c | H_ext: b/a | current b/a = d^-0.5 |
|---|---|---|---|---|---|---|---|
| normal d1 | 0.766 | 0.184 | 0.24 | 0.779 | 0.181 | 0.23 | 1.00 |
| normal d2 | 0.720 | 0.186 | 0.26 | 0.730 | 0.193 | 0.26 | 0.71 |
| normal d3 | 0.633 | 0.158 | 0.25 | 0.661 | 0.159 | 0.24 | 0.58 |
| normal d4 | - | - | - | 0.644 | 0.151 | 0.23 | 0.50 |
| normal d5 | 0.435 | 0.135 | 0.31 | 0.445 | 0.137 | 0.31 | 0.45 |
| normal d6 / d7 | 0.376 (d6) | 0.109 | 0.29 | 0.378 (d7) | 0.102 | 0.27 | 0.41 / 0.38 |
| state d6 / d7 / d8 | - | 0.143 (d6) | - | - | 0.137 / 0.136 | - | - |
| IR (d1) | - | - | - | - | 0.184 | - | - |

The per-VN arrays ready for `Beam_Search_config.ec_decim_ch_weight` / `ec_decim_ext_weight` are
`weights_H.npz` and `weights_H_ext.npz`. Punctured classes get `a = 0`. To use them, set
`ec_decim_degree_alpha = 0` and use either `decimation_policy = "max_abs_llr"` with
`ec_decim_allowed = (vn_type == 0)` or another mask. None of these weights has been FER-tested.

**Effective alpha.** `b/a` is almost **flat in degree** at about 0.23-0.31; it does not follow
`d^-alpha`. A single power-law model over all normal VNs, `lambda = a L + c d^-alpha E`, gives:

- H: alpha = 0.21, c/a = 0.30
- H_ext: alpha = 0.21, c/a = 0.29

The per-degree "alpha_eff" values (1.9 at d2, 1.3 at d3, about 0.7 at d5-d7) are just a
constant-ratio effect read through a power law. The key point is that **E is overconfident by
about 3-4x relative to L_ch at every degree**, including degree 1, where the current score does not
normalize at all.

Two further effects:

- The absolute scale falls with degree (`a_c` 0.77 → 0.38). At the same (L, E), a high-degree VN is
  less reliable, so the scale matters when classes are ranked against each other.
- `b` depends on SNR and on the step. All-steps `b` drops from about 0.21 at 3.5 dB to about 0.13 at
  4.0 dB. Step-0 `b/a` is about 0.31-0.41, higher than the all-steps value, because messages
  inflate as neighbours freeze. A per-step or per-SNR scale is a possible refinement.

## Reliability findings (`reliability_*.png`)

- **Raw `LLR_total` is badly overconfident in every class.** A predicted error of 1e-3.5 is really
  about 1e-1.5 to 1e-2 for normal VNs.
- **After calibration, normal VNs of degree 1-4 are well calibrated** up to about 1e-3.5.
- **Normal VNs of degree 5-7 saturate.** Their top-confidence bins still err at roughly 1e-2 to
  1e-1, which matches the earlier finding that degree-7 VNs are clamped wrong 5.6-8% of the time.
  An error-floor variant, `P = eps + (1-2 eps) sigmoid(lambda)`, fits a small eps: 0.0028 / 0.006 on
  H and 0.0012 / 0.0027 on H_ext.
- **State and IR VNs are never reliable.** The empirical error rate plateaus at about 10-20% no
  matter how large |E| is. The floor fit gives eps of about 0.14 for state d6 (H), 0.12-0.13 for
  state d7/d8 (H_ext) and **0.19 for IR**.

## Ranking test: does a step's top-k contain a wrong VN?

Here k is the decoder's own step size. The test uses all recorded steps and is cross-fitted.

| H_ext pooled (19544 steps) | P(top-k has a wrong VN) | only this one wrong / only current wrong |
|---|---|---|
| current (`normal_only`, alpha 0.5 extrinsic) | 0.096 | - |
| calibrated `|lambda|`, normal only | 0.057 | 225 / 987 (McNemar p ~ 1e-114) |
| calibrated `|lambda|`, normal + IR | 0.056 | 216 / 1000 |
| calibrated `|lambda|`, all classes (incl. state) | 0.052 | 190 / 1058 |
| calibrated + error floor, normal only | 0.057 | 223 / 993 |

On H pooled (17630 steps) the same rows are 0.094, 0.055, 0.055 and 0.048.

- Steps 0-1 are almost never wrong under any score.
- The current score's errors concentrate at step 4 (9.5%) and **step 5 (27%)**. Calibration cuts
  step 5 to about 10%.
- **Steps 6-7 remain bad for every score (40-90%).** The step sizes there (geometric
  2, 3, 5, 7, 10, 15, 23, 34) are too large, so the schedule matters as much as the score.

## Do IR VNs deserve priority? No

Under the calibrated score, the best IR VN of a step sits at the median **68th percentile** of all
unclamped VNs (10%: 58th, 90%: 75th). The mean IR percentile is 0.86, against 0.40 for normal VNs.
At least one IR VN reaches the top-k in only 2.1% of steps. When an IR VN does get there, it is about
as reliable as a normal pick: 8 wrong out of 796, against 1588 out of 137 k. Allowing IR VNs changes
the metric from 0.0572 to 0.0561, which is negligible.

The reliability plateau of about 19% for IR VNs explains why `ir_first` was harmful. The
H_ext > H gain seen earlier without degree normalization is therefore not a ranking effect: IR VNs
would not be picked early under a calibrated score.

## Agreement with the FER alpha grid (FER flat for alpha 0..1.5)

The same proxy metric was evaluated for the current form `|L + E/d^alpha|` (`alpha_proxy.json`,
normal VNs only, steps reached by the alpha = 0.5 policy):

| alpha (current form) | 0 | 0.25 | 0.5 | 1.0 | 1.5 | `|L + 0.15 E|` | calibrated per class |
|---|---|---|---|---|---|---|---|
| H: P(top-k has a wrong VN) | 0.180 | 0.123 | 0.094 | 0.084 | 0.087 | 0.076 | 0.055 |
| H_ext: P(top-k has a wrong VN) | 0.192 | 0.125 | 0.096 | 0.087 | 0.091 | 0.080 | 0.057 |

- **For alpha 0.5-1.5 the calibration agrees with the FER grid.** The proxy is flat there, within
  about ±7%. This is expected: alpha cannot change degree-1 VNs, and `d^-alpha` is the wrong shape;
  the needed correction is a constant factor of about 0.25-0.3 on E. Even the best alpha leaves
  about 35% of the calibrated gain on the table.
- **At alpha = 0 the two disagree.** The proxy is about 2x worse there, yet FER is flat. So the rate
  of wrong clamps on the consistent leaf is only loosely coupled to FER, for three reasons:
  - Exploration clamps are soft (`clamp_llr` 30), so other leaves can still reach the transmitted
    codeword.
  - ML selection among the candidates can absorb a lost leaf.
  - Only 36-59% of frame errors are "consistent-leaf decimation wrong" (table above).
- **The proxy gains are an upper bound.** They will not translate 1:1 into FER. The calibrated
  weights need an FER run before anyone concludes they help. That run has not been done.

## Caveats

- **Selection.** The data covers only frames where EC was entered and the consistent leaf needed
  decimation (it did not converge in settle), and only steps up to the first wrong clamp. Step s ≥ 1
  is conditioned on all earlier clamps (under the current policy) being correct. That is the
  situation where the decision still matters, but only step 0 is counterfactually clean. The step-0
  fits are in `tables.md`; they give a somewhat larger `b/a`.
- **Scale.** `a_c < 1` partly reflects the selection of hard frames, where the channel itself is
  noisier than average. That is the right calibration for this population, not for all frames.
- **Proxy only.** The ranking metric ignores how a different clamp set changes the later BP and
  steps. It is not an FER prediction.
- **Misspecification.** The linear-logistic form is wrong at the top for degree ≥ 5 normal VNs and
  for state/IR VNs (the plateaus above). The error-floor variant captures this but changes the
  ranking little.
- **Sign.** sign(lambda) differs from the hard decision on about 5% of records. The lib always
  clamps to the hard decision; ranking by `lambda * sign(hard)` is marginally better than `|lambda|`.

## Files

- `tables.md`: per-code/SNR/pooled class fits, CIs, step-0 fits, power-law fit, error-floor fit,
  out-of-sample log-loss, ranking table and IR ranking.
- `calibration_results.json`: the same, machine-readable.
- `alpha_proxy.json`: the proxy for the current form at several alpha.
- `weights_vs_degree.png`, `reliability_*.png`, `ranking_topk_contains_wrong.png`,
  `ir_rank_percentile.png`: plots.
- `weights_{H,H_ext}.npz`: per-VN `ec_decim_ch_weight` / `ec_decim_ext_weight` from the pooled fit.
- `events/*.npz`: raw events plus an `info` JSON. `events_local/` and `replicate_local/`: the
  independent replicate.

## Reproduce

Use `.venv-cal`, which is built from lib `feature/decim-calibration` @ 67ae334. Do not use `uv run`.

```
sbatch sweeps/decim_calibration.sbatch                       # collect (4 points, about 2.7 h on 32 CPUs)
.venv-cal/bin/python sweeps/decim_calibration.py fit         # fit, plots, tables (about 8 min)
```
