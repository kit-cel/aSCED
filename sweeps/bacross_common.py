# pylint: disable=invalid-name
"""Shared definitions for the beam <-> aSCED-48 shared-noise cross-test (RESULTS/beam_asced_cross/).

Decoders (both on the same 5G NR BG2 Zc=11 code, plain H 88x154, VNs 0..21 punctured, k=66, n_tx=132):
  beam   headline ISIT beam = RESULTS/prune_scores rows 0005-0008 (sweeps/prunescore_task_runner.py with
         sweeps/prunescore_manifest.csv rows 5-8): acu_maxunsat, plain H, W 64, first_prune_width 128,
         after_chunk, split max_unsat, esD5K5 (tc64 distinct, stop_extra_rounds 5, accept D <= 5 L_c),
         prune_score = linear {bethe_msg: 1, pm_ch: 2} (= S1) at every prune. Built exactly like
         sweeps/prunescore_common.make(64, 128, snr) + the S1 fields of prunescore_task_runner.stop_options.
         Lib feature/prune-score-qbeam @b673d77 (.venv-qb; S1 bit-identical to .venv-psc).
  asced  the aSCED-48 reference (fixed_sequential, mpg 16, mConverged target 6) of
         reproduce_fig3_RL_zc11_asced_5G_LDPC_sequential.py, captured exactly as the earlier cross-test did
         (sweeps/cross_decoders.build_asced_spec: the reference script is executed against a capturing
         Simulation_Env stand-in; same H, k, n, puncturing, Ensemble_config).

Frames: random codewords, BPSK + AWGN at Eb/N0 with r = 66/132, LLR = L_c * y, punctured VNs +-1e-10 with a
random sign -- exactly sweeps/decim_calibration.channel_frames (Simulation_Env's LLRs), only with a float32
BLAS matmul for the encoding (exact: entries <= 66).
"""
import sys
from pathlib import Path

import numpy as np

SWEEPS = Path(__file__).resolve().parent
sys.path.insert(0, str(SWEEPS))
import prunescore_common as pc  # noqa: E402  (chdir's to the repo root)
import prunescore_task_runner as ptr  # noqa: E402
from cross_decoders import build_asced_spec  # noqa: E402

ccl = pc.ccl
NEAR_ZERO = 1e-10
K_INFO, N_TX = 66, 132
TX = np.arange(22, 154)
S1_WEIGHTS = "bethe_msg:1;pm_ch:2"
ROOT_CHUNK = 5  # the beam's root chunk = plain NMSA BP, 5 iterations (the shared gate)


def beam_config(snr):
    code, cfg, row = pc.make(64, 128, snr)
    cfg.prune_score = "linear"
    cfg.prune_score_weights = ptr.parse_weights(S1_WEIGHTS)
    cfg.prune_score_stages = "all"
    cfg.oracle_trace = True  # diagnostics only (decisions unaffected); oracle class of every beam frame
    row = dict(row, prune_score="linear", prune_weights=S1_WEIGHTS, prune_stages="all", prune_genie="0")
    return code, cfg, row


def asced_config(code):
    sp = build_asced_spec()
    assert np.array_equal(sp.H, code["H"]), "aSCED H != beam H"
    assert np.array_equal(np.asarray(sp.puncturing), np.asarray(code["puncturing"]))
    assert sp.k == code["k"] == K_INFO and sp.n == code["n"] == 154
    return sp.make_config(), sp.meta


def generator(code):
    G = np.asarray(code["base"]["G"], dtype=np.int64)[:, :code["n"]]
    assert not ((G @ code["H"].T) % 2).any()
    return G.astype(np.float32)


def channel_frames(Gf, punct, snr, num, rng):
    cw = (np.rint(rng.integers(0, 2, (num, Gf.shape[0])).astype(np.float32) @ Gf).astype(np.int64) % 2).astype(
        np.uint8)
    sigma = np.sqrt(1.0 / (2.0 * (K_INFO / N_TX) * 10 ** (snr / 10)))
    L_c = 2.0 / sigma ** 2
    llr = ((1.0 - 2.0 * cw) + sigma * rng.standard_normal(cw.shape)) * L_c
    llr[:, punct] = np.where(rng.integers(0, 2, (num, len(punct))) == 1, -NEAR_ZERO, NEAR_ZERO)
    return cw, llr, L_c


def is_codeword(H, x):
    return ~np.any((x.astype(np.float32) @ H.T.astype(np.float32)).astype(np.int64) % 2, axis=1)


def correlation(x, llr):
    """sum over the 132 transmitted positions of (1 - 2 x_i) LLR_i (larger = more likely; = sum|L| - 2 D)."""
    return ((1.0 - 2.0 * x[:, TX]) * llr[:, TX]).sum(axis=1)
