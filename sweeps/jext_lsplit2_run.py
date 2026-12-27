# pylint: disable=invalid-name
"""Journal extension J3, stage 2: L_split refinement + full curves, 5G (132,66) BSD-256 (same frames as J3 stage 1).

Same runner, frames ("sanity" stream), lib overlay (feature/bsd-hard-assign @fb93f00) and output directory as
sweeps/jext_lsplit_run.py; only registers more variants "L<L>_a<alpha>":
  L in {3, 4, 6, 7, 8, 12} (alpha 2)      -- finer grid around the stage-1 optimum (L 5 / 10)
  alpha in {1, 3} for L in {5, 10}        -- alpha refit at 4.0 dB
Stage-1 variants keep their names, so new shards of L5/L10/L30 at 4.0 dB (batches 2400-3200) and the new SNR points
(2.5 / 3.5 / 4.5 dB) pair with the stage-1 shards frame for frame.  Writes RESULTS/jext_lsplit/raw/snr<snr>/.
NOT `uv run`.
  PYTHONPATH=<ha pkg> .venv-isit/bin/python sweeps/jext_lsplit2_run.py --snr 4.0 --variant L7_a2 --b0 0 --b1 400
"""
import sys

import bsd_hard_assign_run as bha
import jext_lsplit_run  # noqa: F401  (registers the stage-1 variants)

for L in (3, 4, 6, 7, 8, 12):
    bha.VARIANTS[f"L{L}_a2"] = dict(prune_score_weights=bha.weights(bha.F_BETHE, 2.0), bsd_diag=True,
                                    clamp_llr=float(L))
for L in (5, 10):
    for al in (1, 3):
        bha.VARIANTS[f"L{L}_a{al}"] = dict(prune_score_weights=bha.weights(bha.F_BETHE, float(al)), bsd_diag=True,
                                           clamp_llr=float(L))

if __name__ == "__main__":
    if not any(x.startswith("--out") for x in sys.argv):
        sys.argv += ["--out", "RESULTS/jext_lsplit"]
    bha.main()
