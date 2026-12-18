"""ISIT: verify the in-house OSD-4 reference of the 5G BG2 (132,66) code (RESULTS/osd4_5g, job 594005) before it
replaces the literature points in Fig. 2 (writing-agent request 12-18, docs/isit/osd4_5g_check/REQUEST.md).
Checks
  (1) code: sweeps/osd/data/H_full.txt == the beam's code (isit_transfer_common.build_code("BG2_132_66") = the
      ISIT runner chain), 88 x 154, quasi-cyclic with Z_c = 11 (every 11 x 11 block zero or a circulant
      permutation), full rank, k = 66, punctured VNs 0..21 (22), 132 transmitted; G_full / G_tx / H_tx consistent.
  (2) error equivalence: the projection C(H) -> transmitted coordinates is injective (rank G_tx = dim C(H) = 66,
      equivalently H[:, punctured] has full column rank 22): two codewords that agree on the 132 transmitted bits
      are equal, so "decoded word != sent word on the transmitted bits" <=> full-word frame error.
  (3) channel / counts: every result.json at 2.0-4.5 dB: OSD order 4, genie mode, BPSK all-zero, rate 1/2,
      sigma = sqrt(1 / (2 R Eb/N0)) (= the beam runners' sigma = sqrt(2 / L_c), L_c = 4 R Eb/N0), fer = errors /
      trials, ML-LB kept separate, complete; the genie-vs-plain lines of RESULTS/osd4_5g/validation/validation.log.
Writes RESULTS/osd4_5g/verify_isit.json.
  PYTHONPATH=<isit-ablation overlay pkg> .venv-isit/bin/python sweeps/osd/verify_osd4_5g_isit.py
"""
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "sweeps"))
import isit_transfer_common as itc  # noqa: E402

D = ROOT / "sweeps/osd/data"
R = ROOT / "RESULTS/osd4_5g"


def load(name):
    return np.array([[int(c) for c in line.strip()] for line in open(D / name) if line.strip()], dtype=np.int64)


def gf2_rank(M):
    M = (np.asarray(M) % 2).astype(np.uint8).copy()
    r = 0
    for c in range(M.shape[1]):
        p = np.flatnonzero(M[r:, c])
        if p.size == 0:
            continue
        M[[r, r + p[0]]] = M[[r + p[0], r]]
        nz = np.flatnonzero(M[:, c])
        nz = nz[nz != r]
        M[nz] ^= M[r]
        r += 1
        if r == M.shape[0]:
            break
    return r


