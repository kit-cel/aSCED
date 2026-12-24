# pylint: disable=invalid-name
"""Journal Z1: post-split stop threshold beta (and K <= 5) on ZC6 (78,60) by EXACT replay of the P1 / validation
beta=0/T=155 dumps of the transfer config a2_s0.75 (alpha 2, NMSA 0.75, B 256, T 155, TC 64).  No new decoding.

The dumps (sweeps/isit_transfer_dump.py) store every freeze / round event up to the dump's own stop
(first freeze + 5 rounds, 64 distinct words or T 155), so the output and BP effort are determined for every
beta >= 0, every K <= 5 and every TC <= 64 (P0-validated rule; K < 5 and TC < 64 only shorten S further):
  S = min(first round with a freeze D <= beta L_c, first-freeze round + K, first round with >= TC distinct words,
          T / I, last dump round);  output = first minimum-D freeze in rounds <= S.
Streams: search (P1, batches as in P1/P1b) and valid (disjoint frames, same batch counts) -> select on search,
report on valid.  Paired vs the transfer point (beta 5, K 5): b = transfer wrong & variant right, c = reverse.
Effort = BP effort only (scoring excluded, not replayable; the dump-run upper bound is unchanged).
Writes RESULTS/jext_zc6/z1_beta_replay.json (+ printed table).
  .venv-isit/bin/python sweeps/jext_zc6_beta_replay.py
NOT `uv run`.
"""
import json
import sys
from pathlib import Path

import numpy as np

SWEEPS = Path(__file__).resolve().parent
sys.path.insert(0, str(SWEEPS))
import isit_transfer_dump as dm  # noqa: E402  (pure numpy; no decoder call)

SNRS = (4.875, 5.125, 5.375, 5.625, 5.875, 6.125, 6.375, 6.625)
STREAMS = {"search": "RESULTS/isit_transfer/p1", "valid": "RESULTS/isit_transfer/val"}
BETAS = (0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 5.0)
KS = (0, 1, 2, 3, 4, 5)
TCS = (2, 4, 8, 64)
VARIANT = "a2_s0.75"
T = 155


class ReplayerK(dm.Replayer):
    def frame_level_k(self, beta, K, tc=dm.TC_DISTINCT):
        assert 0 <= K <= dm.K_EXTRA and 1 <= tc <= dm.TC_DISTINCT
        big = 10 ** 6
        acc = np.where(self.minD <= beta * self.L_c, self.cols, big).min(1)
        fd = self.first_distinct if tc == dm.TC_DISTINCT else np.where(self.nd >= tc, self.cols, big).min(1)
        S = np.minimum.reduce([self.last, self.first_freeze + K, acc, fd, np.full_like(self.last, T // dm.ITERS)])
        masked = np.where(self.cols <= S[:, None], self.minD, np.inf)
        j = masked.argmin(1)
        rows = np.arange(len(S))
        ok = np.isfinite(masked[rows, j]) & self.minok[rows, j]
        eff = self.cum[rows, S]
        ok = np.where(self.has_re, ok, self.base_ok)
        eff = np.where(self.has_re, eff, self.base_eff)
        return ok, eff


def paired(ok_ref, ok_v):
    b = int((~ok_ref & ok_v).sum())
    c = int((ok_ref & ~ok_v).sum())
    z = (c - b) / np.sqrt(b + c) if b + c else 0.0
    return b, c, float(z)


def main():
    out = []
    for stream, root in STREAMS.items():
        for snr in SNRS:
            p = Path(root) / "raw/ZC6_78_60" / f"snr{snr:g}" / f"{VARIANT}.npz"
            d = dict(np.load(p))
            R = ReplayerK(d)
            ok0, eff0 = R.frame_level(5.0, T)
            okr, effr = R.frame_level_k(5.0, 5)
            assert np.array_equal(ok0, okr) and np.array_equal(eff0, effr)
            ref = json.load(open(p.with_suffix(".json")))["at_beta5_T155"]
            fe0, es0 = int((~ok0).sum()), int(eff0.sum()) + R.root_eff_sum
            assert fe0 == ref["fe"] and es0 == ref["effort_sum"], (fe0, es0, ref)
            rows = []
            for tc in TCS:
                for K in KS:
                    for beta in BETAS:
                        if tc != 64 and K != 5:
                            continue
                        ok, eff = R.frame_level_k(beta, K, tc)
                        fe, es = int((~ok).sum()), int(eff.sum()) + R.root_eff_sum
                        b, c, z = paired(ok0, ok)
                        rows.append(dict(beta=beta, K=K, tc=tc, fe=fe, fer=fe / R.N, effort=es / R.N,
                                         fer_ratio=fe / fe0, effort_ratio=es / es0, b=b, c=c, z=z))
            out.append(dict(stream=stream, snr=snr, frames=R.N, L_c=R.L_c, fe_transfer=fe0,
                            effort_transfer=es0 / R.N, rows=rows))
            print(f"{stream:6s} {snr:5.3f} dB  N {R.N:8d}  transfer FE {fe0:4d} eff {es0 / R.N:.3f}")
            for r in rows:
                if r["K"] == 5 and r["tc"] == 64 and r["beta"] in (0.0, 0.5, 1.0, 1.5, 2.0):
                    print(f"     beta {r['beta']:4g}: FE {r['fe']:4d} ({r['fer_ratio']:.3f}x)  "
                          f"effort {r['effort_ratio']:.3f}x  b/c {r['b']}/{r['c']}")
    o = Path("RESULTS/jext_zc6")
    o.mkdir(parents=True, exist_ok=True)
    json.dump(dict(points=out, variant=VARIANT, T=T, note=__doc__.split("\n")[0]), open(o / "z1_beta_replay.json", "w"),
              indent=1)


if __name__ == "__main__":
    main()
