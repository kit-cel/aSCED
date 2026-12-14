# pylint: disable=invalid-name
"""ISIT baseline: FER + effort of BP-gated aSCED-48 on 5G BG2 Zc 11 (132,66), >= 300 FE per point,
with the per-path iteration cap RAISED to --max-iter (default 155 = the beam's per-path budget T) for every
ensemble member AND the gate BP. Copy of sweeps/isit_gasced_run.py (job 607673, cap 32) with only the cap changed
(soft_asced_delta_gt1.BP_DEFAULTS["max_iterations"] is set before any decoder is built; everything below that
says "32" / "33" reads cap / cap + 1). Output: RESULTS/isit_baselines/gasced_it<cap>/.


Reproduces the [GATED] decoder of the ISIT handoff (docs/isit/ISIT_HANDOFF_beam_search.md §6.4; HO §5), whose
efforts 36.8 / 11.4 / 5.14 / 3.64 (BP-fail gate) and 160 / 56.5 / 16.9 / 5.87 (8-it gate) came from
hungry-benz-b765c0/soft_asced_gated.py (cost only, 5024 gated frames, no FER). Same modules, same lib build:
    plain BP  = soft_asced_hamming.path_configs("bp", 0)[0]: NMSA (msa, 0.75), flooding, syndrome early stop,
                max 32 iterations, H 88 x 154 (soft_asced_delta_gt1.BP_DEFAULTS)
    ensemble  = soft_asced_mpg_pilot.build(scheme, 0, mpg, tc) = soft_asced_hamming.ensemble_config("asced48", 0):
                hard aSCED-48, 2 candidate-row blocks x segments [2,2,2,2,3] -> 48 paths, each path = the same BP
                (32 it max) on [H; rows] with an affine offset; mpg 0 = full parallel (all 48 paths, ML among the
                converged = the [GATED] decoder); mpg 16 tc 6 = fixed_sequential groups of 16, stop after the group
                in which >= 6 paths converged (the [REF] aSCED-48 schedule of reproduce_fig3_..._sequential.py)
    channel   = random codeword (base.encode_random_message), BPSK/AWGN, L_c = 4 R Eb/N0, punctured VNs 0..21
                +-1e-10 (soft_asced_hamming.fast_llrs)

Two gates evaluated PAIRED on the same frames (the ensemble is deterministic, so it is run once per frame that
either gate opens):
    bpfail  (= "BP first, aSCED-48 only on BP failure"): output BP if BP converged (syndrome 0 within 32 it.),
            else the ensemble output. Realizable version of [GATED]'s BP-fail row ([GATED] counted the ensemble
            on frames with BP output != transmitted word, i.e. additionally on frames where BP converged to a wrong
            word after > 8 it.; those frames are counted here as `bp_conv_wrong_slow`).
    gate8   (Ziv rule, [GATED] 8-it row): output BP if BP converged within 8 iterations, else the ensemble output.
Frame error = decoder output != transmitted codeword on ANY of the n = 154 positions (incl. punctured), as
Simulation_Env / soft_asced_gated.py count it.

Effort (BP iterations per transmitted frame, summed over all executed BP runs) = lib `decoding_effort`, i.e. the
[GATED] / [REF] convention: a NON-converged BP run counts 33 (= cap + 1, lib off-by-one of channel-code-lib2
@452b949), the ensemble effort is the lib's sum over executed paths (same convention per path).
`bp_effort_corrected` additionally counts min(it, 32) for the plain BP stage (iterations actually run).
Histograms (exact, per frame): BP iterations (raw lib value 0..33), ensemble effort per gated frame, total per-frame
effort for each gate (bins 0..HMAX, last bin = overflow).

Ungated check (as hungry-benz soft_asced_bpfirst_fer.py): the ensemble is also run on every frame where BP converged
to a wrong word (would the ungated ensemble fix it?) and on a 1/<check_every> sample of BP-correct frames (does the
ensemble ever break a BP-correct frame?) -> ungated_fer_est. These extra runs are NOT counted in any effort.

Stop: both gates >= --target-fe frame errors, or frames >= --max-frames (1e10, safety only), or --max-wall.
Seeds: np.random.default_rng([seed, crc32(spec), round(1000 snr), round, worker]) (fresh; [GATED] / bpfirst used
integer seeds 1000+i).

Run with the hungry-benz worktree venv (the lib build that produced [GATED]), cwd = beam_search worktree:
  /home/pj9034/aSCED/.claude/worktrees/hungry-benz-b765c0/.venv/bin/python sweeps/isit_gasced_run.py \
      --spec asced48:0:0:0 --snr 3.0
Output: RESULTS/isit_baselines/gasced/<scheme>_<sched>/snr<snr>.json (rewritten after every round).
"""
import argparse
import hashlib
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
os.chdir(REPO_ROOT)  # Codes/TCOM_aSCED/5G_zc=11/max_rank_5G_zc=11.npz (md5-identical in both worktrees)
sys.path.insert(0, str(HB))

