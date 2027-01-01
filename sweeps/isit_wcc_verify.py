# pylint: disable=invalid-name
"""WCC verification (run before / as the dependency of every production job).

(L) library overlay + .so md5 (itc.require_overlay()).
(I) bit identity of the WCC code path (isit_wcc_common.build + decode_batch) against stored Task 1 TEST batches
    (RESULTS/sec4c_rt2048/test/raw, read only): every array of the stored per-batch npz (except wall-clock seconds)
    must be reproduced exactly:
      ext     3.0 dB b10    bsd2048; bsd2048b256t; bsd2048rt   (all three Goal B decoders + the Goal A W 64 cell)
      ext     4.0 dB b1768  bsd2048; bsd2048b256t; bsd2048rt   (frame errors of all three at the highest stored SNR)
      pairedW 3.0 dB b0     bsd2048rtW                         (the W 1024 code path)
      moreW   3.5 dB b292   bsd2048rtW                         (the Task 1 batches Goal A extends onto)
(C) the two new Goal A controls differ from their verified parents in the readback only by beta
    (accept_max_discrepancy = beta L_c), at 3.0 and 3.5 dB.
(S) BSD-256* 2.0 dB reuse (TASK section 2): the 2.0 dB point of rt2048_bsd256rt.dat (RESULTS/isit_ec128 job 620252,
    decoder bsd256rt) has the configuration and the TEST stream of figccsds128_ded256.dat
    (RESULTS/isit_transfer/curves, job 617121): same lib .so, readback equal up to beta L_c, same frame rule
    (llr sha1 of the regenerated 2.0 dB batch 0 and 2.5 dB batches 0 / 1 vs both stored studies), identical 2.5 dB
    totals.
Writes RESULTS/isit_wcc/verify/verdict.json; exit 1 on any failure.
  .venv-isit/bin/python sweeps/isit_wcc_verify.py [--skip-decode]
NOT `uv run`.
"""
import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import isit_wcc_common as W  # noqa: E402

itc = W.itc
CASES = [("ext", 3.0, 10, ["bsd2048", "bsd2048b256t", "bsd2048rt"]),
         ("ext", 4.0, 1768, ["bsd2048", "bsd2048b256t", "bsd2048rt"]),
         ("pairedW", 3.0, 0, ["bsd2048rtW"]),
         ("moreW", 3.5, 292, ["bsd2048rtW"])]
EC128 = W.BS_ROOT / "RESULTS/isit_ec128/raw/main"
XFER = W.BS_ROOT / "RESULTS/isit_transfer/curves/raw/CCSDS_128_64"


def stored_npz(group, snr, b):
    fs = sorted((W.RT_RAW / group / f"snr{snr:g}").glob(f"shard*/b{b:06d}.npz"))
    assert len(fs) == 1, fs
    return fs[0]


def check_identity(code, G, H, nthreads):
    res = []
    for group, snr, b, decs in CASES:
        path = stored_npz(group, snr, b)
        z = np.load(path)
        cfgs, meta = {}, {}
        for d in decs:
            cfgs[d], meta[d] = W.build(code, snr, d)
        t0 = time.time()
        arrays, _full, _secs, _D = W.decode_batch(code, G, H, snr, b, decs, cfgs, meta, nthreads)
        keys_s = {k for k in z.files if not k.endswith("__seconds")}
        keys_n = {k for k in arrays if not k.endswith("__seconds")}
        bad = sorted(k for k in keys_s & keys_n
                     if not (np.asarray(z[k]).dtype == np.asarray(arrays[k]).dtype
                             and np.array_equal(np.asarray(z[k]), np.asarray(arrays[k]))))
        r = dict(group=group, snr=snr, batch=b, decoders=decs, stored=str(path), n_keys=len(keys_s),
                 missing_in_new=sorted(keys_s - keys_n), extra_in_new=sorted(keys_n - keys_s), mismatched=bad,
                 fe={d: int(np.asarray(arrays[f"{d}__fe"]).sum()) for d in decs}, seconds=time.time() - t0)
        r["ok"] = not (r["missing_in_new"] or r["extra_in_new"] or bad)
        W.log(f"(I) {group} {snr} dB b{b} {decs}: {'IDENTICAL' if r['ok'] else 'MISMATCH'} "
              f"({len(keys_s)} arrays, FE {r['fe']})")
        res.append(r)
    return res


def check_controls(code):
    res = []
    for snr in (3.0, 3.5):
        for d in W.NEW:
            _cfg, meta = W.build(code, snr, d)  # asserts diff vs parent == accept_max_discrepancy only
            res.append(dict(snr=snr, decoder=d, parent=meta["parent"], diff=meta["readback_diff_vs_parent"],
                            accept_max_discrepancy=meta["readback"]["accept_max_discrepancy"],
                            beta_Lc=meta["beta"] * itc.lc(code, snr), tag=meta["tag"], ok=True))
            W.log(f"(C) {snr} dB {d}: readback = {meta['parent']} except {meta['readback_diff_vs_parent']}")
    return res


