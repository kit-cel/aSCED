# pylint: disable=invalid-name
"""Review-1 task 1: GF(2) rank of H_I (columns of the untransmitted VNs) for every ISIT code.

Codes are built through the SAME functions the ISIT runners use (sweeps/isit_transfer_common.build_code ->
noir_task_runner.build_code / isit_zc6_task_runner.build_zc6_code), so H and the punctured set I are exactly the
decoder's. Condition: transmitted coordinates determine the untransmitted ones for every codeword  <=>  no nonzero
codeword is supported inside I  <=>  ker(H_I) = {0}  <=>  rank(H_I) = |I|.  Also reports the minimum weight of a
nonzero codeword supported on I (if any) and k of the punctured code (= rank of G restricted to I^c).
  .venv-isit/bin/python docs/isit/review1/scripts/task1_rank.py
"""
import sys
from pathlib import Path

import numpy as np
import galois

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "sweeps"))
import isit_transfer_common as itc  # noqa: E402  (installs ZC6 builder; chdir's to repo root)
import noir_task_runner as base  # noqa: E402

GF = galois.GF2


def analyse(name, code):
    H = np.asarray(code["H"], dtype=np.int64) % 2
    m, nv = H.shape
    I = np.asarray(code.get("puncturing", []), dtype=np.int64)
    Ic = np.setdiff1d(np.arange(nv), I)
    rH = int(np.linalg.matrix_rank(GF(H)))
    if I.size:
        HI = GF(H[:, I])
        rI = int(np.linalg.matrix_rank(HI))
        dker = int(HI.null_space().shape[0])  # dim {z in F2^|I| : H_I z = 0}
    else:
        rI = dker = 0
    G = GF(H).null_space()  # generator of C_v
    k = G.shape[0]
    k_punct = int(np.linalg.matrix_rank(G[:, Ic]))  # dim of punctured code
    # are the first k VNs an information set (systematic positions)? <=> H[:, k:] (m x (nv-k)) has rank m
    info_first_k = bool(int(np.linalg.matrix_rank(GF(H[:, k:]))) == m) if rH == m else None
    assert k - k_punct == dker  # puncturing I loses exactly dim ker(H_I) dimensions
    return dict(code=name, H=f"{m}x{nv}", rank_H=rH, k=k, n_tx=int(Ic.size), I=int(I.size), I_cols=("-" if not I.size else f"{I.min()}..{I.max()}"
                if np.array_equal(I, np.arange(I.min(), I.max() + 1)) else str(I.tolist())),
                rank_HI=rI, dim_ker_HI=dker, k_punctured=k_punct,
                full_col_rank=bool(rI == I.size), first_k_VNs_info_set=info_first_k,
                I_subset_of_first_k=bool(I.size == 0 or I.max() < k))


def main():
    rows = []
    c = itc.build_code("BG2_132_66")
    rows.append(analyse("5G BG2 Zc11 (132,66) H", c))
    # the aSCED-48/-384 runner's H (hungry-benz soft_asced_delta_gt1 construction, replicated) == the beam's H
    Hf = np.load(ROOT / "Codes/TCOM_aSCED/5G_zc=11/max_rank_5G_zc=11.npz")["h"].astype(int)
    Hf = np.delete(Hf, np.arange(6 * 11, 10 * 11), axis=1)
    print("aSCED H (max_rank npz, cols 66..109 deleted, [:88,:154]) == beam H:",
          bool(np.array_equal(Hf[:88, :154], np.asarray(c["H"]))))
    rows.append(analyse("5G BG2 Zc11 (132,66) H_ext", base.build_code("H_ext")))
    for n in (78, 180, 276):
        rows.append(analyse(f"5G BG2 Zc6 ({n},60) ZC6_n{n}", base.build_code(f"ZC6_n{n}")))
    for c in ("CCSDS_128_64", "CCSDS_256_128"):
        rows.append(analyse(c, itc.build_code(c)))
    keys = list(rows[0])
    print("| " + " | ".join(keys) + " |")
    print("|" + "---|" * len(keys))
    for r in rows:
        print("| " + " | ".join(str(r[k]) for k in keys) + " |")


if __name__ == "__main__":
    main()
