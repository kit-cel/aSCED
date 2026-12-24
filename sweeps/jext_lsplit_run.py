# pylint: disable=invalid-name
"""Journal extension J3: sweep of the split prior L_split (clamp_llr) x prune weight alpha, 5G (132,66) BSD-256.

Thin wrapper around sweeps/bsd_hard_assign_run.py (same frames = isit_transfer_common stream "sanity", same headline
config, same per-frame outputs + bsd_diag counters, same lib overlay feature/bsd-hard-assign @fb93f00).  Variant
"L<L>_a<alpha>" = config A of the hard-assignment experiment with clamp_llr = L (BP prior at an assigned VN =
(1-2a) L, replacing the channel LLR; the Bethe VN term uses lambda + (1-2a) L) and score bethe_msg + alpha * pm_ch.  L30_a2 == A bit for bit.
Infinity reference = config C of RESULTS/bsd_hard_assign (hard +-inf assignments).
Writes RESULTS/jext_lsplit/raw/snr<snr>/<variant>__b<b0>.{npz,json}.   NOT `uv run`.
  PYTHONPATH=<ha pkg> .venv-isit/bin/python sweeps/jext_lsplit_run.py --snr 3.0 --variant L10_a2 --b0 0 --b1 50
"""
import sys

import bsd_hard_assign_run as bha

LS = (2, 5, 10, 15, 20, 30, 60)
ALPHAS = (1, 2, 4)
for L in LS:
    for al in ALPHAS:
        bha.VARIANTS[f"L{L}_a{al}"] = dict(prune_score_weights=bha.weights(bha.F_BETHE, float(al)), bsd_diag=True,
                                           clamp_llr=float(L))

if __name__ == "__main__":
    if not any(x.startswith("--out") for x in sys.argv):
        sys.argv += ["--out", "RESULTS/jext_lsplit"]
    bha.main()
