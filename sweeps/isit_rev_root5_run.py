# pylint: disable=invalid-name
"""ISIT revision, Table III item 7: plain NMSA-0.75 flooding BP with a small iteration cap (5) on 5G BG2 Zc 11
(132,66) at 5.0 dB: count INCORRECT CONVERGED outputs (BP returns a valid codeword != transmitted word) and the
total number of converged frames, with a FIXED frame budget (no early stop on detected or undetected errors).

Adapted from sweeps/bpdet_run.py (same code construction, BP config, channel and per-frame classification; that
file is unchanged). Changes: fixed budget --frames (the last batch is trimmed so exactly --frames frames are
decoded per cap), no target / max-FE stop, --seed required (fresh), converged / incorrect-converged counts and a
95% CI on the incorrect-converged rate in the JSON, lib provenance recorded, output under RESULTS/isit_revision.

BP = the initial BP of the beam decoder: NMSA (msa, norm 0.75), flooding, early stopping on the syndrome,
affine_offset 0; ccl.BP_config + ccl.decode_batch. Lib: the beam_search worktree's .venv-qb (channel-code-lib2
built from the prune-score-qbeam worktree, has decode_batch; its BP iteration counter still has the cap+1
off-by-one, which is irrelevant here: only the converged flag and the output word are used).
Frames: ALL-ZERO codeword (NMSA flooding BP and BPSK-AWGN are symmetric, so the statistics do not depend on the
codeword), BPSK (+1) + AWGN, sigma^2 = 1/(2 R Eb/N0), R = k/n_tx, LLR = L_c y, punctured VNs +-1e-10 (random sign).
Classification per frame and cap (own syndrome check with H; the lib's `converged` flag is cross-checked):
  correct     output == 0 on all n decoder positions (incl. punctured)        -> converged, correct
  detected    H x != 0  (BP not converged within the cap)                     -> not converged
  undetected  H x == 0, x != 0 (= incorrect converged output); ML-type if sum_{i in supp x} L_ch,i < 0
converged = frames - detected; incorrect_converged = undetected.
Several array tasks with different --seed values can be pooled (sweeps/isit_rev_root5_collect.py).

  /home/pj9034/aSCED/.claude/worktrees/beam_search/.venv-qb/bin/python sweeps/isit_rev_root5_run.py \\
      --code 5g_bg2_z11 --snr 5.0 --caps 5 --frames 1.875e8 --seed 20261219 --threads 32
NOT `uv run`. Output: RESULTS/isit_revision/root5/<code>_snr<snr>_seed<seed>.json (checkpoint every 5 min,
stop = "running" until the budget is done).
"""
import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import scipy.sparse as sp
from scipy.stats import chi2

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.chdir(REPO_ROOT)

import channel_code_lib2 as ccl  # noqa: E402
from bpdet_run import build_code, make_cfg, NEAR_ZERO  # noqa: E402

OUT_DIR = REPO_ROOT / "RESULTS" / "isit_revision" / "root5"


def poisson_ci(x, conf=0.95):
    a = 1 - conf
    lo = 0.0 if x == 0 else chi2.ppf(a / 2, 2 * x) / 2
    return lo, chi2.ppf(1 - a / 2, 2 * x + 2) / 2


