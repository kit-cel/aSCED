# pylint: disable=invalid-name
"""ISIT round-length / path-budget study (docs/isit/iround/REQUEST.md): BSD-256 (S1 = bethe_msg + 2 pm_ch, W0 128,
W 64, max_unsat split, clamp 30, warm start, NMSA 0.75, esD5K5 with M = 64 distinct, after_chunk prune) with
  I  = BP iterations per round (lib iters_per_round),
  root = "c": the root uses the same limit I (lib beam_initial_iters = 0, Algorithm 1); an integer R: root fixed at R
         (beam_initial_iters = R, children I; control "fixed root"),
  K  = rounds after the first frozen codeword (lib stop_extra_rounds; control "K"),
  T  = path budget in BP iterations INCLUDING the root (lib max_iterations; latency = iterations_used). The lib runs
       chunk = min(round length, T - used), i.e. the last round is truncated to the remaining budget.
Every other parameter = the ablation-manifest row v00_headline (the runner chain behind RESULTS/isit_ablation and
RESULTS/isit_revision/beam), asserted on the bound config.

Shorter budgets (exact replay): each batch is decoded at T_max = max(T list). The decoder's trajectory does not
depend on T until iterations_used would exceed T, so a frame whose T_max latency is <= T' has the identical result
under T'. For every T' < T_max only the frames with latency > T' are re-decoded with max_iterations = T'
(fresh decode, same LLRs) and merged. --verify-batches V re-decodes the first V batches of the task in full at every
T' and asserts per-frame equality (decision, converged flag, oracle class, effort, scored, latency, peak, splits) with
the merged result -- this covers the final partial round (T' mod I != 0).

Frames: isit_transfer_common.frames with NEW stream roles iround_search (6) / iround_valid (7) / iround_test (8),
MASTER_SEED 20261215; role "revision" (5) is accepted for the reproduction check against RESULTS/isit_revision/beam.
Batch b at (code, snr, role) is the same for every variant -> paired comparisons by frame id gid = b * bsz + index.

Per frame (computed from the lib's round / freeze dumps of the run that produced it):
  cause  0 root exit (no split), 1 accept (a freeze of the last round has D <= beta L_c), 2 M distinct codewords,
         3 K rounds after the first freeze, 4 no active path left, 5 budget T reached (paths still active)
  (order = the lib's: convergence rules, then empty, then budget); paths_at_end = active paths after the last round.
Output per (variant, T, shard): <out>/raw/<role>/<code>/snr<snr>/<variant>/T<T>__shard<k>.{json,npz}.
  PYTHONPATH=<isit-ablation overlay pkg> .venv-isit/bin/python sweeps/isit_iround_run.py \
      --manifest sweeps/isit_iround_manifest.csv --row N --out RESULTS/isit_iround
NOT `uv run`.
"""
import argparse
import csv
import hashlib
import json
import os
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

import isit_transfer_common as itc
import isit_rev_beam_run as rbr  # variant_row (v00_headline rows), check_lib, prune_steps, hist_add, pct_from_hist

for _r, _i in (("revision", 5), ("iround_search", 6), ("iround_valid", 7), ("iround_test", 8)):
    itc.ROLE_ID.setdefault(_r, _i)
    assert itc.ROLE_ID[_r] == _i
assert len(set(itc.ROLE_ID.values())) == len(itc.ROLE_ID)
CAUSES = ("root", "accept", "m_distinct", "k_rounds", "empty", "budget")  # k_rounds = K rounds OR A iterations
# lib "stopit": channel-code-lib2 feature/isit-stop-extra-iters (06e3651 + stop_extra_iters), overlay stopit-cp313
STOPIT_WT = Path("/home/pj9034/channel-code-lib2/.claude/worktrees/stop-extra-iters")
rbr.LIBS.setdefault("stopit", dict(worktree=STOPIT_WT, commit="c8acab8", so_md5="367ea83d6e1fd809adfc551b048a3242",
                                   pkg=STOPIT_WT / "build/stopit-cp313/pkg"))
