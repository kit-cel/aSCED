# pylint: disable=invalid-name
"""Runs ONE row of sweeps/isit_zc6_manifest.csv (sweeps/generate_isit_zc6_manifest.py): the ISIT headline S1 beam
(sweeps/isit_task_runner.py, unchanged: lib channel-code-lib2 feature/isit-ablation @38c9c66, .venv-isit) on the
5G BG2 Z_c = 6 codes of the TCOM Fig. 5 scatter plot (n = 78 / 180 / 276), for the beam-width sweep
"required Eb/N0 at FER 1e-3 vs peak concurrent decoders B".

Only addition: manifest pcm "ZC6_n<n>" builds the code exactly as reproduce_fig5_scatter_plot_zc6_5G_LDPC.py
(TCOM repo, main checkout):
  H_full = Codes/TCOM_aSCED/5G_zc=6/max_rank_5G_zc=6.npz["h"] (BG2 lifted with Z_c = 6),
  bg_vn 12, bg_cn 4: n_vn = n + 2 Z_c, harq_part = (n_vn - (12 Z_c + 2 Z_c)) / Z_c, m = 4 Z_c + harq_part Z_c,
  H = H_full[:m, :n_vn], k = n_vn - rank(H) = 60, punctured columns 0..11 (2 Z_c systematic bits = state VNs,
  vn_type 1), Simulation_Env(k, n_vn, "all") (frame error = any of the n_vn positions, punctured ones included),
  Eb/N0 with r = k / (n_vn - 12) = 60 / n.
  n = 78 : H 30 x 90,  n = 180: H 132 x 192,  n = 276: H 228 x 288  (asserted below).
Everything else (decoder config, stop rules, S1 score, T, seed, result.json) is isit_task_runner / budgetcap /
beamtc / beamrules / noir as for the 5G Z_c = 11 rows.

  .venv-isit/bin/python sweeps/isit_zc6_task_runner.py --manifest sweeps/isit_zc6_manifest.csv \\
      --row 1 --results-subdir isit_zc6/raw --target-errors 300 --max-transmissions 10000000000
NOT `uv run`.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import isit_task_runner as itr  # noqa: E402  (installs S1 / stop / cap / T / seed / clamp options)
import beamrules_task_runner as br  # noqa: E402
import noir_task_runner as base  # noqa: E402  (chdir's to the repo root)
from Codes.build_ir_vn_extended_pcm import VN_TYPE_STATE  # noqa: E402

ZC = 6
BG_VN, BG_CN = 12, 4
PCM_FILE = "Codes/TCOM_aSCED/5G_zc=6/max_rank_5G_zc=6.npz"
EXPECTED = {78: (30, 90, 60), 180: (132, 192, 60), 276: (228, 288, 60)}  # n -> (m, n_vn, k)
_orig_build_code = base.build_code


def build_zc6_code(n_tx):
    """reproduce_fig5_scatter_plot_zc6_5G_LDPC.py's H, k, puncturing for n_simul = n_tx."""
    import galois
    H_full = np.load(PCM_FILE)["h"].astype(int)
    n_vn = n_tx + 2 * ZC
    start = BG_VN * ZC + 2 * ZC
    harq_part = (n_vn - start) // ZC
    m = ZC * BG_CN + harq_part * ZC
    assert start + harq_part * ZC == n_vn, (n_tx, n_vn)
    H = np.ascontiguousarray(H_full[:m, :n_vn])
    k = n_vn - int(np.linalg.matrix_rank(galois.GF2(H)))
    assert (m, n_vn, k) == EXPECTED[n_tx], ((m, n_vn, k), EXPECTED[n_tx])
    punct = np.arange(2 * ZC, dtype=int)
    vn_type = np.zeros(n_vn, dtype=np.int64)
    vn_type[punct] = VN_TYPE_STATE
    return dict(pcm=f"ZC6_n{n_tx}", H=H, k=k, n=n_vn, puncturing=punct, vn_type=vn_type, base=None,
                n_transmitted=n_tx, rate=k / n_tx, harq_part=harq_part)


def build_code(pcm):
    if pcm.startswith("ZC6_n"):
        return build_zc6_code(int(pcm[len("ZC6_n"):]))
    return _orig_build_code(pcm)


base.build_code = build_code
for _n in EXPECTED:
    br.MASKS[f"ZC6_n{_n}"] = ("all", "normal")

if __name__ == "__main__":
    itr.main()
