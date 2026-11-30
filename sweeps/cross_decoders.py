# pylint: disable=invalid-name
"""Shared definitions for the ec <-> aSCED-48 shared-sample cross-test
(sweeps/cross_collect_task_runner.py, sweeps/cross_decode.py,
sweeps/collect_cross_test_results.py).

Decoders (each returns a DecoderSpec with its code, puncturing and a
config factory):

  ec_R6_c16    Ziv's explore-then-complete Beam_Search_Decoder on the
               IR-VN-extended PCM (Codes/build_ir_vn_extended_pcm.py,
               num_ad_blocks=2): H_ext 110 x 176, k=66, punctured columns
               0..21 (2*Zc systematic) + 154..175 (IR VNs). Config =
               sweeps/oracle_task_runner.make_config with the ec_R6_c16 row of
               sweeps/oracle_ec_manifest.csv (split_top_k=1, R=6, chunks=16,
               decim_iters=5, initial_iters=32, max_retries=2, hard
               decimation), oracle_trace on (decisions unaffected).
  asced48_tc6  the EXISTING aSCED-48 ensemble (fixed_sequential, mpg=16,
               mConverged target 6) of
               reproduce_fig3_RL_zc11_asced_5G_LDPC_sequential.py. NOT
               reimplemented: the reference script is executed with runpy
               against a capturing stand-in for channel_code_lib2.Simulation_Env,
               which records exactly the (k, n, puncturing, encoder config,
               Ensemble_config) the script would simulate; a real
               Simulation_Env is then built from those. H = H_full[:88, :154],
               k=66, punctured columns 0..21.

Index mapping (verified by verify_mapping()): H_ext = [[H, 0], [C, I_22]]
with C = the first 2 candidate-row blocks, i.e. columns 0..153 of both codes
are the same bits in the same order, the transmitted set is columns 22..153
(132 bits) in both, and the 22 IR columns of ec are the parities C @ c of the
base codeword c. So
  ec -> aSCED: take columns 0..153 (codeword and LLRs);
  aSCED -> ec: codeword: append (C @ c) mod 2; LLRs: append 22 punctured
               values, +-NEAR_ZERO with a random sign (exactly what
               Simulation_Env feeds a punctured column).
Both simulations use the same rate k/n_transmitted = 66/132 for Eb/N0 -> sigma.
"""
import contextlib
import os
import runpy
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
SWEEPS = REPO_ROOT / "sweeps"
if str(SWEEPS) not in sys.path:
    sys.path.insert(0, str(SWEEPS))

import channel_code_lib2 as ccl  # noqa: E402

NEAR_ZERO = 1e-10
N_BASE = 154
TRANSMITTED = np.arange(22, 154)  # identical in both indexings
REFERENCE_SCRIPT = REPO_ROOT / "reproduce_fig3_RL_zc11_asced_5G_LDPC_sequential.py"

EC_TAG = "ec_R6_c16"
ASCED_TAG = "asced48_tc6"
DECODERS = (EC_TAG, ASCED_TAG)

# ec_R6_c16 row of sweeps/oracle_ec_manifest.csv
EC_PARAMS = dict(split_top_k=1, ec_explore_rounds=6, ec_chunks=16, ec_decim_iters=5, ec_initial_iters=32,
                 ec_max_retries=2, ec_hard_decimation=True)
ASCED_MPG = 16
ASCED_TARGET_CONVERGED = 6


@dataclass
class DecoderSpec:
    tag: str
    H: np.ndarray            # the decoder's own PCM (validity check: H @ x == 0)
    k: int
    n: int
    puncturing: np.ndarray
    make_config: callable    # () -> fresh decoder config
    make_encoder: callable   # () -> fresh encoder config
    meta: dict = field(default_factory=dict)


@contextlib.contextmanager
def _pushd(path):
    old = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(old)


