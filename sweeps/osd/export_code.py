"""Export the 5G NR BG2 Zc=11 aSCED-48 code (H 88x154, punctured VNs 0..21) for the OSD binary.

Same construction as sweeps/noir_task_runner.build_code("H"):
  build_ir_vn_code(num_ad_blocks=2, block_offset=0)["H"], puncturing = state_vn_indices = 0..21.
Writes (0/1 text, one row per line) into sweeps/osd/data/:
  H_full.txt   88 x 154   base PCM
  G_full.txt   66 x 154   generator of C(H) (GF(2) null space of H)
  G_tx.txt     66 x 132   G_full restricted to transmitted columns 22..153 (rank checked = 66)
  H_tx.txt     66 x 132   parity-check matrix of the punctured (transmitted) code
  tx_cols.txt  the 132 transmitted column indices
Also a small test code (extended Golay 24,12) G/H for brute-force ML validation.

  .venv-tce/bin/python sweeps/osd/export_code.py
"""
import sys
from pathlib import Path

import numpy as np
import galois

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from Codes.build_ir_vn_extended_pcm import build_ir_vn_code  # noqa: E402

GF2 = galois.GF2
OUT = Path(__file__).resolve().parent / "data"


def save(name, M):
    np.savetxt(OUT / name, np.asarray(M, dtype=int), fmt="%d", delimiter="")


def main():
    OUT.mkdir(exist_ok=True)
    res = build_ir_vn_code(num_ad_blocks=2, block_offset=0)
    H = np.asarray(res["H"], dtype=int)
    punct = np.asarray(res["state_vn_indices"], dtype=int)
    assert H.shape == (88, 154) and np.array_equal(punct, np.arange(22))
    rH = int(np.linalg.matrix_rank(GF2(H)))
    G = np.array(GF2(H).null_space()).astype(int)
    k = G.shape[0]
    assert rH == 88 and k == 66 and not ((G @ H.T) % 2).any()
    tx = np.setdiff1d(np.arange(154), punct)
    Gt = G[:, tx]
    rk = int(np.linalg.matrix_rank(GF2(Gt)))
    print(f"H {H.shape} rank {rH}; G_full {G.shape}; G_tx {Gt.shape} rank {rk}")
    assert rk == 66, "punctured code has lower dimension"
    Ht = np.array(GF2(Gt).null_space()).astype(int)
    assert Ht.shape == (66, 132) and not ((Gt @ Ht.T) % 2).any()
    save("H_full.txt", H); save("G_full.txt", G); save("G_tx.txt", Gt); save("H_tx.txt", Ht)
    np.savetxt(OUT / "tx_cols.txt", tx, fmt="%d")
    # extended Golay (24,12): G = [I | B]
    B = np.array([[int(c) for c in r] for r in [
        "110111000101", "101110001011", "011100010111", "111000101101", "110001011011", "100010110111",
        "000101101111", "001011011101", "010110111001", "101101110001", "011011100011", "111111111110"]])
    Gg = np.hstack([np.eye(12, dtype=int), B])
    Hg = np.array(GF2(Gg).null_space()).astype(int)
    assert np.linalg.matrix_rank(GF2(Gg)) == 12 and not ((Gg @ Hg.T) % 2).any()
    cw = (np.array([[(m >> i) & 1 for i in range(12)] for m in range(4096)]) @ Gg) % 2
    print("Golay24 min weight:", cw.sum(1)[1:].min())
    save("G_golay24.txt", Gg); save("H_golay24.txt", Hg)


if __name__ == "__main__":
    main()
