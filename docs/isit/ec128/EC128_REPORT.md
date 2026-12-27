# EC on CCSDS (128,64): (256,128) configuration transferred unchanged, paired with BSD-256 (job 620252)

Status 2026-12-27: main group 2.0–4.0 dB and the four 3.0 dB ablations are done (≥ 300 EC FE per point).
BSD-1024 and BSD-2048 on the same frames are done (job 620686, §12), and the author's NBP-D / BP-MBS / NN-MBS points are
compared in §13. The optional rows 10–19 (4.5 dB) and 22–23 (3.5 dB ablations) are **skipped** at the author's request. Draft for the author. The storyline wording
(§9) is left open on purpose.

**Sources.** Unless a row says otherwise, every number comes from `RESULTS/isit_ec128/summary.json`, written by
`sweeps/isit_ec128_report.py`. That script reads the shard jsons `RESULTS/isit_ec128/raw/<group>/snr<x>/shard<k>.json`
and the per-batch npz `.../shard<k>/b*.npz`. The npz files are raw and must never be committed. Reference curves are
read from `docs/isit/figures/data/figccsds{128,256}_*.dat`. The summary.json keys named below are written like
`points.main_3.ec`.

## 1. Headline numbers (paired, same TEST frames)

| FER | Eb/N0 EC | BSD-256 | retuned | gain EC vs BSD-256 [95% CI] | gain EC vs retuned [95% CI] | EC − ML |
|---|---|---|---|---|---|---|
| 1e-2 | 2.526 | 2.673 | 2.624 | **+0.146** [0.121, 0.175] | **+0.097** [0.070, 0.126] | −0.575 |
| 1e-3 | 3.091 | 3.273 | 3.221 | **+0.182** [0.159, 0.208] | **+0.130** [0.105, 0.157] | −0.556 |
| 1e-4 | 3.578 | 3.767 | 3.730 | **+0.189** [0.170, 0.210] | **+0.152** [0.132, 0.174] | −0.524 |

Gain = Eb/N0(ref) − Eb/N0(EC), so a positive gain means EC needs less SNR. The CI is the parametric bootstrap that
draws FE ~ Poisson(observed FE) independently per point and decoder, with 20000 draws. A paired variant, which
resamples the four 2×2 cells jointly, is narrower: [0.128, 0.168] / [0.163, 0.203] / [0.172, 0.207] vs BSD-256 and
[0.080, 0.117] / [0.111, 0.151] / [0.136, 0.170] vs retuned (`horizontal.ccsds128.bootstrap`).

- At equal SNR, the FER of EC is 0.33–0.61× that of BSD-256 and 0.40–0.72× that of retuned. Every point has
  McNemar p ≤ 1e-20.
- The cost at equal SNR is 5.1–17.6× the BP iterations of BSD-256 (4.6–17.2× including scoring) and 5.9–18.9× those
  of retuned. The ratio grows with SNR.

## 2. Configuration

EC is `sweeps/isit_ec256_manifest.csv` row 1 (`ec_R10_W128_S1_maxunsat_sg_msa_gi8`). The config is built by the same
function (`isit_ec256_run.make_config` → `ccsds_ec_task_runner.make_config`) with only `code` changed from 256_128 to
128_64. All five (256,128) rows have the same tag; they differ only in snr and seed. I checked the recorded config rows
of all 11 shard jsons against that manifest row: the main `ec` differs only in `code`/`snr`, and each ablation differs
additionally only in its override (check run in this session).

