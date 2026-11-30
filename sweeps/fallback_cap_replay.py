# pylint: disable=invalid-name
"""TODO B (fallback leaf cap): replay every stored aSCED-48 failure frame
(RESULTS/cross_test/collect, 4.0 and 4.5 dB) where aSCED-48 returned NO
codeword -- exactly the frames on which the fallback runs explore-then-complete
-- through EC with capped settings, one frame at a time on one thread, to get
the per-fallback-frame CPU distribution (mean / p99 / max) next to the failure
count. Fallback failures = aSCED-48 valid-wrong frames (fallback never
triggers) + EC failures on the no-codeword frames. Each setting is replayed
with several random draws of the 22 punctured IR-LLR signs (the fallback's
convention), since EC outcomes depend on them.
Run with .venv-ec/bin/python (lib >= 9681cac).
"""
import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cross_decoders import ASCED_TAG, EC_TAG, build_asced_spec, build_ec_spec, is_codeword, map_frames  # noqa: E402
from cross_decode import load_points  # noqa: E402
import channel_code_lib2 as ccl  # noqa: E402

BEST = {"ec_settle_iters": 10, "ec_decim_schedule": "geometric", "ec_decim_first_step": 2, "ec_decim_growth": 1.5}
SETTINGS = {
    "R6_r2 (best)": dict(BEST),
    "R6_r1": dict(BEST, ec_max_retries=1),
    "R6_r0": dict(BEST, ec_max_retries=0),
    "R5_r2": dict(BEST, ec_explore_rounds=5),
    "R5_r0": dict(BEST, ec_explore_rounds=5, ec_max_retries=0),
    "R4_r2": dict(BEST, ec_explore_rounds=4),
    "R4_r0": dict(BEST, ec_explore_rounds=4, ec_max_retries=0),
    "R8_r0": dict(BEST, ec_explore_rounds=8, ec_max_retries=0),
    "R7_r0": dict(BEST, ec_explore_rounds=7, ec_max_retries=0),
    "R7_r1": dict(BEST, ec_explore_rounds=7, ec_max_retries=1),
    "R8_r1": dict(BEST, ec_explore_rounds=8, ec_max_retries=1),
    "R9_r0": dict(BEST, ec_explore_rounds=9, ec_max_retries=0),
}
ROOT = Path(__file__).resolve().parent.parent / "RESULTS"
_CACHE = {}


def _frames(snr):
    if snr not in _CACHE:
        pts = load_points(ROOT)
        pt = pts[(ASCED_TAG, snr)]
        a = pt["arrays"]
        H = build_asced_spec().H
        err = a["is_error"].astype(bool)
        valid = is_codeword(H, a["codeword_decoded"])
        nocw = err & ~valid
        _CACHE[snr] = dict(llr=a["llr"][nocw], sent=a["codeword_sent"][nocw], n_valid_wrong=int((err & valid).sum()),
                           n_err=int(err.sum()), trials=pt["trials"], L_c=pt["headers"][0]["L_c"])
    return _CACHE[snr]


def work(job):
    name, snr, seed = job
    f = _frames(snr)
    spec = build_ec_spec(oracle_trace=False, ec_override=SETTINGS[name])
    cand = spec.meta["candidate_rows"]
    llr_b, sent_b = map_frames(ASCED_TAG, EC_TAG, f["llr"], f["sent"], cand, np.random.default_rng(seed))
    cfg = spec.make_config()
    t, ok = [], []
    for i in range(llr_b.shape[0]):
        t0 = time.perf_counter()
        dec, _, _ = ccl.decode_batch(cfg, llr_b[i:i + 1], num_threads=1, L_c=f["L_c"])
        t.append(time.perf_counter() - t0)
        ok.append(bool(np.all(dec[0] == sent_b[i])))
    return dict(setting=name, snr=snr, seed=seed, n_nocw=int(llr_b.shape[0]), ec_fail=int(len(ok) - sum(ok)),
                fallback_fail=int(len(ok) - sum(ok) + f["n_valid_wrong"]), times=t,
                n_err=f["n_err"], trials=f["trials"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--procs", type=int, default=16)
    ap.add_argument("--out", default=str(ROOT / "fallback_cap_replay.json"))
    ap.add_argument("--only", nargs="*", default=None, help="subset of SETTINGS names")
    args = ap.parse_args()
    names = args.only or list(SETTINGS)
    jobs = [(n, s, seed) for n in names for s in (4.0, 4.5) for seed in range(args.seeds)]
    with ProcessPoolExecutor(args.procs) as ex:
        res = list(ex.map(work, jobs))
    json.dump(res, open(args.out, "w"))
    print(f"{'setting':14s} {'snr':>4s} {'fallback fails (mean [min-max])':>32s} {'FER est':>9s} "
          f"{'EC ms/frame mean':>16s} {'p99':>7s} {'max':>7s}")
    for n in names:
        for s in (4.0, 4.5):
            rs = [r for r in res if r["setting"] == n and r["snr"] == s]
            ff = [r["fallback_fail"] for r in rs]
            t = np.concatenate([r["times"] for r in rs]) * 1e3
            fer = np.mean(ff) / rs[0]["trials"]
            print(f"{n:14s} {s:4.1f} {np.mean(ff):10.1f} [{min(ff)}-{max(ff)}] of {rs[0]['n_err']:<4d}"
                  f"          {fer:9.2e} {t.mean():16.1f} {np.percentile(t, 99):7.0f} {t.max():7.0f}")


if __name__ == "__main__":
    main()
