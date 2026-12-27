# pylint: disable=invalid-name
"""Journal Z3 (beam root gate): verification of the lib branch feature/bsd-root-gate (local, login node).

  decode : decode fixed frames with the library on PYTHONPATH and store every per-frame output
           (codewords, converged, oracle outcome, effort, latency, scored, peak, split types; for the dump
           variant also every freeze / round event) -> RESULTS/jext_zc6/z3/check/<tag>/<point>.npz
           Points: ZC6 (78,60) transfer config at 4.875 / 6.375 dB (search-stream batches 0-1 = the P1 frames),
           5G BG2 (132,66) transfer/headline config at 3.0 / 4.0 dB (sanity-stream batches), + the beta=0 dump
           config (freeze dump on) on ZC6 4.875 dB.
  compare: --tag-a noms --tag-b rg_default  -> every array identical?
  gate   : (rg lib only) gate behaviour on ZC6: never / always fire, discrepancy + linear gates vs the numpy
           root BP (jext_zc6_taxonomy.RootBP, exact vs the lib): per-frame evaluated / fired / features.
  PYTHONPATH=<noms pkg> .venv-isit/bin/python sweeps/jext_zc6_rootgate_check.py decode --tag noms
  PYTHONPATH=<rg pkg>   .venv-isit/bin/python sweeps/jext_zc6_rootgate_check.py decode --tag rg_default
  .venv-isit/bin/python sweeps/jext_zc6_rootgate_check.py compare --tag-a noms --tag-b rg_default
  PYTHONPATH=<rg pkg>   .venv-isit/bin/python sweeps/jext_zc6_rootgate_check.py gate
NOT `uv run`.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

SWEEPS = Path(__file__).resolve().parent
sys.path.insert(0, str(SWEEPS))
import isit_transfer_common as itc  # noqa: E402  (chdirs to the repo root)
import isit_transfer_dump as dm  # noqa: E402

OUT = Path("RESULTS/jext_zc6/z3/check")
# (name, code, snr, role, batches, variant)
POINTS = [("zc6_4.875", "ZC6_78_60", 4.875, "search", list(range(13)), "transfer"),   # = all P1 frames
          ("zc6_6.375", "ZC6_78_60", 6.375, "search", list(range(50)), "transfer"),
          ("bg2_3.0", "BG2_132_66", 3.0, "sanity", list(range(10)), "transfer"),
          ("bg2_4.0", "BG2_132_66", 4.0, "sanity", list(range(50)), "transfer"),
          ("zc6_4.875_dump", "ZC6_78_60", 4.875, "search", list(range(5)), "dump")]
BATCH = 20000


def cfg_for(code, snr, variant):
    if variant == "dump":
        _, cfg = dm.dump_cfg(code, snr, itc.TRANSFER)
    else:
        _, cfg = itc.config_from_row(itc.make_row(code, snr, itc.TRANSFER))
    return cfg


def decode_all(cfg, code, G, snr, role, batches, threads):
    acc = {}
    for b in batches:
        cw, llr, L_c = itc.frames(code, G, snr, role, b, BATCH)
        dec, conv, outcome, info = itc.ccl.decode_batch(cfg, llr, num_threads=threads, L_c=L_c, oracle_codewords=cw,
                                                        return_info=True)
        rows = dict(dec=dec, conv=np.asarray(conv), outcome=np.asarray(outcome), ok=np.all(dec == cw, axis=1))
        for k, v in info.items():
            if isinstance(v, dict):
                for kk, vv in v.items():
                    if isinstance(vv, np.ndarray):
                        rows[f"{k}.{kk}"] = vv
                    elif isinstance(vv, (int, float)):
                        rows[f"{k}.{kk}"] = np.asarray([vv])
            else:
                rows[k] = np.asarray(v)
        for k, v in rows.items():
            acc.setdefault(k, []).append(v)
    return {k: np.concatenate(v) for k, v in acc.items()}


def cmd_decode(a):
    pv = itc.provenance()
    out = OUT / a.tag
    out.mkdir(parents=True, exist_ok=True)
    for name, cname, snr, role, batches, variant in POINTS:
        t0 = time.time()
        code = itc.build_code(cname)
        G = itc.generator(code)
        r = decode_all(cfg_for(code, snr, variant), code, G, snr, role, batches, a.threads)
        np.savez_compressed(out / f"{name}.npz", **r)
        print(f"{a.tag} {name}: N {len(r['ok'])} FE {int((~r['ok']).sum())} effort {r['effort'].mean():.4f} "
              f"keys {len(r)} {time.time() - t0:.1f}s", flush=True)
    json.dump(pv, open(out / "provenance.json", "w"), indent=1, default=str)


def cmd_compare(a):
    allsame = True
    for name, *_ in POINTS:
        A = dict(np.load(OUT / a.tag_a / f"{name}.npz"))
        B = dict(np.load(OUT / a.tag_b / f"{name}.npz"))
        diff = [k for k in sorted(set(A) | set(B)) if k not in A or k not in B or A[k].shape != B[k].shape
                or not np.array_equal(A[k], B[k], equal_nan=A[k].dtype.kind == "f")]
        allsame &= not diff
        print(f"{name}: N {len(A['ok'])} FE {int((~A['ok']).sum())}/{int((~B['ok']).sum())} effort sum "
              f"{int(A['effort'].sum())}/{int(B['effort'].sum())} arrays {len(A)} -> "
              f"{'IDENTICAL' if not diff else 'DIFF ' + str(diff)}")
    print("ALL IDENTICAL" if allsame else "DIFFERENCES FOUND")


def cmd_gate(a):
    from jext_zc6_taxonomy import RootBP
    code = itc.build_code("ZC6_78_60")
    G = itc.generator(code)
    bp = RootBP(code["H"])
    res = {}
    for snr in (4.875, 6.375):
        cw, llr, L_c = itc.frames(code, G, snr, "search", 0, BATCH)
        conv_it, word, post, unsat1, flips1 = bp.run(llr)
        tx = np.abs(llr) > 1e-6
        rconv = conv_it >= 0
        flip = (word != (llr < 0)) & tx
        D = (np.abs(llr) * flip).sum(1)
        nfl = flip.sum(1)
        minpost = np.where(tx, np.abs(post), np.inf).min(1)
        base = itc.decode(cfg_for(code, snr, "transfer"), cw, llr, L_c, num_threads=a.threads)

        def run(**opt):
            cfg = cfg_for(code, snr, "transfer")
            for k, v in opt.items():
                setattr(cfg, k, v)
            dec, conv, outcome, info = itc.ccl.decode_batch(cfg, llr, num_threads=a.threads, L_c=L_c,
                                                            oracle_codewords=cw, return_info=True)
            return dict(ok=np.all(dec == cw, axis=1), dec=dec, effort=np.asarray(info["effort"]),
                        outcome=np.asarray(outcome), rg=info["root_gate"])

        r = {"frames": BATCH, "root_conv_numpy": int(rconv.sum()), "transfer_fe": int((~base["ok"]).sum())}
        # never fire (threshold +inf) -> every output identical to the default
        nv = run(root_gate="discrepancy", root_gate_threshold=float("inf"))
        st = nv["rg"]["state"]
        r["never"] = dict(evaluated=int((st >= 0).sum()), fired=int((st == 1).sum()),
                          evaluated_eq_numpy_conv=bool(np.array_equal(st >= 0, rconv)),
                          identical_dec=bool(np.array_equal(nv["dec"], base["dec"])),
                          identical_effort=bool(np.array_equal(nv["effort"], base["effort"])),
                          identical_outcome=bool(np.array_equal(nv["outcome"], base["outcome"])),
                          D_max_abs_diff=float(np.nanmax(np.abs(nv["rg"]["features"][rconv, 0] - D[rconv]))),
                          conv_it_eq=bool(np.array_equal(nv["rg"]["features"][rconv, 1], conv_it[rconv])))
        # always fire (threshold -inf): unconverged roots unchanged, every converged root re-opened
        al = run(root_gate="discrepancy", root_gate_threshold=float("-inf"))
        st = al["rg"]["state"]
        unc = ~rconv
        r["always"] = dict(fired=int((st == 1).sum()), blocked=int((st == 2).sum()),
                           fired_eq_numpy_conv=bool(np.array_equal(st == 1, rconv)),
                           unconverged_identical_dec=bool(np.array_equal(al["dec"][unc], base["dec"][unc])),
                           unconverged_identical_effort=bool(np.array_equal(al["effort"][unc], base["effort"][unc])),
                           fe=int((~al["ok"]).sum()), effort_ratio=float(al["effort"].sum() / base["effort"].sum()),
                           output_changed=int((al["rg"]["output_changed"] == 1).sum()),
                           b=int((~base["ok"] & al["ok"]).sum()), c=int((base["ok"] & ~al["ok"]).sum()),
                           refound_frames=int((al["rg"]["refound"] > 0).sum()))
        # discrepancy gate at t = 1.0 L_c: lib firing == numpy prediction, per frame
        t = 1.0
        dg = run(root_gate="discrepancy", root_gate_threshold=t * L_c)
        st = dg["rg"]["state"]
        pred = rconv & (D > t * L_c)
        pred_d = pred
        r["disc_t1"] = dict(fired=int((st == 1).sum()), predicted=int(pred.sum()),
                            per_frame_equal=bool(np.array_equal(st == 1, pred)),
                            fe=int((~dg["ok"]).sum()), b=int((~base["ok"] & dg["ok"]).sum()),
                            c=int((base["ok"] & ~dg["ok"]).sum()),
                            unfired_identical_dec=bool(np.array_equal(dg["dec"][st != 1], base["dec"][st != 1])),
                            unfired_identical_effort=bool(np.array_equal(dg["effort"][st != 1],
                                                                         base["effort"][st != 1])),
                            effort_ratio=float(dg["effort"].sum() / base["effort"].sum()))
        # linear gate (Z2 all_logit-like weights on raw features, arbitrary bias): features + firing vs numpy
        w = np.array([6.4 / L_c, 0.5, -0.125, 0.0, -3.0 / L_c, -0.29, -0.0008])
        bias = -8.0
        lg = run(root_gate="linear", root_gate_weights=w.tolist(), root_gate_bias=bias)
        F = lg["rg"]["features"]
        absl = np.sort(np.where(tx, np.abs(llr), np.inf), axis=1)
        cs = np.concatenate([np.zeros((BATCH, 1)), np.cumsum(np.where(np.isfinite(absl), absl, 0), axis=1)], axis=1)
        den = cs[np.arange(BATCH), nfl]
        rho = np.where(nfl > 0, D / np.maximum(den, 1e-300), 1.0)
        u1 = np.where(conv_it == 0, 0, unsat1)
        f1 = np.where(conv_it == 0, 0, flips1)
        Fn = np.column_stack([D, conv_it, nfl, rho, minpost, u1, f1]).astype(float)
        sc = Fn @ w + bias
        pred = rconv & (sc > 0)
        st = lg["rg"]["state"]
        fd = np.abs(F[rconv] - Fn[rconv])
        r["linear"] = dict(fired=int((st == 1).sum()), predicted=int(pred.sum()),
                           per_frame_equal=bool(np.array_equal(st == 1, pred)),
                           feature_max_abs_diff={n: float(fd[:, j].max()) for j, n in
                                                 enumerate(lg["rg"]["feature_names"])},
                           unsat1_numpy_raw_conv0_nonzero=int(((conv_it == 0) & (unsat1 > 0)).sum()),
                           fe=int((~lg["ok"]).sum()), b=int((~base["ok"] & lg["ok"]).sum()),
                           c=int((base["ok"] & ~lg["ok"]).sum()),
                           effort_ratio=float(lg["effort"].sum() / base["effort"].sum()))
        # counts_for_stop: root candidate counted -> with beta 5 the accept test stops right after round 1/2
        cs_ = run(root_gate="discrepancy", root_gate_threshold=t * L_c, root_gate_candidate_counts_for_stop=True)
        r["disc_t1_counts_for_stop"] = dict(fired=int((cs_["rg"]["state"] == 1).sum()),
                                            fe=int((~cs_["ok"]).sum()),
                                            identical_dec_to_default=bool(np.array_equal(cs_["dec"], base["dec"])),
                                            effort_ratio=float(cs_["effort"].sum() / base["effort"].sum()))
        # refound semantics: a child re-finding the root word is a normal counted freeze
        rf = run(root_gate="discrepancy", root_gate_threshold=t * L_c, root_gate_refound_counts_for_stop=True)
        st = rf["rg"]["state"]
        r["disc_t1_refound_counts"] = dict(fired=int((st == 1).sum()), per_frame_equal=bool(np.array_equal(st == 1, pred_d)),
                                           unfired_identical_dec=bool(np.array_equal(rf["dec"][st != 1], base["dec"][st != 1])),
                                           unfired_identical_effort=bool(np.array_equal(rf["effort"][st != 1],
                                                                                        base["effort"][st != 1])),
                                           fe=int((~rf["ok"]).sum()), b=int((~base["ok"] & rf["ok"]).sum()),
                                           c=int((base["ok"] & ~rf["ok"]).sum()),
                                           output_changed=int((rf["rg"]["output_changed"] == 1).sum()),
                                           effort_ratio=float(rf["effort"].sum() / base["effort"].sum()))
        res[str(snr)] = r
        print(json.dumps({snr: r}, indent=1), flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump(dict(results=res, provenance=itc.provenance()), open(OUT / "gate_check.json", "w"), indent=1,
              default=str)


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    d = sp.add_parser("decode")
    d.add_argument("--tag", required=True)
    d.add_argument("--threads", type=int, default=16)
    c = sp.add_parser("compare")
    c.add_argument("--tag-a", required=True)
    c.add_argument("--tag-b", required=True)
    g = sp.add_parser("gate")
    g.add_argument("--threads", type=int, default=16)
    a = ap.parse_args()
    {"decode": cmd_decode, "compare": cmd_compare, "gate": cmd_gate}[a.cmd](a)


if __name__ == "__main__":
    main()