| parameter | value (identical to the (256,128) EC run) |
|---|---|
| architecture | `explore_complete` (Ziv's explore-then-complete), `oracle_trace` on |
| BP | NMSA (`cn_update msa`, norm 0.75), flooding, syndrome early stop, clamp_llr 30, warm start, iters_per_round 5, max_iterations 1000 (base fields of `ccsds_ec_task_runner.make_config`; beam_width 16 / target_converged 1 are base fields that EC does not use) |
| initial BP / gate | `ec_initial_iters` 32; `ec_initial_gate iterations`, threshold 8; `ec_explore_after_initial gated` (converged in ≤ 8 it. → direct output; converged in 9–32 it. or not converged → explore) |
| exploration | `ec_explore_rounds` R = 10, `ec_explore_start channel`, `ec_chunks` 16, `split_policy max_unsat`, `split_top_k` 1 |
| exploration pruning | `ec_explore_width` W_e = 128 (≤ 256 leaves), `prune_score linear`, S1 weights `bethe_msg:1;pm_ch:2` (α = 2), stages `all` |
| completion | `ec_settle_iters` 10, `ec_decim_schedule geometric`, first step 2, growth 1.5, `ec_decim_iters` 5 per step, `ec_hard_decimation` 1 |
| retries | `ec_max_retries` 2 (leaves × 2 per retry; peak 256 / 512 / 1024) |
| output | min-D candidate; if there is no candidate, the fewest-unsat leaf |
| seed column | 2026121520 is copied from row 1 but not used: frames come from the TEST stream |

Differences from the (256,128) run: only the code. The (256,128) run used random codewords from the Simulation_Env on
lib @38c9c66. This run uses the TEST-stream frames on lib @06e3651 (bit-identical EC, see §3).

BSD references (`isit_transfer_curve_run.config`, unchanged):

- BSD-256 = `B256_a2_s0.75_b5_T155`: α 2, scale 0.75, β 5, T 155, W0 128 / W 64.
- Retuned = `B256_a1_s0.675_b5_T130`: α 1, scale 0.675, β 5, T 130, W0 128 / W 64.

**Frames / pairing.** `itc.frames(code, G, snr, role="test", batch_idx=b, num=20000)` is the stream of
`isit_transfer_curve_run.py`. A frame id is (snr, b, index), and every decoder sees the same LLRs (llr_sha1 asserted
for every batch pair in the paired tables).

| point | batches | frames |
|---|---|---|
| 2.0 dB | 1 | 20000 |
| 2.5 dB | 2 | 40000 |
| 3.0 dB | 10 | 200000 |
| 3.5 dB | 99 | 1.98e6 |
| 4.0 dB | 1504 | 3.008e7 |
| 3.0 dB ablations | 11 (0–9 and 11) | 220000 |

The ablations are compared with main EC on the 10 common batches (200000 frames).

## 3. Verification

The builder ran three checks before this report:

1. EC on lib 06e3651 is bit-identical to 38c9c66.
2. A BSD 2.5 dB shard reproduced exactly.
3. The config matches field by field, except for the code-sized arrays.

Their scratch evidence was given as
`/tmp/claude-246141/-home-pj9034-aSCED--claude-worktrees-sim-orchestrator-6e0478/1bccc94a-edab-407b-8e07-e3bfa0359e8a/scratchpad/ec128/`.
That directory was **not present** when this report was written, so treat it as non-durable.

The data independently show two of these:

- The paired BSD-256 at 2.5 dB is 746 / 40000 with 972.6 BP it./frame, identical to `figccsds128_xfer256test.dat`. The
  retuned point is 635 / 40000 with 853.4, identical to `figccsds128_ded256.dat`.
- The runner asserts the derived leaves against the measured peak for every EC frame (`ec_derived`), and
  `isit_ec128_report.py` asserts that the per-class effort sums equal the totals.

Provenance (`provenance`):

| item | value |
|---|---|
| lib | 06e3651341456c9d1408ede009a90991e0c1a44b (feature/isit-transfer-noms, clean), worktree `channel-code-lib2/.claude/worktrees/isit-ablation` |
| `.so` | `build/noms-cp313/.../channel_coding.cpython-313-x86_64-linux-gnu.so`, md5 26032045a3a0721e2de570a79ba45a33 |
| aSCED | beam_search @33c9995 |
| job | 620252, tasks 1–9 and 20–21, all COMPLETED |
| cost | **116.0 core-h** (sacct CPUTimeRAW sum; decode time from shard seconds = 112.2 core-h) |

Core-h by point:

| point | core-h |
|---|---|
| 2.0 dB | 2.99 |
| 2.5 dB | 2.87 |
| 3.0 dB | 5.16 |
| 3.5 dB | 16.0 |
| 4.0 dB | 72.2 |
| ablations, 3.0 dB | 16.8 |

## 4. Performance (`points.main_<snr>`)

The last column is the FER of EC divided by the FER of that row's decoder.

| Eb/N0 | decoder | FE / frames | FER | 95% CI (Clopper-Pearson) | EC / row |
|---|---|---|---|---|---|
| 2.0 | EC | 776 / 20000 | 3.880e-2 | [3.617e-2, 4.157e-2] | |
| 2.0 | BSD-256 | 1281 / 20000 | 6.405e-2 | [6.070e-2, 6.753e-2] | 0.606 |
| 2.0 | retuned | 1077 / 20000 | 5.385e-2 | [5.076e-2, 5.707e-2] | 0.721 |
| 2.5 | EC | 444 / 40000 | 1.110e-2 | [1.010e-2, 1.218e-2] | |
| 2.5 | BSD-256 | 746 / 40000 | 1.865e-2 | [1.735e-2, 2.002e-2] | 0.595 |
| 2.5 | retuned | 635 / 40000 | 1.588e-2 | [1.467e-2, 1.715e-2] | 0.699 |
| 3.0 | EC | 304 / 200000 | 1.520e-3 | [1.354e-3, 1.701e-3] | |
| 3.0 | BSD-256 | 613 / 200000 | 3.065e-3 | [2.827e-3, 3.317e-3] | 0.496 |
| 3.0 | retuned | 490 / 200000 | 2.450e-3 | [2.238e-3, 2.677e-3] | 0.620 |
| 3.5 | EC | 303 / 1980000 | 1.530e-4 | [1.363e-4, 1.713e-4] | |
| 3.5 | BSD-256 | 780 / 1980000 | 3.939e-4 | [3.668e-4, 4.226e-4] | 0.388 |
| 3.5 | retuned | 640 / 1980000 | 3.232e-4 | [2.987e-4, 3.493e-4] | 0.473 |
| 4.0 | EC | 300 / 30080000 | 9.973e-6 | [8.877e-6, 1.117e-5] | |
| 4.0 | BSD-256 | 908 / 30080000 | 3.019e-5 | [2.825e-5, 3.222e-5] | 0.330 |
| 4.0 | retuned | 758 / 30080000 | 2.520e-5 | [2.344e-5, 2.706e-5] | 0.396 |

FER of EC relative to ML (database up to 3.5 dB, OSD-4 at 4.0 dB): 4.4 / 9.5 / 11.5 / 15.0 / 17.2× at
2.0 / 2.5 / 3.0 / 3.5 / 4.0 dB (`ccsds256_vs_128.ccsds128.per_snr`).

## 5. Horizontal comparison (`horizontal.ccsds128`)

Method: log10 FER is interpolated linearly in dB between the bracketing points, and a value is reported only where the
data bracket the target.

- EC, BSD-256 and retuned use the paired rows of this study (2.0–4.0 dB).
- The other references use the plotted .dat files:
  - ML = database up to 3.5 dB, OSD-4 at 4.0 / 4.5 dB.
  - "plotted B256" = `figccsds128_beam256.dat`, older runs with random codewords.
  - "plotted retuned" = `figccsds128_ded256.dat`, TEST shards.

Required Eb/N0 in dB:

| FER | EC | BSD-256 | retuned | NMSA-155 | AED-16 | ML/OSD-4 | NA | plotted B256 | plotted retuned |
|---|---|---|---|---|---|---|---|---|---|
| 1e-2 | 2.526 | 2.673 | 2.624 | 3.568 | 3.504 | 1.952 | 1.892 | 2.655 | 2.625 |
| 1e-3 | 3.091 | 3.273 | 3.221 | 4.147 | 4.085 | 2.536 | 2.475 | 3.280 | 3.220 |
| 1e-4 | 3.578 | 3.767 | 3.730 | 4.633 | 4.587 | 3.054 | 2.919 | 3.764 | 3.730 |
| 1e-5 | 4.000* | – | – | – | – | 3.504 | 3.277 | 4.180 | 4.171 |

\* At 4.0 dB the EC FER is 9.97e-6, so the 1e-5 crossing sits on the last point; it is supplementary only.

Gain of EC = Eb/N0(ref) − Eb/N0(EC), in dB:

| FER | vs BSD-256 | vs retuned | vs NMSA-155 | vs AED-16 | vs ML/OSD-4 | vs NA | vs plotted B256 | vs plotted retuned |
|---|---|---|---|---|---|---|---|---|
| 1e-2 | +0.146 | +0.097 | +1.042 | +0.978 | −0.575 | −0.634 | +0.129 | +0.099 |
| 1e-3 | +0.182 | +0.130 | +1.055 | +0.993 | −0.556 | −0.616 | +0.189 | +0.129 |
| 1e-4 | +0.189 | +0.152 | +1.055 | +1.009 | −0.524 | −0.659 | +0.186 | +0.152 |
| 1e-5 | – | – | – | – | −0.496* | −0.723* | +0.180* | +0.171* |

\* Supplementary: these use the edge EC crossing at 4.0 dB and are compared with the plotted curves, which are not
paired.

**The plotted BSD curves agree with the paired rows.** BSD-256 needs 2.673 / 3.273 / 3.767 dB paired, 2.655 / 3.280 /
3.764 dB in `beam256.dat` and 2.674 / 3.271 / 3.771 dB in `xfer256test.dat`. Retuned needs 2.624 / 3.221 / 3.730 dB
paired and 2.625 / 3.220 / 3.730 dB in `ded256.dat`. So the gains against the plotted curves are within 0.02 dB of the
paired gains.

The gap between BSD-256 and ML is 0.72 / 0.74 / 0.71 dB at 1e-2 / 1e-3 / 1e-4, and EC closes 20 / 25 / 27 % of it.

**ML gap at 1e-2 (checked 12-27).** EC crosses 1e-2 at 2.526 dB, ML at 1.952 dB: EC − ML = −0.575 dB, i.e. **0.57 dB**
(the earlier "0.58" came from rounding 0.5746 twice, via 0.575; corrected throughout). The value ≈ 0.55 dB arises from combining the
*plotted* BSD-256 crossing (`beam256.dat`, 2.655 dB) with the *paired* gain (+0.146 dB): 2.655 − 0.146 − 1.952 = 0.557.
The paired BSD-256 crossing on the same frames is 2.673 dB, 0.018 dB to the right of the plotted one, so the mix
loses 0.018 dB. Use the direct EC − ML value: −0.57 / −0.56 / −0.52 dB at 1e-2 / 1e-3 / 1e-4.

## 6. Complexity at equal SNR

Definitions: effort = BP iterations over all paths per frame, excluding scoring. Latency = BP iterations on the
critical path. The mean peak counts frames decoded by a single path as 1.

| Eb/N0 | decoder | mean BP it./fr | scored/fr | incl. scoring | latency mean / max | peak max / mean |
|---|---|---|---|---|---|---|
| 2.0 | EC | 12179.1 | 260.3 | 12439.4 | 72.3 / 242 | 1024 / 167.0 |
| 2.0 | BSD-256 | 2399.8 | 333.5 | 2733.3 | 35.7 / 155 | 256 / 91.4 |
| 2.0 | retuned | 2067.1 | 269.7 | 2336.8 | 33.1 / 130 | 256 / 89.3 |
| 2.5 | EC | 5983.8 | 153.9 | 6137.7 | 42.0 / 242 | 1024 / 87.8 |
| 2.5 | BSD-256 | 972.6 | 122.0 | 1094.6 | 19.7 / 155 | 256 / 44.7 |
| 2.5 | retuned | 853.4 | 99.8 | 953.2 | 18.8 / 130 | 256 / 43.4 |
| 3.0 | EC | 2372.7 | 69.9 | 2442.7 | 20.0 / 242 | 1024 / 37.4 |
| 3.0 | BSD-256 | 277.3 | 29.3 | 306.7 | 10.4 / 155 | 256 / 16.1 |
| 3.0 | retuned | 248.1 | 24.5 | 272.6 | 10.1 / 130 | 256 / 15.4 |
| 3.5 | EC | 762.4 | 23.8 | 786.3 | 8.4 / 242 | 1024 / 13.1 |
| 3.5 | BSD-256 | 59.8 | 5.2 | 65.1 | 6.5 / 155 | 256 / 4.6 |
| 3.5 | retuned | 54.4 | 4.4 | 58.8 | 6.5 / 130 | 256 / 4.4 |
| 4.0 | EC | 179.2 | 5.8 | 184.9 | 3.7 / 242 | 1024 / 3.9 |
| 4.0 | BSD-256 | 10.2 | 0.6 | 10.8 | 5.3 / 155 | 256 / 1.55 |
| 4.0 | retuned | 9.5 | 0.5 | 10.0 | 5.3 / 130 | 256 / 1.52 |

Effort ratios (`effort_ratios`):

| Eb/N0 | EC/BSD-256 BP | EC/BSD-256 incl. scoring | EC/retuned BP | EC/retuned incl. scoring |
|---|---|---|---|---|
| 2.0 | 5.07 | 4.55 | 5.89 | 5.32 |
| 2.5 | 6.15 | 5.61 | 7.01 | 6.44 |
| 3.0 | 8.56 | 7.97 | 9.56 | 8.96 |
| 3.5 | 12.74 | 12.09 | 14.01 | 13.37 |
| 4.0 | 17.63 | 17.20 | 18.92 | 18.55 |

### EC frame classes and output source (`ec_frequencies.main_<snr>.ec`)

The frame-class columns are shares of all frames.

| Eb/N0 | direct output (init. BP conv. ≤ 8 it.) | explored after conv. (9–32 it.) | explored, root not conv. in 32 it. | ≥ 1 retry (count) | 2 retries (count) |
|---|---|---|---|---|---|
| 2.0 | 49.2 % | 14.6 % | 36.2 % | 5.58 % (1116) | 4.30 % (860) |
| 2.5 | 69.9 % | 11.8 % | 18.3 % | 1.63 % (651) | 1.18 % (470) |
| 3.0 | 86.3 % | 6.87 % | 6.78 % | 0.253 % (505) | 0.174 % (348) |
| 3.5 | 95.3 % | 2.84 % | 1.82 % | 0.031 % (618) | 0.019 % (375) |
| 4.0 | 98.9 % | 0.79 % | 0.337 % | 0.0022 % (647) | 0.0013 % (387) |

Output source, as a share of all frames:

| Eb/N0 | initial | exploration | completion | retry 1 | retry 2 | none |
|---|---|---|---|---|---|---|
| 2.0 | 63.8 % | 26.0 % | 4.62 % | 1.28 % | 1.16 % | 3.14 % |
| 2.5 | 81.7 % | 14.7 % | 1.92 % | 0.45 % | 0.31 % | 0.87 % |
| 3.0 | 93.2 % | 6.06 % | 0.47 % | 0.079 % | 0.059 % | 0.115 % |
| 3.5 | 98.2 % | 1.71 % | 0.079 % | 0.012 % | 0.008 % | 0.011 % |
| 4.0 | 99.66 % | 0.33 % | 0.008 % | 0.0009 % | 0.0006 % | 0.0007 % |

Where the BP effort goes (explored frames only):

| Eb/N0 | share of all EC BP effort: explored after conv. | share: root not conv. | mean BP it. per explored frame: after conv. | mean BP it. per explored frame: not conv. |
|---|---|---|---|---|
| 2.0 | 19.5 % | 80.4 % | 16257 | 27059 |
| 2.5 | 31.8 % | 68.2 % | 16136 | 22328 |
| 3.0 | 46.2 % | 53.7 % | 15960 | 18770 |
| 3.5 | 58.5 % | 41.1 % | 15712 | 17251 |
| 4.0 | 68.1 % | 30.6 % | 15428 | 16280 |

How to read these tables:

- **Completion runs on every explored frame.** The leaves of the last exploration round always enter completion.
  "Completion used" is therefore the explored share: 50.8 / 30.1 / 13.7 / 4.66 / 1.13 % of frames.
- **Completion stages rarely supply the output.** The output comes from completion, retry 1 or retry 2 in only
  7.06 / 2.67 / 0.61 / 0.099 / 0.009 % of frames.
- **The lib labels every converged frame "initial".** `ec_resolved_stage` is "initial" for every frame whose initial
  BP converged within 32 it., including the frames explored after convergence (the counts are equal at every point).
  Whether the output on those frames differs from the initial word is not recorded per frame.
- **Those frames contribute almost nothing against BSD.** Of the BSD-only errors that EC corrects, only 0–3 per point
  have an EC output labelled "initial" (§7). Yet at 3.0–4.0 dB those frames take 46–68 % of the EC BP effort.

## 7. Why EC wins: error classes and paired corrections

**FE split** (`points.*.fe_split`). The ML-type wrong codewords (D(out) < D(tx)) are errors that ML would also make.

| Eb/N0 | EC no cw | EC wrong cw: ML-type / not | BSD-256 no cw | BSD-256 wrong cw: ML-type / not | retuned no cw | retuned wrong cw: ML-type / not |
|---|---|---|---|---|---|---|
| 2.0 | 628 | 29 / 119 | 1232 | 10 / 39 | 1009 | 18 / 50 |
| 2.5 | 348 | 14 / 82 | 713 | 9 / 24 | 588 | 12 / 35 |
| 3.0 | 230 | 9 / 65 | 584 | 7 / 22 | 455 | 5 / 30 |
| 3.5 | 217 | 10 / 76 | 742 | 6 / 32 | 591 | 6 / 43 |
| 4.0 | 218 | 9 / 73 | 865 | 5 / 38 | 701 | 5 / 52 |

- BSD-256 errors are 95–96 % "no codeword", and 98–99 % of its FE have the oracle outcome PRUNED: the transmitted path
  is lost in the W0 128 / W 64 prune. Retuned looks the same (92–94 % no codeword).
- EC errors are 72–81 % "no codeword" (output "none": no candidate after 2 retries, so the fewest-unsat leaf is
  returned). By oracle outcome they are 29–40 % PRUNED (lost in the S1-pruned exploration) and 57–68 % "decimation
  wrong" (completion failed); the remaining 9–29 per point are ML errors.
- Only 9–29 of the EC FE per point are ML-type. Nearly all EC errors are therefore not forced by the code.

**Paired 2×2** (`paired.main_<snr>`). The "BSD-only errors" columns describe the frames that BSD got wrong and EC got
right.

| Eb/N0 | vs | both ok | EC-only err | ref-only err | both err (same wrong word) | exact McNemar p | ref-only errors: share no cw | EC output source on ref-only errors: expl. / compl.+retry / initial | EC-only errors: share no cw |
|---|---|---|---|---|---|---|---|---|---|
| 2.0 | BSD-256 | 18576 | 143 | 648 | 633 (12) | 1.6e-77 | 0.966 | 191 / 457 / 0 | 0.811 |
| 2.0 | retuned | 18746 | 177 | 478 | 599 (12) | 7.1e-33 | 0.941 | 118 / 360 / 0 | 0.808 |
| 2.5 | BSD-256 | 39153 | 101 | 403 | 343 (11) | 1.0e-43 | 0.970 | 129 / 274 / 0 | 0.792 |
| 2.5 | retuned | 39245 | 120 | 311 | 324 (13) | 1.3e-20 | 0.945 | 93 / 218 / 0 | 0.808 |
| 3.0 | BSD-256 | 199288 | 99 | 408 | 205 (8) | 1.5e-45 | 0.963 | 173 / 235 / 0 | 0.768 |
| 3.0 | retuned | 199394 | 116 | 302 | 188 (10) | 3.4e-20 | 0.947 | 129 / 173 / 0 | 0.724 |
| 3.5 | BSD-256 | 1979098 | 122 | 599 | 181 (9) | 2.0e-76 | 0.960 | 275 / 323 / 1 | 0.713 |
| 3.5 | retuned | 1979226 | 134 | 471 | 169 (9) | 7.1e-45 | 0.930 | 209 / 259 / 3 | 0.716 |
| 4.0 | BSD-256 | 30078936 | 156 | 764 | 144 (6) | 7.4e-97 | 0.954 | 437 / 327 / 0 | 0.718 |
| 4.0 | retuned | 30079074 | 168 | 626 | 132 (5) | 8.1e-63 | 0.930 | 348 / 277 / 1 | 0.708 |

Corrections run both ways:

- **EC corrects BSD errors.** EC fixes 403–764 BSD-256 errors per point. Almost all are BSD "no codeword" (pruned)
  frames, and EC's output on them comes from an exploration codeword (29 → 57 % from 2.0 to 4.0 dB) or from a
  completion stage (71 → 43 %).
- **EC loses some frames BSD gets.** EC fails on 99–156 frames per point that BSD-256 decodes, mostly with "none"
  (71–81 %).
- **Shared errors are rarely the same word.** On frames where both decoders fail, they seldom output the same wrong
  word (5–13 per point).

**Ablations at 3.0 dB** (`ablations.3.0`; common batches 0–9, 200000 frames, main EC = 304 FE). Overrides:

- `ec_init5`: `ec_initial_iters` 5.
- `ec_nocomp`: settle 0, first decimation step 1000, retries 0.
- `ec_we64`: W_e 64.
- `ec_a1`: S1 weights `bethe_msg:1;pm_ch:1`.

The columns "FER (11 batches)" and "95% CI" use all 11 ablation batches; the remaining comparisons use the 10 common
batches.

| variant | FER (11 batches) | 95% CI | FE (common) | FER ratio vs EC | vs EC: abl-only / EC-only, p | vs BSD-256: abl-only / BSD-only, p | vs retuned: abl-only / rt-only, p | mean BP it. | effort vs EC | peak |
|---|---|---|---|---|---|---|---|---|---|---|
| EC (main) | 1.520e-3 | [1.354e-3, 1.701e-3] | 304 | 1 | – | 99 / 408, 1.5e-45 | 116 / 302, 3.4e-20 | 2372.7 | 1 | 1024 |
| ec_init5 | 1.495e-3 | [1.338e-3, 1.666e-3] | 303 | 1.00 | 148 / 149, p = 1.0 | 102 / 412, 3.6e-45 | 120 / 307, 5.6e-20 | 3759.4 | 1.58 | 1024 |
| ec_nocomp | 6.995e-3 | [6.651e-3, 7.353e-3] | 1394 | 4.59 | 1090 / 0, p < 1e-300 | 959 / 178, 7.8e-130 | 1037 / 133, 4.6e-174 | 492.9 | 0.21 | 256 |
| ec_we64 | 2.355e-3 | [2.156e-3, 2.566e-3] | 475 | 1.56 | 177 / 6, 8.1e-45 | 190 / 328, 1.4e-9 | 237 / 252, p = 0.53 | 1313.5 | 0.55 | 512 |
| ec_a1 | 1.591e-3 | [1.429e-3, 1.766e-3] | 324 | 1.07 | 48 / 28, p = 0.029 | 116 / 405, 1.6e-38 | 136 / 302, 1.5e-15 | 2393.5 | 1.01 | 1024 |

What each ablation shows:

- **Completion carries most of the gain.** Without it (`ec_nocomp`), EC is 2.3× worse than BSD-256 at 0.21× the EC
  effort (still 1.8× the BP effort of BSD-256), and main EC makes no error that `ec_nocomp` avoids.
  - Caveat: `ec_nocomp` only approximates "completion off". Each leaf gets a one-shot hard decision, and a valid HD is
    still registered as a candidate.
- **A shorter initial BP changes nothing in FER.** `ec_init5` gives the same FER (148 / 149 discordant) at 1.58× the
  effort: 24.1 % of frames are explored instead of 13.7 %.
- **Exploration width matters.** At W_e 64, EC still beats BSD-256 (p = 1.4e-9) but only ties retuned (p = 0.53), at
  4.7× / 5.3× their BP effort.
  - Caveat: BSD's two-stage W0 128 / W 64 first prune cannot be expressed in EC, because the lib has no EC first-prune
    width. `ec_we64` is therefore not "EC with BSD's beam".
- **The S1 weighting is close to neutral.** α = 1 costs 7 % in FER (p = 0.03) at equal effort.

## 8. (256,128) vs (128,64)

| quantity | CCSDS (256,128) | CCSDS (128,64) |
|---|---|---|
| EC data | `figccsds256_ec.dat`: random codewords, lib @38c9c66; **not paired** with the beam | this study: TEST frames, **paired** with BSD-256 / retuned |
| EC − BSD-256 [dB] at 1e-2 / 1e-3 / 1e-4 / 1e-5 | +0.151 / +0.161 / +0.163 / +0.147 (vs plotted `beam256`; FIGURES.md: 0.16 / 0.16 / 0.15 at 1e-3 / 1e-4 / 1e-5) | +0.146 / +0.182 / +0.189 / – (paired); 1e-5 vs plotted B256 only: +0.18* |
| EC − retuned BSD-256 [dB] | +0.080 / +0.113 / +0.101 / – (`ded256`, 2.0–3.5 dB) | +0.097 / +0.130 / +0.152 / – (paired) |
| EC − B 2048 [dB] | +0.083 / +0.080 / +0.064 / +0.054 | +0.055 / +0.061 / +0.065 / – (paired, §12) |
| FER EC / BSD-256 at 2.0 / 2.5 / 3.0 / 3.5 / 4.0 dB | 0.61 / 0.50 / 0.40 / 0.31 / 0.22 | 0.61 / 0.60 / 0.50 / 0.39 / 0.33 |
| effort EC / BSD-256, BP (incl. scoring) | 5.9 / 7.1 / 9.6 / 11.2 / 6.0 (5.3 / 6.5 / 9.2 / 11.1 / 6.1) | 5.1 / 6.2 / 8.6 / 12.7 / 17.6 (4.6 / 5.6 / 8.0 / 12.1 / 17.2) |
| EC BP it./frame at 2.0 → 4.0 dB | 17577 / 5940 / 1557 / 255 / 24.9 | 12179 / 5984 / 2373 / 762 / 179 |
| best available reference | OSD-4 (**not ML**: ML-certain errors 7 / 1 / 0 of its FE) | ML (database up to 3.5 dB; OSD-4 above) |
| EC vs best reference, Eb/N0 at 1e-2 / 1e-3 / 1e-4 | EC − OSD-4 = −0.23 / −0.04 / **+0.10** dB (EC beats OSD-4 at 1e-4) | EC − ML = −0.57 / −0.56 / −0.52 dB |
| FER EC / best reference by SNR | EC/OSD-4 = 3.02 / 1.98 / 0.98 / 0.35 (2.0–3.5 dB) | EC/ML = 4.4 / 9.5 / 11.5 / 15.0 / 17.2 (2.0–4.0 dB) |

\* Supplementary: edge crossing at 4.0 dB.

Sources: `ccsds256_vs_128` in summary.json, computed from `docs/isit/figures/data/figccsds256_{ec,beam256,ded256,beam2048,osd4}.dat`
with the same interpolation. The (256,128) gains reproduce FIGURES.md lines 358–362 (EC 3.24 dB at 1e-4; EC − B 256 = 0.16 / 0.16 / 0.15, EC − B 2048 = 0.08 / 0.06 / 0.05 dB).

## 9. Storyline assessment (facts only; wording for the author)

Supported by the data:

- With the (256,128) configuration transferred unchanged, EC beats BSD-256 on the same frames by 0.15–0.19 dB
  (1e-2 – 1e-4) and retuned BSD-256 by 0.10–0.15 dB. Every point has p ≤ 1e-20. These gains are the same size as, or
  slightly larger than, on (256,128): 0.15–0.16 dB vs B 256.
- The gain comes from frames BSD loses in its prune (its errors are about 95 % no codeword / PRUNED). EC recovers them
  through its exploration codewords and through completion. The ablation shows that completion is necessary: without
  it, EC is worse than BSD.

Where the claim needs care:

- The price is higher on the short code: 5–18× the BP effort of BSD-256, growing with SNR, versus 6–11× on (256,128).
- At 3.0–4.0 dB, 46–68 % of the EC effort goes to frames explored after an initial BP that had already converged in
  9–32 it. Against BSD, those frames contribute at most 0–3 corrections per point.
- EC stays 0.52–0.57 dB from ML on (128,64), with a FER 4–17× that of ML; it closes only 20–27 % of the BSD-to-ML gap.
  On (256,128) it reaches OSD-4, but OSD-4 is not ML there. So "near-ML" cannot be claimed for (128,64).
- EC uses its own gate of 8 it. with 32 initial it. and has no latency budget: its latency reaches 242 BP it. against
  155 / 130 for the BSDs, and its peak is 1024 decoders against 256.

## 10. Open items

- **External curves.** Done: the author's points are in `docs/isit/ec128/ccsds128_references.csv`; see §13.
- **Optional 4.5 dB point** (manifest rows 10–19) and **3.5 dB ablations** (rows 22–23): skipped at the author's
  request (2026-12-27). Estimates were 117–272 and 48–113 core-h.
- **Calibration of those estimates.** Actual cost at 3.0 dB ablations was 16.8 core-h against an estimate of 18–43.
  At 4.0 dB main it was 72.2 core-h against 44–103.
- **Figure data, full regeneration.** A full run of `make_isit_figure_data.py` cannot run in this worktree today: input
  `RESULTS/isit_ablation/raw/0005_.../result.json` is missing. The new series was therefore written with
  `--only-ec128`, which writes only `data/figccsds128_ec.dat`. `data/manifest.json` gets its `figccsds128_ec` entry on
  the next full run.
- **summary.json order.** `sweeps/isit_ec128_collect.py` still writes its own (smaller) `summary.json`. Run
  `isit_ec128_report.py` after it; the collector's output is kept under the `collector` key.

## 11. FIGURES.md-style entry (not yet in FIGURES.md)

**Fig. 3a-EC — CCSDS (128,64) with EC (`fig_ccsds128_ec.tex`)** [12-27]

This is `fig_ccsds128.tex` plus one curve, "EC (S1)", in the style `isit ec` with the legend text of
`fig_ccsds256.tex`. The legend is split into two boxes as in `fig_ccsds256.tex`:

- upper right: NMSA-155, AED-16, EC (S1);
- lower left: Beam B = 256, retuned, Beam B = 1024, Beam B = 2048, ML/OSD-4, NA (row sep −0.6 pt).

Update 12-27: the B = 1024 / 2048 curves were added (styles `isit beam1024` = new, KITcyan!60!black solid squares, and
`isit beam2048` = existing), data `figccsds128_beam{1024,2048}.dat` written by `make_isit_figure_data.py --only-ec128`
from `RESULTS/isit_ec128_bigB/raw/{b1024,b2048}/` shard jsons (`totals.bsd<B>`); all existing .dat files are unchanged
(md5). The literature curves (NBP-D, BP-MBS, NN-MBS) are **not** plotted; they are compared numerically in §13.

Checked at 600 dpi: ML is fully visible; NA passes behind the lower legend's corner, as in `fig_ccsds128.tex`. Preview: `preview/preview_ccsds128_ec.{pdf,png,svg}` (wrapper
`preview/preview_ccsds128_ec.tex`, built with the commands of `build_previews.sh`). Width 246.24 pt × 160.22 pt, equal
to `fig_ccsds128` / `fig_ccsds256` (246.24 pt).

