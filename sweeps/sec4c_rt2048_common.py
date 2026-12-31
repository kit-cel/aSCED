# pylint: disable=invalid-name
"""Sec. IV-C Task 1 (docs/isit/sec4c_ccsds128/PLAN.md section 2): retuned BSD-2048 on CCSDS (128,64) -- shared helpers.

Decoder = exactly isit_ec128_bigB_run.config_wide("bsd2048") (the bsd256 row of the EC study with W0 1024 / W 64:
S_alpha = bethe_msg + alpha pm_ch at every prune, max_unsat split on all VNs, +-30 split priors, prune after the
children's chunk, I = 5 root + child rounds, warm start / message inheritance, esD5K5 stop with 64 distinct words,
min-D output, no completion), with only (alpha, ms_scale, beta, T) varied -- and, in the separate W study only,
W (beam_width) with W0 = 1024 fixed (peak 2048 unchanged).  config() asserts on the bound config object that the
readback differs from the transferred bsd2048 readback only in those fields.

Frame streams: itc.frames with the new roles rt2048_search (9) / rt2048_valid (10) registered here in-process
(pattern of isit_iround_run.py); the final test uses the existing common TEST stream (role "test", 3).
Lib: channel-code-lib2 feature/isit-transfer-noms @06e3651 overlay (itc.require_overlay()).  NOT `uv run`.

Location: these scripts are written in a mirror tree (ROOT = parent of this sweeps/ dir) and are meant to be copied
1:1 into the beam_search worktree (sweeps/, RESULTS/sec4c_rt2048/, docs/isit/sec4c_ccsds128/rt2048/).  The existing
ISIT modules are imported read-only from ISIT_SWEEPS (default: the beam_search worktree's sweeps/; identical to
this directory once copied).  The import chain chdir's to the beam_search repo root, so every output path used
here is absolute (ROOT-based).
"""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BS_SWEEPS = Path(os.environ.get("ISIT_SWEEPS", "/home/pj9034/aSCED/.claude/worktrees/beam_search/sweeps")).resolve()
for _p in (str(BS_SWEEPS), str(HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import isit_transfer_common as itc  # noqa: E402  (chdir's to the beam_search repo root via the runner chain)
import isit_transfer_dump as dm  # noqa: E402
import isit_ec128_bigB_run as bb  # noqa: E402  (imports isit_ec128_run as bb.base)

for _r, _i in (("rt2048_search", 9), ("rt2048_valid", 10)):
    itc.ROLE_ID.setdefault(_r, _i)
    assert itc.ROLE_ID[_r] == _i, (_r, itc.ROLE_ID)
assert len(set(itc.ROLE_ID.values())) == len(itc.ROLE_ID), itc.ROLE_ID

CODE = "CCSDS_128_64"
W_DEF, W0_DEF = 64, 1024
TRANSFER = dict(alpha=2.0, ms_scale=0.75, beta=5.0, T=155, ms_offset=0.0)   # (1) 5G parameters
B256T = dict(alpha=1.0, ms_scale=0.675, beta=5.0, T=130, ms_offset=0.0)     # (2) BSD-256-tuned (transfer study)
ALLOWED_DIFF = {"alpha", "nonzero_weights", "accept_max_discrepancy", "T", "ms_scale"}
RESULTS = ROOT / "RESULTS/sec4c_rt2048"
DOCS = ROOT / "docs/isit/sec4c_ccsds128/rt2048"
BS_ROOT = BS_SWEEPS.parent  # beam_search worktree root (read-only references: RESULTS/isit_ec128*, docs/isit)


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def vtag(alpha, scale, W=W_DEF):
    """variant tag of an (alpha, ms_scale[, W]) dump: a1_s0.675 / a1_s0.675_W128."""
    t = f"a{float(alpha):g}_s{float(scale):g}"
    return t if int(W) == W_DEF else f"{t}_W{int(W)}"


def parse_vtag(tag):
    parts = tag.split("_")
    a, s = float(parts[0][1:]), float(parts[1][1:])
    W = int(parts[2][1:]) if len(parts) > 2 else W_DEF
    return dict(TRANSFER, alpha=a, ms_scale=s), W


_REF_RB = {}


def ref_readback(snr):
    """Readback of the transferred bsd2048 decoder as the EC study's bigB runner builds it."""
    key = f"{snr:g}"
    if key not in _REF_RB:
        code = itc.build_code(CODE)
        _cfg, meta = bb.config_wide(code, snr, "bsd2048")
        _REF_RB[key] = meta["readback"]
    return _REF_RB[key]


def config(code, snr, p, W=W_DEF, W0=W0_DEF, check=True):
    """bsd2048 with parameters p = dict(alpha, ms_scale, beta, T, ms_offset=0) and beam width W (W0 1024)."""
    tag = f"B2048_a{p['alpha']:g}_s{p['ms_scale']:g}_b{p['beta']:g}_T{int(p['T'])}" + ("" if W == W_DEF else f"_W{W}")
    row = itc.make_row(code, snr, p, variant=tag)
    row.update(beam_width=str(int(W)), first_prune_width=str(int(W0)))
    _, cfg = itc.config_from_row(row)
    rb = itc.readback(cfg)
    assert (rb["beam_width"] == W and rb["first_prune_width"] == W0 and rb["alpha"] == p["alpha"]
            and rb["bethe_msg_weight"] == 1.0 and rb["ms_scale"] == p["ms_scale"] and rb["T"] == int(p["T"])
            and not rb["ms_offset"]
            and (abs(rb["accept_max_discrepancy"] - p["beta"] * itc.lc(code, snr)) < 1e-9)), rb
    diff = {}
    if check:
        ref = ref_readback(snr)
        diff = {k: (rb.get(k), ref.get(k)) for k in sorted(set(rb) | set(ref)) if rb.get(k) != ref.get(k)}
        allowed = ALLOWED_DIFF | ({"beam_width"} if W != W_DEF else set())
        assert set(diff) <= allowed, diff
        assert W0 == W0_DEF, W0
    return row, cfg, dict(tag=tag, W=int(W), W0=int(W0), B=2 * max(int(W0), int(W)), params=dict(p), readback=rb,
                          readback_diff_vs_bsd2048=diff)


def dump_config(code, snr, p, W=W_DEF):
    """beta = 0 / T = 155 dump decoder (latest stopping) of variant p at width W, freeze + round dumps on."""
    row, cfg, meta = config(code, snr, dict(p, beta=0.0, T=dm.T_MAX), W=W)
    cfg.freeze_dump_max_records = 1 << 40
    assert cfg.accept_max_discrepancy == 0.0 and cfg.max_iterations == dm.T_MAX
    return row, cfg, meta


def install_dump_widths(W):
    """Make isit_transfer_dump.run_batches build the dump decoder at W0 1024 / W (it calls dm.dump_cfg)."""
    def _dump_cfg(code_, snr, p):
        assert code_["code_name"] == CODE
        row, cfg, _meta = dump_config(code_, snr, p, W=W)
        return row, cfg
    dm.dump_cfg = _dump_cfg


def md5(path):
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


def provenance():
    pv = itc.provenance()
    pv["sec4c_rt2048_scripts"] = str(HERE)
    pv["sec4c_rt2048_script_md5"] = {p.name: md5(p) for p in sorted(HERE.glob("sec4c_rt2048_*"))}
    return pv


def slurm():
    return dict(job=os.environ.get("SLURM_JOB_ID"), array_job=os.environ.get("SLURM_ARRAY_JOB_ID"),
                array_task=os.environ.get("SLURM_ARRAY_TASK_ID"), node=os.environ.get("SLURMD_NODENAME"))


def write_json(path, obj):
    path = Path(path)
    tmp = path.with_suffix(".tmp")
    json.dump(obj, open(tmp, "w"), indent=1, default=str)
    os.replace(tmp, path)


def int_sum(x):
    return int(np.asarray(x, dtype=np.int64).sum())
