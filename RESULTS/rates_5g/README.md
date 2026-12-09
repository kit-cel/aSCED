# rates_5g: headline beam on 5G NR BG2 (Zc 11, K 66) at rates 2/3 and 1/3 (ISIT T2)

## Codes (5G rate matching; sweeps/finetune_task_runner.build_rate_code)

Same family and construction as the rate-1/2 code (88x154, n_tx 132): BG2, Zc = 11, K = 66 (K_b = 6; the 4 info
columns 6..9 of BG2 hold the 44 filler bits of 38.212 and are removed, i.e. shortened known-zero bits), the first
2 Zc = 22 systematic columns punctured (state VNs 0..21). Rate matching = 5G circular buffer, rv 0 (k0 = 0): the
E transmitted bits are columns 22 .. 22+E-1 (whole Zc blocks, so no partial puncturing at the end), and H keeps
the 4 core rows + the first E/Zc - 8 extension rows of BG2:

| code | E = n_tx | H (decoder PCM) | rows / columns kept | punctured | shortened | k | R |
|---|---|---|---|---|---|---|---|
| H_r23 | 99 | 55 x 121 (rank 55) | base rows 0..4, base cols 0..10 | cols 0..21 | none (filler cols removed) | 66 | 2/3 |
| H (rate 1/2, reference) | 132 | 88 x 154 | base rows 0..7, base cols 0..13 | cols 0..21 | none | 66 | 1/2 |
| H_r13 | 198 | 154 x 220 (rank 154) | base rows 0..13, base cols 0..19 | cols 0..21 | none | 66 | 1/3 |

H = `Codes/build_ir_vn_extended_pcm.load_base_pcm_and_candidates(n_simul=E)` (the TCOM max_rank npz slice, as the
rate-1/2 code) and is asserted equal to `Codes/generate_5G_LDPC.generate_5G_LDPC(2, 66, E)` (P = 0..21, S = {}).
G_tx (66 x E) has rank 66 for both. Eb/N0 with R = 66/E (Simulation_Env convention); BPSK/AWGN; FER over all n
decoder positions (incl. punctured).

## Decoders

- 3.8 dB beam point: 1.32e8 frames, 9172 s on 32 cores (82 core-h); OSD-4 r13 3.8 dB: 29 core-h.
- **Beam** = ISIT headline unchanged (S1 = bethe_msg + 2 pm_ch at every prune, plain H, W 64, W0 128 (B 256,
  peak verified), max_unsat, after_chunk, I = 5, root gate 5, T 1000, esD5K5 with τ = 5·L_c, L_c = 4 R Eb/N0).
  Lib channel-code-lib2 `feature/beam-cap` @2961076 (.venv-cap); runner sweeps/finetune_task_runner.py, manifest
  rows 17-20 (r23), 21-24 (r13); jobs 598241, 598265. oracle_trace.json deleted after each run.
- **Variant "gate 20"** (rows 25-28, job 598479; not the headline): rate 1/3 with root BP gate
  beam_initial_iters = 20, everything else unchanged. Added because the 5-iteration gate leaves most rate-1/3
  frames unconverged (see findings).