| Curve | Decoder | Split | Prune score | Stop | Setting | Points | Data source |
|---|---|---|---|---|---|---|---|
| EC (S1) [12-27] | Ziv's explore-then-complete, (256,128) configuration unchanged | max_unsat | S1 (α 2) on the exploration tree, R 10, W_e 128 | min-D candidate after completion (settle 10, geometric 2×1.5 decimation, ≤ 2 retries) | MSA 0.75, 32 initial it., gate 8 (EC's own gate, CAVEAT), no T budget | TEST frames (paired with `ded256` / `xfer256test`), 2.0–4.0 dB, 300–776 FE | `RESULTS/isit_ec128/raw/main/snr*/shard*.json` `totals.ec` (job 620252, lib @06e3651) → `figccsds128_ec.dat` (cols ebn0 fer fe frames effort effort_incl) |

**Key observations.**

- EC / BSD-256 (paired) = 0.61 / 0.60 / 0.50 / 0.39 / 0.33 at 2.0–4.0 dB, at 5.1 / 6.2 / 8.6 / 12.7 / 17.6× the BP
  effort.
- Eb/N0 at FER 1e-4: EC 3.58, BSD-256 3.77, retuned 3.73, ML 3.05 dB.
- EC − BSD-256 = +0.15 / +0.18 / +0.19 dB at 1e-2 / 1e-3 / 1e-4.
- EC − ML = −0.57 / −0.56 / −0.52 dB.
- EC − B 1024 = +0.09 / +0.11 / +0.11 dB; EC − B 2048 = +0.06 / +0.06 / +0.06 dB (paired).

