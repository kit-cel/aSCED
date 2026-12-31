# pylint: disable=invalid-name
"""Task 1 pre-checks (exit status 0 only if ALL pass; verdict -> RESULTS/sec4c_rt2048/verify/verdict.json).

 (L) lib: the NOMS overlay build of channel-code-lib2 @06e3651 is loaded (.so md5), tracked lib tree clean.
 (I) bit identity: transferred BSD-2048 built by sec4c_rt2048_common.config(TRANSFER) re-decodes stored TEST batches
     of RESULTS/isit_ec128_bigB/raw/b2048 (job 620686) bit for bit: every per-frame array of the stored compact npz
     (fe, is_cw, conv, D_out, outcome, effort, latency, scored, peak, splits, tx_found, err_idx / err_dec, trivial
     histograms) plus idx / D_tx / llr_sha1 / n_frames; also readback == bb.config_wide("bsd2048") readback.
 (R) beta/T replay at B = 2048: for 3 (alpha, ms_scale) variants at W 64 (and one variant at W 128 / 256 for the
     W study), the compact beta=0 / T=155 dump (2 batches, written to .npz and re-read) replays per-frame output and
     BP effort EXACTLY equal to direct decodes for beta in BETAS x T in TS (frames of role rt2048_search, batches
     500 / 501 -- never used by the search stage, which uses batches < 500).
 (P) pairing: frames are a pure function of (snr, role, batch); variants share the dump batch hashes; roles 9 / 10
     differ from each other and from the test stream.
  PYTHONPATH=<overlay pkg> PYTHONDONTWRITEBYTECODE=1 .venv-isit/bin/python sweeps/sec4c_rt2048_verify.py
NOT `uv run`.
"""
import argparse
import hashlib
import os
import sys
import time
import traceback
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sec4c_rt2048_common as C  # noqa: E402

itc, dm, bb = C.itc, C.dm, C.bb
base = bb.base
STORED = C.BS_ROOT / "RESULTS/isit_ec128_bigB/raw/b2048"
REPLAY_CASES = [(3.0, 2500), (3.5, 5000)]  # (snr, frames per batch); batches 500, 501
REPLAY_VARIANTS = [("a2_s0.75", (3.0, 3.5)), ("a1_s0.675", (3.0, 3.5)), ("a0.5_s0.6", (3.0,)),
                   ("a1_s0.675_W128", (3.0,)), ("a1_s0.675_W256", (3.0,))]
BETAS, TS = (0.0, 2.75, 5.0, 8.0), (155, 115, 60)


def check_identity(nt, quick=False):
    code = itc.build_code(C.CODE)
    G = itc.generator(code)
    H = np.asarray(code["H"], dtype=np.int64)
    res = []
    for snr in (3.0, 4.0):
        files = sorted((STORED / f"snr{snr:g}").glob("shard*/b*.npz"))
        if snr == 4.0:  # a batch with at least one bsd2048 frame error
            files = [f for f in files[:60] if int(np.load(f)["bsd2048__fe"].sum()) > 0][:1]
        f = files[0]
        z = dict(np.load(f))
        b = int(f.stem[1:])
        cw, llr, L_c = itc.frames(code, G, snr, "test", b, 20000)
        sha = hashlib.sha1(llr.tobytes()).hexdigest()
        if quick:
            cw, llr = cw[:2000], llr[:2000]
        _row, cfg, meta = C.config(code, snr, C.TRANSFER)
        _cfg_ref, meta_ref = bb.config_wide(code, snr, "bsd2048")
        rb_equal = meta["readback"] == meta_ref["readback"]
        D_tx = base.discrepancy(cw, llr)
        t0 = time.time()
        r = base.decode(cfg, cw, llr, L_c, nt)
        sec = time.time() - t0
        fr = base.per_frame("bsd2048", r, cw, llr, H, D_tx)
        arr = base.compact({"bsd2048": fr}, D_tx, sha)
        keys = sorted(k for k in z if not k.endswith("__seconds"))
        if quick:
            res.append(dict(snr=snr, batch=b, quick=True, rb_equal=rb_equal, passed=bool(rb_equal), seconds=sec))
            continue
        neq = [k for k in keys if k not in arr or not np.array_equal(np.asarray(z[k]), np.asarray(arr[k]))]
        extra = sorted(set(k for k in arr if not k.endswith("__seconds")) - set(keys))
        ok = (not neq) and (not extra) and rb_equal
        res.append(dict(snr=snr, batch=b, file=str(f), keys=len(keys), not_equal=neq, extra_keys=extra,
                        rb_equal=rb_equal, fe=int(fr["fe"].sum()), stored_fe=int(z["bsd2048__fe"].sum()),
                        effort=int(fr["effort"].astype(np.int64).sum()), passed=bool(ok), seconds=sec,
                        core_ms_per_frame=sec * nt / len(cw) * 1e3))
        C.log("identity", snr, b, "passed", ok, "neq", neq, f"{sec:.0f}s")
    return dict(passed=all(r["passed"] for r in res), cases=res)


