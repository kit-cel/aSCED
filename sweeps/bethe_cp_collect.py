# pylint: disable=invalid-name
"""Collect sweeps/bethe_cp_fer.py: per SNR and variant FE / FER / mean BP effort, and paired comparisons
(discordant error frames, frames with different effort) for cp vs cur at equal alpha and alpha 1 vs 2.
Writes RESULTS/bethe_cp/summary.json.  NOT `uv run`."""
import glob
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

OUT = Path("RESULTS/bethe_cp")


def main():
    parts = defaultdict(list)
    for js in glob.glob(str(OUT / "raw/snr*/*.json")):
        j = json.load(open(js))
        parts[(j["snr"], j["variant"])].append((j["batches"][0], js[:-5] + ".npz", j))
    data, res = {}, dict(points={}, pairs={})
    for (snr, v), ps in sorted(parts.items()):
        ps.sort()
        err = np.concatenate([np.load(p[1])["err"] for p in ps])
        eff = np.concatenate([np.load(p[1])["eff"] for p in ps]).astype(np.int64)
        data[(snr, v)] = (err, eff)
        res["points"][f"{snr}_{v}"] = dict(snr=snr, variant=v, frames=int(len(err)), fe=int(err.sum()),
                                           fer=float(err.mean()), effort=float(eff.mean()),
                                           shards=[p[0] for p in ps], seconds=sum(p[2]["seconds"] for p in ps))
    for snr in sorted({k[0] for k in data}):
        for a, b in (("cur_a1", "cp_a1"), ("cur_a2", "cp_a2"), ("cur_a2", "cur_a1"), ("cp_a2", "cp_a1")):
            if (snr, a) not in data or (snr, b) not in data:
                continue
            (ea, fa), (eb, fb) = data[(snr, a)], data[(snr, b)]
            assert len(ea) == len(eb)
            res["pairs"][f"{snr}_{a}_vs_{b}"] = dict(
                fe=[int(ea.sum()), int(eb.sum())], only_first_wrong=int((ea & ~eb).sum()),
                only_second_wrong=int((~ea & eb).sum()), effort_diff_frames=int((fa != fb).sum()),
                effort_ratio=float(fb.mean() / fa.mean()))
    json.dump(res, open(OUT / "summary.json", "w"), indent=1)
    for k, v in res["points"].items():
        print(k, v["frames"], v["fe"], f"{v['fer']:.3e}", f"{v['effort']:.3f}")
    for k, v in res["pairs"].items():
        print(k, v)


if __name__ == "__main__":
    main()
