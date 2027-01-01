# pylint: disable=invalid-name
"""WP F2A bit-identity checks of the code path (sweeps/isit_f2a_run.py) against the stored revision results of the
same configuration on the same frames (RESULTS/isit_revision/beam/raw/snr3/{B32,B64,B256}__shard0.*, jobs
617202/617203, stream role 5, batches [0, 50) x 20000 at 3.0 dB).

  smoke  (pre-launch, local): decode batches [0, nb) with the F2A runner for the S1 twins and compare the per-frame
         records (r_*: every frame that split or failed), the non-split effort histograms (ns_hist rows), the error
         frames (gid, LLR, sent word, output, class) with the stored shard restricted to the same batches; then run
         every other F2A variant on --smoke-frames frames of one private batch (batch size != 20000 -> frames that no
         reported run uses) to exercise its asserts, and print frames/s (cost pilot).
  full   (after the runs): compare the cluster outputs S1_B{32,64,256}__shard0 with the stored revision shards:
         every npz array and the JSON aggregates (FE, frames, effort / scored sums, histograms, error frames,
         outcome counts, LLR digest) must be identical.  Optional --w5g DIR: compare S1_B2048 with W5G's B2048_W64
         on the common role-5 batches (PLAN overlap rule).
Writes ROOT/RESULTS/isit_f2a/bitid_<mode>.json.
  PYTHONPATH=<isit-ablation noms-cp313 overlay pkg> <beam_search>/.venv-isit/bin/python sweeps/isit_f2a_bitid.py smoke
NOT `uv run`.
"""
import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import isit_f2a_run as f2a  # noqa: E402  (imports the beam_search ISIT modules; chdir's to the beam_search root)

import numpy as np  # noqa: E402

rbr, itc = f2a.rbr, f2a.itc
REV_RAW = f2a.BS_SWEEPS.parent / "RESULTS" / "isit_revision" / "beam" / "raw" / "snr3"
BSZ = 20000
AGG_KEYS = ("frames", "n_batches", "fe", "effort_sum", "scored_sum", "split", "no_cw", "wrong_root", "latency_max",
            "peak_max", "outcome_counts", "err_outcome_counts", "error_frames", "hist", "per_step",
            "llr_sha1_of_batch_sha1s", "batches", "batch_size", "readback", "widths")


def load_npz(p):
    with np.load(p) as z:
        return {k: z[k] for k in z.files}


def restrict(arr, nb):
    """Stored shard arrays restricted to batches [0, nb)."""
    lim = nb * BSZ
    r = arr["r_gid"] < lim
    out = {k: v[r] for k, v in arr.items() if k.startswith("r_") and k != "r_step_cand"}
    e = arr["e_gid"] < lim
    out.update({k: v[e] for k, v in arr.items() if k.startswith("e_")})
    out["ns_hist"] = arr["ns_hist"][:nb]
    # step candidates: ragged per record (r_n_prune entries each, record order)
    npr = arr["r_n_prune"].astype(np.int64)
    assert int(npr.sum()) == arr["r_step_cand"].size
    out["r_step_cand"] = arr["r_step_cand"][np.repeat(r, npr)]
    return out


def cmp_arrays(a, b, keys):
    bad = []
    for k in keys:
        x, y = a.get(k), b.get(k)
        if x is None or y is None or x.shape != y.shape or x.dtype != y.dtype or not np.array_equal(x, y):
            bad.append(dict(key=k, a=None if x is None else [list(x.shape), str(x.dtype)],
                            b=None if y is None else [list(y.shape), str(y.dtype)]))
    return bad


def smoke(nb, smoke_frames, threads):
    code = itc.build_code(rbr.CODE)
    G = itc.generator(code)
    pv = f2a.provenance()
    rep = dict(mode="smoke", batches=[0, nb], batch_size=BSZ, provenance=pv, twins={}, exercise={})
    for v, rv in f2a.REVISION_TWIN.items():
        t0 = time.time()
        acc, meta = rbr.run_variant(v, 3.0, BSZ, 0, nb, code, G, threads)
        mine = acc.arrays()
        ref = restrict(load_npz(REV_RAW / f"{rv}__shard0.npz"), nb)
        keys = sorted(k for k in ref if k in mine)
        bad = cmp_arrays(mine, ref, keys)
        g = acc.agg
        rep["twins"][v] = dict(revision=rv, frames=g["frames"], fe=g["fe"], records=int(mine["r_gid"].size),
                               compared_keys=keys, mismatches=bad, identical=not bad, seconds=time.time() - t0)
        rbr.log(f"smoke twin {v} vs revision {rv} batches [0,{nb}): FE {g['fe']}, records {mine['r_gid'].size}, "
                f"{'IDENTICAL' if not bad else 'MISMATCH ' + str(bad)}")
    bsz = smoke_frames
    for score in f2a.SCORES:
        for B in (32, 2048):
            v = f"{score}_B{B}"
            t0 = time.time()
            acc, meta = rbr.run_variant(v, 3.0, bsz, 0, 1, code, G, threads)
            s = acc.summary(bsz)
            dt = time.time() - t0
            rep["exercise"][v] = dict(frames=s["frames"], fe=s["fe"], effort_mean=s["effort_mean"],
                                      effort_incl_mean=s["effort_incl_mean"], scored_mean=s["scored_mean"],
                                      peak_max=s["peak_max"], latency_max=s["latency_max"], seconds=dt,
                                      core_s_per_frame=dt * threads / s["frames"], readback=meta["readback"])
            rbr.log(f"smoke exercise {v}: {s['frames']} frames FE {s['fe']} effort {s['effort_mean']:.1f} "
                    f"scored {s['scored_mean']:.2f} peak {s['peak_max']} {dt:.1f}s "
                    f"({dt * threads / s['frames'] * 1e3:.2f} core-ms/frame)")
    rep["all_twins_identical"] = all(t["identical"] for t in rep["twins"].values())
    return rep


