# pylint: disable=invalid-name
"""WCC (ISIT width round 2027-01-01, docs/isit/width_round/{TASK,PLAN}.md): CCSDS (128,64) -- shared helpers.

Goal A (beta / W isolation, diagnostic, no tuning): B 2048, W0 1024, alpha 1.25, NMSA 0.675, T 130 at 3.0 / 3.5 dB,
  W in {64, 1024} x beta in {5, 6.5}.  Existing TEST cells (Task 1, RESULTS/sec4c_rt2048/test, read only):
    bsd2048rt       W 64,   beta 5    (frozen selection.json)
    bsd2048rtW      W 1024, beta 6.5  (frozen w_selection.json)
  Missing controls decoded here on the same TEST frames:
    bsd2048rt_b6.5  W 64,   beta 6.5  (= bsd2048rt with only beta changed; readback diff asserted = beta only)
    bsd2048rtW_b5   W 1024, beta 5    (= bsd2048rtW with only beta changed; readback diff asserted = beta only)
Goal B (Fig. 6 completion): the three W 64 BSD-2048 configurations bsd2048 (transfer), bsd2048b256t (BSD-256
  parameters) and bsd2048rt (retune) at 4.25 dB on common NEW TEST frames (role "test", batches 0.. at 4.25 dB, never
  drawn before), each decoded by exactly the Task 1 builder (sec4c_rt2048_test_run.build).

Every decoder is built by the Task 1 code (sec4c_rt2048_common.config / sec4c_rt2048_test_run.build /
sec4c_rt2048_testw_run.build_w), imported read-only from the beam_search worktree; the per-batch decode is the
loop body of sec4c_rt2048_test_run.main (decode_batch below), and its output format (per-batch npz, shard json) is
identical.  Bit identity against stored Task 1 TEST batches: sweeps/isit_wcc_verify.py.
Frames: itc.frames(code, G, snr, "test", b, 20000) (seed [20261215, 3, round(1000 Eb/N0), 3, b]).
Lib: channel-code-lib2 feature/isit-transfer-noms @06e3651 overlay (itc.require_overlay()).  NOT `uv run`.

Location: written in the mirror tree width_round/ of the orchestrator session (ROOT = parent of this sweeps/ dir), to
be copied 1:1 into beam_search (sweeps/, RESULTS/isit_wcc/, docs/isit/width_round/wcc/).  The import chain chdir's
to the beam_search repo root, so every path here is absolute.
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
BS_ROOT = Path(os.environ.get("ISIT_BS_ROOT", "/home/pj9034/aSCED/.claude/worktrees/beam_search")).resolve()
BS_SWEEPS = BS_ROOT / "sweeps"
for _p in (str(HERE), str(BS_SWEEPS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import sec4c_rt2048_common as C  # noqa: E402  (chdir's to the beam_search root via the import chain)
import sec4c_rt2048_test_run as tr  # noqa: E402
import sec4c_rt2048_testw_run as tw  # noqa: E402

itc, bb, base = C.itc, C.bb, tr.base
CODE = C.CODE
BSZ = 20000
RT_RAW = C.RESULTS / "test" / "raw"          # Task 1 TEST raw results (read only)
OUT = ROOT / "RESULTS" / "isit_wcc"
DOCS = ROOT / "docs" / "isit" / "width_round" / "wcc"
LIB_COMMIT, LIB_SO_MD5 = "06e3651", "26032045a3a0721e2de570a79ba45a33"

EXISTING = ("bsd2048", "bsd2048b256t", "bsd2048rt", "bsd2048rtW")
NEW = {"bsd2048rt_b6.5": ("bsd2048rt", 6.5), "bsd2048rtW_b5": ("bsd2048rtW", 5.0)}
DECODERS = EXISTING + tuple(NEW)
LABEL = {
    "bsd2048": "BSD-2048, 5G parameters (transfer): W 64, W0 1024, alpha 2, NMSA 0.75, beta 5, T 155",
    "bsd2048b256t": "BSD-2048, BSD-256* parameters: W 64, W0 1024, alpha 1, NMSA 0.675, beta 5, T 130",
    "bsd2048rt": "BSD-2048, dedicated retune (W 64): W 64, W0 1024, alpha 1.25, NMSA 0.675, beta 5, T 130",
    "bsd2048rtW": "BSD-2048, W = W0 selection: W 1024, W0 1024, alpha 1.25, NMSA 0.675, beta 6.5, T 130",
    "bsd2048rt_b6.5": "control: W 64, W0 1024, alpha 1.25, NMSA 0.675, beta 6.5, T 130",
    "bsd2048rtW_b5": "control: W 1024, W0 1024, alpha 1.25, NMSA 0.675, beta 5, T 130",
}
CELL = {"bsd2048rt": (64, 5.0), "bsd2048rt_b6.5": (64, 6.5), "bsd2048rtW_b5": (1024, 5.0), "bsd2048rtW": (1024, 6.5)}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def md5(path):
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


def list_sha(bs):
    return hashlib.sha1(",".join(map(str, bs)).encode()).hexdigest()


def provenance():
    pv = C.provenance()
    pv["isit_wcc_scripts"] = str(HERE)
    pv["isit_wcc_script_md5"] = {p.name: md5(p) for p in sorted(HERE.glob("isit_wcc_*")) if p.is_file()}
    pv["selection_md5"] = md5(C.RESULTS / "selection.json")
    pv["w_selection_md5"] = md5(C.RESULTS / "w_selection.json")
    return pv


def build(code, snr, name):
    """(cfg, meta) of decoder `name`; existing decoders via the Task 1 builders, new ones = parent with beta only."""
    if name in ("bsd2048", "bsd2048b256t", "bsd2048rt"):
        return tr.build(code, snr, name)
    if name == "bsd2048rtW":
        return tw.build_w(code, snr)
    parent, beta = NEW[name]
    _pcfg, pmeta = build(code, snr, parent)
    if parent == "bsd2048rt":
        p, W = tr.params_of("bsd2048rt")
    else:
        s = json.load(open(tw.WSEL))
        p, W = dict(C.TRANSFER, alpha=s["alpha"], ms_scale=s["ms_scale"], beta=s["beta"], T=s["T"]), int(s["W"])
    _row, cfg, meta = C.config(code, snr, dict(p, beta=beta), W=W)
    rb, prb = meta["readback"], pmeta["readback"]
    diff = sorted(k for k in set(rb) | set(prb) if rb.get(k) != prb.get(k))
    assert diff == ["accept_max_discrepancy"], (name, diff)
    assert abs(rb["accept_max_discrepancy"] - beta * itc.lc(code, snr)) < 1e-9, rb
    assert (rb["beam_width"], rb["first_prune_width"], meta["B"]) == (CELL[name][0], 1024, 2048), rb
    meta.update(parent=parent, readback_diff_vs_parent=diff, beta=beta,
                parent_selection_md5=pmeta.get("selection_md5") or pmeta.get("w_selection_md5"))
    return cfg, meta


def decode_batch(code, G, H, snr, b, decoders, cfgs, meta, num_threads, max_frames=None):
    """Exactly the per-batch body of sec4c_rt2048_test_run.main: returns (npz arrays, per-frame dicts, seconds, D_tx)."""
    cw, llr, L_c = itc.frames(code, G, snr, "test", b, BSZ)
    sha = hashlib.sha1(llr.tobytes()).hexdigest()  # of the FULL batch
    if max_frames is not None:
        cw, llr = cw[:max_frames], llr[:max_frames]
    D_tx = base.discrepancy(cw, llr)
    secs, full = {}, {}
    for d in decoders:
        t0 = time.time()
        r = base.decode(cfgs[d], cw, llr, L_c, num_threads)
        secs[d] = time.time() - t0
        f = base.per_frame(d, r, cw, llr, H, D_tx)
        if int(f["peak"].max(initial=0)) > meta[d]["B"]:
            raise SystemExit(f"{d}: peak {int(f['peak'].max())} > B {meta[d]['B']}")
        full[d] = f
    arrays = base.compact(full, D_tx, sha)
    arrays.update({f"{d}__seconds": np.array(secs[d]) for d in decoders})
    return arrays, full, secs, D_tx


# ---------------------------------------------------------------- Task 1 TEST batch sets (read only)
def _group_batches(group, snr):
    bs = []
    for js in sorted((RT_RAW / group / f"snr{snr:g}").glob("shard*.json")):
        bs += json.load(open(js))["batches_done"]
    assert len(bs) == len(set(bs)), (group, snr)
    return sorted(bs)


def task1_batches(snr):
    """{group: sorted batch ids} of the Task 1 TEST results at snr (paired / ext: bsd2048rt; pairedW / extW / moreW:
    bsd2048rtW)."""
    return {g: _group_batches(g, snr) for g in ("paired", "ext", "pairedW", "extW", "moreW")}


def goal_a_sets(snr):
    """common = batches with both existing cells; onlyW = batches with bsd2048rtW only (Task 1 moreW)."""
    g = task1_batches(snr)
    rt = set(g["paired"]) | set(g["ext"])
    rtw = set(g["pairedW"]) | set(g["extW"]) | set(g["moreW"])
    assert not rt - rtw, sorted(rt - rtw)[:10]
    kind = {}
    for grp, k in (("paired", "paired"), ("ext", "ext"), ("moreW", "moreW")):
        for b in g[grp]:
            kind[b] = k
    return dict(common=sorted(rt & rtw), onlyW=sorted(rtw - rt), kind=kind)


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    json.dump(obj, open(tmp, "w"), indent=1, default=str)
    os.replace(tmp, path)


def slurm():
    return C.slurm()
