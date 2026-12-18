# pylint: disable=invalid-name
"""P(wrong codeword | BP converged) for the beam's 5-iteration root and plain BP at 32 / 1000 iterations.

Sources (read only):
  5G (132,66), 5 it : RESULTS/beam_asced_cross/summary.json  (overlap.bp5_converged_wrong / (frames * (1 - effort.frac_split)))
  all codes, 32/1000: RESULTS/bp_detected/summary.json       (und / (frames - det), per-cap frame counts)
  CCSDS, 5 it       : RESULTS/isit_transfer/p1/raw/<code>/snr<s>/a2_s0.75.npz  (transfer = headline config, search stream;
                      not committed; split = beam split at least once, wrong root = unsplit & output != sent)
  5G (132,66), 5 it, 5.0 dB (ISIT revision item 7): RESULTS/isit_revision/root5/pooled.json (plain BP cap 5 = the
                      beam's root, 1.5e9 frames, job 617184, collected by sweeps/isit_rev_root5_collect.py)
Writes RESULTS/root_conv/summary.json (rows appended in source order; the 5.0 dB row is last). 95% CIs: exact Poisson (Garwood) on the count, divided by the converged count.
Run: .venv-isit/bin/python sweeps/root_conv_summary.py
"""
import json
from pathlib import Path

import numpy as np
from scipy.stats import chi2

R = Path("RESULTS")


def garwood(k, n):
    lo = 0.0 if k == 0 else chi2.ppf(0.025, 2 * k) / 2
    hi = chi2.ppf(0.975, 2 * k + 2) / 2
    return [lo / n, hi / n]


def row(code, snr, iters, frames, conv, wrong, src):
    return dict(code=code, snr=snr, iterations=iters, frames=int(frames), converged=int(conv), wrong=int(wrong),
                p_wrong_given_conv=wrong / conv, ci95=garwood(wrong, conv), source=src)


rows = []
for p in json.loads((R / "beam_asced_cross/summary.json").read_text()):
    conv = round(p["frames"] * (1 - p["effort"]["frac_split"]))
    rows.append(row("5g_bg2_z11 (132,66)", p["snr"], 5, p["frames"], conv, p["overlap"]["bp5_converged_wrong"],
                    "RESULTS/beam_asced_cross/summary.json"))
for p in json.loads((R / "bp_detected/summary.json").read_text()):
    if p["code"] in ("5g_bg2_z11", "ccsds_128", "ccsds_256"):
        rows.append(row(p["code"], p["snr"], p["cap"], p["frames"], p["frames"] - p["det"], p["und"],
                        "RESULTS/bp_detected/summary.json"))
for code, snrs in (("CCSDS_128_64", ("3", "3.5", "4")), ("CCSDS_256_128", ("2.5", "3", "3.5"))):
    for s in snrs:
        f = R / f"isit_transfer/p1/raw/{code}/snr{s}/a2_s0.75.npz"
        d = np.load(f)
        split = d["rec_splits"].sum(1) > 0
        assert int(d["root_eff"].max()) <= 5 and not np.any(~split & ~d["rec_conv"])
        conv = len(d["root_eff"]) - int(split.sum())
        rows.append(row(code, float(s), 5, len(d["root_eff"]), conv, int((~split & ~d["rec_ok"]).sum()), str(f)))
for p in json.loads((R / "isit_revision/root5/pooled.json").read_text())["rows"]:
    assert p["code"] == "5g_bg2_z11" and p["cap"] == 5 and p["lib_flag_mismatch"] == 0
    rows.append(row("5g_bg2_z11 (132,66)", p["snr"], 5, p["frames"], p["converged"], p["incorrect_converged"],
                    "RESULTS/isit_revision/root5/pooled.json (job 617184, BP cap 5, 8 seeds)"))
(R / "root_conv").mkdir(exist_ok=True)
(R / "root_conv/summary.json").write_text(json.dumps(rows, indent=1) + "\n")
for r in rows:
    print(f"{r['code']:22s} {r['snr']:5.3g} dB {r['iterations']:5d} it  {r['wrong']:3d}/{r['converged']:>11,d}"
          f"  P {r['p_wrong_given_conv']:.3g}  CI [{r['ci95'][0]:.2g}, {r['ci95'][1]:.2g}]")
