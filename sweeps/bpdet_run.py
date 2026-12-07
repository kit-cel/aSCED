# pylint: disable=invalid-name
"""Plain BP: split of frame errors into DETECTED (syndrome != 0 when BP stops) and UNDETECTED (BP returns a
valid codeword != transmitted), for the ISIT introduction claim "BP errors on short LDPC codes are (almost)
always detected". One (code, Eb/N0) point per call; every frame is decoded with EVERY iteration cap in
--caps (same noise, paired).

BP = the initial BP of the beam decoder (beam_search worktree sweeps/HANDOFF_beam_search_isit.md §2-3): NMSA
(msa, norm 0.75), flooding, early stopping on the syndrome, affine_offset 0; ccl.BP_config + ccl.decode_batch
(channel-code-lib2 of /home/pj9034/aSCED/.claude/worktrees/beam_search/.venv-qb).

Frames: all-zero codeword, BPSK (+1) + AWGN, sigma^2 = 1/(2 R Eb/N0), R = k/n_tx, LLR = L_c y (positive = bit 0),
punctured VNs +-1e-10 (random sign), as beam_search sweeps/bacross_common.channel_frames up to the codeword.
NMSA flooding BP and the BPSK-AWGN channel are symmetric, so the error statistics do not depend on the codeword.
Classification per frame and cap (own syndrome check with H, the lib's `converged` flag is cross-checked):
  correct     output == 0 (all n decoder positions, incl. punctured)
  detected    H x != 0
  undetected  H x == 0, x != 0;  ML-type if  sum_{i in supp x} L_ch,i < 0  (x more likely than the sent word,
              so ML would fail too), else non-ML (sent word more likely). Weight of x is recorded.
Stop per cap: >= --target-detected detected FE ("target") or >= --max-fe total FE; a finished cap stops decoding
(its own frame count freezes; caps share the noise of their common frames). Global stop: all caps finished, or
frames >= --max-frames, or wall time >= --max-wall (unfinished caps get stop = max_frames / max_wall). The JSON is
rewritten every 5 min (stop = "running") so a killed job leaves its partial counts.

Codes (--code):
  5g_bg2_z<Z>[_kb<K_b>]  5G NR BG2, rate 1/2, lifting Z, K = K_b Z (K_b: 38.212 rule 6/8/9/10, largest
               consistent one unless given), first 2Z columns
               punctured, (K_b+2) Z rows, n_tx = 2K. z11 = the aSCED-48 / beam code (asserted equal to
               Codes/TCOM_aSCED/5G_zc=11/max_rank_5G_zc=11.npz sliced as in build_ir_vn_code: 88 x 154).
  5g_bg1_z<Z>  5G NR BG1, K_b = 22, rate 1/2 (24 Z rows, 46 Z columns, 2Z punctured), n_tx = 44 Z
  ccsds_128 / ccsds_256   CCSDS (128,64) / (256,128) alists in Codes/CCSDS (no puncturing)

  /home/pj9034/aSCED/.claude/worktrees/beam_search/.venv-qb/bin/python sweeps/bpdet_run.py \\
      --code 5g_bg2_z11 --snr 3.0 --caps 32 1000
NOT `uv run`. Output: RESULTS/bp_detected/<code>_snr<snr>.json
"""
import argparse
import json
import os
import sys
import time
import zlib
from pathlib import Path

import numpy as np
import scipy.sparse as sp

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
os.chdir(REPO_ROOT)

import channel_code_lib2 as ccl  # noqa: E402

OUT_DIR = REPO_ROOT / "RESULTS" / "bp_detected"
NEAR_ZERO = 1e-10


def _kb_bg2(K):
    return 10 if K > 640 else 9 if K > 560 else 8 if K > 192 else 6