- **Plain BP** = the beam's root BP (NMSA 0.75, flooding, syndrome stop), caps 32 and 1000 on the same noise:
  sweeps/finetune_bp_run.py (= sweeps/bpdet_run.py + these codes), sweeps/finetune_bp_array.sbatch, jobs 598242,
  598266 → bp/*.json (≥ 300 detected FE per cap; detected/undetected split as in RESULTS/bp_detected).
- **OSD-4** (sweeps/osd/osd.cpp, genie mode, as RESULTS/osd4_5g): sweeps/finetune_osd_export.py →
  sweeps/osd/data/{r23,r13}_{G,H}_tx.txt; sweeps/finetune_osd_array.sbatch (r13 uses the 4-word build osd_w4, n_tx
  198 > 192), jobs 598243, 598267 → osd4/<code>_snr<snr>/result.json.
- Eb/N0 points from a short pilot (pilot/, sweeps/finetune_pilot_manifest.csv, 50-100 FE) so that the beam FER
  spans ~1e-3 … ~1e-6. All production points ≥ 300 FE, frame cap 1e10 never binding.
- Table: `python3 sweeps/finetune_collect.py` (→ summary.json); this README: `python3 sweeps/finetune_rates_readme.py`.
- Columns: FER (FE); beam FER ±1σ Poisson; "ML-LB": frames whose decoder output is more likely than the sent
  codeword (ML fails too) → lower bound on the ML FER, from OSD-4 and from the beam's oracle (ML_ERROR); effort =
  BP iterations / frame incl. pruned paths; effort incl. scoring = + S1 evaluations / frame; latency = Σ_rounds chunk;
  peak = max concurrent decoders.

## Tables

### rate 2/3 (n_tx 99, H 55x121)

| Eb/N0 | BP-32 | BP-1000 | beam FER ±1σ (FE) | OSD-4 (FE) | ML-LB: OSD / beam (FE) | beam / OSD-4 | effort | effort incl. scoring | latency | peak |
|---|---|---|---|---|---|---|---|---|---|---|
| 4 | 0.00787 (1574) | 0.00596 (1191) | 0.000736 ±5% (413) | 0.000219 (300) | 0.000219 (300) / 0.000192 (108) | 3.35±0.25 | 5.766 | 5.768 | 5.81 | 256 |
| 4.6 | 0.000892 (357) | 0.000698 (419) | 9.11e-05 ±5% (415) | 2.53e-05 (300) | 2.53e-05 (300) / 2.28e-05 (104) | 3.61±0.27 | 3.531 | 3.531 | 5.24 | 256 |
| 5.2 | 9e-05 (324) | 6.04e-05 (326) | 9.79e-06 ±6% (313) | 2.98e-06 (300) | 2.98e-06 (300) / 2.6e-06 (83) | 3.29±0.27 | 2.681 | 2.682 | 5.05 | 256 |
| 5.8 | 6.05e-06 (323) | 4.89e-06 (344) | 8.33e-07 ±6% (300) | 2.7e-07 (300) | 2.7e-07 (300) / 2.58e-07 (93) | 3.08±0.25 | 2.183 | 2.183 | 5.01 | 256 |

### rate 1/3 (n_tx 198, H 154x220)

| Eb/N0 | BP-32 | BP-1000 | beam FER ±1σ (FE) | OSD-4 (FE) | ML-LB: OSD / beam (FE) | beam / OSD-4 | effort | effort incl. scoring | latency | peak |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 0.0547 (9937) | 0.0268 (4870) | 0.00205 ±5% (430) | 0.0104 (334) | 0.00121 (39) / 0.00121 (253) | 0.20±0.01 | 583.7 | 602.9 | 32.5 | 256 |
| 2 gate 20 | | | 0.00193 ±5% (433) | | | 0.19±0.01 | 193.2 | 208.9 | 23.2 | 256 |
| 2.6 | 0.0117 (2123) | 0.00503 (915) | 0.000218 ±5% (435) | 0.00194 (304) | 0.00014 (22) / 0.00013 (260) | 0.11±0.01 | 283.4 | 286.5 | 25.4 | 256 |
| 2.6 gate 20 | | | 0.000267 ±5% (437) | | | 0.14±0.01 | 39.96 | 42.2 | 20.7 | 256 |
| 3.2 | 0.00161 (586) | 0.000693 (378) | 2.36e-05 ±6% (307) | 0.000269 (301) | 1.61e-05 (18) / 1.43e-05 (186) | 0.09±0.01 | 139.8 | 140.1 | 17.6 | 256 |
| 3.2 gate 20 | | | 3.27e-05 ±6% (328) | | | 0.12±0.01 | 9.665 | 9.881 | 20.1 | 256 |
| 3.8 | 0.000197 (322) | 8.94e-05 (325) | 2.3e-06 ±6% (304) | 2.27e-05 (300) | 1.21e-06 (16) / 1.84e-06 (243) | 0.10±0.01 | 59.48 | 59.5 | 10.9 | 256 |
| 3.8 gate 20 | | | 3.76e-06 ±6% (303) | | | 0.17±0.01 | 5.137 | 5.154 | 20 | 256 |

## Findings

- **Rate 2/3: beam = 3.1–3.6× OSD-4**, and OSD-4 is ML here (every OSD-4 error is ML-certain; the beam's own
  ML-LB agrees, 0.87–0.96× OSD). Beam vs plain BP-1000: 6–8× lower FER at effort 2.2–5.8 (≈ BP). Same picture as
  rate 1/2 (2.0–3.3× OSD-4) but the gap is the **early stop**: 69–75% of the beam's frame errors are
  SURVIVED_NOT_FOUND / alive_at_convergence_stop (the transmitted path was still in the beam when the stop fired:
  a wrong codeword was accepted with D ≤ 5·L_c, or K = 5 rounds expired); ML_ERROR 25–31%, PRUNED ≈ 0. A rate-aware
  threshold (τ scaled with d_min or R) is the obvious fix; not tested.
- **Rate 1/3: OSD-4 is not an ML reference** (only 6–12% of its errors are ML-certain; 5–11× worse than the beam).
  The beam is within **1.25–1.7× of the ML lower bound** given by its own ML_ERROR frames (1.7 / 1.7 / 1.65 / 1.25×). Beam vs BP-1000:
  13–30× lower FER.
- **Rate 1/3 effort is dominated by the 5-iteration gate**: root BP-5 converges far less often on this deeper
  graph (likely: long chains of degree-1/2 extension parity VNs need more iterations), so most frames enter the tree; effort 584 / 283 / 140 / 59 BP it/frame
  (rate 1/2 at similar FER: 115 … 3.9). With gate 20 the effort drops 3× / 7× / 14× / 12× (193 / 40 / 9.7 / 5.1) while FER
  changes 0.94× / 1.22× / 1.38× / 1.63× — the extra errors are "frozen_wrong" (the longer root BP
  converges to a wrong codeword that is accepted). For a rate-1/3 figure either state the gate or use gate ~20; the
  rate-1/2 headline is unaffected.
- aSCED-48 references for these rates: none exist (see below).

## Existing aSCED references (read-only search)

All k = 66 Zc = 11 ensemble results found (meta.txt / result.json under /home/pj9034/aSCED/RESULTS and every
worktree's RESULTS incl. hungry-benz-b765c0) are at n_tx = 132 (R = 1/2), plus RESULTS/fig_x_zc11_r4n=110
(aSCED_48_split1_batch2 + nmsa, n_tx 110, R = 0.6, only 1.0–2.0 dB) and k = 110 codes (fig_x_zc11 / fig_x_zc11154 /
fig_x_zc11n=143_AZ / n=154(_AZ): n_tx 143 / 154, R 0.77 / 0.71). The 198/220-column runs in beam_search
RESULTS/phase3 and irblocks are rate-1/2 IR-extended PCMs (punctured IR VNs). **No aSCED-48 at R = 1/3 or 2/3.**
