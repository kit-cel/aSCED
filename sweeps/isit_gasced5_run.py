# pylint: disable=invalid-name
"""ISIT revision: FER + effort of 5-iteration-gated aSCED on 5G BG2 Zc 11 (132,66), >= 300 FE per point.

Decoder (realizable gate; the initial BP STOPS at the gate):
    1. plain BP with cap G = --gate-it (5): NMSA (msa, 0.75), flooding, syndrome early stop, H 88 x 154
       (= soft_asced_hamming.path_configs("bp", 0)[0] with max_iterations = G)
    2. BP converged (syndrome 0 within G it.)  -> output = BP codeword (an undetected BP error is accepted)
       BP not converged after G it.             -> ensemble decodes the SAME channel LLRs, output = ensemble output
    ensemble = soft_asced_mpg_pilot.build(scheme, 0, 0, 0) = soft_asced_hamming.ensemble_config(scheme, 0):
       asced48  : hard aSCED-48, 2 candidate-row blocks x segments [2,2,2,2,3] -> 48 paths
       asced384 : hard aSCED-384, 4 blocks x segments [5,6] -> 384 paths
       every path = NMSA 0.75 flooding BP, max 32 it. on [H; rows] with an affine offset (members unchanged
       w.r.t. sweeps/isit_gasced_run.py); full parallel, ML among the converged paths.
    channel = random codeword (msg ~ U{0,1}^k, cw = msg G mod 2: the numpy equivalent of
       base.encode_random_message, same rng draws, cross-checked on the first 20 frames of every worker call),
       BPSK/AWGN, L_c = 4 R Eb/N0, punctured VNs 0..21 +-1e-10 (soft_asced_hamming.fast_llrs).
Frame error = output != transmitted codeword on ANY of the n = 154 decoder positions (as isit_gasced_run.py).

Effort (BP iterations per transmitted frame) = gate-BP iterations actually run (<= G) + on gated frames the
ensemble's lib decoding_effort = sum over its members of iterations actually run (each <= 32). Lib =
channel-code-lib2 452b949 + cherry-pick of 387bed1 "Fix off-by-one in BP iteration_count" (branch
fix/bpcount-on-452b949, worktree /home/pj9034/channel-code-lib2/.claude/worktrees/bpcount-fix, overlay build
build/bpfix-cp312/pkg): a non-converged run reports its cap, not cap + 1. Verified (2026-12-17) bit-identical
decisions vs the 452b949 venv build and per-member effort <= 32. The runner asserts gate-BP effort <= G and
ensemble effort <= 32 x paths on every frame. No double counting: the gate BP runs once, the ensemble does not
re-run it.

Stop: frame errors >= --target-fe (300) -> "target". --max-frames is a safety net only and never stops a point
below --min-fe (200) FE ("max_frames"). --max-wall stops with "max_wall" (below_min_fe flagged in the JSON).
--pilot: cost pilot, stops at --max-wall (or at the target) whatever the FE ("pilot_wall"); output dir
<config>_pilot. Seeds: np.random.default_rng([seed, crc32(spec), round(1000 snr), round, worker]); seed fresh per
campaign (recorded).

Run with the hungry-benz-b765c0 venv python (numpy / galois / modules; the lib comes from the overlay, which this
script puts first on sys.path and asserts), cwd = beam_search worktree, NOT `uv run`:
  /home/pj9034/aSCED/.claude/worktrees/hungry-benz-b765c0/.venv/bin/python sweeps/isit_gasced5_run.py \
      --spec asced48:0:0:0 --snr 3.0 --seed 20261217
Output: RESULTS/isit_revision/gasced5/<scheme>_fp[_pilot]/snr<snr>.json (rewritten after every round).
"""
import argparse
import contextlib
import hashlib
import io
import json
import multiprocessing as mp
import os
import subprocess
import sys
import time
import zlib
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
HB = Path("/home/pj9034/aSCED/.claude/worktrees/hungry-benz-b765c0")
LIB_WT = Path("/home/pj9034/channel-code-lib2/.claude/worktrees/bpcount-fix")
LIB_PKG_DEFAULT = LIB_WT / "build/bpfix-cp312/pkg"


def _lib_pkg_from_argv():
    if "--lib-pkg" in sys.argv:
        return Path(sys.argv[sys.argv.index("--lib-pkg") + 1])
    return LIB_PKG_DEFAULT