import soft_asced_hamming as M  # noqa: E402
from soft_asced_mpg_pilot import build, wilson  # noqa: E402

n = M.n
MAX_ITER = 155
HMAX = 49 * (MAX_ITER + 1) + 50  # per-frame total effort histogram bins (49 BP runs x (cap+1) max)


def set_cap(cap):
    M.base.BP_DEFAULTS["max_iterations"] = int(cap)


def parse(s):
    sch, b, mpg, tc = s.split(":")
    return sch, float(b), int(mpg), int(tc)


def worker(args):
    spec, snr, nframes, check_every, seed_seq, cap = args
    set_cap(cap)
    rng = np.random.default_rng(seed_seq)
    bp = M.ccl.build_decoder(M.path_configs("bp", 0)[0])
    ens = build(*spec)
    st = dict(frames=0, bp_effort=0.0, bp_effort_corrected=0.0, bp_not_converged=0, bp_conv_wrong=0,
              bp_conv_wrong_slow=0, bp_conv_slow=0, ens_runs=0,
              fe_bpfail=0, ens_effort_bpfail=0.0, gated_bpfail=0,
              fe_gate8=0, ens_effort_gate8=0.0, gated_gate8=0,
              ens_wrong_notconv=0, undetected_ens_wrong=0, checked=0, checked_ens_wrong=0)
    h_bp = np.zeros(cap + 2, np.int64)
    h_ens = np.zeros(HMAX + 1, np.int64)
    h_tot_bpfail = np.zeros(HMAX + 1, np.int64)
    h_tot_gate8 = np.zeros(HMAX + 1, np.int64)
    for _ in range(nframes):
        st["frames"] += 1
        cw = M.base.encode_random_message(rng)[1]
        llr = M.fast_llrs(cw, snr, rng).tolist()
        bp.decode(llr)
        it = int(bp.decoding_effort)
        conv = bool(bp.converged)
        st["bp_effort"] += it
        st["bp_effort_corrected"] += min(it, cap)
        h_bp[min(it, cap + 1)] += 1
        bp_ok = conv and np.array_equal(np.array(bp.get_codeword())[:n], cw)
        st["bp_not_converged"] += int(not conv)
        st["bp_conv_wrong"] += int(conv and not bp_ok)
        st["bp_conv_slow"] += int(conv and it > 8)
        st["bp_conv_wrong_slow"] += int(conv and not bp_ok and it > 8)
        open8 = (not conv) or it > 8
        e, ens_ok = 0, None
        if open8 or (conv and not bp_ok):
            ens.decode(llr)
            e = int(ens.decoding_effort)
            ens_ok = np.array_equal(np.array(ens.get_codeword())[:n], cw)
            st["ens_runs"] += 1
        elif check_every and rng.random() < 1.0 / check_every:  # BP correct within 8 it.
            ens.decode(llr)
            st["checked"] += 1
            st["checked_ens_wrong"] += int(not np.array_equal(np.array(ens.get_codeword())[:n], cw))
        if conv and not bp_ok:
            st["undetected_ens_wrong"] += int(not ens_ok)
        if conv and it > 8 and bp_ok and check_every and rng.random() < 1.0 / check_every:
            st["checked"] += 1  # slow-but-correct BP frames: ensemble already ran (gate8)
            st["checked_ens_wrong"] += int(not ens_ok)
        # gate "bpfail": ensemble iff BP not converged
        if not conv:
            st["gated_bpfail"] += 1
            st["ens_effort_bpfail"] += e
            st["fe_bpfail"] += int(not ens_ok)
            st["ens_wrong_notconv"] += int(not ens_ok)
            h_tot_bpfail[min(it + e, HMAX)] += 1
            h_ens[min(e, HMAX)] += 1
        else:
            st["fe_bpfail"] += int(not bp_ok)
            h_tot_bpfail[min(it, HMAX)] += 1
        # gate8: ensemble iff BP not converged within 8 iterations
        if open8:
            st["gated_gate8"] += 1
            st["ens_effort_gate8"] += e
            st["fe_gate8"] += int(not ens_ok)
            h_tot_gate8[min(it + e, HMAX)] += 1
        else:
            st["fe_gate8"] += int(not bp_ok)
            h_tot_gate8[min(it, HMAX)] += 1
    return st, dict(bp_iters=h_bp, ens_effort_bpfail_gated=h_ens, total_effort_bpfail=h_tot_bpfail,
                    total_effort_gate8=h_tot_gate8)


