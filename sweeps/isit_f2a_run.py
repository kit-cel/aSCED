# pylint: disable=invalid-name
"""Width round WP F2A (docs/isit/width_round/{TASK,PLAN}.md): Fig. 2(a) of the current paper (data name fig1a_*),
FER vs peak concurrency B at 3.0 dB on 5G BG2 (132,66), for the four prune scores
    S1    (paper S_2)                     = ablation row v00_headline (linear bethe_msg:1;pm_ch:2 at every prune)
    unsat (paper wt(s), syndrome weight)  = v04_score_unsat (no prune score: ranking by score_policy unsat_checks)
    qbeam (paper S_Ye)                    = v05_score_qbeam (only the prune score changes)
    genie                                 = v11_genie (S1 + the path consistent with the sent word kept first)
at B in {32, 64, 128, 256, 512, 1024, 2048} with W0 = B / 2 and W = min(W0, 64) (TASK: "W = min(W0, 64)
throughout"; the W = W0 study is WP W5G).  Everything else = the ablation row (handoff D1/D6: max_unsat on all
VNs, +-30 clamps, prune after the children's chunk, I = 5, esD5K5 = D <= 5 L_c else K = 5, 64 distinct words,
min-D output, T = 155, NMSA 0.75 flooding), asserted on the bound config object.

ONE code path = the verified revision runner sweeps/isit_rev_beam_run.py (decode_batch, per-frame records, exact
effort / peak / latency histograms), imported unchanged from the beam_search worktree, with
  * the variants above registered in its VARIANTS table (ablation row + W / W0 override, via its variant_row),
  * build_config: S1 variants through the revision's own build_config (its S1 asserts); unsat / qbeam / genie
    through build_config_any below (the same row -> config chain, score-specific asserts),
  * prune_steps: the revision's function for every score evaluated at every prune (S1, qbeam, genie: the lib counts
    every ranked candidate in scored_candidates[:, 0]); for unsat (no prune score, lib counter [:, 0] stays 0) the
    same reconstruction from the round events, [:, 0] asserted 0, the stage counter [:, 2] asserted as before.
Frames: stream role "revision" (ROLE_ID 5, MASTER_SEED 20261215), 3.0 dB, batch size 20000 -> batches [0, 50) are
EXACTLY the frames of the plotted S1 B 32 / 64 / 256 points (RESULTS/isit_revision/beam, jobs 617202/617203; the
B 256 one is also the Fig. 3 headline at 3.0 dB); batches [50, 75) extend the same stream (not used by any earlier
3.0 dB run of that stream).  Every variant sees the same frames -> the four scores are compared frame by frame at
every B, and across B.  S1_B32 / S1_B64 / S1_B256 on batches [0, 50) must reproduce the stored revision records bit
for bit (sweeps/isit_f2a_bitid.py).
Effort: "effort" = BP iterations summed over all paths; "scored" = the lib's counter of candidates ranked by a prune
score.  Scoring charge (TASK §3: one BP-iteration equivalent per Bethe score evaluation): S1 and genie evaluate the
Bethe term -> effort incl. scoring = effort + scored (hist "effort_incl"); unsat and qbeam evaluate none -> effort
incl. scoring = effort (their "effort_incl" hist is effort + ranked candidates, NOT the charged effort;
"scoring_charge": "none").
Output per (variant, shard): ROOT/RESULTS/isit_f2a/raw/snr3/<variant>__shard<k>.{json,npz} (formats of the revision
runner; npz = raw, never committed).  Resumable per (variant, shard).
Location: mirror tree (ROOT = parent of this sweeps/ dir; PLAN.md write-location rule: the beam_search worktree
refused the write).  The ISIT modules are imported read-only from ISIT_SWEEPS (default: beam_search/sweeps).  The
import chain chdir's to the beam_search root, so every output path here is absolute (ROOT-based).
  PYTHONPATH=<isit-ablation noms-cp313 overlay pkg> <beam_search>/.venv-isit/bin/python sweeps/isit_f2a_run.py \
      --manifest sweeps/isit_f2a_manifest.csv --row N
NOT `uv run`.
"""
import argparse
import csv
import json
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BS_SWEEPS = Path(os.environ.get("ISIT_SWEEPS", "/home/pj9034/aSCED/.claude/worktrees/beam_search/sweeps")).resolve()
for _p in (str(BS_SWEEPS), str(HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import numpy as np  # noqa: E402
import isit_transfer_common as itc  # noqa: E402  (chdir's to the beam_search root)
import isit_rev_beam_run as rbr  # noqa: E402  (registers stream role "revision" = 5)

assert rbr.ROLE == "revision" and itc.ROLE_ID[rbr.ROLE] == 5
OUT_DEF = ROOT / "RESULTS" / "isit_f2a"
SCORES = {"S1": "v00_headline", "unsat": "v04_score_unsat", "qbeam": "v05_score_qbeam", "genie": "v11_genie"}
BETHE_SCORED = {"S1": True, "genie": True, "unsat": False, "qbeam": False}
WIDTHS = (32, 64, 128, 256, 512, 1024, 2048)
# revision variants with the same configuration on the same frames (bit-identity references)
REVISION_TWIN = {"S1_B32": "B32", "S1_B64": "B64", "S1_B256": "B256"}


def widths(B):
    W0 = B // 2
    return min(W0, 64), W0


def parse_variant(variant):
    m = re.fullmatch(r"(S1|unsat|qbeam|genie)_B(\d+)", variant)
    assert m and int(m.group(2)) in WIDTHS, variant
    return m.group(1), int(m.group(2))


for _s, _abl in SCORES.items():
    for _B in WIDTHS:
        _W, _W0 = widths(_B)
        _v = dict(abl=_abl, W=_W, W0=_W0)
        assert rbr.VARIANTS.setdefault(f"{_s}_B{_B}", _v) == _v, _s
for _v, _r in REVISION_TWIN.items():  # the twins carry the revision variants' exact settings
    _rv = rbr.VARIANTS[_r]
    assert rbr.VARIANTS[_v] == dict(abl=_rv["abl"], W=_rv.get("W", 64), W0=_rv.get("W0", 128)), _v
    assert not ({"T", "union"} & set(_rv)), _r


def readback_any(cfg):
    """itc.readback, also for configs without prune-score weights (unsat, qbeam)."""
    if len(list(cfg.prune_score_weights)):
        return itc.readback(cfg)
    out = dict(alpha=None, bethe_msg_weight=None, nonzero_weights={}, accept_max_discrepancy=cfg.accept_max_discrepancy,
               T=int(cfg.max_iterations), ms_scale=cfg.norm_factor, ms_offset=getattr(cfg, "ms_offset", None),
               cn_update_type=cfg.cn_update_type, scheduling_type=cfg.scheduling_type,
               early_stopping=cfg.early_stopping)
    for a in ("beam_width", "first_prune_width", "iters_per_round", "beam_initial_iters", "warm_start",
              "split_policy", "split_top_k", "clamp_llr", "prune_timing", "score_policy", "prune_score",
              "prune_score_stages", "prune_genie", "target_converged", "target_converged_distinct",
              "stop_extra_rounds", "max_concurrent_decoders", "keep_alive_after_convergence", "architecture"):
        if hasattr(cfg, a):
            v = getattr(cfg, a)
            out[a] = v if isinstance(v, (int, float, str, bool)) else str(v)
    out["split_allowed_set"] = int(np.asarray(getattr(cfg, "split_allowed", [])).size)
    out["affine_offset_nonzero"] = int(np.count_nonzero(np.asarray(cfg.affine_offset)))
    return out


_rev_build_config = rbr.build_config
_rev_prune_steps = rbr.prune_steps
_STATE = dict(counter=True)  # does the lib count ranked candidates in scored_candidates[:, 0] for this variant?


def build_config_any(variant, snr):
    score, B = parse_variant(variant)
    _STATE["counter"] = score != "unsat"
    if score == "S1":
        out = _rev_build_config(variant, snr)  # the revision's own builder + its S1 asserts
        assert out[4] == widths(B), (variant, out[4])
        return out
    row = rbr.variant_row(variant, snr)
    code, cfg = itc.config_from_row(row)
    cfg.freeze_dump_max_records = rbr.FREEZE_DUMP_CAP  # diagnostics only: round events -> per-step counts
    rb = readback_any(cfg)
    W, W0 = int(row["beam_width"]), int(row["first_prune_width"])
    assert (W, W0) == widths(B), (variant, W, W0)
    acc = float(row["accept_max_discrepancy"])
    sa = np.asarray(getattr(cfg, "split_allowed", []))
    assert (rb["beam_width"] == W and rb["first_prune_width"] == W0 and rb["T"] == 155 == int(row["max_iterations"])
            and rb["ms_scale"] == 0.75 and not rb.get("ms_offset") and rb["target_converged"] == 64
            and rb["target_converged_distinct"] and rb["stop_extra_rounds"] == 5
            and abs(rb["accept_max_discrepancy"] - acc) < 1e-12 and rb["split_policy"] == "max_unsat"
            and rb["split_top_k"] == 1 and rb["prune_timing"] == "after_chunk" and rb["score_policy"] == "unsat_checks"
            and rb["clamp_llr"] == 30.0 and rb["iters_per_round"] == 5 and rb["beam_initial_iters"] == 0
            and rb["warm_start"] and rb["max_concurrent_decoders"] == 0 and not rb["keep_alive_after_convergence"]
            and rb["cn_update_type"] == "msa" and rb["scheduling_type"] == "flooding"
            and rb["affine_offset_nonzero"] == 0 and row["mask"] == "all" and (sa.size == 0 or sa.all())), rb
    if score == "genie":  # S1 + genie at every prune
        assert (rb["prune_score"] == "linear" and rb["alpha"] == 2.0 and rb["bethe_msg_weight"] == 1.0
                and set(rb["nonzero_weights"]) == {"bethe_msg", "pm_ch"} and rb["prune_score_stages"] == "all"
                and rb["prune_genie"] is True and cfg.oracle_trace), rb
    elif score == "qbeam":
        assert (rb["prune_score"] == "qbeam" and not rb["nonzero_weights"] and rb["prune_score_stages"] == "all"
                and rb["prune_genie"] is False), rb
    else:  # unsat: no prune score -> every prune ranks by score_policy unsat_checks
        assert rb["prune_score"] == "" and not rb["nonzero_weights"] and rb["prune_genie"] is False, rb
    assert code["k"] == 66 and abs(acc - 5 * 2.0 * 10 ** (snr / 10)) < 1e-5, acc  # 5 L_c, L_c = 4 R Eb/N0
    rb["split_allowed_count"] = int(sa.sum()) if sa.size else None
    return row, code, cfg, rb, (W, W0)


def prune_steps_any(re_, scored, n_frames, W, W0):
    """The revision's reconstruction; for unsat (lib counter [:, 0] = 0 by design) the same reconstruction with
    [:, 0] asserted 0 and the candidate sums filled in, so that the revision function's other asserts (round order,
    # prune stages == lib counter [:, 2], no pre-run pruning) run unchanged."""
    if _STATE["counter"]:
        return _rev_prune_steps(re_, scored, n_frames, W, W0)
    sc = np.asarray(scored, dtype=np.int64)
    assert not sc[:, 0].any(), "unsat ranking: the lib's prune-score counter must stay 0"
    fake = sc.copy()
    fr = np.asarray(re_.get("frame", np.zeros(0)), dtype=np.int64)
    a = np.asarray(re_.get("num_active", np.zeros(0)), dtype=np.int64)
    if fr.size:  # same prune rule as the revision function
        start = np.r_[True, fr[1:] != fr[:-1]]
        last = np.r_[fr[1:] != fr[:-1], True]
        grp = np.cumsum(start) - 1
        c1 = (~last & (a > W0)).astype(np.int64)
        cs = np.cumsum(c1)
        prior = (cs - c1) - (cs - c1)[start][grp]
        prune = ~last & ((a > W0) | ((prior > 0) & (a > W)))
        fake[:, 0] = np.bincount(fr[prune], weights=a[prune], minlength=n_frames).astype(np.int64)
    return _rev_prune_steps(re_, fake, n_frames, W, W0)


rbr.build_config = build_config_any  # rbr.run_variant / Acc.add look these names up in rbr's namespace
rbr.prune_steps = prune_steps_any


def provenance(lib="abl"):
    pv = rbr.check_lib(lib)  # aborts unless the isit-ablation @06e3651 noms overlay (.so md5 26032045...) is loaded
    pv["script_md5"].update({p.name: itc._md5(p) for p in sorted(HERE.glob("isit_f2a_*.py"))})  # noqa
    pv["f2a_root"] = str(ROOT)
    pv["isit_sweeps"] = str(BS_SWEEPS)
    return pv


def result_dict(variant, snr, k, b0, b1, bsz, num_threads, acc, meta, pv, task=None, manifest_row=None):
    score, B = parse_variant(variant)
    W, W0 = widths(B)
    res = dict(stage="ISIT_F2A", task=task, code=rbr.CODE, snr=snr, variant=variant, score=score, B=B, W=W, W0=W0,
               scoring_charge="bethe" if BETHE_SCORED[score] else "none", revision_twin=REVISION_TWIN.get(variant),
               role=rbr.ROLE, role_id=itc.ROLE_ID[rbr.ROLE], master_seed=itc.MASTER_SEED, shard=k,
               batches=[b0, b1], batch_size=bsz, num_threads=num_threads, manifest_row=manifest_row, provenance=pv,
               slurm=dict(job=os.environ.get("SLURM_JOB_ID"), array_job=os.environ.get("SLURM_ARRAY_JOB_ID"),
                          array_task=os.environ.get("SLURM_ARRAY_TASK_ID"), node=os.environ.get("SLURMD_NODENAME")),
               note=("FE over all 154 positions; effort = BP iterations summed over all paths (BP only); scored = "
                     "candidates ranked by a prune score (lib counter; 0 for unsat); effort incl. scoring = effort + "
                     "scored iff scoring_charge == 'bethe' (S1, genie), else = effort (hist 'effort_incl' of unsat / "
                     "qbeam = effort + ranked candidates, NOT the charged effort); outcome = Beam_Search oracle "
                     "class (0 ok, 1 ML-type, 2 found-not-selected, 3 pruned, 4 survived-not-found); no_cw = output "
                     "not a codeword (detected failure); latency = parallel BP iteration depth; "
                     "error_frames = [batch, index, outcome]"), **meta, **acc.summary(bsz))
    res["effort_charged_mean"] = res["effort_incl_mean"] if BETHE_SCORED[score] else res["effort_mean"]
    res["peak_equals_B"] = bool(res["peak_max"] == B)
    return res


def write_outputs(vdir, variant, k, res, arr):
    npz = vdir / f"{variant}__shard{k}.npz"
    tmp = npz.with_name(npz.stem + ".tmp.npz")
    np.savez_compressed(tmp, **arr)
    os.replace(tmp, npz)
    js = vdir / f"{variant}__shard{k}.json"
    tmp = js.with_suffix(".tmp")
    with open(tmp, "w") as f:
        json.dump(res, f, indent=1, default=str)
    os.replace(tmp, js)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=str(HERE / "isit_f2a_manifest.csv"))
    ap.add_argument("--row", type=int, required=True)
    ap.add_argument("--out", default=str(OUT_DEF))
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "32")))
    ap.add_argument("--gen-workers", type=int, default=4)
    a = ap.parse_args()
    manifest, out = Path(a.manifest).resolve(), Path(a.out).resolve()  # absolute before anything else
    with open(manifest) as f:
        row = next(r for r in csv.DictReader(f) if int(r["task"]) == a.row)
    assert row["lib"] == "abl", row
    pv = provenance(row["lib"])
    code = itc.build_code(rbr.CODE)
    G = itc.generator(code)
    snr, k = float(row["snr"]), int(row["shard"])
    bsz, b0, b1 = int(row["batch_size"]), int(row["batch0"]), int(row["batch1"])
    vdir = out / "raw" / f"snr{snr:g}"
    vdir.mkdir(parents=True, exist_ok=True)
    (out / "tasks").mkdir(parents=True, exist_ok=True)
    t_task, done = time.time(), []
    for variant in row["variants"].split(";"):
        if (vdir / f"{variant}__shard{k}.json").exists():
            rbr.log(f"  {variant} shard {k}: exists, skipped")
            done.append(variant)
            continue
        rbr.log(f"task {a.row}: {snr} dB {variant} batches [{b0},{b1}) x {bsz}, {a.num_threads} threads")
        acc, meta = rbr.run_variant(variant, snr, bsz, b0, b1, code, G, a.num_threads, a.gen_workers)
        res = result_dict(variant, snr, k, b0, b1, bsz, a.num_threads, acc, meta, pv, task=a.row, manifest_row=row)
        if not res["peak_equals_B"]:
            rbr.log(f"  WARNING {variant}: peak max {res['peak_max']} != B {res['B']}")
        write_outputs(vdir, variant, k, res, acc.arrays())
        rbr.log(f"  {variant} shard {k}: FE {res['fe']} / {res['frames']}, effort {res['effort_mean']:.3f} "
                f"(charged {res['effort_charged_mean']:.3f}), peak max {res['peak_max']}, latency max "
                f"{res['latency_max']}, {res['seconds']:.0f}s")
        done.append(variant)
    with open(out / "tasks" / f"task{a.row:04d}.json", "w") as f:
        json.dump(dict(task=a.row, snr=snr, shard=k, variants=done, seconds=time.time() - t_task, provenance=pv),
                  f, indent=1)


if __name__ == "__main__":
    main()