FREEZE_DUMP_CAP = 1 << 60


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def parse_variant(v):
    """'I8_rootc_K5' -> (8, 0, 5, 0); 'I8_root5_K5' -> (8, 5, 5, 0); 'I8_root5_A25' -> (8, 5, 0, 25)
    (A = fixed allowance of A BP iterations after the first freeze, lib stop_extra_iters, lib "stopit")."""
    import re  # pylint: disable=import-outside-toplevel
    m = re.fullmatch(r"I(\d+)_root(c|\d+)_(K|A)(\d+)", v)
    assert m, v
    K, A = (int(m[4]), 0) if m[3] == "K" else (0, int(m[4]))
    return int(m[1]), (0 if m[2] == "c" else int(m[2])), K, A


def build_config(code_name, snr, I, root, K, T, A=0):
    if code_name == "BG2_132_66":
        row = rbr.variant_row("B256", snr)
        code, cfg = itc.config_from_row(row)
    else:  # CCSDS transfer (frozen 5G setting, no refit): the transfer-study row with the headline parameters
        code = itc.build_code(code_name)
        row = itc.make_row(code, snr, dict(itc.TRANSFER, T=T), variant="iround_transfer")
        code, cfg = itc.config_from_row(row)
    cfg.iters_per_round = int(I)
    cfg.beam_initial_iters = int(root)
    cfg.stop_extra_rounds = int(K)
    if A or hasattr(cfg, "stop_extra_iters"):
        cfg.stop_extra_iters = int(A)  # AttributeError on a lib without the option
    cfg.max_iterations = int(T)
    cfg.freeze_dump_max_records = FREEZE_DUMP_CAP  # diagnostics only (round / freeze events)
    rb = itc.readback(cfg)
    lcv = itc.lc(itc.build_code(code_name), snr)
    assert (rb["beam_width"] == 64 and rb["first_prune_width"] == 128 and rb["T"] == T and rb["alpha"] == 2.0
            and rb["bethe_msg_weight"] == 1.0 and set(rb["nonzero_weights"]) == {"bethe_msg", "pm_ch"}
            and rb["ms_scale"] == 0.75 and not rb.get("ms_offset") and rb["target_converged"] == 64
            and rb["target_converged_distinct"] and rb["stop_extra_rounds"] == K
            and abs(rb["accept_max_discrepancy"] - 5 * lcv) < 1e-5 and rb["split_policy"] == "max_unsat"
            and rb["prune_timing"] == "after_chunk" and rb["prune_score_stages"] == "all" and not rb["prune_genie"]
            and rb["clamp_llr"] == 30.0 and rb["iters_per_round"] == I and rb["beam_initial_iters"] == root
            and getattr(cfg, "stop_extra_iters", 0) == A and rb["max_concurrent_decoders"] == 0 and not rb["keep_alive_after_convergence"]
            and rb["warm_start"] in (True, 1, "True", "1")), rb
    return row, code, cfg, rb


def implemented_limits(I, root, T):
    """Round lengths the lib actually runs at budget T (chunk = min(round length, T - used))."""
    lens, used, r = [], 0, 0
    while used < T:
        r += 1
        c = min(root if (r == 1 and root > 0) else I, T - used)
        lens.append(c)
        used += c
    return dict(rounds_max=len(lens), root_len=lens[0], last_round_len=lens[-1],
                last_round_truncated=bool(lens[-1] < (I if len(lens) > 1 or root == 0 else root)), total=used)