def pct(h, qs):
    c = np.cumsum(h)
    return {str(q): int(np.searchsorted(c, q / 100.0 * c[-1])) for q in qs} if c[-1] else {}


def summarize(tot, hist, meta, rounds, t0, stop):
    f = tot["frames"]
    out = dict(meta, rounds=rounds, wall_s=time.time() - t0, stop=stop, **tot)
    bp_ok_fast = f - tot["gated_gate8"] - (tot["bp_conv_wrong"] - tot["bp_conv_wrong_slow"])
    p_break = tot["checked_ens_wrong"] / tot["checked"] if tot["checked"] else 0.0
    out["ungated_fer_est"] = (tot["ens_wrong_notconv"] + tot["undetected_ens_wrong"]
                              + p_break * (f - tot["bp_not_converged"] - tot["bp_conv_wrong"])) / f
    out["p_ens_breaks_bp_correct"] = p_break
    out["mean_bp_iters"] = tot["bp_effort"] / f
    out["mean_bp_iters_corrected"] = tot["bp_effort_corrected"] / f
    out["bp_fer"] = (tot["bp_not_converged"] + tot["bp_conv_wrong"]) / f
    out["undetected_rate"] = tot["bp_conv_wrong"] / f
    for g in ("bpfail", "gate8"):
        fe = tot[f"fe_{g}"]
        lo, hi = wilson(fe, f)
        out[g] = dict(frame_errors=fe, fer=fe / f, fer_ci95=[lo, hi], p_gate=tot[f"gated_{g}"] / f,
                      effort=tot["bp_effort"] / f + tot[f"ens_effort_{g}"] / f,
                      effort_bp_corrected=tot["bp_effort_corrected"] / f + tot[f"ens_effort_{g}"] / f,
                      mean_ens_effort_given_gate=tot[f"ens_effort_{g}"] / max(tot[f"gated_{g}"], 1),
                      total_effort_pct=pct(hist[f"total_effort_{g}"], (50, 90, 99, 99.9, 99.99, 100)))
    out["hist"] = {k: v.tolist() for k, v in hist.items()}
    out["bp_ok_fast_frames"] = bp_ok_fast
    return out


