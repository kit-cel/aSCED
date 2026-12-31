# pylint: disable=invalid-name
"""Sec. IV-C Task 2 (BSD + completion, CCSDS (128,64)): shared definitions of the study
(docs/isit/sec4c_ccsds128/bsdc/; plan: docs/isit/sec4c_ccsds128/PLAN.md section 3).

Decoder libraries (out-of-tree overlay builds, selected with PYTHONPATH; never `uv run`):
  base  channel-code-lib2 feature/isit-transfer-noms @06e3651, build/noms-cp313 (the EC / BSD-1024 / BSD-2048 runs)
  bsdc  channel-code-lib2 feature/bsd-completion @f6c73a9 (= 06e3651 + Beam_Search_config.bsd_completion),
        worktree .claude/worktrees/bsd-completion, build/bsdc-cp313
check_lib(name) aborts unless the loaded .so is that build (md5, path, lib HEAD, clean tracked tree).

Base decoder = BSD with the 5G parameters (bsd256 of the EC study: alpha 2, NMSA 0.75, beta 5 (x L_c), K 5,
64 distinct, I 5, T 155, L_split 30, max_unsat, S1 = S2 linear prune score at every prune, after-chunk prune timing,
root gate = the 5-it. root chunk), built exactly like isit_ec128_bigB_run.config_wide (itc.make_row + W / W0 +
itc.config_from_row).  B -> (W, W0): 256 -> (64, 128), 1024 -> (64, 512), 2048 -> (64, 1024).

Completion (lib field -> name here):
  bsd_completion         mode   off | A (on_failure) | B (after_rounds)
  bsd_completion_rounds  R      B: complete at the end of the stop test of loop round R + 1 (after R splits)
  bsd_completion_prune   prune  run the regular deferred S2 prune (W0 / W) before completion
  ec_settle_iters        settle BP iterations before the first decimation step
  ec_decim_schedule ...  sched  "g<first>x<growth>" geometric or "u<chunks>" uniform
  ec_decim_iters         di     BP iterations after each decimation step
  ec_hard_decimation     hard   1 = EC's hard freeze (BP_Decoder::freeze_vn), 0 = soft prior +-clamp_llr (30, the
                                split prior); decimation_policy max_abs_llr (EC's)
Named configurations: sweeps/sec4c_bsdc_configs.csv (name -> B, T, mode, R, prune, settle, sched, di, hard;
hard empty = 1).

Frames: itc.frames(code, G, snr, role, batch, num) with the new roles bsdc_screen (11) and bsdc_valid (12)
registered in-process (PLAN.md section 1); the final test uses role "test" (3) and the paired batch plan
sweeps/isit_ec128_bigB_batches.json.  NOT `uv run`.
"""
import csv
import sys
from pathlib import Path

import numpy as np

SWEEPS = Path(__file__).resolve().parent
sys.path.insert(0, str(SWEEPS))
import isit_transfer_common as itc  # noqa: E402  (chdir's to the repo root via noir_task_runner)

ccl = itc.ccl
CODE = "CCSDS_128_64"
for _r, _i in (("bsdc_screen", 11), ("bsdc_valid", 12)):
    itc.ROLE_ID.setdefault(_r, _i)
    assert itc.ROLE_ID[_r] == _i
assert len(set(itc.ROLE_ID.values())) == len(itc.ROLE_ID)

BSDC_WT = Path("/home/pj9034/channel-code-lib2/.claude/worktrees/bsd-completion")
LIBS = {
    "base": dict(worktree=itc.LIB_WORKTREE, commit=itc.LIB_COMMIT, so_md5=itc.OVERLAY_SO_MD5, pkg=itc.OVERLAY_PKG),
    "bsdc": dict(worktree=BSDC_WT, commit="f6c73a9", so_md5="51dac651f10bca673600d9307db34f89",
                 pkg=BSDC_WT / "build/bsdc-cp313/pkg"),
}
WIDTHS = {256: (64, 128), 512: (64, 256), 1024: (64, 512), 2048: (64, 1024)}  # B -> (W, W0), B = 2 W0
FIVE_G = dict(alpha=2.0, beta=5.0, T=155, ms_scale=0.75, ms_offset=0.0)
EC_COMPLETION = dict(settle=10, sched="g2x1.5", di=5)  # EC's completion (EC128_REPORT section 2)
BSDC_COLS = ("triggered", "round", "paths", "pruned", "found", "effort", "latency", "cons_in", "source")
CONFIGS_CSV = SWEEPS / "sec4c_bsdc_configs.csv"


def check_lib(lib):
    spec = LIBS[lib]
    so = itc.loaded_so()
    wt = spec["worktree"]
    g = itc._git  # pylint: disable=W0212
    pv = dict(lib=lib, lib_worktree=str(wt), lib_head=g(wt, "rev-parse", "HEAD"),
              lib_branch=g(wt, "rev-parse", "--abbrev-ref", "HEAD"),
              lib_tracked_dirty=g(wt, "status", "--porcelain", "--untracked-files=no"),
              so_path=str(so), so_md5=itc._md5(so) if so else None,  # pylint: disable=W0212
              ccl_file=str(ccl.__file__), asced_worktree=str(SWEEPS.parent),
              asced_head=g(SWEEPS.parent, "rev-parse", "HEAD"),
              script_md5={p.name: itc._md5(p) for p in sorted(SWEEPS.glob("sec4c_bsdc_*"))  # pylint: disable=W0212
                          if p.suffix in (".py", ".csv", ".json", ".sbatch")})
    ok = (pv["so_md5"] == spec["so_md5"] and pv["lib_head"].startswith(spec["commit"]) and not pv["lib_tracked_dirty"]
          and so is not None and Path(so).resolve().is_relative_to(Path(spec["pkg"]).resolve()))
    if not ok:
        raise SystemExit(f"wrong decoder library for lib={lib}: {pv}")
    return pv