def main():
    out = {}
    H, Gf, Gt, Ht = load("H_full.txt"), load("G_full.txt"), load("G_tx.txt"), load("H_tx.txt")
    tx = np.array([int(x) for x in open(D / "tx_cols.txt").read().split()])
    code = itc.build_code("BG2_132_66")
    Hb = np.asarray(code["H"], dtype=np.int64)
    punct = np.asarray(code["punct"])
    Z = 11
    blocks_ok = True
    for i in range(0, 88, Z):
        for j in range(0, 154, Z):
            B = H[i:i + Z, j:j + Z]
            if B.any():
                s = int(np.flatnonzero(B[0])[0])
                blocks_ok &= bool(np.array_equal(B, np.roll(np.eye(Z, dtype=np.int64), s, axis=1)))
    c1 = dict(H_osd_equals_beam_H=bool(H.shape == Hb.shape and np.array_equal(H, Hb)), shape=list(H.shape),
              qc_Zc11_circulant_blocks=bool(blocks_ok), base_graph_shape=[88 // Z, 154 // Z],
              rank_H=gf2_rank(H), k=int(154 - gf2_rank(H)), beam_k=int(code["k"]),
              punctured=[int(x) for x in punct], n_punct=int(punct.size), n_tx=int(code["n_tx"]),
              tx_cols_are_22_to_153=bool(np.array_equal(tx, np.arange(22, 154))),
              beam_rate=float(code["rate"]))
    c1["ok"] = bool(c1["H_osd_equals_beam_H"] and blocks_ok and c1["rank_H"] == 88 and c1["k"] == 66 == c1["beam_k"]
                    and np.array_equal(punct, np.arange(22)) and c1["n_tx"] == 132 and c1["tx_cols_are_22_to_153"]
                    and abs(c1["beam_rate"] - 0.5) < 1e-12)
    c2 = dict(HGfull_zero=bool(not ((H @ Gf.T) % 2).any()), rank_G_full=gf2_rank(Gf),
              G_tx_equals_G_full_tx_cols=bool(np.array_equal(Gt, Gf[:, tx])), rank_G_tx=gf2_rank(Gt),
              H_tx_G_tx_zero=bool(not ((Ht @ Gt.T) % 2).any()), rank_H_tx=gf2_rank(Ht),
              rank_H_punctured_cols=gf2_rank(H[:, punct]))
    c2["projection_injective"] = bool(c2["rank_G_tx"] == c2["rank_G_full"] == 66 and c2["rank_H_punctured_cols"] == 22)
    c2["ok"] = bool(c2["HGfull_zero"] and c2["G_tx_equals_G_full_tx_cols"] and c2["H_tx_G_tx_zero"]
                    and c2["rank_H_tx"] == 66 and c2["projection_injective"])
    pts, c3ok = {}, True
    for s in (2.0, 2.5, 3.0, 3.5, 4.0, 4.5):
        j = json.load(open(R / f"snr{s:.1f}" / "result.json"))
        sig = math.sqrt(1 / (2 * 0.5 * 10 ** (s / 10)))
        sig_beam = math.sqrt(2 / (4 * 0.5 * 10 ** (s / 10)))
        ok = (j["decoder"] == "OSD-4" and j["order"] == 4 and j["mode"] == "genie" and j["codeword"] == "all-zero"
              and j["k"] == 66 and j["n_transmitted"] == 132 and abs(j["rate"] - 0.5) < 1e-9
              and abs(j["sigma"] - sig) < 1e-7 and abs(sig - sig_beam) < 1e-12 and j["complete"]
              and abs(j["fer"] - j["errors"] / j["trials"]) < 1e-6 * j["fer"] and j["errors"] >= 200
              and j["ml_lower_bound_errors"] + j["non_ml_errors"] == j["errors"])
        c3ok &= ok
        pts[f"{s:.1f}"] = dict(trials=j["trials"], errors=j["errors"], fer=j["errors"] / j["trials"],
                               ml_lb_errors=j["ml_lower_bound_errors"], ml_lb_fer=j["ml_lower_bound_fer"],
                               seed=j["seed"], sigma=j["sigma"], ok=bool(ok))
    log = (R / "validation/validation.log").read_text()
    gl = re.findall(r"OSD-4 Eb/N0=([\d.]+) frames=(\d+) errors=(\d+).*CHECK: genie-vs-plain mismatches=(\d+) "
                    r"invalid=(\d+)", log)
    ml = re.findall(r"ml-test k=66 n=132 order=4 snr=([\d.]+) frames=(\d+): OSD output valid codeword & consistent "
                    r"(\d+)/(\d+).*pruned!=unpruned (\d+), genie!=plain (\d+)", log)
    c4 = dict(genie_vs_plain=[dict(snr=float(a), frames=int(b), errors=int(c), mismatches=int(d), invalid=int(e))
                              for a, b, c, d, e in gl],
              ml_test_5g=[dict(snr=float(a), frames=int(b), valid=int(c), pruned_ne_unpruned=int(e),
                               genie_ne_plain=int(f)) for a, b, c, _d, e, f in ml])
    c4["ok"] = bool(c4["genie_vs_plain"] and all(x["mismatches"] == 0 and x["invalid"] == 0 for x in c4["genie_vs_plain"])
                    and {2.0, 3.0} <= {x["snr"] for x in c4["genie_vs_plain"]}
                    and all(x["pruned_ne_unpruned"] == 0 and x["genie_ne_plain"] == 0 and x["valid"] == x["frames"]
                            for x in c4["ml_test_5g"]))
    out = dict(code=c1, error_equivalence=c2, points=pts, points_ok=bool(c3ok), validation_log=c4,
               all_ok=bool(c1["ok"] and c2["ok"] and c3ok and c4["ok"]))
    with open(R / "verify_isit.json", "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
