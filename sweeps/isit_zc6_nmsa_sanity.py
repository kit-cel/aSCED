# pylint: disable=invalid-name
"""NMSA-32 sanity check for the Z_c = 6 beam sweep: plain NMSA (0.75, flooding, early stopping, 32 it.; exactly
reproduce_fig5_scatter_plot_zc6_5G_LDPC.py's nmsa config) on the Z_c = 6 codes built by sweeps/isit_zc6_task_runner.py,
lib .venv-isit, 300 FE at TCOM's NMSA required SNR (split-0 rows of the TCOM .dat) and +-0.125 dB
-> RESULTS/isit_zc6/nmsa_sanity.json (read by sweeps/isit_zc6_collect.py). ~15 s on 24 threads.
    .venv-isit/bin/python sweeps/isit_zc6_nmsa_sanity.py
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv = sys.argv[:1]
import isit_zc6_task_runner as z  # noqa: E402  (chdir's to the repo root)

ccl = z.base.ccl
TCOM_NMSA = {78: 5.6734375, 180: 3.9234375, 276: 3.415625}  # TCOM .dat split-0 requiredsnr
out = {}
for n, s0 in TCOM_NMSA.items():
    c = z.build_zc6_code(n)
    H, k, nv = c["H"], c["k"], c["n"]
    enc = ccl.PCM_Encoder_config(H, k, nv)
    cfg = ccl.BP_config(H)
    cfg.early_stopping, cfg.max_iterations, cfg.cn_update_type = True, 32, "msa"
    cfg.scheduling_type, cfg.norm_factor = "flooding", 0.75
    sim = z.itr._SimEnv(k, nv, "all")  # pylint: disable=protected-access  (unwrapped Simulation_Env)
    sim.target_errors, sim.max_transmissions, sim.num_threads, sim.seed = 300, 10**8, 24, 777
    sim.auto_save = False
    sim.puncturing(c["puncturing"])
    sim.init(enc, cfg, False)
    snrs = [round(s0 - 0.125, 4), s0, round(s0 + 0.125, 4)]
    t = time.time()
    sim.get_error_rates(snrs)
    out[str(n)] = dict(tcom_required=s0, fer={str(s): sim.error_rates["FER-SNR"][s] for s in snrs},
                       wall=time.time() - t)
    print(n, out[str(n)], flush=True)
p = z.base.REPO_ROOT / "RESULTS/isit_zc6/nmsa_sanity.json"
p.parent.mkdir(parents=True, exist_ok=True)
json.dump(out, open(p, "w"), indent=1)