LIB_PKG = _lib_pkg_from_argv()
os.chdir(REPO_ROOT)  # Codes/TCOM_aSCED/5G_zc=11/max_rank_5G_zc=11.npz (md5-identical in both worktrees)
sys.path.insert(0, str(HB))
sys.path.insert(0, str(LIB_PKG))  # fixed-lib overlay before site-packages

import soft_asced_hamming as M  # noqa: E402
from soft_asced_mpg_pilot import build, wilson  # noqa: E402

ccl = M.ccl
assert Path(ccl.__file__).resolve().is_relative_to(LIB_PKG.resolve()), \
    f"channel_code_lib2 imported from {ccl.__file__}, expected the overlay {LIB_PKG}"
n, k = M.n, M.k
G_INT = np.asarray(M.base.G, dtype=np.int64)
MEMBER_CAP = 32
PATHS = {"asced48": 48, "asced384": 384}


def parse(s):
    sch, b, mpg, tc = s.split(":")
    return sch, float(b), int(mpg), int(tc)


def worker(args):
    spec, snr, nframes, gate_it, seed_seq = args
    rng = np.random.default_rng(seed_seq)
    cfg = M.path_configs("bp", 0)[0]
    cfg.max_iterations = int(gate_it)
    bp = ccl.build_decoder(cfg)
    with contextlib.redirect_stdout(io.StringIO()):  # silence "Simulated num. hard aSCED paths" per round
        ens = build(*spec)
    P = PATHS[spec[0]]
    HM = gate_it + MEMBER_CAP * P + 1
    st = dict(frames=0, frame_errors=0, gated=0, bp_effort=0, ens_effort=0, bp_conv=0, bp_conv_wrong=0,
              bp_conv_at0=0, ens_converged=0, ens_not_converged=0, ens_wrong=0, ens_wrong_converged=0,
              t_bp=0.0, t_ens=0.0, t_frame=0.0, enc_checked=0)
    h_bp = np.zeros(gate_it + 1, np.int64)
    h_ens = np.zeros(HM + 1, np.int64)
    h_tot = np.zeros(HM + 1, np.int64)
    pc = time.perf_counter
    for f in range(nframes):
        t0 = pc()
        msg = rng.integers(0, 2, size=k)
        cw = (msg @ G_INT) % 2
        if f < 20:  # == base.encode_random_message (galois GF(2) product) for the same draws
            assert np.array_equal(cw, np.array(M.base.gf2(msg) @ M.base.gf2(M.base.G)).astype(np.int64))
            st["enc_checked"] += 1
        llr = M.fast_llrs(cw, snr, rng).tolist()
        t1 = pc()
        bp.decode(llr)
        it = int(bp.decoding_effort)
        conv = bool(bp.converged)
        st["t_bp"] += pc() - t1
        if it > gate_it or it < 0:
            raise RuntimeError(f"gate BP effort {it} > cap {gate_it}: wrong lib build?")
        st["frames"] += 1
        st["bp_effort"] += it
        h_bp[it] += 1
        if conv:
            ok = np.array_equal(np.array(bp.get_codeword())[:n], cw)
            st["bp_conv"] += 1
            st["bp_conv_at0"] += int(it == 0)
            st["bp_conv_wrong"] += int(not ok)
            e = 0
        else:
            t2 = pc()
            ens.decode(llr)
            e = int(ens.decoding_effort)
            econv = bool(ens.converged)
            st["t_ens"] += pc() - t2
            if e > MEMBER_CAP * P:
                raise RuntimeError(f"ensemble effort {e} > {MEMBER_CAP} x {P}: wrong lib build?")
            ok = np.array_equal(np.array(ens.get_codeword())[:n], cw)
            st["gated"] += 1
            st["ens_effort"] += e
            st["ens_converged"] += int(econv)
            st["ens_not_converged"] += int(not econv)
            st["ens_wrong"] += int(not ok)
            st["ens_wrong_converged"] += int(econv and not ok)
            h_ens[min(e, HM)] += 1
        st["frame_errors"] += int(not ok)
        h_tot[min(it + e, HM)] += 1
        st["t_frame"] += pc() - t0
    return st, dict(bp_iters=h_bp, ens_effort_gated=h_ens, total_effort=h_tot)


def pct(h, qs):
    c = np.cumsum(h)
    return {str(q): int(np.searchsorted(c, q / 100.0 * c[-1])) for q in qs} if c[-1] else {}