def frame_stats(cw, dec, conv, outcome, info, K, acc_d, T, A=0):
    """Per-frame arrays + prune steps of one decode_batch call."""
    n = cw.shape[0]
    ok = np.all(dec == cw, axis=1)
    eff = np.asarray(info["effort"], dtype=np.int64)
    sc = np.asarray(info["scored_candidates"], dtype=np.int64)
    lat = np.asarray(info["latency"], dtype=np.int64)
    peak = np.asarray(info["peak_active_paths"], dtype=np.int64)
    nspl = np.asarray(info["split_vn_types"], dtype=np.int64).sum(1)
    split = nspl > 0
    fe_ = info.get("freeze_events", {})
    assert int(fe_.get("dropped_frames", 0)) == 0, "freeze/round dump dropped frames"
    re = info.get("round_events", {})
    pf, pa, n_rounds = rbr.prune_steps(re, sc, n, 64, 128)
    assert np.array_equal(n_rounds > 0, split), "round events must exist exactly for the split frames"
    assert np.all(peak[~split] == 1) and np.all(conv[~split]), "non-split frame must be a converged root"
    cause = np.zeros(n, np.int8)
    paths_end = np.zeros(n, np.int64)
    rf = np.asarray(re.get("frame", np.zeros(0)), np.int64)
    if rf.size:
        rr = np.asarray(re["round"], np.int64)
        last = np.r_[rf[1:] != rf[:-1], True]
        lf, lr = rf[last], rr[last]
        la = np.asarray(re["num_active"], np.int64)[last]
        ld = np.asarray(re["num_distinct"], np.int64)[last]
        ll = np.asarray(re["cum_latency"], np.int64)[last]
        assert np.array_equal(ll, lat[lf]), "last round latency != lib latency"
        ff = np.asarray(fe_.get("frame", np.zeros(0)), np.int64)
        fr = np.asarray(fe_.get("round", np.zeros(0)), np.int64)
        fd = np.asarray(fe_.get("disc", np.zeros(0)), np.float64)
        fl = np.asarray(fe_.get("cum_latency", np.zeros(0)), np.int64)
        first = np.full(n, 0, np.int64)
        first_lat = np.full(n, 0, np.int64)
        if ff.size:
            o = np.lexsort((fr, ff))
            ff, fr, fd, fl = ff[o], fr[o], fd[o], fl[o]
            st = np.r_[True, ff[1:] != ff[:-1]]
            first[ff[st]] = fr[st]
            first_lat[ff[st]] = fl[st]
        lastr = np.zeros(n, np.int64)
        lastr[lf] = lr
        acc_hit = np.zeros(n, bool)
        if ff.size:
            m = (fr == lastr[ff]) & (fd <= acc_d)
            acc_hit[ff[m]] = True
        c = np.full(lf.size, -1, np.int8)
        a_ = acc_hit[lf]
        m_ = ld >= 64
        k_ = (((K > 0) & (first[lf] > 0) & (lr >= first[lf] + K))
              | ((A > 0) & (first[lf] > 0) & (ll >= first_lat[lf] + A)))
        if A > 0:  # the allowance is exact: never more than A iterations after the first-freeze round
            assert np.all(ll[first[lf] > 0] <= first_lat[lf][first[lf] > 0] + A), "allowance exceeded"
        conv_stop = a_ | m_ | k_
        c[a_] = 1
        c[(c < 0) & m_] = 2
        c[(c < 0) & k_] = 3
        c[(c < 0) & ~conv_stop & (la == 0)] = 4
        c[(c < 0) & (ll >= T)] = 5
        assert np.all(c >= 0), "unclassified termination"
        cause[lf] = c
        paths_end[lf] = la
    return dict(ok=ok, conv=np.asarray(conv, bool), outcome=np.asarray(outcome, np.int8), effort=eff,
                scored=sc[:, 0] + sc[:, 1], n_prune=sc[:, 2], latency=lat, peak=peak, n_splits=nspl,
                n_rounds=n_rounds, cause=cause, paths_end=paths_end, dec=dec), (pf, pa)


CMP = ("ok", "conv", "outcome", "effort", "scored", "n_prune", "latency", "peak", "n_splits", "n_rounds", "cause",
       "paths_end", "dec")


def merge(base, sub, idx, steps_base, steps_sub):
    out = {k: v.copy() for k, v in base.items()}
    for k in out:
        out[k][idx] = sub[k]
    pf_b, pa_b = steps_base
    pf_s, pa_s = steps_sub
    keep = ~np.isin(pf_b, idx)
    pf = np.r_[pf_b[keep], idx[pf_s]]
    pa = np.r_[pa_b[keep], pa_s]
    o = np.argsort(pf, kind="stable")
    return out, (pf[o], pa[o])


