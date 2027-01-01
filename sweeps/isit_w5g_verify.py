# pylint: disable=invalid-name
"""W5G verification + cost pilot (docs/isit/width_round/w5g/STATUS.md).

(L) library: channel-code-lib2 @06e3651 NOMS overlay, .so md5 26032045... (isit_rev_beam_run.check_lib("abl")).
(C) readback: every W5G variant at 2.0-4.5 dB builds through isit_rev_beam_run.build_config; B256's readback and
    config row equal the stored ones of RESULTS/isit_revision/beam (3.0 / 3.5 / 4.0 / 4.5 dB); the width variants
    differ from B256 only in beam_width / first_prune_width.
(F) frames: the LLR hash chain (sha1 over per-batch sha1s) of stream "revision" (role 5) over the FULL stored batch
    range of the published B256 points at 3.0 / 3.5 / 4.0 dB equals the stored llr_sha1_of_batch_sha1s.
(I) bit identity: this code path (isit_w5g_run.run_one) re-decodes B256 on stored batches and reproduces the stored
    per-frame records exactly (gid, ok, conv, outcome, effort, scored, latency, peak, # splits / rounds / prunes,
    per-step candidates), the non-split effort histogram rows, and the error frames (LLR, sent word, output, class):
    3.0 dB batches 0-2, 3.5 dB batches 0-1, 4.0 dB the first two batches with a frame error, 4.5 dB the first one.
(P) cost pilot on the separate stream "w5g_pilot" (role 13; never used for a reported number): every variant at
    2.0 / 3.0 / 4.0 dB -> seconds, frames/s, BP it./s -> RESULTS/isit_w5g/verify/pilot.json.
Writes RESULTS/isit_w5g/verify/verdict.json; exit code 1 unless (L), (C), (F), (I) all pass.
NOT `uv run`.
"""
import argparse
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import isit_w5g_run as w5  # noqa: E402

rbr, itc = w5.rbr, w5.itc
REV = Path(rbr.__file__).resolve().parent.parent / "RESULTS" / "isit_revision" / "beam"
REC = ("gid", "ok", "conv", "outcome", "effort", "scored", "latency", "peak", "n_splits", "n_rounds", "n_prune")
ERR = ("gid", "llr", "cw", "dec", "outcome")


def stored(snr, variant="B256", shard=0):
    js = REV / "raw" / f"snr{snr:g}" / f"{variant}__shard{shard}.json"
    with open(js) as f:
        r = json.load(f)
    return r, dict(np.load(js.with_suffix(".npz")))


def check_readback():
    out, ok = {}, True
    for snr in (2.0, 2.5, 3.0, 3.5, 4.0, 4.5):
        rbs = {}
        for v in w5.WIDTHS:
            row, _code, _cfg, rb, (W, W0) = rbr.build_config(v, snr)
            assert (W, W0) == w5.WIDTHS[v]
            rbs[v] = (row, rb)
        base_row, base_rb = rbs["B256"]
        diffs = {}
        for v, (row, rb) in rbs.items():
            d = sorted(k for k in set(rb) | set(base_rb) if rb.get(k) != base_rb.get(k))
            dr = sorted(k for k in set(row) | set(base_row) if row.get(k) != base_row.get(k))
            diffs[v] = dict(readback=d, row=dr)
            if v != "B256":
                good = set(d) <= {"beam_width", "first_prune_width"} and set(dr) <= {"beam_width",
                                                                                  "first_prune_width", "variant"}
                ok &= good
        ent = dict(diffs=diffs, readback_B256=base_rb)
        if snr >= 3.0:
            r, _ = stored(snr)
            srb = json.loads(json.dumps(r["readback"]))
            mine = json.loads(json.dumps(base_rb, default=str))
            same_rb = srb == mine
            srow = {k: v for k, v in r["config_row"].items()}
            same_row = srow == {k: str(v) for k, v in base_row.items()}
            ent.update(stored_readback_equal=same_rb, stored_row_equal=same_row,
                       stored_rb_diff=sorted(k for k in set(srb) | set(mine) if srb.get(k) != mine.get(k)),
                       stored_row_diff=sorted(k for k in set(srow) | set(base_row) if srow.get(k) != str(base_row.get(k))))
            ok &= same_rb and same_row
        out[f"{snr:g}"] = ent
    return ok, out


def llr_chain(code, G, snr, bsz, b0, b1, workers=16):
    def one(b):
        _cw, llr, _lc = itc.frames(code, G, snr, "revision", b, bsz)
        return hashlib.sha1(np.ascontiguousarray(llr).data).digest()
    sha = hashlib.sha1()
    with ThreadPoolExecutor(workers) as ex:
        for d in ex.map(one, range(b0, b1)):
            sha.update(d)
    return sha.hexdigest()


def check_frames(code, G):
    out, ok = {}, True
    for snr in (3.0, 3.5, 4.0):
        r, _ = stored(snr)
        b0, b1 = r["batches"]
        t = time.time()
        h = llr_chain(code, G, snr, r["batch_size"], b0, b1)
        good = h == r["llr_sha1_of_batch_sha1s"]
        ok &= good
        out[f"{snr:g}"] = dict(batches=[b0, b1], batch_size=r["batch_size"], stored=r["llr_sha1_of_batch_sha1s"],
                               recomputed=h, equal=good, seconds=time.time() - t)
        rbr.log(f"(F) {snr} dB batches [{b0},{b1}) x {r['batch_size']}: LLR chain equal = {good}")
    return ok, out


