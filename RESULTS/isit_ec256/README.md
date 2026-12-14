# EC with max_unsat split + S1-pruned exploration on CCSDS (256,128) (job isit_ec256)

Config: explore_complete, split max_unsat, R = 10 exploration rounds, exploration pruned to W_e = 128 by S1
(bethe_msg:1;pm_ch:2, stages all; <= 256 leaves, peak 256 decoders), completion as ccsds_combo ec_R8_sg_msa_gi8
(settle 10, geometric 2×1.5, 5 it/step, hard decimation, 32 initial it., gate > 8 it., <= 2 retries),
NMSA 0.75 flooding (cn_update 'msa', norm 0.75), random codewords. Lib feature/isit-ablation @38c9c66, .venv-isit.
Effort = BP it./frame; incl. = + S1-scored candidates/frame.

| Eb/N0 | FER (FE) | frames | effort (incl. scoring) | / beam B256 FER ; effort | / EC R8 FER ; effort | / OSD-4 | core-h | outcomes |
|---|---|---|---|---|---|---|---|---|
| 2.0 | 5.793e-02 (415) | 7164 | 17577.2 (17878.7) | 0.61 ; 5.89 | – ; – | 3.02 | 2.7 | {'CONSISTENT_CONVERGED_WRONG': 0, 'CONSISTENT_DECIMATION_WRONG': 251, 'CONSISTENT_NOT_CONVERGED': 0, 'EC_OTHER': 0, 'FOUND_NOT_SELECTED': 0, 'INITIAL_BP_WRONG': 0, 'ML_ERROR': 0, 'PRUNED': 164, 'SUCCESS': 6749, 'SURVIVED_NOT_FOUND': 0} |
| 2.5 | 7.700e-03 (464) | 60262 | 5939.5 (6082.1) | 0.50 ; 7.09 | 0.83 ; 1.31 | 1.98 | 7.4 | {'CONSISTENT_CONVERGED_WRONG': 0, 'CONSISTENT_DECIMATION_WRONG': 261, 'CONSISTENT_NOT_CONVERGED': 0, 'EC_OTHER': 0, 'FOUND_NOT_SELECTED': 0, 'INITIAL_BP_WRONG': 0, 'ML_ERROR': 0, 'PRUNED': 203, 'SUCCESS': 59798, 'SURVIVED_NOT_FOUND': 0} |
| 3.0 | 5.169e-04 (434) | 839701 | 1556.6 (1600.5) | 0.40 ; 9.61 | 0.83 ; 1.62 | 0.98 | 25.4 | {'CONSISTENT_CONVERGED_WRONG': 0, 'CONSISTENT_DECIMATION_WRONG': 240, 'CONSISTENT_NOT_CONVERGED': 0, 'EC_OTHER': 0, 'FOUND_NOT_SELECTED': 0, 'INITIAL_BP_WRONG': 0, 'ML_ERROR': 0, 'PRUNED': 194, 'SUCCESS': 839267, 'SURVIVED_NOT_FOUND': 0} |
| 3.5 | 1.628e-05 (315) | 19353581 | 254.6 (262.2) | 0.31 ; 11.22 | 0.80 ; 1.88 | 0.35 | 60.1 | {'CONSISTENT_CONVERGED_WRONG': 0, 'CONSISTENT_DECIMATION_WRONG': 160, 'CONSISTENT_NOT_CONVERGED': 0, 'EC_OTHER': 0, 'FOUND_NOT_SELECTED': 0, 'INITIAL_BP_WRONG': 0, 'ML_ERROR': 0, 'PRUNED': 155, 'SUCCESS': 19353266, 'SURVIVED_NOT_FOUND': 0} |
| 4.0 | 1.809e-07 (200) | 1105430239 | 24.9 (25.7) | 0.22 ; 5.99 | 0.77 ; 1.87 | – | 328.7 | {'CONSISTENT_CONVERGED_WRONG': 0, 'CONSISTENT_DECIMATION_WRONG': 79, 'CONSISTENT_NOT_CONVERGED': 0, 'EC_OTHER': 0, 'FOUND_NOT_SELECTED': 0, 'INITIAL_BP_WRONG': 0, 'ML_ERROR': 0, 'PRUNED': 121, 'SUCCESS': 1105430039, 'SURVIVED_NOT_FOUND': 0} |

Pending: none. 4.0 dB targets 200 FE (cost; see sweeps/isit_ec256_array.sbatch).
