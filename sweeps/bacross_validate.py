# pylint: disable=invalid-name
"""Checks for the beam <-> aSCED-48 cross-test, on the frames dumped by the earlier EC <-> aSCED-48 cross-test
(RESULTS/cross_test/collect/*asced48_tc6*: every aSCED-48 failure + a uniform success sample, 4.0 / 4.5 dB,
Simulation_Env with lib feature/split-score-policy-interfaces):
  1. aSCED-48 as built by sweeps/bacross_common.asced_config in .venv-qb reproduces the dumped aSCED-48 outputs
     bit for bit (same decoder in this lib).
  2. the headline beam replays those frames: an independent (paired-by-construction) estimate of the fraction of
     aSCED-48 failures the beam decodes, and of beam failures on aSCED-48 successes.
Writes RESULTS/beam_asced_cross/validate.json.
  .venv-qb/bin/python sweeps/bacross_validate.py --num-threads 32
"""
import argparse
import json
import os
from collections import defaultdict
from pathlib import Path

import numpy as np

import bacross_common as bc  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 8)))
a = ap.parse_args()

pts = defaultdict(list)
for rj in sorted(Path("RESULTS/cross_test/collect").glob("*asced48_tc6*/result.json")):
    r = json.load(open(rj))
    (dj,) = sorted((rj.parent / "frames").glob("frame_dump_snr*.json"))
    h, arr = bc.ccl.load_frame_dump(dj)
    pts[float(r["snr"])].append((r, h, arr))

out = {}
for snr, items in sorted(pts.items()):
    code, bcfg, _ = bc.beam_config(snr)
    acfg, _ = bc.asced_config(code)
    llr = np.concatenate([x["llr"] for _, _, x in items])
    cw = np.concatenate([x["codeword_sent"] for _, _, x in items])
    dec = np.concatenate([x["codeword_decoded"] for _, _, x in items])
    err = np.concatenate([x["is_error"] for _, _, x in items]).astype(bool)
    L_c = items[0][1]["L_c"]
    da, _, _ = bc.ccl.decode_batch(acfg, llr, num_threads=a.num_threads, L_c=L_c)
    same = np.all(da == dec, axis=1)
    db, _, oc, info = bc.ccl.decode_batch(bcfg, llr, num_threads=a.num_threads, L_c=L_c, oracle_codewords=cw,
                                          return_info=True)
    b_ok = np.all(db == cw, axis=1)
    b_valid = bc.is_codeword(code["H"], db)
    ct, cb = bc.correlation(cw, llr), bc.correlation(db, llr)
    r = dict(frames=int(len(err)), asced_errors=int(err.sum()), asced_trials=int(sum(x["trials"] for x, _, _ in items)),
             asced_replay_identical=int(same.sum()),
             beam_correct_on_asced_failures=int((err & b_ok).sum()),
             beam_wrong_on_asced_failures=int((err & ~b_ok).sum()),
             beam_ml_on_asced_failures=int((err & ~b_ok & b_valid & (cb >= ct)).sum()),
             asced_successes_sampled=int((~err).sum()), beam_wrong_on_asced_success_sample=int((~err & ~b_ok).sum()))
    out[f"{snr:g}"] = r
    print(snr, r, flush=True)
Path("RESULTS/beam_asced_cross").mkdir(parents=True, exist_ok=True)
json.dump(out, open("RESULTS/beam_asced_cross/validate.json", "w"), indent=2)
