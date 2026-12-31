# pylint: disable=invalid-name
"""Bit-identity proof for Task 2: lib bsdc (feature/bsd-completion @f6c73a9) with bsd_completion "off" vs the
base lib (06e3651) on the same frames, per frame: decoded word, converged flag, oracle outcome, BP effort, latency,
the five scored-candidate counters and the peak path count (+ split counts by VN type).

  dump:    PYTHONPATH=<pkg of lib L> .venv-isit/bin/python sweeps/sec4c_bsdc_bitid.py --lib L --dump <npz>
           decodes BSD-256 and BSD-1024 (5G parameters, sec4c_bsdc_common.build_config with mode off) on TEST batch
           0 (20000 frames each) at 2.5 / 3.0 / 3.5 dB.  With --lib bsdc it also decodes "off_knobs" (mode off,
           but every completion knob set to EC's values) and checks that it equals "off" and that every
           info["bsd_completion"] row is (0, 0, 0, 0, 0, 0, 0, -1, 0 or 2).
  compare: .venv-isit/bin/python sweeps/sec4c_bsdc_bitid.py --compare <base npz> <bsdc npz> --out <json>
           exact per-frame equality of every array, plus a cross-check of the base-lib dump against the stored
           per-frame results of the published runs (RESULTS/isit_ec128 main bsd256, job 620252;
           RESULTS/isit_ec128_bigB b1024 bsd1024, job 620686) on their stored frames of batch 0.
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
import sec4c_bsdc_common as sc  # noqa: E402

itc = sc.itc
SNRS = (2.5, 3.0, 3.5)
BS = (256, 1024)
FIELDS = ("dec", "conv", "outcome", "effort", "latency", "scored", "peak", "splits")
STORED = {256: ("RESULTS/isit_ec128/raw/main", "bsd256"), 1024: ("RESULTS/isit_ec128_bigB/raw/b1024", "bsd1024")}


def spec(B, mode="off"):
    return dict(name=f"B{B}_off", B=B, T=155, mode=mode, R=0, prune=False, settle=0, sched="g2x1.5", di=5)


def dump(lib, out, nthreads):
    pv = sc.check_lib(lib)
    code = itc.build_code(sc.CODE)
    G = itc.generator(code)
    arrays, meta = {}, dict(lib=lib, provenance=pv, points={})
    for snr in SNRS:
        cw, llr, L_c = itc.frames(code, G, snr, "test", 0, 20000)
        sha = hashlib.sha1(llr.tobytes()).hexdigest()
        for B in BS:
            cfg, m = sc.build_config(code, snr, spec(B))
            t0 = time.time()
            r = sc.decode(cfg, cw, llr, L_c, nthreads)
            key = f"B{B}_snr{snr:g}"
            for f in FIELDS:
                arrays[f"{key}__{f}"] = np.packbits(r[f], axis=1) if f == "dec" else r[f]
            meta["points"][key] = dict(llr_sha1=sha, fe=int((~r["ok"]).sum()), effort=float(r["effort"].mean()),
                                       seconds=time.time() - t0, readback=m["readback"])
            if lib == "bsdc":
                bc = r["bsdc"]
                assert (bc[:, :7] == 0).all() and (bc[:, 7] == -1).all(), "completion counters not idle"
                assert np.array_equal(bc[:, 8], np.where(r["conv"], 0, 2)), "output source != frozen/fallback"
                # completion knobs set (EC's values) while mode is off -> must not change anything
                cfg2, _ = sc.build_config(code, snr, spec(B))
                cfg2.ec_settle_iters, cfg2.ec_decim_schedule = 10, "geometric"
                cfg2.ec_decim_first_step, cfg2.ec_decim_growth, cfg2.ec_decim_iters = 2, 1.5, 5
                r2 = sc.decode(cfg2, cw, llr, L_c, nthreads)
                same = all(np.array_equal(r[f], r2[f]) for f in FIELDS + ("bsdc",))
                meta["points"][key]["off_knobs_identical"] = bool(same)
                assert same, f"{key}: off with completion knobs differs"
            print(time.strftime("%H:%M:%S"), lib, key, meta["points"][key]["fe"], round(meta["points"][key]["effort"], 2),
                  round(meta["points"][key]["seconds"], 1), "s", flush=True)
    np.savez_compressed(out, **arrays)
    Path(str(out) + ".json").write_text(json.dumps(meta, indent=1, default=str))


def stored_check(Z, B, snr):
    root, dname = STORED[B]
    p = Path(root) / f"snr{snr:g}" / "shard0" / "b000000.npz"
    if not p.exists():
        return dict(available=False, path=str(p))
    z = np.load(p)
    key = f"B{B}_snr{snr:g}"
    idx = z["idx"]
    n = int(z["n_frames"])
    assert n == 20000
    dec = np.unpackbits(Z[f"{key}__dec"], axis=1)[:, :128]
    res = dict(available=True, path=str(p), stored_frames=int(idx.size))
    eff = Z[f"{key}__effort"]
    lat = Z[f"{key}__latency"]
    peak = Z[f"{key}__peak"]
    sco = Z[f"{key}__scored"][:, 0].astype(np.int64) + Z[f"{key}__scored"][:, 1]
    chk = dict(effort=np.array_equal(eff[idx], z[f"{dname}__effort"]),
               latency=np.array_equal(lat[idx], z[f"{dname}__latency"]),
               peak=np.array_equal(peak[idx], z[f"{dname}__peak"]),
               scored=np.array_equal(sco[idx], z[f"{dname}__scored"]),
               conv=np.array_equal(Z[f"{key}__conv"][idx], z[f"{dname}__conv"]),
               outcome=np.array_equal(Z[f"{key}__outcome"][idx], z[f"{dname}__outcome"]))
    # error words: the stored wrong outputs (packed) at err_idx
    ei = z[f"{dname}__err_idx"]
    chk["err_words"] = bool(np.array_equal(np.packbits(dec[ei].astype(np.uint8), axis=1), z[f"{dname}__err_dec"]))
    # trivial (not stored) frames: effort / latency histograms
    rest = np.setdiff1d(np.arange(n), idx)
    chk["triv_effort_hist"] = bool(np.array_equal(
        np.trim_zeros(np.bincount(eff[rest].astype(np.int64)), "b"), np.trim_zeros(z[f"{dname}__triv_effort_hist"], "b")))
    chk["triv_latency_hist"] = bool(np.array_equal(
        np.trim_zeros(np.bincount(lat[rest].astype(np.int64)), "b"), np.trim_zeros(z[f"{dname}__triv_latency_hist"], "b")))
    res.update({k: bool(v) for k, v in chk.items()})
    return res


def compare(a, b, out):
    A, Bz = np.load(a), np.load(b)
    ma, mb = json.load(open(str(a) + ".json")), json.load(open(str(b) + ".json"))
    rep = dict(base=dict(npz=str(a), lib=ma["lib"], provenance=ma["provenance"]),
               bsdc=dict(npz=str(b), lib=mb["lib"], provenance=mb["provenance"]), points={})
    all_ok = True
    for key in ma["points"]:
        pa, pb = ma["points"][key], mb["points"][key]
        assert pa["llr_sha1"] == pb["llr_sha1"], key
        eq = {f: bool(np.array_equal(A[f"{key}__{f}"], Bz[f"{key}__{f}"])) for f in FIELDS}
        n = int(A[f"{key}__conv"].size)
        dmask = np.zeros(n, bool)
        for f in FIELDS:
            x, y = A[f"{key}__{f}"], Bz[f"{key}__{f}"]
            dmask |= np.any((x != y).reshape(n, -1), axis=1)
        ndiff = int(dmask.sum())
        B, snr = int(key.split("_")[0][1:]), float(key.split("snr")[1])
        st = stored_check(A, B, snr)
        z = np.load(st["path"]) if st.get("available") else None
        if z is not None:
            st["llr_sha1_match"] = bool(str(z["llr_sha1"]) == pa["llr_sha1"])
        ok = all(eq.values()) and pb.get("off_knobs_identical", False)
        all_ok &= ok
        rep["points"][key] = dict(frames=n, fe_base=pa["fe"], fe_bsdc=pb["fe"], effort_base=pa["effort"],
                                  effort_bsdc=pb["effort"], identical_fields=eq, frames_with_any_difference=ndiff,
                                  off_knobs_identical=pb.get("off_knobs_identical"), stored_published_check=st)
        print(key, "identical" if ok else "DIFFERENT", eq, "| stored:", {k: v for k, v in st.items() if k != "path"})
    rep["verdict"] = "bit-identical on every frame and field" if all_ok else "DIFFERENCES FOUND"
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(rep, indent=1, default=str))
    print(rep["verdict"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lib", choices=sorted(sc.LIBS))
    ap.add_argument("--dump")
    ap.add_argument("--compare", nargs=2)
    ap.add_argument("--out", default="RESULTS/sec4c_bsdc/bitid/bitid.json")
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "32")))
    a = ap.parse_args()
    if a.compare:
        compare(*a.compare, a.out)
    else:
        dump(a.lib, a.dump, a.num_threads)


if __name__ == "__main__":
    main()
