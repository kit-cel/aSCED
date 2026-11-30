# pylint: disable=invalid-name
"""Summarizes sweeps/ir_prior_replay.py outputs (.npz/.json prefixes given on the command line).

Per (mode, snr, variant): failures mean / min / max over seeds, the number of
frames whose outcome is not constant over the seeds ("unstable"), the mean
pairwise outcome flips between two seeds, and (paired, same seed) frames
fixed / broken relative to "base".

  .venv-ir/bin/python sweeps/summarize_ir_prior_replay.py RESULTS/ir_prior_replay/fallback_grid [...]
"""
import sys
from collections import defaultdict

import numpy as np


def load(prefixes):
    runs = defaultdict(dict)  # (mode, snr, variant) -> seed -> ok
    for p in prefixes:
        z = np.load(p + ".npz")
        for k in z.files:
            mode, snr, var, seed = k.split("|")
            runs[(mode, float(snr), var)][seed] = z[k]
    return runs


def main():
    runs = load(sys.argv[1:])
    keys = sorted(runs, key=lambda k: (k[0], k[1], k[2] != "base", k[2]))
    hdr = f"{'mode':8s} {'snr':>4s} {'variant':>12s} {'n':>3s} {'fail mean':>9s} {'min':>4s} {'max':>4s} " \
          f"{'unstable':>8s} {'pairflip':>8s} {'fixed':>6s} {'broken':>6s}"
    print(hdr)
    for key in keys:
        mode, snr, var = key
        seeds = sorted(runs[key])
        oks = np.array([runs[key][s] for s in seeds])
        fails = (~oks).sum(axis=1)
        unstable = int((oks.any(axis=0) & ~oks.all(axis=0)).sum())
        pf = [int((oks[i] != oks[j]).sum()) for i in range(len(seeds)) for j in range(i + 1, len(seeds))]
        base = runs.get((mode, snr, "base"), {})
        common = [s for s in seeds if s in base]
        fixed = broken = float("nan")
        if var != "base" and common:
            fixed = np.mean([(~base[s] & runs[key][s]).sum() for s in common])
            broken = np.mean([(base[s] & ~runs[key][s]).sum() for s in common])
        print(f"{mode:8s} {snr:4.1f} {var:>12s} {len(seeds):3d} {fails.mean():9.1f} {fails.min():4d} {fails.max():4d} "
              f"{unstable:8d} {np.mean(pf) if pf else float('nan'):8.1f} {fixed:6.1f} {broken:6.1f}")


if __name__ == "__main__":
    main()