def build_ec_spec(oracle_trace=True, ec_override=None):
    """ec_override: dict merged over EC_PARAMS (e.g. the 6477231 settle/geometric knobs; needs .venv-ec)."""
    params = dict(EC_PARAMS, **(ec_override or {}))
    from Codes.build_ir_vn_extended_pcm import build_ir_vn_code, vn_type_array
    from oracle_task_runner import make_config

    with _pushd(REPO_ROOT):
        res = build_ir_vn_code(num_ad_blocks=2, block_offset=0)
    H_ext, k, n_ext = res["H_ext"], res["k"], res["n_ext"]
    vn_type = vn_type_array(res)

    def mk():
        cfg = make_config(H_ext, 16, vn_type, architecture="explore_complete", ec=dict(params))
        cfg.oracle_trace = bool(oracle_trace)
        return cfg

    return DecoderSpec(EC_TAG, H_ext, k, n_ext, np.asarray(res["combined_puncturing"]), mk,
                       lambda: ccl.PCM_Encoder_config(H_ext, k, n_ext),
                       meta=dict(candidate_rows=res["candidate_rows"][:res["Delta"]], params=dict(params),
                                 base="oracle_task_runner.make_config (MSA 0.75 flooding, warm start, clamp 30, "
                                      "max_iterations 1000, iters_per_round 5)"))


class _CapturingSim:
    """Stand-in for ccl.Simulation_Env: records what the reference script sets up, simulates nothing."""
    instances = []

    def __init__(self, k, n, scope):
        self.__dict__.update(k=k, n=n, scope=scope, punct=None, enc_cfg=None, dec_cfg=None, all_zero=None)
        self.error_rates = {"FER-SNR": {}}
        _CapturingSim.instances.append(self)

    def puncturing(self, bits):
        self.punct = np.asarray(bits)

    def init(self, enc_cfg, dec_cfg, all_zero):
        self.enc_cfg, self.dec_cfg, self.all_zero = enc_cfg, dec_cfg, all_zero

    def all_zero_init(self, dec_cfg):
        raise RuntimeError("reference script unexpectedly used the all-zero codeword")

    def get_error_rates(self, snrs):
        pass


def _capture_reference(mpg, tc, snr=4.0):
    argv = [str(REFERENCE_SCRIPT), "asced48", "132", f"{snr}", f"{snr}", "fixed_sequential", str(mpg), str(tc)]
    real_sim, real_argv = ccl.Simulation_Env, sys.argv
    _CapturingSim.instances = []
    ccl.Simulation_Env, sys.argv = _CapturingSim, argv
    try:
        with _pushd(REPO_ROOT), contextlib.redirect_stdout(open(os.devnull, "w")):
            g = runpy.run_path(str(REFERENCE_SCRIPT), run_name="__cross_capture__")
    finally:
        ccl.Simulation_Env, sys.argv = real_sim, real_argv
    (sim,) = _CapturingSim.instances
    assert sim.all_zero is False and sim.scope == "all"
    return sim, g


def build_asced_spec(mpg=ASCED_MPG, tc=ASCED_TARGET_CONVERGED):
    sim, g = _capture_reference(mpg, tc)
    H = np.array(g["H"]).astype(int)
    k, n, punct = sim.k, sim.n, sim.punct

    def mk():  # each call re-runs the reference construction -> a fresh, independent config
        return _capture_reference(mpg, tc)[0].dec_cfg

    return DecoderSpec(ASCED_TAG, H, k, n, punct, mk, lambda: ccl.PCM_Encoder_config(H, k, n),
                       meta=dict(script=REFERENCE_SCRIPT.name, members_per_group=mpg, target_num_converged=tc,
                                 selector="fixed_sequential", reference_sim_settings=dict(
                                     target_errors=getattr(sim, "target_errors", None),
                                     max_transmissions=getattr(sim, "max_transmissions", None))))


def build_spec(tag, ec_override=None):
    if tag == EC_TAG:
        return build_ec_spec(ec_override=ec_override)
    if tag == ASCED_TAG:
        return build_asced_spec()
    raise ValueError(f"unknown decoder tag {tag!r}")


# ------------------------------------------------------------------ mapping


def ir_parities(candidate_rows, cw_base):
    """IR columns of ec for base codewords cw_base (N, 154)."""
    return (cw_base.astype(np.int64) @ candidate_rows.T.astype(np.int64)) % 2


def map_frames(src_tag, dst_tag, llr, cw, candidate_rows, rng):
    """Map (N, n_src) LLRs / codewords from src's to dst's indexing."""
    if src_tag == dst_tag:
        return llr, cw
    if src_tag == EC_TAG and dst_tag == ASCED_TAG:
        return llr[:, :N_BASE].copy(), cw[:, :N_BASE].copy()
    if src_tag == ASCED_TAG and dst_tag == EC_TAG:
        N = llr.shape[0]
        ir_llr = np.where(rng.integers(0, 2, size=(N, candidate_rows.shape[0])) == 1, -NEAR_ZERO, NEAR_ZERO)
        return (np.hstack([llr[:, :N_BASE], ir_llr]),
                np.hstack([cw[:, :N_BASE], ir_parities(candidate_rows, cw[:, :N_BASE])]).astype(np.uint8))
    raise ValueError((src_tag, dst_tag))


