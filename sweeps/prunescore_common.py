# pylint: disable=invalid-name
"""Shared helpers for the first-prune score study (RESULTS/prune_scores/).

Lib channel-code-lib2 feature/prune-scores (.venv-psc): Beam_Search_config.prune_score /
prune_score_weights / prune_score_stages / prune_genie / prune_dump_max_records / prune_dump_all_stages.
Config = sweeps/beamfpw_task_runner.py's acu_maxunsat esD5K5 row (after_chunk + unsat_checks + max_unsat,
5 it/round, tc64 distinct + stop_extra_rounds 5 + accept D <= 5 L_c), plain H.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beamtc_task_runner as tc  # noqa: E402
import decim_calibration as dc  # noqa: E402

ccl = tc.base.ccl


def esd5k5_row(bw, fpw, snr, pcm="H"):
    """beamfpw manifest row (accept_max_discrepancy = 5 L_c, L_c = 4 R Eb/N0)."""
    lc = 4.0 * (66 / 132) * 10 ** (snr / 10)
    return dict(tag=f"{pcm}_bw{bw}_fpw{fpw}_esD5K5", pcm=pcm, architecture="beam", beam_width=str(bw),
                prune_timing="after_chunk", score_policy="unsat_checks", split_top_k="1", split_policy="max_unsat",
                mask="all", beam_initial_iters="0", first_prune_width=str(fpw), target_converged="64",
                target_converged_distinct="1", stop_extra_rounds="5", accept_max_discrepancy=f"{5 * lc:.6f}",
                snr=str(snr))


def make(bw, fpw, snr, pcm="H"):
    row = esd5k5_row(bw, fpw, snr, pcm)
    code, cfg, meta, allowed, stop = tc.row_config(row)
    cfg.oracle_trace = True
    return code, cfg, row


def frames(code, snr, n, seed, batch_idx):
    rng = np.random.default_rng([seed, int(round(snr * 1000)), batch_idx])
    return dc.channel_frames(code, snr, n, rng)