def summarize(tot, hist, meta, rounds, t0, stop):
    f = max(tot["frames"], 1)
    fe = tot["frame_errors"]
    lo, hi = wilson(fe, f)
    wall = time.time() - t0
    out = dict(meta, rounds=rounds, wall_s=wall, stop=stop, below_min_fe=bool(fe < meta["min_fe"]), **tot)
    out.update(
        fer=fe / f, fer_ci95=[lo, hi],
        gate_count=tot["gated"], p_gate=tot["gated"] / f,
        mean_effort=(tot["bp_effort"] + tot["ens_effort"]) / f,
        mean_effort_bp=tot["bp_effort"] / f, mean_effort_ens=tot["ens_effort"] / f,
        mean_ens_effort_given_gate=tot["ens_effort"] / max(tot["gated"], 1),
        fe_from_bp_conv_wrong=tot["bp_conv_wrong"], fe_from_ensemble=tot["ens_wrong"],
        undetected_bp_rate=tot["bp_conv_wrong"] / f,
        p_ens_wrong_given_gate=tot["ens_wrong"] / max(tot["gated"], 1),
        total_effort_pct=pct(hist["total_effort"], (50, 90, 99, 99.9, 99.99, 100)),
        ens_effort_given_gate_pct=pct(hist["ens_effort_gated"], (50, 90, 99, 100)),
        cost=dict(core_s_per_frame=tot["t_frame"] / f, bp_core_s_per_frame=tot["t_bp"] / f,
                  ens_core_s_per_gated_frame=tot["t_ens"] / max(tot["gated"], 1),
                  ens_core_s_per_ens_iteration=tot["t_ens"] / max(tot["ens_effort"], 1),
                  wall_core_s_per_frame=wall * meta["procs"] / f,
                  core_h_so_far=wall * meta["procs"] / 3600,
                  note="t_* = per-worker perf_counter sums (core-seconds inside the frame loop); "
                       "wall_core_s_per_frame = wall x procs / frames (incl. pool overhead / idle workers)"))
    out["hist"] = {k2: v.tolist() for k2, v in hist.items()}
    return out


