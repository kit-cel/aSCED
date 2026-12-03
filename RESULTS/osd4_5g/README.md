# OSD-4 near-ML reference, 5G NR BG2 Zc=11 (aSCED-48 code)

Code: `build_ir_vn_code(num_ad_blocks=2, block_offset=0)['H']` (88x154, full rank), VNs 0..21 punctured,
k=66, n_tx=132, R=1/2. Generator of the transmitted code = null space of H restricted to columns 22..153
(rank 66). BPSK (0->+1) over AWGN, all-zero codeword, sigma = sqrt(1/(2 R Eb/N0)) with R = 66/132
(= channel_code_lib2 Simulation_Env `Eb/N0` convention after `puncturing()`, r = k/n_transmitted).
Decoder: exact OSD order 4 (all <=4-bit test patterns on the MRB, min correlation discrepancy),
with exact pruning (see sweeps/osd/osd.cpp). `ml_lower_bound`: frame errors whose OSD output has a
smaller discrepancy than the transmitted codeword -> the ML decoder errs too, so ML FER >= this.
Code: sweeps/osd/ (osd.cpp, export_code.py, validate_5g.py, osd4_array.sbatch, collect.py).
Validation log: validation/validation.log.

| Eb/N0 | frames | OSD-4 FE | OSD-4 FER | ML-LB FE | ML-LB FER | non-ML FE | lit. OSD-4 | aSCED-48 | beam best | core-h | complete |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1.0 | 6100 | 647 | 1.061e-01 | 628 | 1.030e-01 | 19 | 1.120e-01 | 3.571e-01 | - | 0.03 | True |
| 1.5 | 10300 | 423 | 4.107e-02 | 406 | 3.942e-02 | 17 | 3.609e-02 | 1.849e-01 | - | 0.03 | True |
| 2.0 | 37800 | 336 | 8.889e-03 | 310 | 8.201e-03 | 26 | 9.891e-03 | 6.885e-02 | - | 0.05 | True |
| 2.5 | 178000 | 307 | 1.725e-03 | 268 | 1.506e-03 | 39 | 1.623e-03 | 1.985e-02 | - | 0.11 | True |
| 3.0 | 1340600 | 301 | 2.245e-04 | 262 | 1.954e-04 | 39 | 2.514e-04 | 3.620e-03 | 6.160e-04 | 0.32 | True |
| 3.5 | 10508600 | 300 | 2.855e-05 | 277 | 2.636e-05 | 23 | - | 4.911e-04 | 9.170e-05 | 0.87 | True |
| 4.0 | 101456300 | 300 | 2.957e-06 | 288 | 2.839e-06 | 12 | - | 4.433e-05 | 1.060e-05 | 2.86 | True |
| 4.5 | 837980600 | 300 | 3.580e-07 | 291 | 3.473e-07 | 9 | - | 2.966e-06 | 1.360e-06 | 11.06 | True |

lit. OSD-4: curve already in sweeps/fig3_literature_data.tex (\cite{stuttgart_ldpc_aed}, 1.0-3.0 dB,
no FE counts given). beam best = H bw64 early stop.

Validation (job 593996, validation/validation.log): Golay(24,12) OSD-k == brute-force ML on 20000/20000 frames
(orders 2-12, 0/1/3 dB); 5G: pruned == unpruned OSD-4 (1000 frames each at 2.0/3.0 dB), genie == plain
counts on every frame (2.0/3.0/4.0 dB, 0 mismatches), 8000 dumped outputs at 2.0 dB: all codewords of H_tx,
punctured bits recovered with H_full c = 0, D recomputed exactly, every error correctly classified.
Production: job 594005 (8 tasks x 32 cores), ~15 core-h total. 5.0 dB not run: est. FER ~3-4e-8 ->
~9e9 frames x ~35 us ~ 90 core-h for 300 FE.
