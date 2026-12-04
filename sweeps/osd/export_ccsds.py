"""Export the CCSDS (128,64) and (256,128) LDPC codes for the OSD binary (sweeps/osd/osd.cpp).

Same construction as sweeps/ccsds_ec_task_runner.load_code (used by the beam sweeps): H from the alist
(Codes/CCSDS/CCSDS_ldpc_n128_k64.alist.txt | 256_128.txt), G = GF(2) null space of H, no puncturing.
Writes (0/1 text, one row per line) into sweeps/osd/data/:
  ccsds128_G.txt (64 x 128), ccsds128_H.txt, ccsds256_G.txt (128 x 256), ccsds256_H.txt
The (256,128) code needs the OSD binary built with -DOSD_W=4 (n = 256 > 192 bits).

  .venv-psc/bin/python sweeps/osd/export_ccsds.py
"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "sweeps"))
import ccsds_ec_task_runner as cc  # noqa: E402

OUT = Path(__file__).resolve().parent / "data"


def save(name, M):
    np.savetxt(OUT / name, np.asarray(M, dtype=int), fmt="%d", delimiter="")


def main():
    OUT.mkdir(exist_ok=True)
    for code, tag in (("128_64", "ccsds128"), ("256_128", "ccsds256")):
        H, G, k, n = cc.load_code(code)
        assert not ((G @ H.T) % 2).any() and 2 * k == n
        save(f"{tag}_G.txt", G)
        save(f"{tag}_H.txt", H)
        print(f"{tag}: H {H.shape}, G {G.shape}, k={k} n={n}")


if __name__ == "__main__":
    main()
