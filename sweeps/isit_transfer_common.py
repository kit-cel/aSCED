# pylint: disable=invalid-name
"""Transfer-vs-dedicated calibration study (docs/isit/transfer_study/): shared config builder + paired frames.

Builds the ISIT headline beam (handoff D1/D6: S1 prune at every prune, W 64, W0 128 -> B 256, max_unsat on all
VNs, +-30 split priors, prune after the children's chunk, I = 5, warm start, root gate = the 5-it. root chunk,
esD5K5 = accept D <= beta L_c else stop K = 5 rounds after the first freeze, 64 distinct words, min-D output,
T = 155, NMSA 0.75 flooding) through the EXISTING runner chain (sweeps/isit_zc6_task_runner -> isit_task_runner
-> budgetcap -> beamcap -> prunescore -> beamtc -> beamrules -> noir; CCSDS via ccsdsS1 -> beamscan), so the
decoder is bit-for-bit the one behind RESULTS/isit_ablation, isit_extension, budget_cap and isit_zc6, and exposes
the four calibration groups under names that do not collide:
  alpha      weight of pm_ch in S1 = bethe_msg + alpha * pm_ch      (Beam_Search_config.prune_score_weights)
  beta       stop threshold D <= beta * L_c                           (Beam_Search_config.accept_max_discrepancy)
  T          per-path / latency budget incl. the root chunk          (Beam_Search_config.max_iterations)
  ms_scale   NOMS scale  (= BP_config.norm_factor)
  ms_offset  NOMS offset in LLR units (BP_config.ms_offset; needs the lib build with NOMS, see PHASE0_INSPECTION.md)
L_c = 4 R 10^(EbN0/10) with R = k / n_transmitted (66/132, 60/78, 64/128, 128/256) -- identical to
Simulation_Env (sigma^2 = 1 / (2 R EbN0), L_c = 2 / sigma^2) and to the existing manifests.

Frames for paired evaluation (decode_batch path): random full codewords, BPSK/AWGN, LLR = L_c y, punctured VNs
+-1e-10 with a random sign (Simulation_Env convention); batch b of stream `role` at (code, snr) is drawn from
default_rng([MASTER_SEED, CODE_ID[code], round(1000 snr), ROLE_ID[role], b]) -> frame id = (role, b, index),
identical for every variant (pairing independent of decoder work).
NOT `uv run`.
"""
import csv
import hashlib
import subprocess
import sys
from pathlib import Path

import numpy as np

SWEEPS = Path(__file__).resolve().parent
sys.path.insert(0, str(SWEEPS))
import isit_zc6_task_runner as z6  # noqa: E402,F401  (installs ZC6 codes + the whole ISIT option chain)
import isit_task_runner as itr  # noqa: E402
import budgetcap_task_runner as bct  # noqa: E402
import beamtc_task_runner as tc  # noqa: E402
import beamscan_task_runner as bs  # noqa: E402
import ccsdsS1_task_runner as cs  # noqa: E402
import prunescore_task_runner as ps  # noqa: E402

base = tc.base
ccl = base.ccl
NEAR_ZERO = 1e-10
TRANSFER = dict(alpha=2.0, beta=5.0, T=155, ms_scale=0.75, ms_offset=0.0)
PCM = {"BG2_132_66": "H", "ZC6_78_60": "ZC6_n78", "CCSDS_128_64": "CCSDS128", "CCSDS_256_128": "CCSDS256"}
CODE_ID = {"BG2_132_66": 1, "ZC6_78_60": 2, "CCSDS_128_64": 3, "CCSDS_256_128": 4}
ROLE_ID = {"repro": 0, "search": 1, "valid": 2, "test": 3, "sanity": 4}
MASTER_SEED = 20261215
# Decoder library for the study (author decision 2026-12-15): channel-code-lib2 feature/isit-transfer-noms @06e3651
# (NOMS ms_offset on top of 38c9c66 = the published .venv-isit build), out-of-tree overlay build (no uv):
LIB_WORKTREE = Path("/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation")
LIB_COMMIT = "06e3651"
OVERLAY_PKG = LIB_WORKTREE / "build/noms-cp313/pkg"
OVERLAY_SO_MD5 = "26032045a3a0721e2de570a79ba45a33"
with open(SWEEPS / "isit_abl_manifest.csv") as _f:
    TEMPLATE = dict(next(csv.DictReader(_f)))  # v00_headline row (3.0 dB)