class Acc:
    REC = dict(gid=np.int64, ok=bool, conv=bool, outcome=np.int8, effort=np.uint32, scored=np.uint32,
               latency=np.uint16, peak=np.uint16, n_splits=np.uint16, n_rounds=np.uint16, n_prune=np.uint16,
               cause=np.int8, paths_end=np.uint16)
    HISTS = ("effort", "effort_incl", "peak", "latency", "n_prune", "paths_end_budget")

    def __init__(self):
        self.rec = {k: [] for k in self.REC}
        self.h = {k: {} for k in self.HISTS}
        self.steps = {}
        self.agg = dict(frames=0, n_batches=0, fe=0, effort_sum=0, scored_sum=0, split=0, no_cw=0, wrong_root=0,
                        root_exit=0, prune_sum=0, pruned_frames=0, latency_sum=0, latency_max=0, peak_max=0,
                        cause_counts={c: 0 for c in CAUSES}, cause_counts_err={c: 0 for c in CAUSES},
                        outcome_counts={}, err_outcome_counts={})

    def add(self, b, bsz, s, steps):
        n = s["ok"].size
        g = self.agg
        ok, split = s["ok"], s["n_splits"] > 0
        g["frames"] += n
        g["n_batches"] += 1
        g["fe"] += int((~ok).sum())
        g["effort_sum"] += int(s["effort"].sum())
        g["scored_sum"] += int(s["scored"].sum())
        g["split"] += int(split.sum())
        g["no_cw"] += int((~s["conv"]).sum())
        g["root_exit"] += int((~split).sum())
        g["wrong_root"] += int((~split & ~ok).sum())
        g["prune_sum"] += int(s["n_prune"].sum())
        g["pruned_frames"] += int((s["n_prune"] > 0).sum())
        g["latency_sum"] += int(s["latency"].sum())
        g["latency_max"] = max(g["latency_max"], int(s["latency"].max(initial=0)))
        g["peak_max"] = max(g["peak_max"], int(s["peak"].max(initial=0)))
        for ci, cname in enumerate(CAUSES):
            g["cause_counts"][cname] += int((s["cause"] == ci).sum())
            g["cause_counts_err"][cname] += int(((s["cause"] == ci) & ~ok).sum())
        for o, c in zip(*np.unique(s["outcome"], return_counts=True)):
            g["outcome_counts"][int(o)] = g["outcome_counts"].get(int(o), 0) + int(c)
        for o, c in zip(*np.unique(s["outcome"][~ok], return_counts=True)):
            g["err_outcome_counts"][int(o)] = g["err_outcome_counts"].get(int(o), 0) + int(c)
        for k, v in zip(self.HISTS, (s["effort"], s["effort"] + s["scored"], s["peak"], s["latency"], s["n_prune"],
                                     s["paths_end"][s["cause"] == 5])):
            rbr.hist_add(self.h[k], v)
        pf, pa = steps
        if pf.size:
            st = np.r_[True, pf[1:] != pf[:-1]]
            step = np.arange(pf.size) - np.flatnonzero(st)[np.cumsum(st) - 1] + 1
            for q in np.unique(step).tolist():
                rbr.hist_add(self.steps.setdefault(q, {}), pa[step == q])
        keep = np.flatnonzero(split | ~ok)
        gid = np.int64(b) * bsz + np.arange(n, dtype=np.int64)
        vals = dict(s, gid=gid)
        for k, dt in self.REC.items():
            self.rec[k].append(vals[k][keep].astype(dt))

    def arrays(self):
        return {"r_" + k: (np.concatenate(v).astype(self.REC[k]) if v else np.zeros(0, self.REC[k]))
                for k, v in self.rec.items()}

    def summary(self, bsz):
        g = dict(self.agg)
        f = max(g["frames"], 1)
        g.update(fer=g["fe"] / f, effort_mean=g["effort_sum"] / f,
                 effort_incl_mean=(g["effort_sum"] + g["scored_sum"]) / f, scored_mean=g["scored_sum"] / f,
                 latency_mean=g["latency_sum"] / f, split_fraction=g["split"] / f, prunes_per_frame=g["prune_sum"] / f)
        g["percentiles"] = {k: rbr.pct_from_hist(h) for k, h in self.h.items()}
        g["per_step"] = {q: dict(frames=sum(h.values()), cand_mean=sum(k * c for k, c in h.items()) / sum(h.values()),
                                 cand_max=max(h), hist=dict(sorted(h.items()))) for q, h in sorted(self.steps.items())}
        g["hist"] = {k: dict(sorted(h.items())) for k, h in self.h.items()}
        ok = np.concatenate(self.rec["ok"]) if self.rec["ok"] else np.zeros(0, bool)
        gid = np.concatenate(self.rec["gid"]) if self.rec["gid"] else np.zeros(0, np.int64)
        g["error_gids"] = [int(x) for x in gid[~ok]]
        return g


