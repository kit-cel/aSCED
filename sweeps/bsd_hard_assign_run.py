# pylint: disable=invalid-name
"""Hard vs soft split assignments in BSD-256 (ISIT review 1): paired A / B / C on IDENTICAL frames.

  A  current: BP prior (1-2a) L_split at assigned VNs (clamp_vn replaces lambda; L_split = clamp 30); score
     S = bethe_msg (f10, Bethe VN prior lambda + (1-2a) L_split) + 2 pm_ch
  B  same BP as A; score S = bethe_msg_ind (f28: exact indicator prior q_j(b) = 1{b = a_j}) + 2 pm_ch
  C  hard assignments (assign_mode "hard", +-inf, sign-only NMSA, posterior fixed), score as B,
     GF(2)-infeasible children killed at split time (kill_infeasible)
  C9 C with hard_assign_llr = 1e9 (large-finite approximation; equivalence check)
  Cnk C without kill_infeasible (optional; contradictions handled by BP / the +inf score only)
Headline otherwise unchanged (W0 128, W 64, B 256, I_round 5, T 155, NMSA 0.75, max_unsat incl. state VNs, prune after
each round, beta 5 / K 5 / M 64, alpha 2 not refitted).  Frames: isit_transfer_common stream "sanity" (role 4),
batches [b0, b1) of 20000 = the bethe_cp frames (A == bethe_cp cur_a2 on shared batches).
Lib: channel-code-lib2 feature/bsd-hard-assign, overlay build/ha/pkg.  All configs run with bsd_diag (observational).
Writes RESULTS/bsd_hard_assign/raw/snr<snr>/<variant>__b<b0>.npz + .json.   NOT `uv run`.
  PYTHONPATH=<ha pkg> .venv-isit/bin/python sweeps/bsd_hard_assign_run.py --snr 3.0 --variant A --b0 0 --b1 50
Per frame (all N): err, eff (BP iterations, uint32), scored (scored_candidates[0] + [1]), outcome (oracle), conv,
latency.  Sparse: diag rows (bsd_diag, int64, 28 cols) for frames with >= 1 split or an error; per-stage kept /
candidate hash chains (uint32 x 32) for frames with >= 1 pruning stage.  diag_sum = column sums over all frames.
"""
import argparse
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

import numpy as np

import isit_transfer_common as itc

ccl = itc.ccl
LIB_WT = Path("/home/pj9034/channel-code-lib2/.claude/worktrees/hard-assign")
F_BETHE, F_PMCH, F_IND, NF = 10, 4, 28, 29


def weights(feat, alpha=2.0):
    w = [0.0] * NF
    w[feat], w[F_PMCH] = 1.0, alpha
    return w


WA, WB = weights(F_BETHE), weights(F_IND)
VARIANTS = {
    "A": dict(prune_score_weights=WA, bsd_diag=True, prune_shadow_weights=WB),
    "B": dict(prune_score_weights=WB, bsd_diag=True, prune_shadow_weights=WA),
    "C": dict(prune_score_weights=WB, bsd_diag=True, assign_mode="hard", kill_infeasible=True),
    "C9": dict(prune_score_weights=WB, bsd_diag=True, assign_mode="hard", kill_infeasible=True, hard_assign_llr=1e9),
    "Cnk": dict(prune_score_weights=WB, bsd_diag=True, assign_mode="hard"),
}
I_CHILDREN, I_PRUNE = 12, 19


def make_cfg(code, snr, variant):
    _, cfg = itc.config_from_row(itc.make_row(code, snr, itc.TRANSFER))
    for k, v in VARIANTS[variant].items():
        setattr(cfg, k, v)
    assert list(cfg.prune_score_weights) == VARIANTS[variant]["prune_score_weights"]
    assert cfg.prune_score == "linear" and cfg.norm_factor == 0.75 and int(cfg.max_iterations) == 155
    assert cfg.oracle_trace and cfg.bsd_diag
    return cfg