def restrict(arr, g0, g1):
    """Stored per-frame records / error frames with g0 <= gid < g1 (+ their per-step candidates)."""
    gid = arr["r_gid"].astype(np.int64)
    m = (gid >= g0) & (gid < g1)
    npr = arr["r_n_prune"].astype(np.int64)
    off = np.r_[0, np.cumsum(npr)]
    sc = np.concatenate([arr["r_step_cand"][off[i]:off[i + 1]] for i in np.flatnonzero(m)]) if m.any() \
        else np.zeros(0, arr["r_step_cand"].dtype)
    rec = {k: arr["r_" + k][m] for k in REC}
    rec["step_cand"] = sc
    eg = arr["e_gid"].astype(np.int64)
    me = (eg >= g0) & (eg < g1)
    err = {k: arr["e_" + k][me] for k in ERR}
    return rec, err


def compare(new_arr, st_arr, b0, b1, bsz, st_b0):
    g0, g1 = b0 * bsz, b1 * bsz
    rec_s, err_s = restrict(st_arr, g0, g1)
    rec_n, err_n = restrict(new_arr, g0, g1)
    res = {}
    for k in rec_s:
        res["r_" + k] = bool(rec_s[k].shape == rec_n[k].shape and np.array_equal(rec_s[k], rec_n[k]))
    for k in err_s:
        res["e_" + k] = bool(err_s[k].shape == err_n[k].shape and np.array_equal(err_s[k], err_n[k]))
    res["ns_hist"] = bool(np.array_equal(st_arr["ns_hist"][b0 - st_b0:b1 - st_b0], new_arr["ns_hist"]))
    return all(res.values()), res, dict(split_frames=int(rec_n["gid"].size), fe=int(err_n["gid"].size))


def check_identity(code, G, pv, num_threads):
    out, ok = {}, True
    plan = []
    for snr, rng in ((3.0, [(0, 3)]), (3.5, [(0, 2)])):
        plan += [(snr, b0, b1) for b0, b1 in rng]
    for snr, n in ((4.0, 2), (4.5, 1)):
        r, _ = stored(snr)
        eb = sorted({int(b) for b, _i, _c in r["error_frames"]})[:n]
        plan += [(snr, b, b + 1) for b in eb]
    for snr, b0, b1 in plan:
        r, arr = stored(snr)
        bsz, st_b0 = r["batch_size"], r["batches"][0]
        res, acc = w5.run_one("B256", "revision", snr, bsz, b0, b1, code, G, num_threads, w5.OUT, pv, save=False)
        good, detail, cnt = compare(acc.arrays(), arr, b0, b1, bsz, st_b0)
        ok &= good
        out[f"{snr:g}_b{b0}_{b1}"] = dict(equal=good, fields=detail, counts=cnt, frames=res["frames"],
                                          fe=res["fe"], seconds=res["seconds"])
        rbr.log(f"(I) {snr} dB batches [{b0},{b1}) x {bsz}: identical = {good} ({cnt})")
    return ok, out


PILOT = ((2.0, 2000, 2), (3.0, 20000, 1), (4.0, 200000, 1))


def pilot(code, G, pv, num_threads):
    out = {}
    for snr, bsz, nb in PILOT:
        for v in ("B256", "B256_W128", "B2048_W64", "B2048_W1024"):
            res, _ = w5.run_one(v, "w5g_pilot", snr, bsz, 0, nb, code, G, num_threads, w5.OUT, pv)
            f = res["frames"]
            out[f"{v}@{snr:g}"] = dict(frames=f, fe=res["fe"], seconds=res["seconds"], t_beam=res["t_beam"],
                                       effort_mean=res["effort_mean"], effort_incl_mean=res["effort_incl_mean"],
                                       split_fraction=res["split_fraction"], peak_max=res["peak_max"],
                                       latency_max=res["latency_max"], effort_max=res["percentiles"]["effort"]["max"],
                                       core_s_per_frame=res["seconds"] * num_threads / f,
                                       it_incl_per_core_s=res["effort_incl_mean"] * f / (res["seconds"] * num_threads))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "32")))
    ap.add_argument("--skip-pilot", action="store_true")
    a = ap.parse_args()
    vdir = w5.OUT / "verify"
    vdir.mkdir(parents=True, exist_ok=True)
    pv = w5.provenance()
    code = itc.build_code(rbr.CODE)
    G = itc.generator(code)
    verdict = dict(L=dict(ok=True, provenance=pv), slurm_job=os.environ.get("SLURM_JOB_ID"),
                   node=os.environ.get("SLURMD_NODENAME"), num_threads=a.num_threads)
    okC, verdict["C"] = check_readback()
    rbr.log(f"(C) readback ok = {okC}")
    okF, verdict["F"] = check_frames(code, G)
    okI, verdict["I"] = check_identity(code, G, pv, a.num_threads)
    verdict["pass"] = bool(okC and okF and okI)
    verdict["summary"] = dict(L=True, C=okC, F=okF, I=okI)
    with open(vdir / "verdict.json", "w") as f:
        json.dump(verdict, f, indent=1, default=str)
    rbr.log(f"verdict: {verdict['summary']} -> pass = {verdict['pass']}")
    if verdict["pass"] and not a.skip_pilot:
        p = pilot(code, G, pv, a.num_threads)
        with open(vdir / "pilot.json", "w") as f:
            json.dump(dict(stream="w5g_pilot (role 13)", num_threads=a.num_threads,
                           node=os.environ.get("SLURMD_NODENAME"), slurm_job=os.environ.get("SLURM_JOB_ID"),
                           points=p), f, indent=1)
        rbr.log("pilot written")
    sys.exit(0 if verdict["pass"] else 1)


if __name__ == "__main__":
    main()