assert TEMPLATE["variant"] == "v00_headline"


def build_code(code_name):
    pcm = PCM[code_name]
    code = bs.build_ccsds(pcm) if pcm in bs.CCSDS else base.build_code(pcm)
    H = np.asarray(code["H"], dtype=np.int64)
    punct = np.asarray(code.get("puncturing", []), dtype=np.int64)
    n_tx = H.shape[1] - len(punct)
    code = dict(code, code_name=code_name, punct=punct, n_tx=n_tx, rate=code["k"] / n_tx)
    return code


def lc(code, snr):
    return 4.0 * code["rate"] * 10 ** (snr / 10)


def make_row(code, snr, p, seed=0, variant="transfer"):
    """Manifest row (existing ISIT columns) for parameters p = dict(alpha, beta, T, ms_scale, ms_offset)."""
    row = dict(TEMPLATE)
    beta = float(p["beta"])
    row.update(variant=variant, group="X", pcm=PCM[code["code_name"]], snr=repr(float(snr)),
               accept_max_discrepancy=repr(beta * lc(code, snr)) if beta >= 0 else "-1",
               prune_weights=f"bethe_msg:1;pm_ch:{float(p['alpha'])!r}", max_iterations=str(int(p["T"])),
               seed=str(seed), clamp_llr="30", ms_scale=repr(float(p["ms_scale"])),
               ms_offset=repr(float(p["ms_offset"])))
    row["tag"] = (f"{code['code_name']}_{variant}_a{p['alpha']:g}_b{beta:g}_T{int(p['T'])}"
                  f"_s{p['ms_scale']:g}_o{p['ms_offset']:g}")
    return row


def config_from_row(row):
    """(code-dict, cfg) exactly as the ISIT runners build them, + ms_scale / ms_offset."""
    bct.MAXIT["value"] = int(base.cell(row, "max_iterations") or 1000)
    itr.OPT["clamp_llr"] = float(base.cell(row, "clamp_llr") or 30.0)
    if base.cell(row, "pcm") in bs.CCSDS:
        code, cfg, _meta, _allowed = cs.row_config(row)  # ccsdsS1: beamscan CCSDS + ps.stop_options (beamcap-patched)
    else:
        code, cfg, _meta, _allowed, _stop = tc.row_config(row)  # beamtc.install(): br + stop/prune/cap options
    cfg.oracle_trace = True  # diagnostics only (as in every ISIT run)
    if base.cell(row, "ms_scale"):
        cfg.norm_factor = float(row["ms_scale"])
    off = float(base.cell(row, "ms_offset") or 0.0)
    if hasattr(cfg, "ms_offset"):
        cfg.ms_offset = off
    elif off != 0.0:
        raise SystemExit("ms_offset != 0 needs the NOMS lib build (PYTHONPATH=<lib>/build/noms-cp313/pkg)")
    return code, cfg


def readback(cfg):
    """The parameter values that actually reach the decoder (read from the bound config object)."""
    w = list(cfg.prune_score_weights)
    nz = {ps.FEATS[i] if i < len(ps.FEATS) else f"f{i}": v for i, v in enumerate(w) if v != 0.0}
    out = dict(alpha=w[ps.FEATS.index("pm_ch")], bethe_msg_weight=w[ps.FEATS.index("bethe_msg")],
               nonzero_weights=nz, accept_max_discrepancy=cfg.accept_max_discrepancy, T=int(cfg.max_iterations),
               ms_scale=cfg.norm_factor, ms_offset=getattr(cfg, "ms_offset", None),
               cn_update_type=cfg.cn_update_type, scheduling_type=cfg.scheduling_type,
               early_stopping=cfg.early_stopping)
    for a in ("beam_width", "first_prune_width", "iters_per_round", "beam_initial_iters", "warm_start",
              "split_policy", "split_top_k", "clamp_llr", "prune_timing", "score_policy", "prune_score",
              "prune_score_stages", "prune_genie", "target_converged", "target_converged_distinct",
              "stop_extra_rounds", "max_concurrent_decoders", "keep_alive_after_convergence", "architecture"):
        if hasattr(cfg, a):
            v = getattr(cfg, a)
            out[a] = v if isinstance(v, (int, float, str, bool)) else str(v)
    sa = np.asarray(getattr(cfg, "split_allowed", []))
    out["split_allowed_set"] = int(sa.size)
    out["affine_offset_nonzero"] = int(np.count_nonzero(np.asarray(cfg.affine_offset)))
    return out