**Caption addition (draft).** "EC (S1): explore-then-complete [Ziv] with the (256,128) configuration unchanged."

## 12. BSD-1024 and BSD-2048 on the same frames (job 620686)

BSD-1024 = W0 512 / W 64 and BSD-2048 = W0 1024 / W 64, with the 5G parameters (`a2_s0.75_b5_T155`, identical to
BSD-256 except W0), run on exactly the EC study's TEST frames, so every frame is paired with EC, BSD-256 and retuned.
Runner `sweeps/isit_ec128_bigB_run.py` (lib overlay @06e3651, same .so as EC), collector
`sweeps/isit_ec128_bigB_collect.py` → `RESULTS/isit_ec128_bigB/summary.json`; all 12 tasks COMPLETED, every paired batch
present (`missing_paired` empty). Checks before submission: bsd1024 with W0 128 reproduces bsd256 frame for frame;
re-decoding a stored batch reproduces ec / bsd256 / bsd256rt exactly. ≥ 391 FE per point.

| Eb/N0 | B | FE / frames | FER | FER / BSD-256 | no-cw share | wrong cw (ML-certain) | effort BP it./frame (incl. scoring) | effort / BSD-256 | EC-only / B-only err, p | B-only / BSD-256-only err, p |
|---|---|---|---|---|---|---|---|---|---|---|
| 2.0 | 1024 | 1102 / 20 000 | 5.510e-02 | 0.86 | 94 % | 63 (12) | 3943.9 (4343.6) | 1.64 | 180 / 506, 9.8e-37 | 37 / 216, 6.2e-32 |
| 2.0 | 2048 | 990 / 20 000 | 4.950e-02 | 0.77 | 92 % | 82 (17) | 5916.6 (6428.6) | 2.47 | 197 / 411, 2.6e-18 | 54 / 345, 5.3e-53 |
| 2.5 | 1024 | 632 / 40 000 | 1.580e-02 | 0.85 | 93 % | 44 (12) | 1648.7 (1796.2) | 1.70 | 123 / 311, 7.3e-20 | 25 / 139, 2.3e-20 |
| 2.5 | 2048 | 549 / 40 000 | 1.372e-02 | 0.74 | 90 % | 55 (14) | 2461.8 (2650.5) | 2.53 | 143 / 248, 1.2e-07 | 32 / 229, 7.1e-38 |
| 3.0 | 1024 | 475 / 200 000 | 2.375e-03 | 0.77 | 93 % | 32 (7) | 477.6 (512.5) | 1.72 | 117 / 288, 9.6e-18 | 35 / 173, 3.8e-23 |
| 3.0 | 2048 | 391 / 200 000 | 1.955e-03 | 0.64 | 90 % | 41 (7) | 696.2 (740.3) | 2.51 | 137 / 224, 5.4e-06 | 29 / 251, 2.7e-45 |
| 3.5 | 1024 | 536 / 1.98e6 | 2.707e-04 | 0.69 | 94 % | 32 (8) | 100.1 (106.1) | 1.67 | 150 / 383, 1.6e-24 | 38 / 282, 3.3e-47 |
| 3.5 | 2048 | 430 / 1.98e6 | 2.172e-04 | 0.55 | 91 % | 40 (8) | 141.1 (148.5) | 2.36 | 167 / 294, 3.5e-09 | 37 / 387, 1.2e-74 |
| 4.0 | 1024 | 570 / 3.008e7 | 1.895e-05 | 0.63 | 92 % | 43 (6) | 15.2 (15.9) | 1.50 | 189 / 459, 7.5e-27 | 55 / 393, 5.2e-64 |
| 4.0 | 2048 | 432 / 3.008e7 | 1.436e-05 | 0.48 | 87 % | 55 (5) | 19.9 (20.6) | 1.96 | 204 / 336, 1.5e-08 | 62 / 538, 1.2e-95 |

