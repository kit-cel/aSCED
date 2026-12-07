# pylint: disable=invalid-name
"""Collects RESULTS/bp_detected/<code>_snr<snr>.json (sweeps/bpdet_run.py) into RESULTS/bp_detected/tables.md and
summary.json: per code / cap / Eb/N0 FER, detected and undetected FE, undetected share with a 95% Poisson CI on
the undetected count (exact Garwood), ML share of the undetected errors, median weight of the wrong codewords.
  python3 sweeps/bpdet_collect.py      (needs scipy: use the .venv-qb python)
"""
import json
from pathlib import Path

import numpy as np
from scipy.stats import chi2

D = Path(__file__).resolve().parent.parent / "RESULTS" / "bp_detected"
ORDER = ["5g_bg2_z11", "ccsds_128", "ccsds_256", "5g_bg2_z32", "5g_bg2_z64_kb8", "5g_bg2_z104", "5g_bg1_z96"]
LABEL = {"5g_bg2_z11": "5G BG2 Z11 (132,66)", "ccsds_128": "CCSDS (128,64)", "ccsds_256": "CCSDS (256,128)",
         "5g_bg2_z32": "5G BG2 Z32 (512,256)", "5g_bg2_z64_kb8": "5G BG2 Z64 (1024,512)",
         "5g_bg2_z104": "5G BG2 Z104 (2080,1040)", "5g_bg1_z96": "5G BG1 Z96 (4224,2112)"}


def garwood(x, a=0.05):
    lo = 0.0 if x == 0 else chi2.ppf(a / 2, 2 * x) / 2
    return lo, chi2.ppf(1 - a / 2, 2 * x + 2) / 2


def main():
    rows = []
    for f in sorted(D.glob("*_snr*.json")):
        d = json.loads(f.read_text())
        for cap, v in d["caps"].items():
            lo, hi = garwood(v["undetected"])
            fe = v["fe"]
            fr = v.get("frames", d["frames"])  # per-cap frames (older runs: all caps on all frames)
            rows.append(dict(code=d["code"], n=d["n_tx"], k=d["k"], cap=int(cap), snr=d["snr"], frames=fr,
                             stop=v.get("stop", d["stop"]), fer=fe / fr, fe=fe, det=v["detected"], und=v["undetected"],
                             und_ml=v["und_ml"], und_share=v["undetected"] / fe if fe else None,
                             und_share_ci=[lo / fe, min(1.0, hi / fe)] if fe else None,
                             fer_und=v["undetected"] / fr, fer_und_ci=[lo / fr, hi / fr],
                             ml_share=(v["und_ml"] / v["undetected"]) if v["undetected"] else None,
                             und_w_median=float(np.median(v["und_weights"])) if v["und_weights"] else None,
                             und_w_min=min(v["und_weights"]) if v["und_weights"] else None,
                             lib_flag_mismatch=v["lib_flag_mismatch"]))
    rows.sort(key=lambda r: (ORDER.index(r["code"]) if r["code"] in ORDER else 99, r["cap"], r["snr"]))
    (D / "summary.json").write_text(json.dumps(rows, indent=1))
    out = ["| code | cap | Eb/N0 | frames | FER | det FE | und FE | und share [95% CI] | FER_und | ML share of und | "
           "und weight min/med | stop |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        sh = (f"{100 * r['und_share']:.2f}% [{100 * r['und_share_ci'][0]:.2f}, {100 * r['und_share_ci'][1]:.2f}]"
              if r["fe"] else "-")
        ml = f"{r['und_ml']}/{r['und']}" if r["und"] else "-"
        w = f"{r['und_w_min']}/{r['und_w_median']:.0f}" if r["und"] else "-"
        out.append(f"| {LABEL.get(r['code'], r['code'])} | {r['cap']} | {r['snr']} | {r['frames']:.3g} | "
                   f"{r['fer']:.2e} | {r['det']} | {r['und']} | {sh} | {r['fer_und']:.1e} | {ml} | {w} | {r['stop']} |")
    (D / "tables.md").write_text("\n".join(out) + "\n")
    print("\n".join(out))
    bad = [r for r in rows if r["lib_flag_mismatch"]]
    print("lib converged-flag mismatches:", len(bad))


if __name__ == "__main__":
    main()