def git(path, *args):
    try:
        return subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception:  # pylint: disable=broad-except
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True, help="scheme:bias:mpg:tc, full parallel only, e.g. asced48:0:0:0")
    ap.add_argument("--snr", type=float, required=True)
    ap.add_argument("--gate-it", type=int, default=5, help="gate BP iteration cap (BP stops here)")
    ap.add_argument("--target-fe", type=int, default=300)
    ap.add_argument("--min-fe", type=int, default=200, help="--max-frames never stops a point below this FE")
    ap.add_argument("--max-frames", type=float, default=1e10)
    ap.add_argument("--max-wall", type=float, default=40 * 3600)
    ap.add_argument("--pilot", action="store_true", help="cost pilot: stop at --max-wall whatever the FE")
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--first-chunk", type=int, default=50, help="frames per worker in round 1")
    ap.add_argument("--round-seconds", type=float, default=600.0)
    ap.add_argument("--procs", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", os.cpu_count() or 1)))
    ap.add_argument("--lib-pkg", default=str(LIB_PKG_DEFAULT), help="overlay package dir (read before import)")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    spec = parse(a.spec)
    if spec[2] != 0 or spec[0] not in PATHS:
        raise SystemExit("isit_gasced5_run.py: only full-parallel asced48 / asced384 (mpg 0) are set up")
    cfgname = f"{spec[0]}_fp" + ("_pilot" if a.pilot else "")
    out = Path(a.out) if a.out else REPO_ROOT / "RESULTS/isit_revision/gasced5" / cfgname / f"snr{a.snr:.1f}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    so = next(Path(ccl.__file__).parent.glob("channel_coding*.so"))
    mods = {m: hashlib.md5((HB / f"{m}.py").read_bytes()).hexdigest()
            for m in ("soft_asced_hamming", "soft_asced_delta_gt1", "soft_asced_mpg_pilot")}
    meta = dict(snr_db=a.snr, spec=a.spec, scheme=spec[0], mpg=spec[2], tc=spec[3], sched="fp", config=cfgname,
                gate_it=a.gate_it, member_cap=MEMBER_CAP, paths=PATHS[spec[0]], pilot=a.pilot,
                target_fe=a.target_fe, min_fe=a.min_fe, max_frames=a.max_frames, max_wall=a.max_wall,
                procs=a.procs, seed=a.seed,
                seed_rule="default_rng([seed, crc32(spec), round(1000 snr), round, worker])",
                code="5G BG2 Zc 11, H 88x154, k 66, n_tx 132, punctured VNs 0..21",
                decoder=f"BP NMSA 0.75 flooding cap {a.gate_it} (stops at the gate); not converged -> "
                        f"{spec[0]} full parallel (members NMSA 0.75 flooding cap {MEMBER_CAP}), ML among "
                        "converged; converged -> BP output",
                effort_note="iterations actually run (fixed lib counter): gate BP (<= gate_it) + ensemble members "
                            "(each <= 32) on gated frames",
                fe_rule="output != transmitted codeword on any of the 154 decoder positions",
                codeword="random (msg @ G mod 2, numpy; == base.encode_random_message, checked)",
                lib_file=ccl.__file__, lib_so=str(so), lib_so_md5=hashlib.md5(so.read_bytes()).hexdigest(),
                lib_commit=git(LIB_WT, "rev-parse", "HEAD"),
                lib_branch=git(LIB_WT, "rev-parse", "--abbrev-ref", "HEAD"),
                lib_src_dirty=bool(git(LIB_WT, "status", "--porcelain", "--", "src", "include")),
                lib_base="452b949 + cherry-pick 387bed1 (BP iteration_count off-by-one fix)",
                hungry_benz_commit=git(HB, "rev-parse", "HEAD"), module_md5=mods,
                runner_md5=hashlib.md5(Path(__file__).read_bytes()).hexdigest(), python=sys.executable,
                host=os.uname().nodename, slurm_job=os.environ.get("SLURM_JOB_ID"),
                slurm_task=os.environ.get("SLURM_ARRAY_TASK_ID"))
    t0 = time.time()
    tot, hist, rounds, chunk, stop = None, None, 0, a.first_chunk, "running"
    key = zlib.crc32(a.spec.encode())
    print(json.dumps(meta), flush=True)
    with mp.get_context("fork").Pool(a.procs) as pool:
        while True:
            rounds += 1
            tr = time.time()
            args = [(spec, a.snr, chunk, a.gate_it, [a.seed, key, int(round(a.snr * 1000)), rounds, i])
                    for i in range(a.procs)]
            for st, h in pool.map(worker, args):
                if tot is None:
                    tot, hist = st, h
                else:
                    tot = {k2: tot[k2] + st[k2] for k2 in tot}
                    hist = {k2: hist[k2] + h[k2] for k2 in hist}
            fe = tot["frame_errors"]
            wall = time.time() - t0
            if fe >= a.target_fe:
                stop = "target"
            elif a.pilot and wall >= a.max_wall:
                stop = "pilot_wall"
            elif tot["frames"] >= a.max_frames and fe >= a.min_fe:
                stop = "max_frames"
            elif wall >= a.max_wall:
                stop = "max_wall"
            res = summarize(tot, hist, meta, rounds, t0, stop)
            tmp = out.with_suffix(".tmp")
            tmp.write_text(json.dumps(res, indent=1))
            tmp.replace(out)
            dt = max(time.time() - tr, 1e-3)
            print(f"round {rounds}: frames {tot['frames']:.3e} FE {fe} p_gate {res['p_gate']:.4f} effort "
                  f"{res['mean_effort']:.3f} (bp {res['mean_effort_bp']:.3f} ens {res['mean_effort_ens']:.3f}) "
                  f"[{dt:.0f}s, chunk {chunk}]", flush=True)
            if stop != "running":
                break
            # next chunk: aim at the remaining FE (+15%), at most round_seconds per round and 20x growth;
            # a pilot additionally never plans past its wall budget
            by_time = chunk * a.round_seconds / dt
            if a.pilot:
                by_time = min(by_time, chunk * max(a.max_wall - (time.time() - t0), 0.05 * dt) / dt)
            if fe > 0:
                need = (a.target_fe - fe) * tot["frames"] / fe * 1.15 / a.procs
                chunk = int(max(20, min(need, by_time, chunk * 20)))
            else:
                chunk = int(max(20, min(by_time, chunk * 20)))
    print(f"-> {out}", flush=True)


if __name__ == "__main__":
    main()