"EC-only / B-only err": frames EC gets wrong and B gets right / the reverse (exact McNemar p). Effort = BP iterations per
frame without scoring; ratio vs BSD-256 on the same frames.

Required Eb/N0 and gains (`RESULTS/isit_ec128/compare.json`, written by `sweeps/isit_ec128_compare.py`; same
interpolation rule as §5; CI = Poisson bootstrap, 20000 draws, seed 20261227):

| FER | BSD-256 | retuned | BSD-1024 | BSD-2048 | EC | EC − B 1024 [95 % CI] | EC − B 2048 [95 % CI] | B 1024 − BSD-256 | B 2048 − BSD-256 | B 2048 − B 1024 |
|---|---|---|---|---|---|---|---|---|---|---|
| 1e-2 | 2.673 | 2.624 | 2.621 | 2.581 | 2.526 | **+0.094** [0.067, 0.123] | **+0.055** [0.027, 0.084] | +0.052 | +0.091 | +0.039 |
| 1e-3 | 3.273 | 3.221 | 3.199 | 3.153 | 3.091 | **+0.108** [0.084, 0.135] | **+0.061** [0.035, 0.089] | +0.074 | +0.120 | +0.047 |
| 1e-4 | 3.767 | 3.730 | 3.687 | 3.643 | 3.578 | **+0.109** [0.089, 0.131] | **+0.065** [0.043, 0.088] | +0.080 | +0.124 | +0.044 |