def full(root, w5g):
    raw = Path(root) / "raw" / "snr3"
    rep = dict(mode="full", twins={})
    for v, rv in f2a.REVISION_TWIN.items():
        a_js, b_js = raw / f"{v}__shard0.json", REV_RAW / f"{rv}__shard0.json"
        if not a_js.exists():
            rep["twins"][v] = dict(status="missing")
            continue
        ja, jb = json.loads(a_js.read_text()), json.loads(b_js.read_text())
        agg_bad = [k for k in AGG_KEYS if json.dumps(ja.get(k), sort_keys=True, default=str)
                   != json.dumps(jb.get(k), sort_keys=True, default=str)]
        na, nb_ = load_npz(raw / f"{v}__shard0.npz"), load_npz(REV_RAW / f"{rv}__shard0.npz")
        arr_bad = cmp_arrays(na, nb_, sorted(set(na) | set(nb_)))
        rep["twins"][v] = dict(revision=rv, fe=[ja["fe"], jb["fe"]], frames=[ja["frames"], jb["frames"]],
                               llr_digest=[ja["llr_sha1_of_batch_sha1s"], jb["llr_sha1_of_batch_sha1s"]],
                               json_mismatch=agg_bad, npz_mismatch=arr_bad, identical=not agg_bad and not arr_bad)
    if w5g:
        ov = w5g_overlap(raw, Path(w5g))
        rep["w5g"] = dict(status=("compared" if ov else "pending: no W5G role-5 ('revision') 3.0 dB B2048_W64 output "
                                  "with batch size 20000 overlapping F2A batches yet"), w5g_root=str(w5g), pairs=ov,
                          all_identical=bool(ov) and all(p["identical_errors"] for p in ov))
    rep["all_twins_identical"] = all(t.get("identical") for t in rep["twins"].values())
    return rep


def w5g_overlap(raw, w5g_raw):
    """S1_B2048 (F2A) vs B2048_W64 (W5G) on the role-5 3.0 dB batches both ran (error sets, per-frame records)."""
    out = []
    mine = sorted(raw.glob("S1_B2048__shard*.json"))
    theirs = sorted(Path(w5g_raw).glob("**/revision/snr3/B2048_W64__b*.json"))
    for ta in theirs:
        jt = json.loads(ta.read_text())
        for ma in mine:
            jm = json.loads(ma.read_text())
            if jm["batch_size"] != jt["batch_size"]:
                continue
            lo, hi = max(jm["batches"][0], jt["batches"][0]), min(jm["batches"][1], jt["batches"][1])
            if lo >= hi:
                continue
            em = {tuple(x) for x in jm["error_frames"] if lo <= x[0] < hi}
            et = {tuple(x) for x in jt["error_frames"] if lo <= x[0] < hi}
            d = dict(f2a=ma.name, w5g=str(ta), common_batches=[lo, hi], fe=[len(em), len(et)],
                     identical_errors=em == et)
            if jm["batches"] == jt["batches"]:  # same range: aggregates and per-frame arrays must be identical
                d["json_mismatch"] = [k for k in AGG_KEYS if k not in ("readback", "widths") and json.dumps(
                    jm.get(k), sort_keys=True, default=str) != json.dumps(jt.get(k), sort_keys=True, default=str)]
                d["npz_mismatch"] = cmp_arrays(load_npz(ma.with_suffix(".npz")), load_npz(ta.with_suffix(".npz")),
                                               sorted(load_npz(ma.with_suffix(".npz"))))
            out.append(d)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("smoke", "full"))
    ap.add_argument("--batches", type=int, default=2, help="smoke: stored batches [0, n) to reproduce")
    ap.add_argument("--smoke-frames", type=int, default=1500, help="smoke: frames per exercised variant")
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--root", default=str(f2a.OUT_DEF))
    ap.add_argument("--w5g", default=None, help="full: W5G results root (RESULTS/isit_w5g)")
    a = ap.parse_args()
    root = Path(a.root).resolve()
    rep = smoke(a.batches, a.smoke_frames, a.threads) if a.mode == "smoke" else full(root, a.w5g)
    root.mkdir(parents=True, exist_ok=True)
    out = root / f"bitid_{a.mode}.json"
    with open(out, "w") as f:
        json.dump(rep, f, indent=1, default=str)
    rbr.log(f"wrote {out}: all twins identical = {rep['all_twins_identical']}")
    if not rep["all_twins_identical"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