def run_task(code_name, snr, role, variant, Ts, bsz, b0, b1, nthreads, verify_batches, gen_workers=4):
    I, root, K, A = parse_variant(variant)
    Ts = sorted(set(Ts), reverse=True)
    cfgs = {T: build_config(code_name, snr, I, root, K, T, A) for T in Ts}
    code = itc.build_code(code_name)  # frames exactly as isit_transfer_common / isit_rev_beam_run generate them
    G = itc.generator(code)
    L_c = itc.lc(code, snr)
    acc_d = cfgs[Ts[0]][3]["accept_max_discrepancy"]
    accs = {T: Acc() for T in Ts}
    sha = hashlib.sha1()
    t0 = time.time()
    tdec = {T: 0.0 for T in Ts}
    n_redec = {T: 0 for T in Ts}
    verified = {T: 0 for T in Ts}

    def gen(b):
        cw, llr, lc_ = itc.frames(code, G, snr, role, b, bsz)
        return b, cw, llr, lc_, hashlib.sha1(np.ascontiguousarray(llr).data).digest()

    def dec_(T, cw, llr):
        t1 = time.time()
        d, c, o, info = itc.ccl.decode_batch(cfgs[T][2], llr, num_threads=nthreads, L_c=L_c, oracle_codewords=cw,
                                            return_info=True)
        tdec[T] += time.time() - t1
        return frame_stats(cw, d, np.asarray(c, bool), o, info, K, acc_d, T, A)

    with ThreadPoolExecutor(gen_workers) as ex:
        pending, nxt = deque(), b0
        while nxt < b1 and len(pending) <= gen_workers:
            pending.append(ex.submit(gen, nxt))
            nxt += 1
        while pending:
            b, cw, llr, lc_, dig = pending.popleft().result()
            assert abs(lc_ - L_c) < 1e-12
            if nxt < b1:
                pending.append(ex.submit(gen, nxt))
                nxt += 1
            sha.update(dig)
            s_max, st_max = dec_(Ts[0], cw, llr)
            accs[Ts[0]].add(b, bsz, s_max, st_max)
            for T in Ts[1:]:
                idx = np.flatnonzero(s_max["latency"] > T)
                n_redec[T] += idx.size
                if idx.size:
                    s_sub, st_sub = dec_(T, cw[idx], llr[idx])
                    s_T, st_T = merge(s_max, s_sub, idx, st_max, st_sub)
                else:
                    s_T, st_T = s_max, st_max
                if b - b0 < verify_batches:  # explicit full decode at T: must equal the merged replay
                    s_x, st_x = dec_(T, cw, llr)
                    for k in CMP:
                        assert np.array_equal(s_x[k], s_T[k]), f"replay != explicit at T={T}, field {k}, batch {b}"
                    assert np.array_equal(st_x[0], st_T[0]) and np.array_equal(st_x[1], st_T[1]), "prune steps"
                    verified[T] += cw.shape[0]
                accs[T].add(b, bsz, s_T, st_T)
            if (b - b0) % 50 == 0:
                log(f"  {variant} batch {b + 1}/{b1}: FE " + " ".join(f"T{T}:{accs[T].agg['fe']}" for T in Ts)
                    + f" / {accs[Ts[0]].agg['frames']}")
    meta = {T: dict(config_row=cfgs[T][0], readback=cfgs[T][3], implemented_limits=implemented_limits(I, root, T),
                    llr_sha1_of_batch_sha1s=sha.hexdigest(), L_c=L_c, seconds_decode=tdec[T],
                    frames_redecoded=n_redec[T], frames_verified_explicit=verified[T],
                    replay_rule=("decoded at T" if T == Ts[0] else
                                 f"frames with T{Ts[0]} latency > {T} re-decoded at T={T}, others = the T{Ts[0]} result"))
            for T in Ts}
    return accs, meta, time.time() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="sweeps/isit_iround_manifest.csv")
    ap.add_argument("--row", type=int, required=True)
    ap.add_argument("--out", default="RESULTS/isit_iround")
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "32")))
    ap.add_argument("--max-batches", type=int, default=None, help="local smoke only")
    ap.add_argument("--batch-size", type=int, default=None, help="local smoke only")
    ap.add_argument("--verify-batches", type=int, default=None)
    a = ap.parse_args()
    with open(a.manifest) as f:
        row = next(r for r in csv.DictReader(f) if int(r["task"]) == a.row)
    pv = rbr.check_lib(row.get("lib") or "abl")
    pv["script_md5"].update({p.name: itc._md5(p) for p in sorted(itc.SWEEPS.glob("isit_iround_*.py"))})  # noqa
    code_name, snr, role, variant = row["code"], float(row["snr"]), row["role"], row["variant"]
    Ts = [int(x) for x in row["T_list"].split(";")]
    k = int(row["shard"])
    bsz = a.batch_size or int(row["batch_size"])
    b0, b1 = int(row["batch0"]), int(row["batch1"])
    if a.max_batches is not None:
        b1 = min(b1, b0 + a.max_batches)
    vb = a.verify_batches if a.verify_batches is not None else int(row.get("verify_batches") or 1)
    vdir = Path(a.out) / "raw" / role / code_name / f"snr{snr:g}" / variant
    if all((vdir / f"T{T}__shard{k}.json").exists() for T in Ts):
        log(f"task {a.row}: exists, skipped")
        return
    vdir.mkdir(parents=True, exist_ok=True)
    log(f"task {a.row}: {code_name} {snr} dB {role} {variant} T {Ts} batches [{b0},{b1}) x {bsz}, "
        f"{a.num_threads} threads, verify {vb}")
    accs, meta, secs = run_task(code_name, snr, role, variant, Ts, bsz, b0, b1, a.num_threads, vb)
    I, root, K, A = parse_variant(variant)
    for T, acc in accs.items():
        res = dict(stage="ISIT_IROUND", task=a.row, code=code_name, snr=snr, role=role, role_id=itc.ROLE_ID[role],
                   master_seed=itc.MASTER_SEED, variant=variant, I=I, root=("common" if root == 0 else root), K=K, A=A,
                   T=T, shard=k, batches=[b0, b1], batch_size=bsz, num_threads=a.num_threads, manifest_row=row,
                   provenance=pv, task_seconds=secs,
                   slurm=dict(job=os.environ.get("SLURM_JOB_ID"), array_job=os.environ.get("SLURM_ARRAY_JOB_ID"),
                              array_task=os.environ.get("SLURM_ARRAY_TASK_ID"), node=os.environ.get("SLURMD_NODENAME")),
                   note=("FE over all positions (full word); effort = BP iterations summed over all paths incl. "
                         "the root (BP only); effort_incl = + S1-scored candidates (one unit per Bethe evaluation); "
                         "latency = iterations_used (root included); causes " + ", ".join(
                             f"{i} {c}" for i, c in enumerate(CAUSES)) + "; error_gids = batch * batch_size + index"),
                   **meta[T], **acc.summary(bsz))
        base = vdir / f"T{T}__shard{k}"
        np.savez_compressed(str(base) + ".tmp.npz", **acc.arrays())
        os.replace(str(base) + ".tmp.npz", str(base) + ".npz")
        with open(str(base) + ".tmp", "w") as f:
            json.dump(res, f, indent=1, default=str)
        os.replace(str(base) + ".tmp", str(base) + ".json")
        log(f"  T{T}: FE {res['fe']} / {res['frames']} (FER {res['fer']:.3e}), effort {res['effort_mean']:.3f} "
            f"(+scoring {res['effort_incl_mean']:.3f}), latency mean {res['latency_mean']:.2f} max "
            f"{res['latency_max']}, peak {res['peak_max']}, causes {res['cause_counts']}, redecoded "
            f"{res['frames_redecoded']}, verified {res['frames_verified_explicit']}, {res['seconds_decode']:.0f}s")


if __name__ == "__main__":
    main()
