# pylint: disable=invalid-name
"""Plain-BP latency (= iterations until the syndrome check passes) distribution, ISIT T6 comparator
(RESULTS/latency_dist/bp.json). Short local run, fresh frames.

BP = sweeps/bpdet_run.py (NMSA 0.75, flooding, syndrome early stop; ccl.BP_config + ccl.decode_batch, .venv-qb),
same codes (5g_bg2_z11 = the beam's 88 x 154 H; ccsds_128 / ccsds_256), all-zero codeword (symmetric), caps 32
and 1000 on the same noise. Per frame: iterations = info["effort"] (BP decode()'s iteration_count). This lib
(no fix/bp-iteration-count-off-by-one-v2) reports cap + 1 for a NON-converged decode; the histogram stores the
corrected value min(effort, cap) and counts the corrected frames (asserted: only non-converged frames exceed cap).
Second lib quirk: BP_Flooding::decode() returns immediately when the channel hard decision is already a codeword,
leaving iteration_count / bp_converged STALE from the previous frame decoded by that thread's decoder. Such frames
(H sign(L) = 0, checked here with H) are counted as 0 iterations, converged ("hd_valid" in the tally).
.venv-qb/bin/python sweeps/latency_dist_bp_run.py --threads 16
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpdet_run as bd  # noqa: E402  (chdir's to the repo root, imports ccl)

ccl = bd.ccl
PLAN = {
    "5g_bg2_z11": [(3.0, 2_000_000), (3.5, 4_000_000), (4.0, 4_000_000), (4.5, 8_000_000)],
    "ccsds_128": [(3.0, 2_000_000), (3.5, 2_000_000), (4.0, 4_000_000), (4.5, 4_000_000), (5.0, 8_000_000)],
    "ccsds_256": [(2.5, 1_000_000), (3.0, 2_000_000), (3.5, 2_000_000), (4.0, 4_000_000)],
}
CAPS = (32, 1000)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--codes", default=",".join(PLAN))
    ap.add_argument("--batch", type=int, default=200_000)
    ap.add_argument("--seed", type=int, default=20261211)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--threads", type=int, default=16)
    ap.add_argument("--out", default="RESULTS/latency_dist/bp.json")
    a = ap.parse_args()
    res = {}
    for name in a.codes.split(","):
        code = bd.build_code(name)
        H, k, n_tx, punct = code["H"], code["k"], code["n_tx"], code["punct"]
        n = H.shape[1]
        tx = np.setdiff1d(np.arange(n), punct)
        Hs = bd.sp.csr_matrix(H.astype(np.int32))
        cfgs = {c: bd.make_cfg(H, c) for c in CAPS}
        res[name] = {}
        for snr, nfr in PLAN[name]:
            nfr = int(nfr * a.scale)
            sigma = np.sqrt(1.0 / (2.0 * (k / n_tx) * 10 ** (snr / 10)))
            L_c = 2.0 / sigma ** 2
            hist = {c: np.zeros(c + 1, np.int64) for c in CAPS}
            tally = {c: dict(frames=0, not_converged=0, corrected_cap_plus_1=0, fe=0, hd_valid=0) for c in CAPS}
            t0 = time.time()
            b = 0
            while tally[CAPS[0]]["frames"] < nfr:
                nb = min(a.batch, nfr - tally[CAPS[0]]["frames"])
                rng = np.random.default_rng([a.seed, zlib_key(name), int(round(snr * 1000)), b])
                llr = np.empty((nb, n))
                llr[:, tx] = (1.0 + sigma * rng.standard_normal((nb, len(tx)))) * L_c
                if len(punct):
                    llr[:, punct] = np.where(rng.integers(0, 2, (nb, len(punct))) == 1, -bd.NEAR_ZERO, bd.NEAR_ZERO)
                hd = (llr < 0).astype(np.int32)
                hd_valid = ~((Hs @ hd.T) % 2).any(axis=0)
                for c in CAPS:
                    x, conv, _, info = ccl.decode_batch(cfgs[c], llr, num_threads=a.threads, L_c=L_c,
                                                        return_info=True)
                    it = np.asarray(info["effort"], np.int64)
                    it[hd_valid] = 0
                    conv = conv | hd_valid
                    over = it > c
                    assert not (over & conv).any() and (it[~conv] >= c).all()
                    it = np.minimum(it, c)
                    hist[c] += np.bincount(it, minlength=c + 1)[:c + 1]
                    t = tally[c]
                    t["hd_valid"] += int(hd_valid.sum())
                    t["frames"] += nb; t["not_converged"] += int((~conv).sum())
                    t["corrected_cap_plus_1"] += int(over.sum()); t["fe"] += int(x.any(axis=1).sum())
                b += 1
            for c in CAPS:
                tally[c]["wall_seconds"] = time.time() - t0
            print(f"{name} {snr} dB " + " | ".join(f"cap {c}: {tally[c]}" for c in CAPS), flush=True)
            res[name][str(snr)] = {str(c): dict(tally=tally[c], hist=hist[c].tolist()) for c in CAPS}
    info = dict(seed=a.seed, lib="channel-code-lib2 of .venv-qb (sweeps/bpdet_run.py BP)", host=os.uname().nodename,
                threads=a.threads, plan={c: PLAN[c] for c in res}, scale=a.scale, caps=list(CAPS))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(dict(info=info, points=res)))


def zlib_key(s):
    import zlib
    return zlib.crc32(s.encode())


if __name__ == "__main__":
    main()