def parse_sched(s):
    if s.startswith("g"):
        first, growth = s[1:].split("x")
        return dict(ec_decim_schedule="geometric", ec_decim_first_step=int(first), ec_decim_growth=float(growth))
    if s.startswith("u"):
        return dict(ec_decim_schedule="uniform", ec_chunks=int(s[1:]))
    raise ValueError(s)


def load_configs(path=CONFIGS_CSV):
    out = {}
    with open(path) as f:
        for r in csv.DictReader(f):
            if not r["name"] or r["name"].startswith("#"):
                continue
            assert r["name"] not in out, r["name"]
            out[r["name"]] = dict(name=r["name"], B=int(r["B"]), T=int(r["T"]), mode=r["mode"],
                                  R=int(r["R"] or 0), prune=bool(int(r["prune"] or 0)),
                                  settle=int(r["settle"] or 0), sched=r["sched"] or "g2x1.5", di=int(r["di"] or 5),
                                  hard=bool(int(r.get("hard") or 1)), note=r.get("note", ""))
    return out


def build_config(code, snr, spec, oracle=True):
    """Beam_Search_config of a named configuration spec (dict from load_configs()) + its readback."""
    B = int(spec["B"])
    W, W0 = WIDTHS[B]
    p = dict(FIVE_G, T=int(spec["T"]))
    row = itc.make_row(code, snr, p, variant=spec["name"])
    row.update(beam_width=str(W), first_prune_width=str(W0))
    _, cfg = itc.config_from_row(row)
    cfg.oracle_trace = bool(oracle)
    mode = spec["mode"]
    if mode != "off":
        assert hasattr(cfg, "bsd_completion"), "completion needs the bsdc lib"
        cfg.bsd_completion = {"A": "on_failure", "B": "after_rounds"}[mode]
        cfg.bsd_completion_rounds = int(spec["R"]) if mode == "B" else 0
        cfg.bsd_completion_prune = bool(spec["prune"])
        cfg.ec_settle_iters = int(spec["settle"])
        for k, v in parse_sched(spec["sched"]).items():
            setattr(cfg, k, v)
        cfg.ec_decim_iters = int(spec["di"])
        cfg.ec_hard_decimation = bool(spec.get("hard", True))
        cfg.decimation_policy = "max_abs_llr"
    rb = itc.readback(cfg)
    assert (rb["beam_width"] == W and rb["first_prune_width"] == W0 and rb["alpha"] == FIVE_G["alpha"]
            and rb["ms_scale"] == FIVE_G["ms_scale"] and rb["T"] == p["T"] and rb["architecture"] == "beam"
            and abs(rb["accept_max_discrepancy"] - FIVE_G["beta"] * itc.lc(code, snr)) < 1e-9
            and rb["prune_timing"] == "after_chunk" and rb["iters_per_round"] == 5 and rb["clamp_llr"] == 30.0
            and rb["split_policy"] == "max_unsat" and rb["stop_extra_rounds"] == 5 and rb["target_converged"] == 64
            and rb["prune_score_stages"] == "all" and rb["max_concurrent_decoders"] == 0), rb
    if hasattr(cfg, "bsd_completion"):
        for a in ("bsd_completion", "bsd_completion_rounds", "bsd_completion_prune", "ec_settle_iters",
                  "ec_decim_schedule", "ec_decim_first_step", "ec_decim_growth", "ec_chunks", "ec_decim_iters",
                  "ec_hard_decimation", "decimation_policy", "ec_decim_degree_alpha"):
            v = getattr(cfg, a)
            rb[a] = v if isinstance(v, (int, float, str, bool)) else str(v)
    return cfg, dict(spec=dict(spec), W=W, W0=W0, params=p, readback=rb)


def decode(cfg, cw, llr, L_c, num_threads):
    """decode_batch with every per-frame field the study uses (bsd_completion only on the bsdc lib)."""
    dec, conv, outcome, info = ccl.decode_batch(cfg, llr, num_threads=num_threads, L_c=L_c, oracle_codewords=cw,
                                                return_info=True)
    r = dict(ok=np.all(dec == cw, axis=1), dec=dec, conv=np.asarray(conv), outcome=np.asarray(outcome),
             effort=np.asarray(info["effort"]), latency=np.asarray(info["latency"]),
             scored=np.asarray(info["scored_candidates"]), peak=np.asarray(info["peak_active_paths"]),
             splits=np.asarray(info["split_vn_types"]))
    if "bsd_completion" in info:
        r["bsdc"] = np.asarray(info["bsd_completion"])
    return r
