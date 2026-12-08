# pylint: disable=invalid-name
"""Per-frame split / effort / latency distributions of the headline ISIT beam (RESULTS/split_stats/).

Headline decoder (S1 = bethe_msg + 2 pm_ch at every prune, W 64, W0 128 uncapped (B = 256), after_chunk, max_unsat,
5 it/round, T 1000, esD5K5): 5G = sweeps/bacross_common.beam_config (identical to RESULTS/beam_cap rows 0009-0012),
CCSDS = sweeps/ccsdsS1fu_dump.make_row(pcm, 128, snr, "S1") + ccsdsS1_task_runner.row_config (identical to
RESULTS/beam_cap rows 0031-0039). Lib channel-code-lib2 feature/beam-cap @2961076 (.venv-cap).
decode_batch(return_info=True) per frame: effort, latency, split_vn_types (# split operations), peak_active_paths.
Stored as exact histograms (np.bincount) over all frames and over split frames (split = >= 1 split operation).
Fresh frames (seed 20261208).  .venv-cap/bin/python sweeps/splitstats_run.py --code H --out RESULTS/split_stats/raw/H.npz
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

PLAN = {
    "H": [(3.0, 1_000_000), (3.5, 2_000_000), (4.0, 5_000_000), (4.5, 20_000_000)],
    "CCSDS128": [(3.0, 500_000), (3.5, 1_000_000), (4.0, 3_000_000), (4.5, 10_000_000), (5.0, 20_000_000)],
    "CCSDS256": [(2.5, 200_000), (3.0, 500_000), (3.5, 2_000_000), (4.0, 10_000_000)],
}


def setup(code_name, snr):
    if code_name == "H":
        import bacross_common as bc
        code, cfg, row = bc.beam_config(snr)
        Gf = bc.generator(code)
        punct = np.asarray(code["puncturing"])

        def gen(num, rng):
            cw, llr, L_c = bc.channel_frames(Gf, punct, snr, num, rng)
            return cw, llr, L_c
        return cfg, row, gen, bc.ccl
    import ccsdsS1fu_dump as fu
    row = fu.make_row(code_name, 128, snr, "S1")
    code, cfg, _, _ = fu.cr.row_config(row)
    G = np.asarray(code["G"], dtype=np.int64)
    k, n = G.shape
    Gf = G.astype(np.float32)

    def gen(num, rng):
        cw = (np.rint(rng.integers(0, 2, (num, k)).astype(np.float32) @ Gf).astype(np.int64) % 2).astype(np.uint8)
        sigma = np.sqrt(1.0 / (2.0 * (k / n) * 10 ** (snr / 10)))
        L_c = 2.0 / sigma ** 2
        llr = ((1.0 - 2.0 * cw) + sigma * rng.standard_normal(cw.shape)) * L_c
        return cw, llr, L_c
    return cfg, row, gen, fu.ccl


def addhist(h, x):
    b = np.bincount(x)
    if len(b) > len(h):
        h = np.concatenate([h, np.zeros(len(b) - len(h), np.int64)])
    h[:len(b)] += b
    return h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", required=True, choices=list(PLAN))
    ap.add_argument("--batch", type=int, default=200_000)
    ap.add_argument("--seed", type=int, default=20261208)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    threads = int(os.environ.get("SLURM_CPUS_PER_TASK", 16))
    res = {}
    for snr, nfr in PLAN[a.code]:
        nfr = int(nfr * a.scale)
        cfg, row, gen, ccl = setup(a.code, snr)
        cfg.oracle_trace = False
        H = {k: np.zeros(1, np.int64) for k in ("eff_all", "lat_all", "ns_all", "eff_s", "lat_s", "ns_s", "peak_s",
                                                 "eff_err", "lat_err", "ns_err")}
        tally = dict(frames=0, split=0, errors=0, no_cw=0)
        t0 = time.time()
        b = 0
        while tally["frames"] < nfr:
            nb = min(a.batch, nfr - tally["frames"])
            rng = np.random.default_rng([a.seed, int(round(snr * 1000)), b])
            cw, llr, L_c = gen(nb, rng)
            dec, conv, _, info = ccl.decode_batch(cfg, llr, num_threads=threads, L_c=L_c, return_info=True)
            eff = np.asarray(info["effort"], np.int64)
            lat = np.asarray(info["latency"], np.int64)
            ns = np.asarray(info["split_vn_types"], np.int64).sum(axis=1)
            pk = np.asarray(info["peak_active_paths"], np.int64)
            err = (dec != cw).any(axis=1)
            s = ns > 0
            H["eff_all"] = addhist(H["eff_all"], eff); H["lat_all"] = addhist(H["lat_all"], lat)
            H["ns_all"] = addhist(H["ns_all"], ns)
            H["eff_s"] = addhist(H["eff_s"], eff[s]); H["lat_s"] = addhist(H["lat_s"], lat[s])
            H["ns_s"] = addhist(H["ns_s"], ns[s]); H["peak_s"] = addhist(H["peak_s"], pk[s])
            H["eff_err"] = addhist(H["eff_err"], eff[err]); H["lat_err"] = addhist(H["lat_err"], lat[err])
            H["ns_err"] = addhist(H["ns_err"], ns[err])
            tally["frames"] += nb; tally["split"] += int(s.sum()); tally["errors"] += int(err.sum())
            tally["no_cw"] += int((~conv).sum())
            b += 1
            print(f"[{time.time() - t0:.0f}s] {a.code} {snr} dB frames {tally['frames']} split {tally['split']} "
                  f"err {tally['errors']}", flush=True)
        tally["wall_seconds"] = time.time() - t0
        res[str(snr)] = dict(tally=tally, row=row, hist={k: v.tolist() for k, v in H.items()})
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    info = dict(code=a.code, seed=a.seed, lib="channel-code-lib2 feature/beam-cap @2961076 (.venv-cap)",
                slurm_job=os.environ.get("SLURM_JOB_ID"), host=os.uname().nodename)
    Path(a.out).write_text(json.dumps(dict(info=info, points=res)))


if __name__ == "__main__":
    main()
