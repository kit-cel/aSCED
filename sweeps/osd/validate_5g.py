"""Check an `osd --mode plain --dump N file` dump on the 5G code (sweeps/osd/README in RESULTS/osd4_5g):
every OSD output is a codeword of the transmitted code, its punctured bits are recoverable (unique
full 154-bit codeword with H_full c = 0), the reported discrepancy is right, and every frame error
is classified correctly (ML-certain: D(out) < D(tx); otherwise OSD failure with D(out) > D(tx)).

  .venv-tce/bin/python sweeps/osd/validate_5g.py dump.txt
"""
import sys
from pathlib import Path

import numpy as np
import galois

D = Path(__file__).resolve().parent / "data"
GF2 = galois.GF2


def load(name):
    return np.array([[int(c) for c in line.strip()] for line in open(D / name) if line.strip()])


def main(fn):
    H, G, Gt, Ht = load("H_full.txt"), load("G_full.txt"), load("G_tx.txt"), load("H_tx.txt")
    tx = np.loadtxt(D / "tx_cols.txt", dtype=int)
    # left inverse of G_tx restricted to an information set: m = c_tx[I] @ inv(G_tx[:, I])
    I = []
    for j in range(Gt.shape[1]):
        if np.linalg.matrix_rank(GF2(Gt[:, I + [j]])) > len(I):
            I.append(j)
        if len(I) == Gt.shape[0]:
            break
    Binv = np.linalg.inv(GF2(Gt[:, I]))
    stats = dict(frames=0, errors=0, ml_certain=0, non_ml=0, bad_codeword=0, bad_full=0, bad_D=0, bad_class=0)
    for line in open(fn):
        p = line.split()
        err, mlc, Dout, Dtx = int(p[0]), int(p[1]), float(p[2]), float(p[3])
        c = np.array([int(ch) for ch in p[4]])
        y = np.array([float(v) for v in p[5:]])
        stats["frames"] += 1
        z = (y < 0).astype(int)
        if ((Ht @ c) % 2).any():
            stats["bad_codeword"] += 1
            continue
        m = GF2(c[I]) @ Binv
        full = np.array(m @ GF2(G)).astype(int)
        if not np.array_equal(full[tx], c) or ((H @ full) % 2).any():
            stats["bad_full"] += 1
        Dc, Dt = np.abs(y)[c != z].sum(), np.abs(y)[z == 1].sum()
        if abs(Dc - Dout) > 1e-6 * max(1, Dt) or abs(Dt - Dtx) > 1e-6 * max(1, Dt):
            stats["bad_D"] += 1
        is_err = int(c.any())
        if is_err != err or (is_err and (mlc != int(Dc < Dt))) or (is_err and not mlc and not Dc > Dt):
            stats["bad_class"] += 1
        stats["errors"] += is_err
        stats["ml_certain"] += is_err and Dc < Dt
        stats["non_ml"] += is_err and Dc > Dt
    print(stats)
    bad = sum(v for k, v in stats.items() if k.startswith("bad_"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main(sys.argv[1])
