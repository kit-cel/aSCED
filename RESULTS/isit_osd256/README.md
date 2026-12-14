# OSD reference, CCSDS (256,128) (ISIT plot, job isit_osd256)

Binary `sweeps/osd/osd_w4` (osd.cpp, -DOSD_W=4), genie mode (exact OSD-w error / ML-certain decisions),
all-zero codeword, BPSK/AWGN, Eb/N0 with R = 1/2. Sources: [CS1] `RESULTS/ccsds_S1/osd/` (job osd_ccsds),
[NEW] `RESULTS/isit_osd256/raw/` (job isit_osd256). Parts pooled. ML-LB = ML-certain errors (ML FER >= ML-LB).

| order | Eb/N0 | FER | FE | frames | ±1σ | ML-LB FE | core-h | complete | beam B256 / OSD | sources |
|---|---|---|---|---|---|---|---|---|---|---|
| OSD-3 | 2.0 | 6.367e-02 | 503 | 7900 | 4% | 1 | 0.0 | True | 1.48 | NEW |
| OSD-3 | 2.5 | 2.000e-02 | 366 | 18300 | 5% | 0 | 0.1 | True | 0.77 | CS1 |
| OSD-3 | 3.0 | 3.798e-03 | 316 | 83200 | 6% | 0 | 0.2 | True | 0.34 | CS1 |
| OSD-3 | 3.5 | 6.890e-04 | 300 | 435400 | 6% | 0 | 0.5 | True | 0.08 | CS1 |
| OSD-3 | 4.0 | 6.482e-05 | 300 | 4627900 | 6% | 0 | 3.1 | True | 0.01 | CS1 |
| OSD-4 | 2.0 | 1.916e-02 | 364 | 19000 | 5% | 7 | 1.7 | True | 4.93 | NEW |
| OSD-4 | 2.5 | 3.884e-03 | 315 | 81100 | 6% | 1 | 5.3 | True | 3.94 | CS1 |
| OSD-4 | 3.0 | 5.252e-04 | 307 | 584500 | 6% | 0 | 22.1 | True | 2.45 | CS1 |
| OSD-4 | 3.5 | 4.675e-05 | 300 | 6416600 | 6% | 0 | 108.2 | True | 1.14 | NEW |

Highest complete order with >= 200 FE per Eb/N0 (`osd256.dat`): 2.0 dB OSD-4 1.916e-02 (364), 2.5 dB OSD-4 3.884e-03 (315), 3.0 dB OSD-4 5.252e-04 (307), 3.5 dB OSD-4 4.675e-05 (300), 4.0 dB OSD-3 6.482e-05 (300)
Missing grid points: none.

OSD-4 at 4.0 dB is held (est. > 200 core-h); OSD-5 is not affordable (see sweeps/isit_osd256_array.sbatch).
Caution: OSD-3 is far worse than OSD-4 on this code (and worse than the beam at >= 2.5 dB: beam B256 / OSD-3
column), so a curve that switches from OSD-4 to OSD-3 at high SNR is not a 'near-ML' reference; prefer plotting
OSD-4 only where it exists. Neither order is ML-certain here (ML-LB column).
