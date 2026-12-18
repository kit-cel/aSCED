# pylint: disable=invalid-name
"""ISIT revision runs for BSD-B on 5G BG2 (132,66) (docs/isit/ISIT_HANDOFF_beam_search.md D1-D3, D6): ONE
decode_batch runner with per-frame records for
  (1) Fig. 1(a) / Fig. 2 / Table II at T = 155: S1 B 32 (W = W0 = 16), S1 B 64 (W = W0 = 32), headline B 256
      (W 64, W0 128): FE, effort BP-only and incl. S1 scoring, scored candidates per prune step, peak, percentiles;
  (2) Table I paired: headline v00 vs v10 (tc8) / v02 (state VNs excluded) on the SAME frames;
  (3) headline at T = 105 vs T = 155 on the same frames;
  (4) union = headline B 256 + aSCED-48 (ungated ensemble, sweeps/bacross_common.asced_config) iff the beam split
      and spent > 200 BP iterations (rule of sweeps/isit_trigunion_run.py), output = more likely valid codeword.
Configs: rows of sweeps/isit_abl_manifest.csv via isit_transfer_common.config_from_row (the runner chain behind
RESULTS/isit_ablation); B 32 / B 64 / T 105 = the v00 row with beam_width / first_prune_width / max_iterations
changed; at SNRs without an ablation row: the variant's 3.0 dB row with snr and accept_max_discrepancy =
f"{5 L_c:.6f}" (= sweeps/generate_isit_manifests.lc5) replaced.
Frames: isit_transfer_common.frames with the NEW stream role "revision" (ROLE_ID 5, MASTER_SEED 20261215): batch b
at (code, snr) = default_rng([20261215, 1, round(1000 snr), 5, b]) with the row's batch_size -> every variant
decoding batch b sees the same frames (paired across variants and across the two library builds).
Libraries (overlay packages via PYTHONPATH, no uv): lib "abl" = channel-code-lib2 isit-ablation @06e3651 (NOMS
overlay, the build of itc.require_overlay); lib "union" = channel-code-lib2 fix/isit-union-bpfix @6fbc291 (= 06e3651
+ cherry-pick of 387bed1: BP_Flooding::decode() no longer counts a non-converged run as max_it + 1, so an aSCED-48
member that does not converge counts 32, not 33; the beam uses init_decode/run_chunk, untouched).
Scored candidates per prune step: reconstructed from info["round_events"] (freeze_dump_max_records > 0; never
affects decoding): a prune runs after round r iff r is not the frame's last round and num_active_r > W0 (before
the first prune) or > W (after it); #scored = num_active_r. Asserted per frame against
info["scored_candidates"][:, 0] (scored post-run) and [:, 2] (# post-run prune stages); [:, 1] = [:, 3] = 0.
Effort incl. scoring = effort + scored_candidates[:, 0] + [:, 1] (handoff D3; S1 for every beam variant here).
Output per (variant, snr, shard) under <out>/raw/snr<snr>/:
  <variant>__shard<k>.json  aggregates (FE, frames, effort sums, exact histograms of effort / effort incl.
                            scoring / peak / latency / per-step candidates, error frame ids + classes, provenance)
  <variant>__shard<k>.npz   per-frame records of every frame that split or failed (gid = batch * batch_size +
                            index; ok, conv, oracle outcome, effort, scored, latency, peak, # splits / rounds /
                            prune stages, ragged per-step candidates; union: aSCED / union fields of the triggered frames), the per-batch
                            effort histogram of the non-split frames (root only, identical for every variant on a
                            frame), and LLR / sent word / output of every error frame (offline replay).
Resumable per (variant, shard).  Aborts unless the row's library build is the loaded one.
  PYTHONPATH=<overlay pkg of the row's lib> .venv-isit/bin/python sweeps/isit_rev_beam_run.py \
      --manifest sweeps/isit_rev_beam_manifest.csv --row N --out RESULTS/isit_revision/beam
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

ROLE = "revision"
itc.ROLE_ID.setdefault(ROLE, 5)
assert itc.ROLE_ID[ROLE] == 5 and len(set(itc.ROLE_ID.values())) == len(itc.ROLE_ID)
CODE = "BG2_132_66"
UNION_WT = Path("/home/pj9034/channel-code-lib2/.claude/worktrees/union-bpfix")
LIBS = {
    "abl": dict(worktree=itc.LIB_WORKTREE, commit=itc.LIB_COMMIT, so_md5=itc.OVERLAY_SO_MD5, pkg=itc.OVERLAY_PKG),
    "union": dict(worktree=UNION_WT, commit="6fbc291", so_md5="28856482215c33273c4f908322c1dfb9",
                  pkg=UNION_WT / "build/union-cp313/pkg"),
}
VARIANTS = {  # name -> ablation-manifest variant + overrides (W, W0 = beam_width, first_prune_width; T)
    "B256": dict(abl="v00_headline"),
    "B256_T105": dict(abl="v00_headline", T=105),
    "B64": dict(abl="v00_headline", W=32, W0=32),
    "B32": dict(abl="v00_headline", W=16, W0=16),
    "v02_nostate": dict(abl="v02_no_state_split"),
    "v10_tc8": dict(abl="v10_stop_tc8"),
    "union": dict(abl="v00_headline", union=True),
}
UNION_X = 200  # a-priori trigger threshold on the beam's BP-only effort (RESULTS/trig_union)
FREEZE_DUMP_CAP = 1 << 60
ROOT_CHUNK = 5
NS_BINS = ROOT_CHUNK + 1  # effort histogram of the non-split frames: values 0..5
N = 154


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def lc5(snr):
    return f"{5 * 2 * 10 ** (snr / 10):.6f}"  # = sweeps/generate_isit_manifests.lc5 (5 L_c at R 1/2)


def variant_row(variant, snr):
    v = VARIANTS[variant]
    with open(itc.SWEEPS / "isit_abl_manifest.csv") as f:
        rows = [r for r in csv.DictReader(f) if r["variant"] == v["abl"]]
    exact = [r for r in rows if abs(float(r["snr"]) - snr) < 1e-9]
    row = dict(exact[0] if exact else next(r for r in rows if r["snr"] == "3.0"))
    if not exact:
        row["snr"] = f"{snr:.1f}"
        if float(row["accept_max_discrepancy"]) >= 0:
            row["accept_max_discrepancy"] = lc5(snr)
    if "W" in v:
        row.update(beam_width=str(v["W"]), first_prune_width=str(v["W0"]))
    if "T" in v:
        row["max_iterations"] = str(v["T"])
    row["abl_variant"], row["variant"] = row["variant"], variant
    return row


def build_config(variant, snr):
    row = variant_row(variant, snr)
    code, cfg = itc.config_from_row(row)
    cfg.freeze_dump_max_records = FREEZE_DUMP_CAP  # diagnostics only: round events -> per-step counts
    rb = itc.readback(cfg)
    W, W0 = int(row["beam_width"]), int(row["first_prune_width"])
    acc = float(row["accept_max_discrepancy"])
    sa = np.asarray(getattr(cfg, "split_allowed", []))
    assert (rb["beam_width"] == W and rb["first_prune_width"] == W0 and rb["T"] == int(row["max_iterations"])
            and rb["alpha"] == 2.0 and rb["bethe_msg_weight"] == 1.0
            and set(rb["nonzero_weights"]) == {"bethe_msg", "pm_ch"} and rb["ms_scale"] == 0.75
            and not rb.get("ms_offset") and rb["target_converged"] == int(row["target_converged"])
            and rb["target_converged_distinct"] == bool(int(row["target_converged_distinct"]))
            and rb["stop_extra_rounds"] == int(row["stop_extra_rounds"])
            and abs(rb["accept_max_discrepancy"] - acc) < 1e-12 and rb["split_policy"] == "max_unsat"
            and rb["prune_timing"] == "after_chunk" and rb["prune_score_stages"] == "all" and not rb["prune_genie"]
            and rb["clamp_llr"] == 30.0 and rb["iters_per_round"] == 5 and rb["beam_initial_iters"] == 0
            and rb["max_concurrent_decoders"] == 0 and not rb["keep_alive_after_convergence"]), rb
    if row["mask"] == "normal":
        vt = np.asarray(code["vn_type"])
        assert sa.size == vt.size and np.array_equal(sa.astype(bool), vt == 0) and int(sa.sum()) == 132, sa
    else:
        assert row["mask"] == "all" and (sa.size == 0 or sa.all()), sa
    if acc >= 0:
        assert code["k"] == 66 and abs(acc - 5 * 2.0 * 10 ** (snr / 10)) < 1e-5, acc  # 5 L_c, L_c = 4 R Eb/N0
    rb["split_allowed_count"] = int(sa.sum()) if sa.size else None
    return row, code, cfg, rb, (W, W0)


def check_lib(lib):
    spec = LIBS[lib]
    so = itc.loaded_so()
    wt = spec["worktree"]
    pv = dict(lib=lib, lib_worktree=str(wt), lib_head=itc._git(wt, "rev-parse", "HEAD"),  # pylint: disable=W0212
              lib_branch=itc._git(wt, "rev-parse", "--abbrev-ref", "HEAD"),  # pylint: disable=W0212
              lib_tracked_dirty=itc._git(wt, "status", "--porcelain", "--untracked-files=no"),  # pylint: disable=W0212
              so_path=str(so), so_md5=itc._md5(so) if so else None,  # pylint: disable=W0212
              ccl_file=str(itc.ccl.__file__), asced_worktree=str(itc.SWEEPS.parent),
              asced_head=itc._git(itc.SWEEPS.parent, "rev-parse", "HEAD"),  # pylint: disable=W0212
              asced_branch=itc._git(itc.SWEEPS.parent, "rev-parse", "--abbrev-ref", "HEAD"),  # pylint: disable=W0212
              script_md5={p.name: itc._md5(p) for p in sorted(itc.SWEEPS.glob("isit_rev_beam_*.py"))})  # noqa
    pv["script_md5"]["isit_transfer_common.py"] = itc._md5(itc.SWEEPS / "isit_transfer_common.py")  # noqa
    ok = (pv["so_md5"] == spec["so_md5"] and pv["lib_head"].startswith(spec["commit"]) and not pv["lib_tracked_dirty"]
          and so is not None and Path(so).resolve().is_relative_to(Path(spec["pkg"]).resolve()))
    if not ok:
        raise SystemExit(f"wrong decoder library for lib={lib}: {pv}")
    return pv


def prune_steps(re, scored, n_frames, W, W0):
    """(frame, #candidates) of every prune step, in frame / round order, + # rounds per frame, from the round
    events; asserts the lib's per-frame counters (scored post-run, # post-run prune stages)."""
    fr = np.asarray(re.get("frame", np.zeros(0)), dtype=np.int64)
    a = np.asarray(re.get("num_active", np.zeros(0)), dtype=np.int64)
    rnd = np.asarray(re.get("round", np.zeros(0)), dtype=np.int64)
    if fr.size:
        start = np.r_[True, fr[1:] != fr[:-1]]
        last = np.r_[fr[1:] != fr[:-1], True]
        assert np.all(np.diff(fr) >= 0) and np.all((np.diff(rnd) == 1) | start[1:]), "round events out of order"
        assert np.all(rnd[start] == 1), "round events must start at round 1"
        grp = np.cumsum(start) - 1
        c1 = (~last & (a > W0)).astype(np.int64)
        cs = np.cumsum(c1)
        prior = (cs - c1) - (cs - c1)[start][grp]  # rows with a > W0 strictly before this row, same frame
        prune = ~last & ((a > W0) | ((prior > 0) & (a > W)))
    else:
        prune = np.zeros(0, bool)
    sc = np.asarray(scored, dtype=np.int64)
    rec_sc = np.bincount(fr[prune], weights=a[prune], minlength=n_frames).astype(np.int64)
    rec_st = np.bincount(fr[prune], minlength=n_frames).astype(np.int64)
    assert np.array_equal(rec_sc, sc[:, 0]), "scored-candidate reconstruction != lib counter"
    assert np.array_equal(rec_st, sc[:, 2]), "prune-stage reconstruction != lib counter"
    assert not sc[:, 1].any() and not sc[:, 3].any() and not sc[:, 4].any(), "pre-run pruning must be off"
    return fr[prune], a[prune], np.bincount(fr, minlength=n_frames).astype(np.int64)


def hist_add(h, values):
    v, c = np.unique(np.asarray(values, dtype=np.int64), return_counts=True)
    for x, y in zip(v.tolist(), c.tolist()):
        h[x] = h.get(x, 0) + y


def pct_from_hist(h, qs=(50, 99, 99.9)):
    """Exact inverted-CDF percentiles (smallest x with F(x) >= q), max and mean of a {value: count} histogram."""
    if not h:
        return {}
    keys = np.array(sorted(h), dtype=np.int64)
    cnt = np.array([h[k] for k in sorted(h)], dtype=np.int64)
    cum = np.cumsum(cnt)
    out = {f"p{q:g}": int(keys[min(np.searchsorted(cum, q / 100 * cum[-1], side="left"), keys.size - 1)])
           for q in qs}
    out.update(max=int(keys[-1]), mean=float((keys * cnt).sum() / cum[-1]), n=int(cum[-1]))
    return out


class Acc:
    """Accumulator of one (variant, shard)."""

    REC = dict(gid=np.int64, ok=bool, conv=bool, outcome=np.int8, effort=np.uint32, scored=np.uint32,
               latency=np.uint16, peak=np.uint16, n_splits=np.uint16, n_rounds=np.uint16, n_prune=np.uint16)
    UREC = dict(gid=np.int64, b_valid=bool, a_ok=bool, a_valid=bool, a_eff=np.uint32, corr_b=np.float64,
                corr_a=np.float64, u_ok=bool)  # triggered frames only (elsewhere the union output = the beam's)
    HISTS = ("effort", "effort_incl", "peak", "latency", "n_prune")
    UHISTS = ("a_eff_trig", "union_effort", "union_effort_incl")

    def __init__(self, union):
        self.union = union
        self.rec = {k: [] for k in self.REC}
        self.urec = {k: [] for k in self.UREC}
        self.step_cand = []
        self.ns = []
        self.err = {k: [] for k in ("gid", "llr", "cw", "dec", "outcome")}
        self.uerr = {k: [] for k in ("gid", "llr", "cw", "b_dec", "a_dec", "b_outcome")}
        self.h = {k: {} for k in self.HISTS + (self.UHISTS if union else ())}
        self.steps = {}
        self.agg = dict(frames=0, n_batches=0, fe=0, effort_sum=0, scored_sum=0, split=0, no_cw=0, wrong_root=0,
                        latency_max=0, peak_max=0, outcome_counts={}, err_outcome_counts={})
        if union:
            self.agg.update(fe_union=0, n_trig=0, a_eff_sum=0, a_fe_trig=0, union_pick_a=0, union_ties=0,
                            fe_beam_rescued=0, fe_union_new=0)

    def add(self, b, bsz, cw, llr, dec, conv, outcome, info, W, W0, ua=None):
        n = cw.shape[0]
        ok = np.all(dec == cw, axis=1)
        conv = np.asarray(conv, dtype=bool)
        outcome = np.asarray(outcome, dtype=np.int8)
        eff = np.asarray(info["effort"], dtype=np.int64)
        sc = np.asarray(info["scored_candidates"], dtype=np.int64)
        scored = sc[:, 0] + sc[:, 1]
        lat = np.asarray(info["latency"], dtype=np.int64)
        peak = np.asarray(info["peak_active_paths"], dtype=np.int64)
        nspl = np.asarray(info["split_vn_types"], dtype=np.int64).sum(1)
        split = nspl > 0
        assert int(info.get("freeze_events", {}).get("dropped_frames", 0)) == 0, "round dump dropped frames"
        pf, pa, n_rounds = prune_steps(info.get("round_events", {}), sc, n, W, W0)
        assert np.array_equal(n_rounds > 0, split), "round events must exist exactly for the split frames"
        assert np.all(eff[~split] <= ROOT_CHUNK) and np.all(peak[~split] == 1), "non-split frame beyond the root"
        gid = np.int64(b) * bsz + np.arange(n, dtype=np.int64)
        keep = split | ~ok | ~conv
        assert np.all(keep[pf])
        g = self.agg
        g["frames"] += n
        g["n_batches"] += 1
        g["fe"] += int((~ok).sum())
        g["effort_sum"] += int(eff.sum())
        g["scored_sum"] += int(scored.sum())
        g["split"] += int(split.sum())
        g["no_cw"] += int((~conv).sum())
        g["wrong_root"] += int((~split & ~ok).sum())
        g["latency_max"] = max(g["latency_max"], int(lat.max(initial=0)))
        g["peak_max"] = max(g["peak_max"], int(peak.max(initial=0)))
        for o, c in zip(*np.unique(outcome, return_counts=True)):
            g["outcome_counts"][int(o)] = g["outcome_counts"].get(int(o), 0) + int(c)
        for o, c in zip(*np.unique(outcome[~ok], return_counts=True)):
            g["err_outcome_counts"][int(o)] = g["err_outcome_counts"].get(int(o), 0) + int(c)
        for k, v in zip(self.HISTS, (eff, eff + scored, peak, lat, sc[:, 2])):
            hist_add(self.h[k], v)
        self.ns.append(np.bincount(eff[~split], minlength=NS_BINS)[:NS_BINS])
        if pf.size:  # candidates of prune step s = 1, 2, ... (within the frame)
            st = np.r_[True, pf[1:] != pf[:-1]]
            step = np.arange(pf.size) - np.flatnonzero(st)[np.cumsum(st) - 1] + 1
            for s in np.unique(step).tolist():
                hist_add(self.steps.setdefault(s, {}), pa[step == s])
        idx = np.flatnonzero(keep)
        vals = dict(gid=gid, ok=ok, conv=conv, outcome=outcome, effort=eff, scored=scored, latency=lat, peak=peak,
                    n_splits=nspl, n_rounds=n_rounds, n_prune=sc[:, 2])
        for k, dt in self.REC.items():
            self.rec[k].append(vals[k][idx].astype(dt))
        self.step_cand.append(pa.astype(np.uint16))
        e = np.flatnonzero(~ok)
        for k, v in zip(("gid", "llr", "cw", "dec", "outcome"), (gid, llr, cw, dec, outcome)):
            self.err[k].append(v[e])
        if self.union:
            trig, b_valid, a_ok, a_valid, a_eff, corr_b, corr_a, u_ok, pick_a, ties, a_dec = ua
            assert not (trig & ~split).any()
            assert np.array_equal(u_ok[~trig], ok[~trig])
            uv = dict(gid=gid, b_valid=b_valid, a_ok=a_ok, a_valid=a_valid, a_eff=a_eff, corr_b=corr_b,
                      corr_a=corr_a, u_ok=u_ok)
            it = np.flatnonzero(trig)
            for k, dt in self.UREC.items():
                self.urec[k].append(uv[k][it].astype(dt))
            g["fe_union"] += int((~u_ok).sum())
            g["n_trig"] += int(trig.sum())
            g["a_eff_sum"] += int(a_eff.sum())
            g["a_fe_trig"] += int((trig & ~a_ok).sum())
            g["union_pick_a"] += int(pick_a.sum())
            g["union_ties"] += int(ties.sum())
            g["fe_beam_rescued"] += int((~ok & u_ok).sum())
            g["fe_union_new"] += int((ok & ~u_ok).sum())
            hist_add(self.h["a_eff_trig"], a_eff[trig])
            hist_add(self.h["union_effort"], eff + a_eff)
            hist_add(self.h["union_effort_incl"], eff + scored + a_eff)
            ue = np.flatnonzero(~u_ok)
            for k, v in zip(("gid", "llr", "cw", "b_dec", "a_dec", "b_outcome"), (gid, llr, cw, dec, a_dec, outcome)):
                self.uerr[k].append(v[ue])

    @staticmethod
    def _cat(v, dt, shape=(0,)):
        return np.concatenate(v).astype(dt) if v else np.zeros(shape, dt)

    def arrays(self):
        c = self._cat
        arr = {"r_" + k: c(self.rec[k], dt) for k, dt in self.REC.items()}
        arr["r_step_cand"] = c(self.step_cand, np.uint16)
        assert arr["r_step_cand"].size == int(arr["r_n_prune"].astype(np.int64).sum())
        arr["ns_hist"] = np.stack(self.ns).astype(np.int64) if self.ns else np.zeros((0, NS_BINS), np.int64)
        for k, dt, sh in (("gid", np.int64, (0,)), ("llr", np.float64, (0, N)), ("cw", np.uint8, (0, N)),
                          ("dec", np.uint8, (0, N)), ("outcome", np.int8, (0,))):
            arr["e_" + k] = c(self.err[k], dt, sh)
        if self.union:
            arr.update({"u_" + k: c(self.urec[k], dt) for k, dt in self.UREC.items()})
            for k, dt, sh in (("gid", np.int64, (0,)), ("llr", np.float64, (0, N)), ("cw", np.uint8, (0, N)),
                              ("b_dec", np.uint8, (0, N)), ("a_dec", np.uint8, (0, N)), ("b_outcome", np.int8, (0,))):
                arr["ue_" + k] = c(self.uerr[k], dt, sh)
        return arr

    def summary(self, bsz):
        g = dict(self.agg)
        f = max(g["frames"], 1)
        g.update(fer=g["fe"] / f, effort_mean=g["effort_sum"] / f,
                 effort_incl_mean=(g["effort_sum"] + g["scored_sum"]) / f, scored_mean=g["scored_sum"] / f,
                 split_fraction=g["split"] / f)
        g["percentiles"] = {k: pct_from_hist(h) for k, h in self.h.items() if k != "n_prune"}
        g["peak_mean"], g["peak_p99"] = g["percentiles"]["peak"].get("mean"), g["percentiles"]["peak"].get("p99")
        g["per_step"] = {s: dict(frames=sum(h.values()), cand_sum=sum(k * c for k, c in h.items()),
                                 cand_mean=sum(k * c for k, c in h.items()) / sum(h.values()), cand_max=max(h),
                                 hist=dict(sorted(h.items()))) for s, h in sorted(self.steps.items())}
        g["hist"] = {k: dict(sorted(h.items())) for k, h in self.h.items()}
        gid, oc = self._cat(self.err["gid"], np.int64), self._cat(self.err["outcome"], np.int8)
        g["error_frames"] = [[int(x // bsz), int(x % bsz), int(o)] for x, o in zip(gid, oc)]  # [batch, idx, class]
        if self.union:
            g.update(fer_union=g["fe_union"] / f, a_eff_mean=g["a_eff_sum"] / f,
                     union_effort_mean=(g["effort_sum"] + g["a_eff_sum"]) / f,
                     union_effort_incl_mean=(g["effort_sum"] + g["scored_sum"] + g["a_eff_sum"]) / f,
                     trig_fraction=g["n_trig"] / f)
            ug = self._cat(self.uerr["gid"], np.int64)
            uo = self._cat(self.uerr["b_outcome"], np.int8)
            g["union_error_frames"] = [[int(x // bsz), int(x % bsz), int(o)] for x, o in zip(ug, uo)]
        return g


def union_parts(code, acfg, cw, llr, L_c, dec_b, info_b, num_threads):
    """aSCED-48 on the triggered frames + the union decision (exactly sweeps/isit_trigunion_run.py, X = 200)."""
    import bacross_common as bc  # pylint: disable=import-outside-toplevel
    from isit_trigunion_run import union_err  # pylint: disable=import-outside-toplevel
    eff = np.asarray(info_b["effort"], dtype=np.int64)
    split = np.asarray(info_b["split_vn_types"]).sum(axis=1) > 0
    b_ok = np.all(dec_b == cw, axis=1)
    b_valid = bc.is_codeword(code["H"], dec_b)
    trig = split & (eff > UNION_X)
    idx = np.flatnonzero(trig)
    dec_a = np.zeros_like(dec_b)
    a_eff = np.zeros(cw.shape[0], np.int64)
    if idx.size:
        da, _, _, info_a = itc.ccl.decode_batch(acfg, llr[idx], num_threads=num_threads, L_c=L_c, return_info=True)
        dec_a[idx] = da
        a_eff[idx] = np.asarray(info_a["effort"], dtype=np.int64)
        assert a_eff[idx].max() <= 48 * 32, "aSCED-48 effort > 48 x 32: off-by-one counting not fixed"
    a_ok = np.all(dec_a == cw, axis=1) & trig
    a_valid = bc.is_codeword(code["H"], dec_a) & trig
    corr_b, corr_a = bc.correlation(dec_b, llr), bc.correlation(dec_a, llr)
    u_err = union_err(trig, b_ok, b_valid, a_ok, a_valid, corr_b, corr_a)
    pick_a = trig & a_valid & (~b_valid | (corr_a > corr_b))
    ties = trig & a_valid & b_valid & (corr_a == corr_b) & (a_ok != b_ok)
    return trig, b_valid, a_ok, a_valid, a_eff, corr_b, corr_a, ~u_err, pick_a, ties, dec_a


def run_variant(variant, snr, bsz, b0, b1, code, G, num_threads, gen_workers=4, log_every=900):
    row, code_v, cfg, rb, (W, W0) = build_config(variant, snr)
    union = VARIANTS[variant].get("union", False)
    acfg = ameta = None
    if union:
        import bacross_common as bc  # pylint: disable=import-outside-toplevel
        acfg, ameta = bc.asced_config(code_v)
    acc = Acc(union)
    sha = hashlib.sha1()  # over the per-batch sha1 digests of the LLR arrays, in batch order
    t0 = last = time.time()
    tb = ta = 0.0

    def gen(b):  # every batch has its own seed -> parallel generation is exact (numpy releases the GIL)
        cw, llr, L_c = itc.frames(code, G, snr, ROLE, b, bsz)
        return b, cw, llr, L_c, hashlib.sha1(np.ascontiguousarray(llr).data).digest()

    with ThreadPoolExecutor(gen_workers) as ex:
        pending, nxt = deque(), b0
        while nxt < b1 and len(pending) <= gen_workers:
            pending.append(ex.submit(gen, nxt))
            nxt += 1
        while pending:
            b, cw, llr, L_c, dig = pending.popleft().result()
            if nxt < b1:
                pending.append(ex.submit(gen, nxt))
                nxt += 1
            sha.update(dig)
            t1 = time.time()
            dec, conv, outcome, info = itc.ccl.decode_batch(cfg, llr, num_threads=num_threads, L_c=L_c,
                                                            oracle_codewords=cw, return_info=True)
            tb += time.time() - t1
            ua = None
            if union:
                t1 = time.time()
                ua = union_parts(code_v, acfg, cw, llr, L_c, dec, info, num_threads)
                ta += time.time() - t1
            acc.add(b, bsz, cw, llr, dec, conv, outcome, info, W, W0, ua)
            if time.time() - last > log_every:
                last = time.time()
                g = acc.agg
                log(f"    {variant} batch {b + 1}/{b1}: FE {g['fe']}" + (f" union {g['fe_union']}" if union else "")
                    + f" / {g['frames']}, {g['frames'] / (time.time() - t0):.0f} frames/s")
    meta = dict(config_row=row, readback=rb, widths=dict(W=W, W0=W0), llr_sha1_of_batch_sha1s=sha.hexdigest(),
                L_c=itc.lc(code, snr), seconds=time.time() - t0, t_beam=tb, t_asced=ta)
    if union:
        meta.update(union_rule=dict(X=UNION_X, trigger="beam split and beam BP-only effort > X",
                                    output="more likely valid codeword; exact tie between different words = error"),
                    asced_meta=dict(ameta))
    return acc, meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="sweeps/isit_rev_beam_manifest.csv")
    ap.add_argument("--row", type=int, required=True)
    ap.add_argument("--out", default="RESULTS/isit_revision/beam")
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "32")))
    ap.add_argument("--gen-workers", type=int, default=4, help="threads generating upcoming batches")
    ap.add_argument("--max-batches", type=int, default=None, help="local smoke only")
    ap.add_argument("--batch-size", type=int, default=None, help="local smoke only (other frames than the runs)")
    a = ap.parse_args()
    with open(a.manifest) as f:
        row = next(r for r in csv.DictReader(f) if int(r["task"]) == a.row)
    pv = check_lib(row["lib"])
    code = itc.build_code(CODE)
    G = itc.generator(code)
    snr, k = float(row["snr"]), int(row["shard"])
    bsz = a.batch_size or int(row["batch_size"])
    b0, b1 = int(row["batch0"]), int(row["batch1"])
    if a.max_batches is not None:
        b1 = min(b1, b0 + a.max_batches)
    out = Path(a.out)
    vdir = out / "raw" / f"snr{snr:g}"
    vdir.mkdir(parents=True, exist_ok=True)
    (out / "tasks").mkdir(parents=True, exist_ok=True)
    t_task, done = time.time(), []
    for variant in row["variants"].split(";"):
        assert (variant == "union") == (row["lib"] == "union"), (variant, row["lib"])
        js = vdir / f"{variant}__shard{k}.json"
        if js.exists():
            log(f"  {variant} shard {k}: exists, skipped")
            done.append(variant)
            continue
        log(f"task {a.row}: {snr} dB {variant} batches [{b0},{b1}) x {bsz}, {a.num_threads} threads")
        acc, meta = run_variant(variant, snr, bsz, b0, b1, code, G, a.num_threads, a.gen_workers)
        res = dict(stage="ISIT_REVISION", task=a.row, code=CODE, snr=snr, variant=variant, role=ROLE,
                   role_id=itc.ROLE_ID[ROLE], master_seed=itc.MASTER_SEED, shard=k, batches=[b0, b1],
                   batch_size=bsz, num_threads=a.num_threads, manifest_row=row, provenance=pv,
                   slurm=dict(job=os.environ.get("SLURM_JOB_ID"), array_job=os.environ.get("SLURM_ARRAY_JOB_ID"),
                              array_task=os.environ.get("SLURM_ARRAY_TASK_ID"),
                              node=os.environ.get("SLURMD_NODENAME")),
                   note=("FE over all 154 positions; effort = BP iterations summed over all paths (BP only); "
                         "effort_incl = + S1-scored candidates (D3); outcome = Beam_Search oracle class "
                         "(0 ok, 1 ML-type, 2 found-not-selected, 3 pruned, 4 survived-not-found); "
                         "error_frames = [batch, index, outcome]"), **meta, **acc.summary(bsz))
        arr = acc.arrays()
        npz = vdir / f"{variant}__shard{k}.npz"
        tmp = npz.with_name(npz.stem + ".tmp.npz")
        np.savez_compressed(tmp, **arr)
        os.replace(tmp, npz)
        tmp = js.with_suffix(".tmp")
        with open(tmp, "w") as f:
            json.dump(res, f, indent=1, default=str)
        os.replace(tmp, js)
        log(f"  {variant} shard {k}: FE {res['fe']}" + (f" (union {res['fe_union']})" if "fe_union" in res else "")
            + f" / {res['frames']}, effort {res['effort_mean']:.3f} (+scoring {res['effort_incl_mean']:.3f}), "
            f"peak max {res['peak_max']}, latency max {res['latency_max']}, {res['seconds']:.0f}s")
        done.append(variant)
    with open(out / "tasks" / f"task{a.row:04d}.json", "w") as f:
        json.dump(dict(task=a.row, snr=snr, shard=k, variants=done, seconds=time.time() - t_task, provenance=pv),
                  f, indent=1)


if __name__ == "__main__":
    main()