def check_replay(out, nt, quick=False):
    code = itc.build_code(C.CODE)
    G = itc.generator(code)
    d = out / "replay"
    d.mkdir(parents=True, exist_ok=True)
    res, hashes = [], {}
    for snr, bsz in REPLAY_CASES:
        if quick:
            bsz = 300
        L_c = itc.lc(code, snr)
        batches = [500, 501]
        fr = [itc.frames(code, G, snr, "rt2048_search", b, bsz) for b in batches]
        cw = np.concatenate([f[0] for f in fr])
        llr = np.concatenate([f[1] for f in fr])
        for tag, snrs in REPLAY_VARIANTS:
            if snr not in snrs:
                continue
            p, W = C.parse_vtag(tag)
            C.install_dump_widths(W)
            t0 = time.time()
            dd, meta = dm.run_batches(code, snr, p, "rt2048_search", batches, batch_size=bsz, num_threads=nt, G=G)
            rb = meta["readback"]
            assert rb["beam_width"] == W and rb["first_prune_width"] == 1024 and rb["T"] == 155, rb
            t_dump = time.time() - t0
            f = d / f"snr{snr:g}_{tag}.npz"
            np.savez_compressed(f, **dd)
            dd = dict(np.load(f))
            hashes.setdefault(f"{snr:g}", []).append(list(dd["batch_sha1"]))
            R = dm.Replayer(dd)
            grid = []
            for T in TS:
                for beta in BETAS:
                    ok_r, eff_r = dm.dense(dd, *R.frame_level(beta, T))
                    _row, cfg, _m = C.config(code, snr, dict(p, beta=beta, T=T), W=W)
                    r = itc.decode(cfg, cw, llr, L_c, num_threads=nt)
                    agg = R.aggregate(beta, T)
                    eq = bool(np.array_equal(ok_r, r["ok"]) and np.array_equal(eff_r, r["effort"])
                              and agg["fe"] == int((~r["ok"]).sum()) and agg["effort_sum"] == int(r["effort"].sum()))
                    grid.append(dict(T=T, beta=beta, equal=eq, fe_direct=int((~r["ok"]).sum()), fe_replay=agg["fe"],
                                     effort_direct=int(r["effort"].sum()), effort_replay=agg["effort_sum"]))
            split = int((dd["rec_splits"].sum(1) > 0).sum())
            rr = dict(snr=snr, frames=2 * bsz, variant=tag, W=W, passed=all(g["equal"] for g in grid),
                      recorded=int(len(dd["rec_gid"])), split_frames=split, dump_fe=int((~dd["rec_ok"]).sum()),
                      npz_bytes=f.stat().st_size, seconds=time.time() - t0, t_dump=t_dump, readback=rb, grid=grid)
            res.append(rr)
            C.log("replay", snr, tag, "passed", rr["passed"], "rec", rr["recorded"], "split", split,
                  "FE(b5,T155)", [g["fe_direct"] for g in grid if g["beta"] == 5.0 and g["T"] == 155],
                  f"{rr['seconds']:.0f}s")
    return dict(passed=all(r["passed"] for r in res), cases=res), hashes


def check_pairing(hashes):
    code = itc.build_code(C.CODE)
    G = itc.generator(code)
    h = lambda role, b: dm.batch_hash(*itc.frames(code, G, 3.5, role, b, 500)[:2])  # noqa: E731
    out = dict(regenerate_equal=h("rt2048_search", 0) == h("rt2048_search", 0),
               batches_differ=h("rt2048_search", 0) != h("rt2048_search", 1),
               roles_differ=len({h(r, 0) for r in ("rt2048_search", "rt2048_valid", "test", "search", "valid")}) == 5,
               variants_share_frames=all(all(x == hs[0] for x in hs) for hs in hashes.values()),
               role_ids={k: itc.ROLE_ID[k] for k in ("rt2048_search", "rt2048_valid", "test")})
    out["passed"] = all(v for k, v in out.items() if k != "role_ids")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(C.RESULTS / "verify"))
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "32")))
    ap.add_argument("--quick", action="store_true", help="local code-path test only (not a verdict)")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    verdict = dict(quick=a.quick, started=time.strftime("%Y-%m-%d %H:%M:%S"), slurm=C.slurm())
    try:
        pv = C.itc.require_overlay()
        verdict["L"] = dict(passed=True, provenance=C.provenance())
        verdict["I"] = check_identity(a.num_threads, a.quick)
        verdict["R"], hashes = check_replay(out, a.num_threads, a.quick)
        verdict["P"] = check_pairing(hashes)
        verdict["lib"] = dict(head=pv["lib_head"], so_md5=pv["so_md5"])
    except Exception:  # noqa: BLE001
        verdict["error"] = traceback.format_exc()
        C.log(verdict["error"])
    verdict["passed"] = bool(all(verdict.get(k, {}).get("passed") for k in ("L", "I", "R", "P"))
                             and "error" not in verdict)
    verdict["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    C.write_json(out / ("verdict_quick.json" if a.quick else "verdict.json"), verdict)
    C.log("VERDICT", verdict["passed"], {k: verdict.get(k, {}).get("passed") for k in ("L", "I", "R", "P")})
    sys.exit(0 if verdict["passed"] else 1)


if __name__ == "__main__":
    main()