BSD-1024 vs retuned: +0.003 / +0.022 / +0.043 dB (the 1e-2 value is not significant: CI [−0.021, 0.026]).
BSD-2048 vs ML: −0.630 / −0.617 / −0.588 dB.

Findings:

- **Width helps BSD, with diminishing returns.** 4× the width (1024) gains 0.05–0.08 dB for 1.5–1.7× the effort;
  8× (2048) gains 0.09–0.12 dB for 2.0–2.5×. Each doubling from 1024 to 2048 buys 0.04–0.05 dB. The effort grows far
  less than the width because most frames stop early (gate / stop rule), and the ratio falls at 4.0 dB.
- **EC beats both wider beams on every point**, with McNemar p ≤ 5e-6. The margin shrinks with width: +0.09–0.11 dB vs
  B 1024 and +0.06 dB vs B 2048, against +0.15–0.19 dB vs B 256. EC needs 3.1–11.8× (vs 1024) and 2.1–9.0× (vs 2048) the
  BP effort of the wider beams, and the same peak (1024) as BSD-1024.
- **The error mechanism is unchanged.** 87–94 % of the wider beams' FE are still no-codeword (PRUNED) errors; the wrong
  codewords rise slightly with width (32–82 per point), and ML-certain wrong codewords stay at 5–17 per point.
