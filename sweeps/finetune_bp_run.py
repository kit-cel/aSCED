# pylint: disable=invalid-name
"""Plain NMSA BP (= the beam's root BP: msa 0.75, flooding, syndrome early stop) on the rate-matched 5G NR BG2
Zc 11 K 66 codes of sweeps/finetune_task_runner.build_rate_code, iteration caps 32 and 1000 on the same noise.
Thin wrapper of sweeps/bpdet_run.py (frames, stop rule, JSON layout, detected/undetected split unchanged) with
two extra --code names:  5g_bg2_z11_r23 (E = 99, H 55x121, R 2/3)  and  5g_bg2_z11_r13 (E = 198, H 154x220, R 1/3).
Output RESULTS/rates_5g/bp/<code>_snr<snr>.json. Stop per cap at >= --target-detected detected FE (300 here).

  .venv-cap/bin/python sweeps/finetune_bp_run.py --code 5g_bg2_z11_r13 --snr 2.5 --caps 32 1000 \\
      --target-detected 300 --max-frames 1e11 --max-wall 864000
NOT `uv run`.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpdet_run as bd  # noqa: E402  (chdir's to the repo root)
from finetune_task_runner import build_rate_code  # noqa: E402

_orig = bd.build_code
CODES = {"5g_bg2_z11_r23": 99, "5g_bg2_z11_r13": 198}


def build_code(name):
    if name in CODES:
        c = build_rate_code(CODES[name])
        return dict(H=c["H"], k=c["k"], n_tx=CODES[name], punct=np.arange(22))
    return _orig(name)


bd.build_code = build_code
bd.OUT_DIR = bd.REPO_ROOT / "RESULTS" / "rates_5g" / "bp"

if __name__ == "__main__":
    if "--out" not in sys.argv:
        a = dict(zip(sys.argv[1::2], sys.argv[2::2]))
        sys.argv += ["--out", str(bd.OUT_DIR / f"{a['--code']}_snr{float(a['--snr']):.2f}.json")]
    bd.OUT_DIR.mkdir(parents=True, exist_ok=True)
    bd.main()