def generator(code):
    if code.get("G") is not None:
        G = np.asarray(code["G"], dtype=np.int64)
    elif code.get("base") is not None:
        G = np.asarray(code["base"]["G"], dtype=np.int64)[:, :code["n"]]
    else:
        import galois
        G = np.asarray(galois.GF2(np.asarray(code["H"], dtype=np.int64) % 2).null_space(), dtype=np.int64)
    assert G.shape == (code["k"], code["n"]) and not ((G @ np.asarray(code["H"]).T) % 2).any()
    return G


def frames(code, G, snr, role, batch_idx, num):
    rng = np.random.default_rng([MASTER_SEED, CODE_ID[code["code_name"]], int(round(snr * 1000)), ROLE_ID[role],
                                 int(batch_idx)])
    msg = rng.integers(0, 2, (num, G.shape[0]))
    # float32 BLAS product is exact here (entries <= k <= 128 < 2^24); identical to the integer product
    cw = (np.rint(msg.astype(np.float32) @ G.astype(np.float32)).astype(np.int64) % 2).astype(np.uint8)
    L_c = lc(code, snr)
    sigma = np.sqrt(2.0 / L_c)  # = sqrt(1 / (2 R EbN0))
    llr = ((1.0 - 2.0 * cw) + sigma * rng.standard_normal(cw.shape)) * L_c
    if len(code["punct"]):
        llr[:, code["punct"]] = np.where(rng.integers(0, 2, (num, len(code["punct"]))) == 1, -NEAR_ZERO, NEAR_ZERO)
    return cw, llr, L_c


def decode(cfg, cw, llr, L_c, num_threads=1):
    dec, conv, outcome, info = ccl.decode_batch(cfg, llr, num_threads=num_threads, L_c=L_c, oracle_codewords=cw,
                                                return_info=True)
    return dict(ok=np.all(dec == cw, axis=1), dec=dec, conv=np.asarray(conv), outcome=np.asarray(outcome),
                effort=np.asarray(info["effort"]), latency=np.asarray(info["latency"]),
                scored=np.asarray(info["scored_candidates"]), peak=np.asarray(info["peak_active_paths"]),
                splits=np.asarray(info["split_vn_types"]))


def _md5(path):
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


def _git(repo, *args):
    try:
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()
    except Exception as e:  # pragma: no cover
        return f"ERROR {e}"


def loaded_so():
    pkg = Path(ccl.__file__).resolve().parent
    sos = sorted(pkg.glob("channel_coding*.so"))
    return sos[0] if sos else None


def provenance():
    """Lib commit / loaded .so / aSCED worktree HEAD + md5 of the study scripts (recorded in every output)."""
    so = loaded_so()
    repo = SWEEPS.parent
    scripts = {p.name: _md5(p) for p in sorted(SWEEPS.glob("isit_transfer_*.py"))}
    return dict(lib_worktree=str(LIB_WORKTREE), lib_head=_git(LIB_WORKTREE, "rev-parse", "HEAD"),
                lib_branch=_git(LIB_WORKTREE, "rev-parse", "--abbrev-ref", "HEAD"),
                lib_tracked_dirty=_git(LIB_WORKTREE, "status", "--porcelain", "--untracked-files=no"),
                so_path=str(so), so_md5=_md5(so) if so else None, ccl_file=str(ccl.__file__),
                asced_worktree=str(repo), asced_head=_git(repo, "rev-parse", "HEAD"),
                asced_branch=_git(repo, "rev-parse", "--abbrev-ref", "HEAD"), study_script_md5=scripts)


def require_overlay():
    """Abort unless the NOMS overlay build of LIB_COMMIT is the loaded library."""
    pv = provenance()
    if not (pv["so_md5"] == OVERLAY_SO_MD5 and pv["lib_head"].startswith(LIB_COMMIT) and not pv["lib_tracked_dirty"]):
        raise SystemExit(f"wrong decoder library: {pv}")
    return pv
