# pylint: disable=invalid-name
"""Collect P1 of the transfer study: verify pairing and tabulate replayed FER / BP effort.

Pairing: every variant of a (code, snr) must carry the same frame count and the same per-batch sha1 list
(frame id = (search, batch, index)); otherwise the point is flagged and excluded.  Writes
RESULTS/isit_transfer/p1/summary.json with, per (code, snr, variant), FE and mean BP effort on the beta x T grid
(beta 0..8 step 0.25, T 25..155 step 5 -- exact replays) plus the dump-run diagnostics.  NOT `uv run`.
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

import isit_transfer_common as itc  # noqa: F401  (chdir to repo root via the runner chain)
import isit_transfer_dump as dm

OUT = Path("RESULTS/isit_transfer/p1")
BETAS = tuple(np.round(np.arange(0, 8.0001, 0.25), 2))
TS = tuple(range(25, 156, 5))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT))
    out = Path(ap.parse_args().out)
    pts = defaultdict(dict)
    for js in sorted(out.glob("raw/*/snr*/*.json")):
        r = json.load(open(js))
        pts[(r["code"], r["snr"])][r["variant"]] = (r, js.with_suffix(".npz"))
    summary = dict(points=[], provenance=itc.provenance())
    for (code, snr), vs in sorted(pts.items()):
        ref = vs.get("a2_s0.75", next(iter(vs.values())))[0]
        paired = all(r["frames"] == ref["frames"] and r["batch_sha1"] == ref["batch_sha1"] for r, _ in vs.values())
        pt = dict(code=code, snr=snr, frames=ref["frames"], paired=paired, n_variants=len(vs), variants={})
        for tag, (r, npz) in sorted(vs.items()):
            R = dm.Replayer(dict(np.load(npz)))
            grid = {f"T{T}": {f"{b:g}": (lambda g: [g["fe"], g["effort_sum"] / g["frames"]])(R.aggregate(b, T))
                              for b in BETAS} for T in TS}
            pt["variants"][tag] = dict(params=r["params"], diagnostics=r["diagnostics_dump_run"],
                                       transfer_point=r["at_beta5_T155"], grid_fe_effort=grid,
                                       lib_head=r["provenance"]["lib_head"], so_md5=r["provenance"]["so_md5"])
        summary["points"].append(pt)
        print(code, snr, "paired" if paired else "PAIRING MISMATCH", len(vs), "variants", flush=True)
    json.dump(summary, open(out / "summary.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
