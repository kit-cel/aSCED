# pylint: disable=invalid-name
"""Export the rate-matched 5G NR BG2 Zc 11 K 66 codes of sweeps/finetune_task_runner.build_rate_code (rate 2/3:
E = 99, H 55x121; rate 1/3: E = 198, H 154x220; first 22 columns punctured) for the OSD binary (sweeps/osd/osd.cpp),
as sweeps/osd/export_code.py does for the rate-1/2 code. Writes sweeps/osd/data/{r23,r13}_{H_full,G_tx,H_tx}.txt:
  G_tx = generator of C(H) (GF(2) null space) restricted to the transmitted columns 22..n-1 (rank checked = 66),
  H_tx = its dual (parity-check matrix of the transmitted code).
  .venv-cap/bin/python sweeps/finetune_osd_export.py
"""
import sys
from pathlib import Path

import numpy as np
import galois

sys.path.insert(0, str(Path(__file__).resolve().parent))
from finetune_task_runner import build_rate_code  # noqa: E402

GF2 = galois.GF2
OUT = Path(__file__).resolve().parent / "osd" / "data"


def save(name, M):
    np.savetxt(OUT / name, np.asarray(M, dtype=int), fmt="%d", delimiter="")


for tag, ntx in (("r23", 99), ("r13", 198)):
    c = build_rate_code(ntx)
    H = c["H"]
    G = np.array(GF2(H).null_space()).astype(int)
    assert G.shape[0] == 66 and not ((G @ H.T) % 2).any()
    tx = np.setdiff1d(np.arange(H.shape[1]), c["puncturing"])
    Gt = G[:, tx]
    assert int(np.linalg.matrix_rank(GF2(Gt))) == 66
    Ht = np.array(GF2(Gt).null_space()).astype(int)
    assert Ht.shape == (ntx - 66, ntx) and not ((Gt @ Ht.T) % 2).any()
    save(f"{tag}_H_full.txt", H); save(f"{tag}_G_tx.txt", Gt); save(f"{tag}_H_tx.txt", Ht)
    print(tag, "H", H.shape, "G_tx", Gt.shape, "H_tx", Ht.shape)