- On (256,128) EC − B 2048 is +0.08 / +0.06 / +0.05 dB at 1e-3 / 1e-4 / 1e-5 (FIGURES.md); here +0.06 / +0.06 / +0.07 dB
  at 1e-2 / 1e-3 / 1e-4 — the same size.

## 13. Literature references (author-supplied points)

The NBP-D (10,4,4), BP-MBS and NN-MBS points are in `docs/isit/ec128/ccsds128_references.csv` (verbatim from the author;
1.0–3.5 dB for the MBS curves, 0–4.5 dB for NBP-D). Same horizontal rule: a target is reported only where **both**
curves bracket it, so the MBS curves give no 1e-4 value (their last point, 3.5 dB, is 2.4e-4 / 1.3e-4). These curves come
from other papers and other frames: the gains are unpaired and have no CI.

Required Eb/N0 [dB]: NBP-D 2.648 / 3.405 / 4.029; BP-MBS 2.499 / 3.149 / –; NN-MBS 2.411 / 3.049 / – at 1e-2 / 1e-3 / 1e-4.

Gain = Eb/N0(reference) − Eb/N0(decoder) [dB]; positive = the decoder is better:

| decoder | vs NBP-D @1e-2 / 1e-3 / 1e-4 | vs BP-MBS @1e-2 / 1e-3 | vs NN-MBS @1e-2 / 1e-3 |
|---|---|---|---|
| EC | +0.122 / +0.313 / +0.451 | −0.028 / +0.057 | **−0.116 / −0.043** |
| BSD-2048 | +0.067 / +0.252 / +0.387 | −0.083 / −0.004 | −0.171 / −0.104 |
| BSD-1024 | +0.028 / +0.205 / +0.342 | −0.122 / −0.050 | −0.210 / −0.151 |
| retuned BSD-256 | +0.025 / +0.183 / +0.299 | −0.125 / −0.073 | −0.213 / −0.173 |
| BSD-256 | −0.024 / +0.132 / +0.262 | −0.174 / −0.124 | −0.262 / −0.224 |

Findings:

- Every beam decoder beats NBP-D at 1e-3 and 1e-4, by more as FER falls (NBP-D has a flatter slope). At 1e-2 only EC,
  BSD-2048 and BSD-1024/retuned are ahead, the last two by under 0.03 dB.
- **BP-MBS ≈ EC**: −0.03 dB at 1e-2, +0.06 dB at 1e-3. BSD-2048 ties BP-MBS at 1e-3 (−0.004 dB).
- **NN-MBS beats every decoder in this study**, EC included, by 0.04 dB (1e-3) to 0.12 dB (1e-2). The gap to EC shrinks
  as FER falls, but there is no NN-MBS point below 1.3e-4 to tell whether the curves cross.

