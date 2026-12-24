# Task 6: abstract claim at equal FER 10^-3 (5G (132,66)), 2026-12-24

> Claim under test: "BSD with beam width 256 gains 0.53 dB over gated affine subcode ensemble decoding with 48 paths
> at a frame error rate of 10^-3, while requiring approximately 40% less mean decoding effort."
> The comparison is at equal FER: each decoder runs at its own required Eb/N0. The equal-SNR comparisons in the
> numerical results, Fig. 2 and its data files are unchanged; the new runs write to their own directory, which the
> figure script does not read.

## Verdict
**The claim holds.** Measured at FER 10^-3, BSD-256 needs **2.799 dB** and the 5-it.-gated aSCED-48 needs
**3.337 dB**. The horizontal gain is **0.537 dB (95% CI 0.522–0.551)**, and BSD-256 uses **43.5% less mean effort
(95% CI 42.0–45.2%)**: 198.9 vs 352.2 BP iterations per frame.
- "0.53 dB" can stay: it lies inside the CI ("0.54 dB" would be the rounded point estimate).
- "approximately 40% less mean decoding effort" can stay and is conservative; the whole CI lies above 40%.
  "more than 40%" is also supported.
- Both operating points shifted slightly from the Fig. 2 interpolation (BSD +0.017 dB, aSCED-48 +0.020 dB), so the
  gain is essentially unchanged (Fig. 2 interpolation: 0.535 dB, 43.5%).

## Measurements
Each decoder was run at three Eb/N0 points bracketing FER 10^-3 on fresh frames, with at least 1000 frame errors per
point.

| Decoder | Eb/N0 (dB) | Frames | FE | FER (95% CI) | Mean effort ± SE |
|---|---|---|---|---|---|
| BSD-256 | 2.73 | 1 600 000 | 1974 | 1.234e-3 (1.18–1.29e-3) | 233.4 ± 0.6 |
| BSD-256 | 2.78 | 1 600 000 | 1671 | 1.044e-3 (0.99–1.09e-3) | 208.2 ± 0.6 |
| BSD-256 | 2.83 | 1 600 000 | 1473 | 9.21e-4 (0.87–0.97e-3) | 185.1 ± 0.6 |
| aSCED-48, 5-it. gate | 3.27 | 783 232 | 1029 | 1.314e-3 (1.23–1.39e-3) | 383.0 ± 0.7 |
| aSCED-48, 5-it. gate | 3.32 | 968 896 | 1060 | 1.094e-3 (1.03–1.16e-3) | 359.8 ± 0.6 |
| aSCED-48, 5-it. gate | 3.37 | 1 250 848 | 1075 | 8.59e-4 (0.81–0.91e-3) | 337.7 ± 0.5 |

Effort (manuscript convention):
- BSD-256: BP iterations over all paths + scored candidates (S_2 scoring, one unit per scored candidate). The BP
  iterations alone are 221.8 / 198.1 / 176.5.
- aSCED-48: gate BP (≤ 5 it.) + all ensemble member iterations on gated frames, fixed lib counter. Split: gate BP
  4.36 / 4.33 / 4.29, ensemble 378.6 / 355.5 / 333.4; fraction of frames sent to the ensemble 29.3 / 27.5 / 25.9%.

| At FER 10^-3 | BSD-256 | aSCED-48 (5-it. gate) | Difference |
|---|---|---|---|
| Required Eb/N0 | 2.799 dB (CI 2.789–2.812) | 3.337 dB (CI 3.328–3.346) | gain 0.537 dB (CI 0.522–0.551) |
| Mean effort | 198.9 (CI 193.2–203.5) | 352.2 (CI 347.9–356.0) | ratio 0.565, reduction 43.5% (CI 42.0–45.2%) |
| Fig. 2 interpolation (for reference) | 2.782 dB, 199.6 | 3.317 dB, 353.1 | 0.535 dB, 43.5% |

- The crossing comes from a weighted least-squares fit of log10 FER (weights = FE) and of ln(mean effort) against
  Eb/N0 over each decoder's three points (local slopes: BSD −1.28, aSCED-48 −1.85 decades/dB).
- Uncertainty: parametric bootstrap with 20 000 draws (FE ~ Poisson, mean effort ~ Normal with the SE from the exact
  per-frame effort histograms), 95% percentile intervals.
- Cross-check: plain log-linear interpolation between the two bracketing points gives 2.797 / 3.339 dB, a 0.541 dB
  gain and 43.1% less effort.
- Effort reduction without BSD's scoring cost (BP iterations only, about 189.6 at 2.799 dB): about 46%.

## Configurations and provenance
- **BSD-256:** headline configuration unchanged (W 64, W0 128, I_round 5, T 155, NMSA 0.75, S_2 = α 2, stop rule
  β 5·L_c / K 5 / M 64, ±30 split prior). Runner `sweeps/isit_rev_beam_run.py` (unchanged), manifest
  `sweeps/isit_eqfer_beam_manifest.csv`, sbatch `sweeps/isit_eqfer_beam_array.sbatch`, job 620182 (6 tasks, 2 shards
  per point). Lib channel-code-lib2 isit-ablation @06e3651, noms-cp313 overlay, so md5 26032045…. Stream role 5
  ("revision"), fresh frames at these Eb/N0 values. Random codewords. No frame reached T (latency max 135 of 155);
  peak 256. Two wrong-root errors at 2.73 dB, none elsewhere.
- **aSCED-48, 5-it. gate:** exactly the Fig. 2 configuration (gate BP NMSA 0.75 stops at 5 it.; if not converged,
  48 members in full parallel, each NMSA 0.75 ≤ 32 it.; ML among converged members). Runner
  `sweeps/isit_gasced5_run.py` (unchanged), `--target-fe 1000 --min-fe 1000`, fresh seed 20261224; manifest
  `sweeps/isit_eqfer_asced_manifest.csv`, sbatch `sweeps/isit_eqfer_asced_array.sbatch`, job 620183 (3 tasks). Lib
  fix/bpcount-on-452b949 @e756c3e (fixed counter), so md5 62754bc8…. Random codewords. 2 of the 3 164 FE came
  from BP converging to a wrong word within the 5-it. gate (1 each at 3.27 and 3.37 dB); all others are ensemble
  errors.
- FE definition: output differs from the transmitted codeword on any of the 154 decoder positions (Task 1).
- Collector `docs/isit/review1/scripts/task6_eqfer_collect.py` → `RESULTS/isit_review1/eqfer/summary.json`.

## Suggested wording
Unchanged wording is supported. If more precision is wanted: "…gains 0.54 dB over gated affine subcode ensemble
decoding with 48 paths at a frame error rate of 10^-3, while requiring more than 40% less mean decoding effort."
