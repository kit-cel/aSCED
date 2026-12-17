# pylint: disable=invalid-name
"""Root discrepancy-gate diagnostic on ZC6 (78,60), transfer config (author question 2026-12-16; local only).

Would accepting the ROOT codeword only if D <= beta_root L_c (else branch as if the root had not converged) help?
On the P1 SEARCH-stream frames (isit_transfer_common.frames, role search, batches 0..; identical to P1's transfer
run a2_s0.75) decode with the transfer config and, for every frame whose root BP converged (no split):
  D / L_c = sum_{i: xhat_i != hard(y_i)} |L_ch,i| / L_c  (punctured state VNs contribute 0)
  ML-certain wrong root (oracle, diagnostic only): D(xhat) < D(transmitted)  -> no root gate can fix it
Per beta_root: detection (wrong roots with D > beta_root), false alarms (correct roots with D > beta_root),
FER-gain upper bound = caught & not ML-certain / all FE, effort cost ~ false alarms x mean effort of a split frame.
  PYTHONPATH=<overlay pkg> .venv-isit/bin/python sweeps/isit_transfer_root_gate_diag.py
Writes RESULTS/isit_transfer/root_gate_diag/summary.json.  NOT `uv run`.
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np

import isit_transfer_common as itc

BETAS = (0.25, 0.4, 0.5, 0.6, 0.75, 1, 1.25, 1.5, 2, 3, 4, 5, 6)  # root D / L_c < 2 in practice
POINTS = {4.875: 13, 5.375: 39, 5.875: 121, 6.375: 200}  # snr: batches (P1/P1b: 13, 39, 121, 401)


def d_over_lc(words, llr, L_c, punct):
    hard = (llr < 0).astype(np.uint8)
    w = np.abs(llr) / L_c
    if len(punct):
        w[:, punct] = 0.0
    return ((words != hard) * w).sum(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--num-threads", type=int, default=4)
    ap.add_argument("--out", default="RESULTS/isit_transfer/root_gate_diag")
    a = ap.parse_args()
    pv = itc.require_overlay()
    code = itc.build_code("ZC6_78_60")
    G = itc.generator(code)
    res = []
    for snr, nb in POINTS.items():
        t0 = time.time()
        _, cfg = itc.config_from_row(itc.make_row(code, snr, itc.TRANSFER))
        acc = {k: [] for k in ("ok", "split", "eff", "d_root", "d_tx")}
        for b in range(nb):
            cw, llr, L_c = itc.frames(code, G, snr, "search", b, 20000)
            r = itc.decode(cfg, cw, llr, L_c, num_threads=a.num_threads)
            acc["ok"].append(r["ok"])
            acc["split"].append(r["splits"].sum(1) > 0)
            acc["eff"].append(r["effort"].astype(np.int64))
            acc["d_root"].append(d_over_lc(r["dec"], llr, L_c, code["punct"]))
            acc["d_tx"].append(d_over_lc(cw, llr, L_c, code["punct"]))
        ok, split, eff, d, dtx = (np.concatenate(acc[k]) for k in ("ok", "split", "eff", "d_root", "d_tx"))
        N = len(ok)
        root = ~split
        wr, cr = root & ~ok, root & ok
        ml = wr & (d < dtx)
        split_eff = float(eff[split].mean())
        split_ok_eff = float(eff[split & ok].mean())
        q = (0.01, 0.1, 0.5, 0.9, 0.99)
        rows = []
        for beta in BETAS:
            caught = wr & (d > beta)
            fa = int((cr & (d > beta)).sum())
            rows.append(dict(beta_root=beta, wrong_caught=int(caught.sum()),
                             wrong_caught_not_ml=int((caught & ~ml).sum()),
                             detection=float(caught.sum() / max(wr.sum(), 1)), false_alarms=fa,
                             false_alarm_rate=fa / max(int(cr.sum()), 1),
                             fer_gain_upper_bound=float((caught & ~ml).sum() / max(int((~ok).sum()), 1)),
                             added_effort_per_frame=fa * split_eff / N,
                             added_effort_rel=fa * split_eff / N / float(eff.mean())))
        pt = dict(snr=snr, frames=N, batches=[0, nb - 1], fe=int((~ok).sum()), fer=float((~ok).sum() / N),
                  wrong_root=int(wr.sum()), wrong_root_ml_certain=int(ml.sum()),
                  wrong_root_ml_fraction=float(ml.sum() / max(wr.sum(), 1)), correct_root=int(cr.sum()),
                  split_frames=int(split.sum()), mean_effort=float(eff.mean()), mean_effort_split_frame=split_eff,
                  mean_effort_split_correct=split_ok_eff,
                  d_wrong_root_quantiles=dict(zip(map(str, q), np.quantile(d[wr], q).tolist())) if wr.any() else None,
                  d_wrong_root_not_ml_quantiles=(dict(zip(map(str, q), np.quantile(d[wr & ~ml], q).tolist()))
                                                 if (wr & ~ml).any() else None),
                  d_correct_root_quantiles=dict(zip(map(str, q), np.quantile(d[cr], q).tolist())),
                  per_beta=rows, seconds=time.time() - t0)
        res.append(pt)
        Path(a.out).mkdir(parents=True, exist_ok=True)
        np.savez_compressed(Path(a.out) / f"snr{snr:g}.npz", ok=ok, split=split, effort=eff.astype(np.uint32),
                            d_root=d.astype(np.float32), d_tx=dtx.astype(np.float32))  # never commit
        print(json.dumps({k: pt[k] for k in ("snr", "frames", "fe", "wrong_root", "wrong_root_ml_certain",
                                             "mean_effort", "mean_effort_split_frame", "seconds")}), flush=True)
        for rr in rows:
            print("    b%-5g caught %4d (!ML %4d, det %.3f)  FA %5d (rate %.2e)  FER-gain<= %.4f  +effort %.5f/fr (%.4f rel)"
                  % (rr["beta_root"], rr["wrong_caught"], rr["wrong_caught_not_ml"], rr["detection"], rr["false_alarms"],
                     rr["false_alarm_rate"], rr["fer_gain_upper_bound"], rr["added_effort_per_frame"],
                     rr["added_effort_rel"]), flush=True)
        print("    D wrong", pt["d_wrong_root_quantiles"], "\n    D wrong!ML", pt["d_wrong_root_not_ml_quantiles"],
              "\n    D correct", pt["d_correct_root_quantiles"], flush=True)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    json.dump(dict(points=res, provenance=pv, config="transfer (alpha 2, beta 5, T 155, NMSA 0.75, offset 0)",
                   stream="search (P1 frames)"), open(out / "summary.json", "w"), indent=1)


if __name__ == "__main__":
    main()
