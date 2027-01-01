# Coverage checklist (TASK §2)

Rule: from the left axis limit, fill missing interior points, continue until the right axis limit or a measured FER
≤ 1e-5 (near-threshold values such as 1.08e-5 do not qualify), whichever comes first. New points ≥ 300 FE; published
points kept if ≥ 200 FE. Literature curves stay at their reported samples. ☐ = open, ◐ = running, ☑ = done.

## Fig. 3 — 5G (132,66), axis 2.0–4.5 dB (main session audit, 2027-01-01, from docs/isit/figures/data)

| curve (data) | points | stops at | FE range | status |
|---|---|---|---|---|
| BSD-256 (`fig5g_beam256`) | 2.0–4.5 | 4.5 dB, 1.11e-6 (4.0 dB = 1.01e-5, near threshold) | 326–444 | ☑ complete |
| BSD-64 (`fig5g_beam64`) | 2.0–4.5 | 4.5 dB, 1.45e-6 | 332–710 | ☑ complete |
| NMSA-155 (`fig5g_bp155`) | 2.0–5.0 | right axis limit 4.5 dB (4.97e-5); 5.0 dB kept | 301–667 | ☑ complete |
| aSCED-48, 5-it. gate (`fig5g_asced48g5`) | 2.0–4.5 | 4.5 dB, 2.63e-6 | 303–358 | ☑ complete |
| aSCED-384, 5-it. gate (`fig5g_asced384g5`) | 2.0–4.5 | 4.5 dB, 5.32e-7 | 200–327 | ☑ complete (≥ 200) |
| Ye et al. as-is (`fig5g_ye`) | 2.0–4.5 | 4.5 dB, 8.06e-6 | 311–466 | ☑ complete |
| union (journal candidate, `fig5g_union`) | 2.0–4.5 | 4.0 dB, 5.37e-6 | 328–2716 | ☑ complete |
| OSD-4 reference (`fig5g_osd4`) | 2.0–4.5 | 4.0 dB, 2.96e-6 | 300–336 | ☑ complete |
| AED-11 (`fig5g_aed11`) | literature | – | – | ☑ as reported |
| new: B 256 / W 128 (W5G) | 2.0–4.0 | 4.0 dB, 8.44e-6 (CP upper < 1e-5) | 1018–1266 | ☑ W5G |
| new: B 2048 / W 64 (W5G) | 2.0–4.0 | 4.0 dB, 7.79e-6 | 949–1169 | ☑ W5G |
| new: B 2048 / W 1024 (W5G) | 2.0–4.0 | 4.0 dB, 7.45e-6 | 870–1118 | ☑ W5G |
| B 256 / W 64 on the same frames (published batches reused at 3.0–4.0 dB, matched control at 2.0 / 2.5 dB) | 2.0–4.0 | 4.0 dB, 9.53e-6 on 1.5e8 frames (published curve unchanged) | 1175–1429 | ☑ W5G |

## Fig. 2(a) — pruning, 5G at 3 dB, B = 32 … 2048, W = min(W0, 64) (F2A)

| score | published B | missing B (to be verified by F2A) | status |
|---|---|---|---|
| S_2 (`fig1a_S1_snr30`) | 32, 64, 128, 256 | 512, 1024, 2048 | ☑ F2A (common 1.5e6 frames, ≥ 396 FE) |
| wt(s) (`fig1a_unsat_snr30`) | 128, 256, 512, 1024, 2048 | 32, 64 | ☑ F2A (common 1.5e6 frames, ≥ 396 FE) |
| S_Ye (`fig1a_qbeam_snr30`) | 128, 256, 2048 | 32, 64, 512, 1024 | ☑ F2A (common 1.5e6 frames, ≥ 396 FE) |
| genie (`fig1a_genie_snr30`) | 128, 256 | 32, 64, 512, 1024, 2048 | ☑ F2A (common 1.5e6 frames, ≥ 396 FE) |
| OSD-4 line (`fig1a_osd4_snr30`) | constant | no new runs (TASK) | ☑ |
| B = 256 values | Table I ablation sample vs Fig. 3 sample to be recorded | | ☑ F2A (common 1.5e6 frames, ≥ 396 FE) |

## Fig. 4 — rounds (`figrounds`)

☑ No runs requested (TASK §2).

## Fig. 5 — required Eb/N0 at FER 1e-3, Z_c 6 (`figzc6_beam_n{78,180,276}`; main session audit)

☑ Every beam point (n 78 / 180 / 276 × B 32 … 1024, 18 curves) has measured grid points on both sides of 1e-3
(0.125 dB grid, `RESULTS/isit_zc6/summary.json`), each with 395–464 FE. No runs needed. TCOM reference points are
external.

## Fig. 6 — CCSDS (128,64), axis 2.0–5.0 dB (WCC; main-session pre-audit)

| curve | points | stops at | status |
|---|---|---|---|
| NMSA-155 (`figccsds128_bp155`) | 2.0–5.0 | right axis limit (5.0 dB, 1.46e-5) | ☑ complete (WCC confirmed) |
| BSD-256 (`figccsds128_beam256`) | 2.0–5.0 | 4.5 dB, 1.50e-6; 5.0 dB kept | ☑ complete (WCC confirmed) |
| BSD-256* (`figccsds128_ded256`) | 2.0–4.5 | 4.5 dB, 1.54e-6; 2.0 dB reused from `rt2048_bsd256rt.dat` (1077 FE, verified same config and stream) | ☑ WCC |
| BSD-2048 transfer (`figccsds128_beam2048`, Task 1 `bsd2048`) | 2.0–4.25 | 4.25 dB, 3.35e-6 (444 FE) | ☑ WCC |
| BSD-2048, BSD-256 parameters (`bsd2048b256t`) | 2.0–4.25 | 4.25 dB, 2.31e-6 (307 FE) | ☑ WCC |
| BSD-2048, W 64 retune (`bsd2048rt`) | 2.0–4.25 | 4.25 dB, 2.26e-6 (300 FE) | ☑ WCC |
| BSD-2048, W = W0 = 1024, β 6.5, α 1.25 (`bsd2048rtW`) | 2.0–4.0 | 4.0 dB, 3.28e-6 | ☑ complete; separate labeled candidate |
| ML / OSD-4 (`figccsds128_ml`) | 1.0–4.5 | 4.0 dB, 5.79e-7 | ☑ complete |
| EC, BSD + completion | journal-only | – | audit note only (TASK) |
| NBP-D, BP-MBS, NN-MBS | literature | – | ☑ as reported |

## §1 diagnostics — CCSDS β/W isolation (WCC)

| B 2048, α 1.25, NMSA 0.675, T 130 | β 5 | β 6.5 |
|---|---|---|
| W 64 | exists (`bsd2048rt`; + 50 moreW batches at 3.5 dB) | ☑ 1077 / 1199 FE |
| W 1024 | ☑ 361 / 339 FE | exists (`bsd2048rtW`) |
