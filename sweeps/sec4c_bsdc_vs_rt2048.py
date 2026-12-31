# pylint: disable=invalid-name
"""Paired TEST comparison of Task 2 (BSD-1024 + completion, B1024_B10_s0_u16) with Task 1 (retuned BSD-2048,
W 64 `bsd2048rt`, and the W-study pick W 1024 `bsd2048rtW`) on CCSDS (128,64).

Frames: every TEST batch that both studies decoded (same role `test` stream, same batch index; llr_sha1 and n_frames
asserted equal per batch). Per-frame errors from the compact per-batch npz (`err_idx`):
  Task 2: RESULTS/sec4c_bsdc/test/raw/B1024_B10_s0_u16/snr*/shard*/b*.npz
  Task 1: RESULTS/sec4c_rt2048/test/raw/{paired,ext,pairedW,extW,moreW}/snr*/shard*/b*.npz  (raw not committed)
Output: RESULTS/sec4c_bsdc/vs_rt2048.json. Exact McNemar per SNR; horizontal gain = Eb/N0(Task 1) - Eb/N0(BSD-1024 +
completion) at FER 1e-2 / 1e-3 / 1e-4 (log10-FER linear in dB), 95 % CI from a paired multinomial bootstrap of the
4 cells per SNR (20000 draws, seed 20261231). > 0 means BSD-1024 + completion is better.
  .venv-isit/bin/python sweeps/sec4c_bsdc_vs_rt2048.py      (NOT `uv run`)
"""
import glob
import json
import re
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

ROOT = Path(__file__).resolve().parents[1]
SNRS = [2.0, 2.5, 3.0, 3.5, 4.0]
TARGETS = [1e-2, 1e-3, 1e-4]
BSDC = "B1024_B10_s0_u16"


def bmap(pattern, dec=None):
    d = {}
    for p in glob.glob(str(pattern)):
        if dec is not None and f"{dec}__fe" not in np.load(p).files:
            continue
        b = int(re.search(r"/b(\d+)\.npz$", p).group(1))
        assert b not in d, (p, d.get(b))
        d[b] = p
    return d


def errs(p, dec=None):
    z = np.load(p)
    pre = f"{dec}__" if dec else ""
    e = set(z[pre + "err_idx"].tolist())
    assert len(e) == int(z[pre + "fe"].sum()), p
    return int(z["n_frames"]), str(z["llr_sha1"]), e


def task1(dec, snr):
    d = {}
    for g in ("paired", "ext", "pairedW", "extW", "moreW"):
        for b, p in bmap(ROOT / f"RESULTS/sec4c_rt2048/test/raw/{g}/snr{snr:g}/shard*/b*.npz", dec).items():
            assert b not in d
            d[b] = p
    return d


def cross(x, f, t):
    lf, lt = np.log10(f), np.log10(t)
    for i in range(len(x) - 1):
        if (lf[i] - lt) * (lf[i + 1] - lt) <= 0 and lf[i] != lf[i + 1]:
            return x[i] + (lt - lf[i]) / (lf[i + 1] - lf[i]) * (x[i + 1] - x[i])
    return float("nan")


def main():
    rng = np.random.default_rng(20261231)
    out = {"bsdc": BSDC, "sources": {"task2": f"RESULTS/sec4c_bsdc/test/raw/{BSDC}", "task1": "RESULTS/sec4c_rt2048/test/raw"},
           "comparisons": {}}
    for other in ("bsd2048rt", "bsd2048rtW"):
        rows, C = [], []
        for snr in SNRS:
            A = bmap(ROOT / f"RESULTS/sec4c_bsdc/test/raw/{BSDC}/snr{snr:g}/shard*/b*.npz")
            B = task1(other, snr)
            common = sorted(set(A) & set(B))
            n = a = b = both = 0
            for bb in common:
                na, sa, ea = errs(A[bb])
                nb, sb, eb = errs(B[bb], other)
                assert na == nb and sa == sb, (snr, bb)
                n += na
                a += len(ea - eb)
                b += len(eb - ea)
                both += len(ea & eb)
            p = binomtest(a, a + b).pvalue if a + b else 1.0
            C.append((n, a, b, both))
            rows.append({"ebn0": snr, "batches": len(common), "frames": n, "fe_bsdc": a + both, f"fe_{other}": b + both,
                         "only_bsdc": a, f"only_{other}": b, "both": both, "fer_ratio_bsdc_over_other": (a + both) / (b + both),
                         "mcnemar_p": p})
            print(rows[-1])
        C = np.array(C, float)
        n = C[:, 0]
        gains = {}
        for t in TARGETS:
            g = cross(SNRS, (C[:, 2] + C[:, 3]) / n, t) - cross(SNRS, (C[:, 1] + C[:, 3]) / n, t)
            bs = []
            for _ in range(20000):
                s = np.array([rng.multinomial(int(c[0]), [c[1] / c[0], c[2] / c[0], c[3] / c[0],
                                                          1 - (c[1] + c[2] + c[3]) / c[0]]) for c in C])
                bs.append(cross(SNRS, (s[:, 1] + s[:, 2]) / n, t) - cross(SNRS, (s[:, 0] + s[:, 2]) / n, t))
            lo, hi = np.nanpercentile(np.array(bs), [2.5, 97.5])
            gains[f"{t:.0e}"] = {"gain_db": round(float(g), 4), "ci95": [round(float(lo), 4), round(float(hi), 4)]}
            print(other, t, gains[f"{t:.0e}"])
        out["comparisons"][other] = {"per_snr": rows, "gain_bsdc_vs_other": gains}
    with open(ROOT / "RESULTS/sec4c_bsdc/vs_rt2048.json", "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