def build_code(name):
    """-> dict(H (m x n int), k, n_tx, punct (indices))"""
    if name.startswith("5g_bg"):
        from Codes.generate_5G_LDPC import generate_5G_LDPC
        bg = int(name[5])
        Z = int(name.split("_z")[1].split("_")[0])
        if "_kb" in name:
            K_b = int(name.split("_kb")[1])
        else:  # largest K_b consistent with the 38.212 rule for K = K_b Z
            K_b = max(kb for kb in (6, 8, 9, 10) if _kb_bg2(kb * Z) == kb) if bg == 2 else 22
        assert bg == 1 or _kb_bg2(K_b * Z) == K_b, (Z, K_b)
        K = K_b * Z
        H, P, S, Zr, _ = generate_5G_LDPC(bg, K, 2 * K)
        assert Zr == Z and len(S) == 0 and np.array_equal(np.sort(P), np.arange(2 * Z)), (Zr, len(S), len(P))
        H = np.asarray(H, dtype=int)
        assert H.shape == ((K_b + 2) * Z, (2 * K_b + 2) * Z), H.shape
        if name == "5g_bg2_z11":
            Hf = np.load(REPO_ROOT / "Codes/TCOM_aSCED/5G_zc=11/max_rank_5G_zc=11.npz")["h"].astype(int)
            Hf = np.delete(Hf, np.arange(6 * 11, 10 * 11), axis=1)
            assert np.array_equal(Hf[:88, :154], H), "5g_bg2_z11 != aSCED-48 code"
        return dict(H=H, k=K, n_tx=2 * K, punct=np.arange(2 * Z))
    if name.startswith("ccsds_"):
        from Codes.read_AList import read_AList
        path = {"ccsds_128": "Codes/CCSDS/CCSDS_ldpc_n128_k64.alist.txt", "ccsds_256": "Codes/CCSDS/256_128.txt"}[name]
        _, _, H = read_AList(str(REPO_ROOT / path))
        H = np.asarray(H).astype(int)
        n = H.shape[1]
        return dict(H=H, k=n // 2, n_tx=n, punct=np.array([], dtype=int))
    raise ValueError(name)


def make_cfg(H, cap):
    cfg = ccl.BP_config(H)
    cfg.early_stopping = True
    cfg.max_iterations = int(cap)
    cfg.cn_update_type = "msa"
    cfg.scheduling_type = "flooding"
    cfg.norm_factor = 0.75
    cfg.affine_offset = np.zeros(H.shape[0], dtype=int)
    return cfg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", required=True)
    ap.add_argument("--snr", type=float, required=True)
    ap.add_argument("--caps", type=int, nargs="+", default=[32, 1000])
    ap.add_argument("--target-detected", type=int, default=200)
    ap.add_argument("--max-fe", type=int, default=5000)
    ap.add_argument("--max-frames", type=float, default=2e9)
    ap.add_argument("--batch", type=int, default=0, help="frames per decode_batch call (0: auto)")
    ap.add_argument("--threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 8)))
    ap.add_argument("--max-wall", type=float, default=12 * 3600, help="seconds; then stop (stop='max_wall')")
    ap.add_argument("--seed", type=int, default=None)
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
    batch = a.batch or max(2000, min(200000, int(4e7 // n)))
    seed = a.seed if a.seed is not None else zlib.crc32(f"{a.code}_{a.snr:.3f}".encode())
    rng = np.random.default_rng(seed)
    cfgs = {c: make_cfg(H, c) for c in a.caps}
    st = {c: dict(detected=0, undetected=0, und_ml=0, und_nonml=0, und_weights=[], und_delta_over_Lc=[],
                  lib_flag_mismatch=0) for c in a.caps}
    frames, t0, last_ckpt = 0, time.time(), time.time()
    for c in a.caps:
        st[c].update(frames=0, stop="running")
    path = Path(a.out) if a.out else OUT_DIR / f"{a.code}_snr{a.snr:.2f}.json"
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    def write(stop_all):
        out = dict(code=a.code, m=m, n=n, k=k, n_tx=n_tx, rate=R, snr=a.snr, sigma=sigma, frames=frames, seed=seed,
                   wall_s=time.time() - t0, threads=a.threads, target_detected=a.target_detected, stop=stop_all,
                   bp="NMSA 0.75 flooding early-stop (ccl.BP_config)",
                   codeword="all-zero (symmetric decoder/channel)", caps={})
        for c in a.caps:
            s = st[c]
            fe, fr = s["detected"] + s["undetected"], max(s["frames"], 1)
            out["caps"][str(c)] = dict(s, fe=fe, fer=fe / fr, fer_detected=s["detected"] / fr,
                                       fer_undetected=s["undetected"] / fr,
                                       undetected_share=(s["undetected"] / fe if fe else None))
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(out, indent=1))
        tmp.replace(path)

    print(f"{a.code}: H {m}x{n}, k={k}, n_tx={n_tx}, R={R:.4f}, Eb/N0={a.snr}, caps={a.caps}, batch={batch}, "
          f"threads={a.threads}, seed={seed}", flush=True)
    while True:
        active = [c for c in a.caps if st[c]["stop"] == "running"]
        if not active:
            stop_all = "target"
            break
        if frames >= a.max_frames or time.time() - t0 >= a.max_wall:
            stop_all = "max_frames" if frames >= a.max_frames else "max_wall"
            for c in active:
                st[c]["stop"] = stop_all
            break
        llr = np.empty((batch, n))
        llr[:, tx] = (1.0 + sigma * rng.standard_normal((batch, len(tx)))) * L_c
        if len(punct):
            llr[:, punct] = np.where(rng.integers(0, 2, (batch, len(punct))) == 1, -NEAR_ZERO, NEAR_ZERO)
        for c in active:  # a cap that reached its target stops decoding (its frame count freezes)
            s = st[c]
            x, conv, _ = ccl.decode_batch(cfgs[c], llr, num_threads=a.threads, L_c=L_c)
            s["frames"] += batch
            x = np.asarray(x, dtype=np.int32)
            conv = np.asarray(conv, dtype=bool)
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
            if s["detected"] >= a.target_detected:
                s["stop"] = "target"
            elif s["detected"] + s["undetected"] >= a.max_fe:
                s["stop"] = "max_fe"
        frames += batch
        el = time.time() - t0
        print(f"  frames {frames:.3e}  " + "  ".join(
            f"T{c}: det {st[c]['detected']} und {st[c]['undetected']}" for c in a.caps) + f"  [{el:.0f}s]", flush=True)
        if time.time() - last_ckpt > 300:
            write("running")
            last_ckpt = time.time()
    write(stop_all)
    print(f"-> {path}", flush=True)

if __name__ == "__main__":
    main()