def lib_provenance():
    d = Path(ccl.__file__).parent
    so = next(d.glob("channel_coding*.so"))
    info = dict(lib_file=ccl.__file__, lib_so_md5=hashlib.md5(so.read_bytes()).hexdigest())
    for du in d.parent.glob("channel_code_lib2-*.dist-info/direct_url.json"):
        info["lib_direct_url"] = json.loads(du.read_text())
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", default="5g_bg2_z11")
    ap.add_argument("--snr", type=float, default=5.0)
    ap.add_argument("--caps", type=int, nargs="+", default=[5])
    ap.add_argument("--frames", type=float, required=True, help="fixed frame budget (per cap, all caps paired)")
    ap.add_argument("--batch", type=int, default=0, help="frames per decode_batch call (0: auto)")
    ap.add_argument("--threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 8)))
    ap.add_argument("--max-wall", type=float, default=1e9, help="seconds; safety only (stop='max_wall')")
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    code = build_code(a.code)
    H, k, n_tx, punct = code["H"], code["k"], code["n_tx"], code["punct"]
    m, n = H.shape
    Hs = sp.csr_matrix(H.astype(np.int32))
    tx = np.setdiff1d(np.arange(n), punct)
    R = k / n_tx
    sigma = np.sqrt(1.0 / (2.0 * R * 10 ** (a.snr / 10)))
    L_c = 2.0 / sigma ** 2
    budget = int(a.frames)
    batch = a.batch or max(2000, min(200000, int(4e7 // n)))
    rng = np.random.default_rng(a.seed)
    cfgs = {c: make_cfg(H, c) for c in a.caps}
    st = {c: dict(detected=0, undetected=0, und_ml=0, und_nonml=0, und_weights=[], und_delta_over_Lc=[],
                  lib_flag_mismatch=0, lib_converged=0) for c in a.caps}
    frames, t0, last_ckpt = 0, time.time(), time.time()
    path = Path(a.out) if a.out else OUT_DIR / f"{a.code}_snr{a.snr:.2f}_seed{a.seed}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    prov = lib_provenance()

    def write(stop):
        out = dict(code=a.code, m=m, n=n, k=k, n_tx=n_tx, rate=R, snr=a.snr, sigma=sigma, frames=frames,
                   frame_budget=budget, seed=a.seed, batch=batch, wall_s=time.time() - t0, threads=a.threads,
                   stop=stop, bp="NMSA 0.75 flooding early-stop (ccl.BP_config, affine offset 0)",
                   codeword="all-zero (symmetric decoder/channel)", python=sys.executable,
                   runner_md5=hashlib.md5(Path(__file__).read_bytes()).hexdigest(), host=os.uname().nodename,
                   slurm_job=os.environ.get("SLURM_JOB_ID"), slurm_task=os.environ.get("SLURM_ARRAY_TASK_ID"),
                   **prov, caps={})
        for c in a.caps:
            s = st[c]
            fe, fr = s["detected"] + s["undetected"], max(frames, 1)
            conv = frames - s["detected"]
            lo, hi = poisson_ci(s["undetected"])
            out["caps"][str(c)] = dict(s, frames=frames, converged=conv, incorrect_converged=s["undetected"],
                                       correct=frames - fe, fe=fe, fer=fe / fr,
                                       p_incorrect_converged=s["undetected"] / fr,
                                       p_incorrect_converged_ci95=[lo / fr, hi / fr],
                                       p_incorrect_given_converged=s["undetected"] / max(conv, 1),
                                       p_not_converged=s["detected"] / fr)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(out, indent=1))
        tmp.replace(path)

    print(f"{a.code}: H {m}x{n}, k={k}, n_tx={n_tx}, R={R:.4f}, Eb/N0={a.snr}, caps={a.caps}, budget={budget:.3e}, "
          f"batch={batch}, threads={a.threads}, seed={a.seed}, lib={prov}", flush=True)
    stop = "budget"
    while frames < budget:
        if time.time() - t0 >= a.max_wall:
            stop = "max_wall"
            break
        b = min(batch, budget - frames)
        llr = np.empty((b, n))
        llr[:, tx] = (1.0 + sigma * rng.standard_normal((b, len(tx)))) * L_c
        if len(punct):
            llr[:, punct] = np.where(rng.integers(0, 2, (b, len(punct))) == 1, -NEAR_ZERO, NEAR_ZERO)
        for c in a.caps:
            s = st[c]
            x, conv, _ = ccl.decode_batch(cfgs[c], llr, num_threads=a.threads, L_c=L_c)
            x = np.asarray(x, dtype=np.int32)
            conv = np.asarray(conv, dtype=bool)
            s["lib_converged"] += int(conv.sum())
            err = np.flatnonzero(x.any(axis=1))
            if len(err):
                xe = x[err]
                det = np.asarray(((Hs @ xe.T).T % 2).any(axis=1)).ravel()
                s["lib_flag_mismatch"] += int((conv[err] == det).sum())  # converged must equal (syndrome == 0)
                s["detected"] += int(det.sum())
                for j in np.flatnonzero(~det):
                    f = err[j]
                    supp = np.flatnonzero(xe[j])
                    delta = float(llr[f, supp].sum())  # log P(y|0) - log P(y|x)
                    s["undetected"] += 1
                    s["und_ml" if delta < 0 else "und_nonml"] += 1
                    s["und_weights"].append(int(len(supp)))
                    s["und_delta_over_Lc"].append(delta / L_c)
        frames += b
        if time.time() - last_ckpt > 300:
            el = time.time() - t0
            print(f"  frames {frames:.4e}  " + "  ".join(
                f"T{c}: det {st[c]['detected']} und {st[c]['undetected']}" for c in a.caps)
                + f"  [{el:.0f}s, {frames / el:.3e} fr/s]", flush=True)
            write("running")
            last_ckpt = time.time()
    write(stop)
    print(f"done: frames {frames:.4e}  " + "  ".join(
        f"T{c}: det {st[c]['detected']} und {st[c]['undetected']}" for c in a.caps)
        + f"  [{time.time() - t0:.0f}s] -> {path}", flush=True)


if __name__ == "__main__":
    main()
