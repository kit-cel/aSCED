# pylint: disable=invalid-name
"""P0 of the transfer study: self-checking smoke job.  Exit status 0 only if ALL checks pass, so P1
(sbatch --dependency=afterok:<P0>) never starts on a broken setup.  Verdict: <out>/verdict.json.

  (L) library provenance: the overlay NOMS build of channel-code-lib2 feature/isit-transfer-noms @06e3651 is the
      loaded library (md5), tracked lib tree clean; the published build (.venv-isit) md5 is the recorded one.
  (a) decision reproduction: for all 4 codes (BG2 (132,66) at 2.0 / 3.0 dB, ZC6 (78,60) 5.125, CCSDS (128,64) 3.0,
      CCSDS (256,128) 3.0) the PUBLISHED manifest row on the PUBLISHED .so and the transfer row built with explicit
      parameters (alpha 2, beta 5, T 155, ms_scale 0.75, ms_offset 0) on the overlay .so give bit-identical
      per-frame decisions and counters on a fixed sample (codewords, conv, oracle outcome, effort, latency, scored
      candidates, peak paths, split types); the transfer readback must equal the frozen values.
  (b) beta/T replay: for all 4 codes and 3 (alpha, ms_scale) variants, the compact beta=0 / T=155 dump (written to
      .npz and re-read, 2 batches -> frame-id offsets exercised) replays per-frame output and BP effort EXACTLY
      equal to direct decodes on the same frames for beta in {0,1,2,3,5,8} x T in {155,105,55,25}.
  (p) pairing: frames are a pure function of (code, snr, role, batch) (regenerated hash equal), identical across
      variants (dump hashes equal), distinct across batches and across the repro / search roles.
Run (via sweeps/isit_transfer_p0.sbatch):
  PYTHONPATH=<overlay pkg> .venv-isit/bin/python sweeps/isit_transfer_p0.py --out RESULTS/isit_transfer/p0
NOT `uv run`.
"""
import argparse
import json
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

import numpy as np

import isit_transfer_common as itc
import isit_transfer_dump as dm

PUBLISHED_SO_MD5 = "7ec9fab9c94a6c9000303ccf72653521"  # .venv-isit == lib build/cp313-cp313-linux_x86_64 (38c9c66)
REPRO_FRAMES = {"bg2_2.0": 4000, "bg2_3.0": 8000, "zc6_5.125": 200000, "c128_3.0": 8000, "c256_3.0": 4000}
REPLAY_CASES = [("BG2_132_66", 2.0, 1000), ("ZC6_78_60", 4.875, 25000), ("CCSDS_128_64", 3.0, 2000),
                ("CCSDS_256_128", 3.0, 1500)]  # (code, snr, frames per batch); 2 batches each
REPLAY_VARIANTS = [dict(alpha=2.0, ms_scale=0.75), dict(alpha=0.0, ms_scale=1.0), dict(alpha=4.0, ms_scale=0.6)]
BETAS, TS = (0.0, 1.0, 2.0, 3.0, 5.0, 8.0), (155, 105, 55, 25)


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def check_lib():
    pv = itc.provenance()
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    code = ("import sys; sys.path.insert(0, %r); import isit_transfer_common as itc, json; "
            "print(json.dumps(itc.provenance()))" % str(itc.SWEEPS))
    pub = json.loads(subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True,
                                    check=True, cwd=str(itc.SWEEPS.parent)).stdout.strip().splitlines()[-1])
    ok = (pv["so_md5"] == itc.OVERLAY_SO_MD5 and pv["lib_head"].startswith(itc.LIB_COMMIT)
          and not pv["lib_tracked_dirty"] and pub["so_md5"] == PUBLISHED_SO_MD5)
    return dict(passed=bool(ok), overlay=pv, published_so=pub["so_path"], published_so_md5=pub["so_md5"])


def check_a(out, nt):
    import isit_transfer_repro_check as rc
    d = out / "repro"
    res = {}
    env_pub = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env_ovl = dict(os.environ, PYTHONPATH=str(itc.OVERLAY_PKG))
    script = str(itc.SWEEPS / "isit_transfer_repro_check.py")
    for case in rc.CASES:
        nfr = str(REPRO_FRAMES[case])
        t0 = time.time()
        for mode, env in (("orig", env_pub), ("transfer", env_ovl)):
            subprocess.run([sys.executable, script, mode, "--case", case, "--out", str(d), "--num-threads", str(nt),
                            "--frames", nfr], env=env, check=True, cwd=str(itc.SWEEPS.parent))
        cmp = subprocess.run([sys.executable, script, "compare", "--a", str(d / f"{case}_orig.npz"),
                              "--b", str(d / f"{case}_transfer.npz")], env=env_ovl, check=True, capture_output=True,
                             text=True, cwd=str(itc.SWEEPS.parent))
        c = json.loads(cmp.stdout)
        mo = json.load(open(d / f"{case}_orig.json"))
        mt = json.load(open(d / f"{case}_transfer.json"))
        rb = mt["readback"]
        rb_ok = (rb["alpha"] == 2.0 and rb["bethe_msg_weight"] == 1.0 and len(rb["nonzero_weights"]) == 2
                 and abs(rb["accept_max_discrepancy"] - 5.0 * mt["L_c"]) < 1e-12 and rb["T"] == 155
                 and rb["ms_scale"] == 0.75 and rb["ms_offset"] == 0.0 and rb["cn_update_type"] == "msa")
        libs_ok = (mo["provenance"]["so_md5"] == PUBLISHED_SO_MD5 and mt["provenance"]["so_md5"] == itc.OVERLAY_SO_MD5)
        res[case] = dict(passed=bool(c["all_equal"] and rb_ok and libs_ok), all_equal=c["all_equal"],
                         fields=c["equal"], readback_ok=rb_ok, libs_ok=libs_ok, frames=int(nfr), orig=c["a"],
                         transfer=c["b"], accept_orig=mo["readback"]["accept_max_discrepancy"],
                         accept_transfer=rb["accept_max_discrepancy"], seconds=time.time() - t0)
        log("check_a", case, json.dumps({k: res[case][k] for k in ("passed", "all_equal", "readback_ok", "libs_ok")}))
    return dict(passed=all(r["passed"] for r in res.values()), cases=res)


