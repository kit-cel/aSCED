# pylint: disable=invalid-name
"""Pool the per-seed JSONs of sweeps/isit_rev_root5_run.py (Table III item 7) per (code, snr, cap).

  python3 sweeps/isit_rev_root5_collect.py [RESULTS/isit_revision/root5]
-> prints a table and writes <dir>/pooled.json (only files with stop == "budget" are pooled; others listed).
"""
import glob
import json
import sys
from collections import defaultdict
from pathlib import Path

from scipy.stats import chi2

d = Path(sys.argv[1] if len(sys.argv) > 1 else "RESULTS/isit_revision/root5")
pool, seeds, skipped = defaultdict(lambda: defaultdict(int)), defaultdict(list), []
for p in sorted(glob.glob(str(d / "*_seed*.json"))):
    r = json.load(open(p))
    if r["stop"] != "budget":
        skipped.append((p, r["stop"], r["frames"]))
        continue
    for cap, c in r["caps"].items():
        q = pool[(r["code"], r["snr"], int(cap))]
        for key in ("frames", "converged", "incorrect_converged", "detected", "und_ml", "und_nonml",
                    "lib_flag_mismatch"):
            q[key] += c[key]
        q["files"] += 1
        seeds[(r["code"], r["snr"], int(cap))].append(r["seed"])
out = []
for (code, snr, cap), q in sorted(pool.items()):
    x, f = q["incorrect_converged"], q["frames"]
    lo = 0.0 if x == 0 else chi2.ppf(0.025, 2 * x) / 2
    hi = chi2.ppf(0.975, 2 * x + 2) / 2
    row = dict(code=code, snr=snr, cap=cap, **q, seeds=seeds[(code, snr, cap)], p_incorrect_converged=x / f,
               p_incorrect_converged_ci95=[lo / f, hi / f], p_incorrect_given_converged=x / q["converged"])
    out.append(row)
    print(f"{code} {snr} dB cap {cap}: frames {f:.4e} converged {q['converged']:.4e} incorrect-converged {x} "
          f"(rate {x / f:.3e}, 95% CI [{lo / f:.2e}, {hi / f:.2e}]), not converged {q['detected']}, "
          f"files {q['files']}, flag mismatches {q['lib_flag_mismatch']}")
for s in skipped:
    print("skipped (not finished):", *s)
(d / "pooled.json").write_text(json.dumps(dict(rows=out, skipped=skipped), indent=1))