def git_rev(path):
    try:
        return subprocess.run(["git", "-C", str(path), "rev-parse", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception:  # pylint: disable=broad-except
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True, help="scheme:bias:mpg:tc, e.g. asced48:0:0:0 (full parallel)")
    ap.add_argument("--snr", type=float, required=True)
    ap.add_argument("--target-fe", type=int, default=300)
    ap.add_argument("--max-frames", type=float, default=1e10)
    ap.add_argument("--max-wall", type=float, default=40 * 3600)
    ap.add_argument("--check-every", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=20261210)
    ap.add_argument("--first-chunk", type=int, default=100, help="frames per worker in round 1")
    ap.add_argument("--round-seconds", type=float, default=600.0)
    ap.add_argument("--max-iter", type=int, default=MAX_ITER)
    ap.add_argument("--procs", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", os.cpu_count() or 1)))
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    spec = parse(a.spec)
    set_cap(a.max_iter)
    sched = "fp" if spec[2] == 0 else f"mpg{spec[2]}_tc{spec[3]}"
    out = Path(a.out) if a.out else REPO_ROOT / f"RESULTS/isit_baselines/gasced_it{a.max_iter}" / f"{spec[0]}_{sched}" / \
        f"snr{a.snr:.1f}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    mods = {m: hashlib.md5((HB / f"{m}.py").read_bytes()).hexdigest()
            for m in ("soft_asced_hamming", "soft_asced_delta_gt1", "soft_asced_mpg_pilot")}
    meta = dict(snr_db=a.snr, spec=a.spec, scheme=spec[0], mpg=spec[2], tc=spec[3], sched=sched,
                target_fe=a.target_fe, max_frames=a.max_frames, check_every=a.check_every, procs=a.procs,
                seed=a.seed, seed_rule="default_rng([seed, crc32(spec), round(1000 snr), round, worker])",
                code="5G BG2 Zc 11, H 88x154, k 66, n_tx 132, punctured VNs 0..21",
                bp=f"NMSA 0.75 flooding, syndrome early stop, max {a.max_iter} it (per path and for the gate BP)", max_iter=a.max_iter,
                effort_note=f"lib decoding_effort: non-converged BP run = {a.max_iter + 1} (cap+1, lib off-by-one); "
                            f"bp_effort_corrected uses min(it, {a.max_iter}) for the gate BP",
                fe_rule="output != transmitted codeword on any of the 154 decoder positions",
                hungry_benz_commit=git_rev(HB), module_md5=mods, python=sys.executable,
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
            args = [(spec, a.snr, chunk, a.check_every, [a.seed, key, int(round(a.snr * 1000)), rounds, i], a.max_iter)
                    for i in range(a.procs)]
            for st, h in pool.map(worker, args):
                if tot is None:
                    tot, hist = st, h
                else:
                    tot = {k: tot[k] + st[k] for k in tot}
                    hist = {k: hist[k] + h[k] for k in hist}
            fe_min = min(tot["fe_bpfail"], tot["fe_gate8"])
            if fe_min >= a.target_fe:
                stop = "target"
            elif tot["frames"] >= a.max_frames:
                stop = "max_frames"
            elif time.time() - t0 >= a.max_wall:
                stop = "max_wall"
            res = summarize(tot, hist, meta, rounds, t0, stop)
            tmp = out.with_suffix(".tmp")
            tmp.write_text(json.dumps(res, indent=1))
            tmp.replace(out)
            dt = max(time.time() - tr, 1e-3)
            print(f"round {rounds}: frames {tot['frames']:.3e} FE bpfail {tot['fe_bpfail']} gate8 {tot['fe_gate8']} "
                  f"effort bpfail {res['bpfail']['effort']:.3f} gate8 {res['gate8']['effort']:.3f} "
                  f"[{dt:.0f}s, chunk {chunk}]", flush=True)
            if stop != "running":
                break
            # next chunk: aim at the remaining FE (+15%), at most round_seconds per round and 20x growth
            by_time = chunk * a.round_seconds / dt
            if fe_min > 0:
                need = (a.target_fe - fe_min) * tot["frames"] / fe_min * 1.15 / a.procs
                chunk = int(max(50, min(need, by_time, chunk * 20)))
            else:
                chunk = int(max(chunk, min(by_time, chunk * 20)))
    print(f"-> {out}", flush=True)


if __name__ == "__main__":
    main()