def is_codeword(H, x):
    """(N,) bool: H @ x == 0 (mod 2) for each row of x (N, n)."""
    return ~np.any((x.astype(np.int64) @ H.T.astype(np.int64)) % 2, axis=1)


def correlation(x, llr):
    """sum over the 132 transmitted positions of (1 - 2 x_i) * LLR_i (higher = more likely)."""
    return ((1.0 - 2.0 * x[:, TRANSMITTED]) * llr[:, TRANSMITTED]).sum(axis=1)


def verify_mapping(ec=None, asced=None, num_codewords=200, seed=0, verbose=True):
    """Concrete checks of the index mapping; raises AssertionError on failure."""
    import galois

    ec = ec or build_ec_spec()
    asced = asced or build_asced_spec()
    H, He, C = asced.H, ec.H, ec.meta["candidate_rows"]
    m = H.shape[0]
    out = {}
    assert H.shape == (88, 154) and He.shape == (110, 176), (H.shape, He.shape)
    assert np.array_equal(He[:m, :N_BASE], H), "H_ext's base block != aSCED H"
    assert not He[:m, N_BASE:].any(), "IR columns touch base rows"
    assert np.array_equal(He[m:, :N_BASE], C) and np.array_equal(He[m:, N_BASE:], np.eye(22, dtype=int))
    assert ec.k == asced.k == 66
    assert np.array_equal(asced.puncturing, np.arange(22))
    assert np.array_equal(np.sort(ec.puncturing), np.r_[np.arange(22), np.arange(154, 176)])
    tx_ec = np.setdiff1d(np.arange(ec.n), ec.puncturing)
    tx_as = np.setdiff1d(np.arange(asced.n), asced.puncturing)
    assert np.array_equal(tx_ec, TRANSMITTED) and np.array_equal(tx_as, TRANSMITTED)
    out["rate"] = (ec.k / len(tx_ec), asced.k / len(tx_as))
    # random codewords of each code mapped into the other are codewords there
    rng = np.random.default_rng(seed)
    gf2 = galois.GF2
    G_as = np.array(gf2(H).null_space()).astype(np.int64)
    G_ec = np.array(gf2(He).null_space()).astype(np.int64)
    assert G_as.shape[0] == G_ec.shape[0] == 66
    u = rng.integers(0, 2, size=(num_codewords, 66))
    c_as = (u @ G_as) % 2
    c_ec = (u @ G_ec) % 2
    assert is_codeword(H, c_as).all() and is_codeword(He, c_ec).all()
    llr_dummy = np.zeros((num_codewords, 176))
    _, c_as_in_ec = map_frames(ASCED_TAG, EC_TAG, llr_dummy[:, :154], c_as, C, rng)
    _, c_ec_in_as = map_frames(EC_TAG, ASCED_TAG, llr_dummy, c_ec, C, rng)
    assert is_codeword(He, c_as_in_ec).all(), "extended aSCED codeword not an ec codeword"
    assert is_codeword(H, c_ec_in_as).all(), "restricted ec codeword not an aSCED codeword"
    # restriction is a bijection between the two codes (same dimension, injective)
    assert np.linalg.matrix_rank(G_ec[:, :N_BASE].astype(float)) == 66
    # the ec codeword's IR part is determined by its base part
    assert np.array_equal(ir_parities(C, c_ec[:, :N_BASE]), c_ec[:, N_BASE:])
    out["checked_codewords"] = num_codewords
    if verbose:
        print(f"mapping OK: H_ext = [[H,0],[C,I22]], same 132 transmitted columns 22..153, rates {out['rate']}, "
              f"{num_codewords} random codewords each way map to codewords")
    return out


def sim_from_spec(spec, num_threads, target_errors, max_transmissions, seed=0):
    sim = ccl.Simulation_Env(spec.k, spec.n, "all")
    sim.target_errors = int(target_errors)
    sim.max_transmissions = int(max_transmissions)
    sim.num_threads = int(num_threads)
    sim.seed = int(seed)
    sim.puncturing(np.asarray(spec.puncturing))
    return sim


if __name__ == "__main__":
    verify_mapping()