def check_bsd256star(code, G):
    out = {}
    e2 = json.load(open(EC128 / "snr2/shard0.json"))
    e25 = json.load(open(EC128 / "snr2.5/shard0.json"))
    x = {p.parent.name: json.load(open(p)) for p in sorted(XFER.glob("snr*/B256_a1_s0.675_b5_T130__shard0.json"))}
    so = {"ec128_2.0": e2["provenance"]["so_md5"], "ec128_2.5": e25["provenance"]["so_md5"]}
    so.update({f"xfer_{k}": v["provenance"]["so_md5"] for k, v in x.items()})
    out["so_md5"] = so
    out["so_ok"] = set(so.values()) == {W.LIB_SO_MD5}
    rb2 = e2["configs"]["bsd256rt"]["readback"]
    rbd = {}
    for k, v in x.items():
        snr = float(k[3:])
        diff = sorted(kk for kk in set(rb2) | set(v["readback"]) if rb2.get(kk) != v["readback"].get(kk))
        rbd[k] = dict(diff=diff, acc=v["readback"]["accept_max_discrepancy"], beta_Lc=5.0 * itc.lc(code, snr))
    acc2 = rb2["accept_max_discrepancy"]
    out["readback_vs_ded256"] = rbd
    out["ec128_2.0_accept"] = dict(acc=acc2, beta_Lc=5.0 * itc.lc(code, 2.0))
    out["readback_ok"] = (all(v["diff"] in ([], ["accept_max_discrepancy"]) and abs(v["acc"] - v["beta_Lc"]) < 1e-9
                              for v in rbd.values()) and abs(acc2 - 5.0 * itc.lc(code, 2.0)) < 1e-9
                          and e2["configs"]["bsd256rt"]["tag"] == "B256_a1_s0.675_b5_T130")
    # frames: regenerate and compare llr sha1 with both studies
    sha = {}
    for snr, bs in ((2.0, [0]), (2.5, [0, 1])):
        comb = hashlib.sha1()
        for b in bs:
            _cw, llr, _L = itc.frames(code, G, snr, "test", b, W.BSZ)
            comb.update(llr.tobytes())
            sha[f"{snr:g}_b{b}"] = dict(regen=hashlib.sha1(llr.tobytes()).hexdigest(),
                                        ec128=str(np.load(EC128 / f"snr{snr:g}/shard0/b{b:06d}.npz")["llr_sha1"]))
        if snr == 2.5:
            sha["2.5_combined"] = dict(regen=comb.hexdigest(), xfer=x["snr2.5"]["llr_sha1"])
    out["llr_sha1"] = sha
    out["frames_ok"] = all(len(set(v.values())) == 1 for v in sha.values())
    t25, x25 = e25["totals"]["bsd256rt"], x["snr2.5"]
    out["totals_2.5"] = dict(ec128=[t25["fe"], t25["frames"], t25["effort"]], xfer=[x25["fe"], x25["frames"], x25["effort"]],
                             batches=[e25["batches_done"], x25["batches"]])
    out["totals_ok"] = out["totals_2.5"]["ec128"] == out["totals_2.5"]["xfer"]
    t2 = e2["totals"]["bsd256rt"]
    out["point_2.0"] = dict(fe=t2["fe"], frames=t2["frames"], no_cw=t2["no_cw"], wrong_cw=t2["wrong_cw"],
                            wrong_cw_ml=t2["wrong_cw_ml"], effort=t2["effort"] / t2["frames"],
                            effort_incl=(t2["effort"] + t2["scored"]) / t2["frames"], batches=e2["batches_done"],
                            job=e2.get("slurm"))
    out["ok"] = out["so_ok"] and out["readback_ok"] and out["frames_ok"] and out["totals_ok"]
    W.log(f"(S) BSD-256* 2.0 dB reuse: so {out['so_ok']} readback {out['readback_ok']} frames {out['frames_ok']} "
          f"2.5 dB totals {out['totals_ok']}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "32")))
    ap.add_argument("--skip-decode", action="store_true", help="only (L), (C), (S) (local, seconds)")
    a = ap.parse_args()
    pv = W.provenance()
    itc.require_overlay()
    code = itc.build_code(W.CODE)
    G = itc.generator(code)
    H = np.asarray(code["H"], dtype=np.int64)
    v = dict(stage="isit_wcc_verify", provenance=pv, slurm=W.slurm(), num_threads=a.num_threads,
             lib_ok=pv.get("so_md5") == W.LIB_SO_MD5)
    v["controls"] = check_controls(code)
    v["bsd256star_2.0"] = check_bsd256star(code, G)
    v["identity"] = None if a.skip_decode else check_identity(code, G, H, a.num_threads)
    ok = v["lib_ok"] and v["bsd256star_2.0"]["ok"] and all(r["ok"] for r in v["controls"])
    if v["identity"] is not None:
        ok = ok and all(r["ok"] for r in v["identity"])
    v["ok"] = bool(ok)
    name = "verdict.json" if not a.skip_decode else "verdict_nodecode.json"
    W.write_json(W.OUT / "verify" / name, v)
    W.log(f"verdict: {'PASS' if ok else 'FAIL'} -> {W.OUT / 'verify' / name}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
