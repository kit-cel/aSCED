# pylint: disable=invalid-name
"""Manifest of the Z_c = 6 beam-width sweep (TCOM Fig. 5 scatter: required Eb/N0 at FER 1e-3 vs # paths):
sweeps/isit_zc6_manifest.csv, runner sweeps/isit_zc6_task_runner.py (= sweeps/isit_task_runner.py + the TCOM Z_c = 6
code construction), lib channel-code-lib2 feature/isit-ablation @38c9c66, .venv-isit, -> RESULTS/isit_zc6/raw.

Every row = the ISIT headline beam row (sweeps/isit_abl_manifest.csv v00_headline: S1 = linear {bethe_msg 1, pm_ch 2}
at every prune (weights from Z_c 11, not refitted), prune after the chunk, split max_unsat on all VNs (state VNs
included), I = 5, root gate 5 (beam_initial_iters 0), tc64 distinct, K 5, clamp 30, T = 155, NMSA 0.75 flooding)
with: pcm ZC6_n<n>, snr, beam_width W / first_prune_width W0 (peak concurrent decoders B = 2 W0, D2 convention),
accept_max_discrepancy = 5 L_c with L_c = 4 R Eb/N0 (R = 60 / n; = the lib's 2 / sigma^2), seed per (n, snr)
shared by all widths (paired noise): seed = 6000000 * 10 + n * 10000 + round(100 * EbN0) (fresh).
    python3 sweeps/generate_isit_zc6_manifest.py
"""
import csv
from pathlib import Path

SW = Path(__file__).resolve().parent
src = list(csv.DictReader(open(SW / "isit_abl_manifest.csv")))
HEAD = next(r for r in src if r["variant"] == "v00_headline" and r["snr"] == "3.0")
FIELDS = list(src[0].keys())
K = 60
WIDTHS = {32: (16, 16), 64: (32, 32), 128: (64, 64), 256: (64, 128), 512: (128, 256), 1024: (256, 512)}
def _g(lo, hi, step=0.125):
    return [round(lo + i * step, 3) for i in range(int(round((hi - lo) / step)) + 1)]


# SNR grid per (n, B) in dB (Eb/N0), 0.125 dB steps, chosen from the smoke / probe runs (2026-12-11, few FE, 6-32
# threads, scratchpad only): n78 B32 = B256 FER 8.2e-4 at 5.25 dB, B256 2.0e-3 at 5.0 dB; n180 B32 7.7e-4 at 2.75,
# 3.4e-4 at 3.0, B256 2.9e-4 at 2.75; n276 B32 8.1e-4 at 2.5 dB. Each grid spans >= 0.25 dB on both sides of the
# estimated crossing SNR_C below.
SNR_C = {78: {B: 5.2 for B in WIDTHS},
         180: {32: 2.67, 64: 2.6, 128: 2.55, 256: 2.5, 512: 2.45, 1024: 2.4},
         276: {32: 2.47, 64: 2.4, 128: 2.35, 256: 2.3, 512: 2.25, 1024: 2.2}}
GRID = {}
for B in WIDTHS:
    GRID[(78, B)] = _g(4.875, 5.375)
    GRID[(180, B)] = _g(2.375, 2.875) if B <= 64 else (_g(2.25, 2.75) if B <= 256 else _g(2.125, 2.75))
    GRID[(276, B)] = _g(2.25, 2.75) if B == 32 else (_g(2.125, 2.625) if B == 64 else
                                                    (_g(2.0, 2.5) if B <= 256 else _g(1.875, 2.5)))
# cost model (probe runs): mean effort E(n) (B / 32)^0.3 BP iterations per frame, CORE_S_PER_IT(n) core-s per BP
# iteration, FER = 1e-3 * 10^(-1.5 (snr - SNR_C)), frames = target / FER
E_REF = {78: 5.0, 180: 200.0, 276: 250.0}
CORE_S_PER_IT = {78: 1.0e-5, 180: 2.4e-5, 276: 3.6e-5}


def est_core_h(n, B, snr, target=300):
    fer = min(0.5, 1e-3 * 10 ** (-1.5 * (snr - SNR_C[n][B])))
    return target / fer * E_REF[n] * (B / 32) ** 0.3 * CORE_S_PER_IT[n] / 3600


def lc5(n, snr):
    return f"{5 * 4 * (K / n) * 10 ** (snr / 10):.6f}"


def tag(r):
    return (f"{r['pcm']}_B{r['peak_B']}_bw{r['beam_width']}_fpw{r['first_prune_width']}_{r['split_policy']}"
            f"_{r['prune_timing']}_{r['prune_score']}_tc{r['target_converged']}d_K{r['stop_extra_rounds']}_es"
            f"_{r['mask']}_c{r['clamp_llr']}_T{r['max_iterations']}")


def make_row(n, B, snr):
    W, W0 = WIDTHS[B]
    r = dict(HEAD)
    r.update(variant=f"zc6_n{n}_B{B}", group="Z", config=f"B{B}", pcm=f"ZC6_n{n}", beam_width=str(W),
             first_prune_width=str(W0), snr=f"{snr:.3f}", accept_max_discrepancy=lc5(n, snr),
             seed=str(60000000 + n * 10000 + int(round(100 * snr))))
    r["peak_B"] = str(B)
    r["tag"] = tag(r)
    return r


def rows(grid):
    return [make_row(n, B, s) for (n, B), snrs in sorted(grid.items()) for s in snrs]


def write(path, rs):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS + ["peak_B"])
        w.writeheader()
        w.writerows(rs)
    print(f"{path}: {len(rs)} rows")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--smoke":
        write(sys.argv[2], [make_row(78, 256, 5.0), make_row(180, 256, 2.75), make_row(276, 256, 2.5),
                            make_row(180, 32, 3.0), make_row(78, 32, 5.25), make_row(276, 32, 2.75)])
    else:
        import json
        rs = rows(GRID)
        write(SW / "isit_zc6_manifest.csv", rs)
        est = [dict(row=i + 1, n=int(r["pcm"][5:]), B=int(r["peak_B"]), snr=float(r["snr"]),
                    core_h=round(est_core_h(int(r["pcm"][5:]), int(r["peak_B"]), float(r["snr"])), 3))
               for i, r in enumerate(rs)]
        tot = sum(e["core_h"] for e in est)
        by = {}
        for e in est:
            by[f"n{e['n']}_B{e['B']}"] = round(by.get(f"n{e['n']}_B{e['B']}", 0) + e["core_h"], 2)
        json.dump(dict(total_core_h=round(tot, 1), by_code_width=by, tasks=est,
                       model="see est_core_h() in sweeps/generate_isit_zc6_manifest.py"),
                  open(SW / "isit_zc6_cost_estimate.json", "w"), indent=1)
        print(f"estimated total {tot:.1f} core-h; max task {max(e['core_h'] for e in est):.1f} core-h")
        print(json.dumps(by))
