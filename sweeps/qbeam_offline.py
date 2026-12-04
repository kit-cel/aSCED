# pylint: disable=invalid-name
"""Offline evaluation of the Ye-Wecker-Delfosse beam score (arXiv:2512.07057, Sec. II / Alg. 3) as a prune score,
with EXACTLY the protocol of sweeps/prunescore_analyze.py (Groups / evaluate / evaluate_actual imported from it):
first-prune events per fpw F and bw, loss = consistent path not in the kept top-bw (random tie-break expectation),
within-stage AUC; --all-stages dumps: first vs later prunes of the real bw64 fpw64 run.

Scores (lower = better, as in prunescore_analyze):
  unsat_checks   #unsat * 1e6 + channel discrepancy (baseline)
  S1             bethe_msg + 2 pm_ch
  S2             clogit_3 with the deployed (full-data) weights of RESULTS/prune_scores/offline_pooled.json
  mean_abs       -mean |LLR_total| over unclamped VNs, last iteration of the chunk
  sum_abs        -(n - n_clamps) * mean_abs = -sum |LLR_total| over unclamped VNs (paper form, last iteration only)
  qbeam          -(sum_unclamped |sum_t LLR_total(t)|) / iters over the chunk (paper's exact score; new dumps only)
Only the needed columns are read (the rows.npy of the npz is streamed in chunks).
  .venv-qb/bin/python sweeps/qbeam_offline.py --dumps RESULTS/prune_scores/dump_*.npz --out RESULTS/prune_qbeam/offline_old.json
NOT `uv run`.
"""
import argparse
import json
import sys
import time
import zipfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prunescore_analyze as pa  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
N_VN = 154  # plain H 88 x 154 (5G BG2 Zc 11), incl. punctured VNs (mean_abs counts every unclamped VN)
NEED = ("gframe", "stage", "n_cand", "consistent", "oracle_found", "prunes", "first_prune", "depth", "unsat", "disc",
        "pm_ch", "bethe_msg", "unsat_min", "n_clamps", "mean_abs", "qbeam")


def load_cols(path, chunk_rows=1_000_000):
    zf = zipfile.ZipFile(path)
    meta = json.loads(str(np.load(path)["meta"]))
    cols = meta["columns"]
    want = [c for c in NEED if c in cols]
    idx = [cols.index(c) for c in want]
    with zf.open("rows.npy") as f:
        ver = np.lib.format.read_magic(f)
        shape, fortran, dt = (np.lib.format.read_array_header_1_0(f) if ver == (1, 0)
                              else np.lib.format.read_array_header_2_0(f))
        assert not fortran
        nr, nc = shape
        out = np.empty((nr, len(idx)), np.float32)
        r = 0
        while r < nr:
            k = min(chunk_rows, nr - r)
            buf = np.frombuffer(f.read(k * nc * dt.itemsize), dtype=dt).reshape(k, nc)
            out[r:r + k] = buf[:, idx]
            r += k
    return out, {c: i for i, c in enumerate(want)}, meta


def scores(g, w2):
    c = g.col
    s = {"unsat_checks": c("unsat") * 1e6 + c("disc"),
         "S1": c("bethe_msg") + 2 * c("pm_ch"),
         "S2": sum(v * c(k) for k, v in w2.items()),
         "mean_abs": -c("mean_abs"),
         "sum_abs": -(N_VN - c("n_clamps")) * c("mean_abs")}
    if "qbeam" in g.C:
        s["qbeam"] = c("qbeam")
    return s


def clamp_stats(g, ev_idx):
    """per first-prune event group: does the number of clamped VNs (lineage depth) differ between candidates?"""
    nc = g.col("n_clamps")
    mn = np.minimum.reduceat(nc, g.start)
    mx = np.maximum.reduceat(nc, g.start)
    d = (mx - mn)[ev_idx]
    return dict(events=int(len(ev_idx)), frac_differs=float((d > 0).mean()) if len(d) else float("nan"),
                mean_range=float(d.mean()) if len(d) else float("nan"), max_range=float(d.max()) if len(d) else 0.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dumps", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    w2 = json.load(open(ROOT / "RESULTS/prune_scores/offline_pooled.json"))["clogit_weights"]["clogit_3"]
    allres = {}
    for path in a.dumps:
        t0 = time.time()
        R, C, meta = load_cols(path)
        g = pa.Groups(R, C).compact()  # valid groups only, as the published (pooled) analysis
        del R
        sc = scores(g, w2)
        print(f"{path}: rows={len(g.R)} groups={g.G} frames={meta['frames']} valid={int(g.valid.sum())} "
              f"[{time.time() - t0:.0f}s]", flush=True)
        d = dict(meta={k: v for k, v in meta.items() if k != "columns"})
        if meta.get("all_stages"):
            d["scores"] = pa.evaluate_actual(g, sc, meta["frames"], meta["bw"])
            first = g.prunes_full & g.first_flag & g.valid
            later = g.prunes_full & ~g.first_flag & g.valid
            d["clamp_stats"] = dict(first=clamp_stats(g, np.flatnonzero(first)), later=clamp_stats(g, np.flatnonzero(later)))
            for n, r in d["scores"].items():
                print(f"  {n:14s} first {r['first']['lost']:.1f}/{r['first']['events']}  later "
                      f"{r['later']['lost']:.1f}/{r['later']['events']}", flush=True)
        else:
            d["scores"] = pa.evaluate(g, sc, meta["frames"])
            d["clamp_stats"] = {}
            for F in (16, 64, 128, 1024):
                idx = np.flatnonzero(g.ev[F])
                d["clamp_stats"][f"F{F}"] = clamp_stats(g, idx[g.valid[idx]])
            for n, r in d["scores"].items():
                print(f"  {n:14s} " + " ".join(f"{k}:{r[k]['lost']:.1f}/{r[k]['events']}({r[k]['auc']:.3f})" for k in (
                    "F16_bw16", "F64_bw16", "F64_bw64", "F128_bw64", "F256_bw64", "F1024_bw64") if k in r), flush=True)
        print("  clamp_stats", d["clamp_stats"], flush=True)
        allres[Path(path).stem] = d
        del g
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    json.dump(allres, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