def provenance():
    so = sorted(Path(ccl.__file__).resolve().parent.glob("channel_coding*.so"))[0]
    git = lambda *a: subprocess.run(["git", "-C", str(LIB_WT), *a], capture_output=True, text=True).stdout.strip()
    return dict(lib=ccl.__file__, so=str(so), so_md5=hashlib.md5(so.read_bytes()).hexdigest(),
                lib_commit=git("rev-parse", "HEAD"), lib_dirty=git("status", "--short", "--untracked-files=no"),
                script_md5=hashlib.md5(Path(__file__).read_bytes()).hexdigest())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snr", type=float, required=True)
    ap.add_argument("--variant", required=True, choices=sorted(VARIANTS))
    ap.add_argument("--b0", type=int, required=True)
    ap.add_argument("--b1", type=int, required=True)
    ap.add_argument("--batch", type=int, default=20000)
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "8")))
    ap.add_argument("--out", default="RESULTS/bsd_hard_assign")
    a = ap.parse_args()
    assert "hard-assign" in ccl.__file__, ccl.__file__
    code = itc.build_code("BG2_132_66")
    G = itc.generator(code)
    cfg = make_cfg(code, a.snr, a.variant)
    od = Path(a.out) / "raw" / f"snr{a.snr:g}"
    od.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    acc = {k: [] for k in ("err", "eff", "scored", "outcome", "conv", "latency")}
    sp_idx, sp_diag, st_idx, st_kept, st_cand = [], [], [], [], []
    diag_sum, cols, off = None, None, 0
    for b in range(a.b0, a.b1):
        cw, llr, L_c = itc.frames(code, G, a.snr, "sanity", b, a.batch)
        dec, conv, outcome, info = ccl.decode_batch(cfg, llr, num_threads=a.num_threads, L_c=L_c,
                                                    oracle_codewords=cw, return_info=True)
        err = ~np.all(dec == cw, axis=1)
        sc = np.asarray(info["scored_candidates"])
        acc["err"].append(err)
        acc["eff"].append(np.asarray(info["effort"]).astype(np.uint32))
        acc["scored"].append((sc[:, 0] + sc[:, 1]).astype(np.uint32))
        acc["outcome"].append(np.asarray(outcome).astype(np.int8))
        acc["conv"].append(np.asarray(conv).astype(bool))
        acc["latency"].append(np.asarray(info["latency"]).astype(np.uint32))
        D = np.asarray(info["bsd_diag"])
        cols = list(info["bsd_diag_columns"])
        diag_sum = D[:, :-2].sum(0) if diag_sum is None else diag_sum + D[:, :-2].sum(0)
        sel = np.where((D[:, I_CHILDREN] > 0) | err)[0]
        sp_idx.append(sel + off)
        sp_diag.append(D[sel])
        sel = np.where(D[:, I_PRUNE] > 0)[0]
        st_idx.append(sel + off)
        st_kept.append(np.asarray(info["bsd_stage_kept"])[sel])
        st_cand.append(np.asarray(info["bsd_stage_cand"])[sel])
        off += len(err)
    out = {k: np.concatenate(v) for k, v in acc.items()}
    out.update(sp_idx=np.concatenate(sp_idx).astype(np.uint32), sp_diag=np.concatenate(sp_diag),
               st_idx=np.concatenate(st_idx).astype(np.uint32), st_kept=np.concatenate(st_kept),
               st_cand=np.concatenate(st_cand), diag_sum=diag_sum)
    stem = od / f"{a.variant}__b{a.b0}"
    np.savez_compressed(f"{stem}.npz", **out)
    err, eff = out["err"], out["eff"]
    meta = dict(snr=a.snr, variant=a.variant, cfg_mods={k: v for k, v in VARIANTS[a.variant].items()},
                batches=[a.b0, a.b1], batch=a.batch, frames=int(len(err)), fe=int(err.sum()),
                effort_mean=float(eff.mean()), effort_incl_scoring_mean=float((eff + out["scored"]).mean()),
                diag_columns=cols, diag_sum={c: int(x) for c, x in zip(cols, diag_sum)},
                max_finite_msg=int(out["sp_diag"][:, cols.index("max_finite_msg")].max()) if len(out["sp_diag"]) else 0,
                seconds=time.time() - t0, num_threads=a.num_threads, slurm=os.environ.get("SLURM_JOB_ID"),
                slurm_task=os.environ.get("SLURM_ARRAY_TASK_ID"), **provenance())
    json.dump(meta, open(f"{stem}.json", "w"), indent=1)
    print(f"{a.variant} {a.snr} dB b[{a.b0},{a.b1}): FE {meta['fe']}/{len(err)} effort {meta['effort_mean']:.3f} "
          f"(+scoring {meta['effort_incl_scoring_mean']:.3f}) {meta['seconds']:.0f}s", flush=True)


if __name__ == "__main__":
    main()