def check_b(out, nt):
    d = out / "replay"
    d.mkdir(parents=True, exist_ok=True)
    res, hashes = [], {}
    for code_name, snr, bsz in REPLAY_CASES:
        code = itc.build_code(code_name)
        G = itc.generator(code)
        L_c = itc.lc(code, snr)
        batches = [11, 12]
        fr = [itc.frames(code, G, snr, "repro", b, bsz) for b in batches]
        cw = np.concatenate([f[0] for f in fr])
        llr = np.concatenate([f[1] for f in fr])
        for v in REPLAY_VARIANTS:
            p = dict(itc.TRANSFER, **v)
            t0 = time.time()
            dd, meta = dm.run_batches(code, snr, p, "repro", batches, batch_size=bsz, num_threads=nt, G=G)
            f = d / f"{code_name}_snr{snr:g}_a{p['alpha']:g}_s{p['ms_scale']:g}.npz"
            np.savez_compressed(f, **dd)
            dd = dict(np.load(f))
            hashes.setdefault(code_name, []).append(list(dd["batch_sha1"]))
            R = dm.Replayer(dd)
            grid = []
            for T in TS:
                for beta in BETAS:
                    ok_r, eff_r = dm.dense(dd, *R.frame_level(beta, T))
                    _, cfg = itc.config_from_row(itc.make_row(code, snr, dict(p, beta=beta, T=T)))
                    r = itc.decode(cfg, cw, llr, L_c, num_threads=nt)
                    agg = R.aggregate(beta, T)
                    eq = bool(np.array_equal(ok_r, r["ok"]) and np.array_equal(eff_r, r["effort"])
                              and agg["fe"] == int((~r["ok"]).sum()) and agg["effort_sum"] == int(r["effort"].sum()))
                    grid.append(dict(T=T, beta=beta, equal=eq, fe_direct=int((~r["ok"]).sum()), fe_replay=agg["fe"],
                                     effort_direct=int(r["effort"].sum()), effort_replay=agg["effort_sum"]))
            rr = dict(code=code_name, snr=snr, frames=2 * bsz, variant=v, passed=all(g["equal"] for g in grid),
                      recorded=int(len(dd["rec_gid"])), npz_bytes=f.stat().st_size, seconds=time.time() - t0,
                      readback=meta["readback"], grid=grid)
            res.append(rr)
            log("check_b", code_name, snr, v, "passed", rr["passed"], "rec", rr["recorded"], f"{rr['seconds']:.0f}s")
    return dict(passed=all(r["passed"] for r in res), cases=res), hashes


def check_p(hashes):
    out = {}
    code = itc.build_code("CCSDS_128_64")
    G = itc.generator(code)
    h = lambda role, b: dm.batch_hash(*itc.frames(code, G, 3.5, role, b, 500)[:2])  # noqa: E731
    out["regenerate_equal"] = h("search", 0) == h("search", 0)
    out["batches_differ"] = h("search", 0) != h("search", 1)
    out["roles_differ"] = len({h(r, 0) for r in itc.ROLE_ID}) == len(itc.ROLE_ID)
    out["variants_share_frames"] = all(all(x == hs[0] for x in hs) for hs in hashes.values())
    out["passed"] = all(out.values())
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="RESULTS/isit_transfer/p0")
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "32")))
    ap.add_argument("--quick", action="store_true", help="local code-path test only (tiny samples; not a verdict)")
    a = ap.parse_args()
    if a.quick:
        global REPRO_FRAMES, REPLAY_CASES, BETAS, TS  # pylint: disable=global-statement
        REPRO_FRAMES = {k: max(200, v // 40) for k, v in REPRO_FRAMES.items()}
        REPLAY_CASES = [(c, s, max(100, b // 20)) for c, s, b in REPLAY_CASES]
        BETAS, TS = (0.0, 3.0, 5.0), (155, 55)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    verdict = dict(stage="P0" + (" QUICK (not a verdict)" if a.quick else ""), started=time.strftime("%Y-%m-%d %H:%M:%S"), num_threads=a.num_threads,
                   slurm_job=os.environ.get("SLURM_JOB_ID"))
    checks = {}
    try:
        checks["lib"] = check_lib()
        log("lib", checks["lib"]["passed"])
        checks["a_reproduction"] = check_a(out, a.num_threads)
        checks["b_replay"], hashes = check_b(out, a.num_threads)
        checks["p_pairing"] = check_p(hashes)
    except Exception:  # any crash = fail
        checks["exception"] = dict(passed=False, traceback=traceback.format_exc())
        log(checks["exception"]["traceback"])
    verdict.update(checks=checks, passed=all(c.get("passed") for c in checks.values()) and len(checks) == 4,
                   seconds=time.time() - t0, provenance=itc.provenance())
    json.dump(verdict, open(out / "verdict.json", "w"), indent=1, default=str)
    log("P0 VERDICT", "PASS" if verdict["passed"] else "FAIL", {k: c.get("passed") for k, c in checks.items()})
    sys.exit(0 if verdict["passed"] else 1)


if __name__ == "__main__":
    main()
