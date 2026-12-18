# pylint: disable=invalid-name
"""alpha = 1.9 vs alpha = 2 on the (132,66) BG2 headline (= transfer) config, paired on identical frames.

Author request 2026-12-15: support the statement "alpha = 1.9 (conditional-logit fit ratio) gives virtually the
same FER as alpha = 2" (2 chosen for hardware).  Everything else frozen at the headline / transfer config
(beta 5, T 155, NMSA 0.75, ms_offset 0, W 64, W0 128, ...).  Fresh frame stream role "alpha_check" (ROLE_ID 5,
disjoint from repro / search / valid / test / sanity), batch b of (BG2, snr) identical for both alphas
(frame id = (alpha_check, b, index); batch sha1 stored).  Direct decodes (no replay) with the prune dump at every
pruning stage (diagnostic only, never affects decoding) -> per prune: the survivor set (top W of
S1 = bethe_msg + alpha pm_ch, ascending, lib order 'alpha pm_ch + bethe_msg') under the run's own alpha and under
the OTHER alpha; a frame 'alpha changes survivors' iff some prune of its run differs (the first such prune is
where the two trajectories split; before it the runs are identical).  Exact score ties at the W boundary
(nth_element: arbitrary) are flagged separately.
Writes RESULTS/isit_transfer/alpha_check/raw/snr<snr>/a<alpha>.{npz,json}; npz = dense per-frame ok / BP effort /
scored candidates + sparse prune stats (never commit).  Collect: sweeps/isit_transfer_alpha_collect.py.
  PYTHONPATH=<overlay pkg> .venv-isit/bin/python sweeps/isit_transfer_alpha_run.py --row N
NOT `uv run`.
"""
import argparse
import csv
import json
import os
import time
from pathlib import Path

import numpy as np

import isit_transfer_common as itc
import isit_transfer_dump as dm

ROLE = "alpha_check"
itc.ROLE_ID.setdefault(ROLE, 5)  # in-process only (isit_transfer_common is left unchanged while P1 runs)
assert itc.ROLE_ID[ROLE] == 5 and len(set(itc.ROLE_ID.values())) == len(itc.ROLE_ID)


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def survivor_stats(pd, W, alpha_own, alpha_other, off):
    """Per pruning stage of this run: survivor set under alpha_own vs alpha_other (lib score order)."""
    cols = {c: i for i, c in enumerate(pd["columns"])}
    rows = np.asarray(pd["rows"])
    if rows.size:
        rows = rows[rows[:, cols["prunes"]] == 1.0]
    if rows.size == 0:  # no prune in this batch (common at 4.0 dB)
        return dict(gid=np.zeros(0, np.int64), n_prunes=np.zeros(0, np.int32), first_change=np.zeros(0, np.int32),
                    ambiguous=np.zeros(0, bool), changed_prunes=0, prunes=0)
    fr = rows[:, cols["frame"]].astype(np.int64)
    st = rows[:, cols["stage"]].astype(np.int64)
    pm, bm = rows[:, cols["pm_ch"]], rows[:, cols["bethe_msg"]]
    s_own = (0.0 + alpha_own * pm) + 1.0 * bm
    s_oth = (0.0 + alpha_other * pm) + 1.0 * bm
    key = fr * 100000 + st
    order = np.argsort(key, kind="stable")
    key, s_own, s_oth, fr, st = key[order], s_own[order], s_oth[order], fr[order], st[order]
    bounds = np.flatnonzero(np.diff(key)) + 1
    starts = np.r_[0, bounds]
    ends = np.r_[bounds, len(key)]
    per_frame = {}
    changed_prunes = 0
    for a, b in zip(starts, ends):
        f, s = int(fr[a]), int(st[a])
        x, y = s_own[a:b], s_oth[a:b]
        n = b - a
        assert n > W, (n, W)
        ox, oy = np.sort(x), np.sort(y)
        amb = bool(ox[W - 1] == ox[W] or oy[W - 1] == oy[W])
        keep_x = set(np.argsort(x, kind="stable")[:W].tolist())
        keep_y = set(np.argsort(y, kind="stable")[:W].tolist())
        ch = keep_x != keep_y
        changed_prunes += int(ch)
        rec = per_frame.setdefault(f, [0, -1, False])
        rec[0] += 1
        if ch and rec[1] < 0:
            rec[1] = s
        rec[2] |= amb
    g = np.array(sorted(per_frame), dtype=np.int64)
    return dict(gid=g + off, n_prunes=np.array([per_frame[i][0] for i in g], np.int32),
                first_change=np.array([per_frame[i][1] for i in g], np.int32),
                ambiguous=np.array([per_frame[i][2] for i in g], bool), changed_prunes=changed_prunes,
                prunes=int(len(starts)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="sweeps/isit_transfer_alpha_manifest.csv")
    ap.add_argument("--row", type=int, required=True)
    ap.add_argument("--out", default="RESULTS/isit_transfer/alpha_check")
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "32")))
    ap.add_argument("--max-batches", type=int, default=None, help="local smoke only")
    a = ap.parse_args()
    pv = itc.require_overlay()
    row = next(r for r in csv.DictReader(open(a.manifest)) if int(r["task"]) == a.row)
    assert row["role"] == ROLE and row["code"] == "BG2_132_66"
    code = itc.build_code(row["code"])
    G = itc.generator(code)
    snr, alpha, other = float(row["snr"]), float(row["alpha"]), float(row["alpha_other"])
    nb = int(row["n_batches"]) if a.max_batches is None else min(a.max_batches, int(row["n_batches"]))
    bsz = int(row["batch_size"])
    p = dict(itc.TRANSFER, alpha=alpha)
    mrow = itc.make_row(code, snr, p, seed=0, variant=f"alpha_check_a{alpha:g}")
    _, cfg = itc.config_from_row(mrow)
    cfg.prune_dump_max_records = 1 << 40
    cfg.prune_dump_all_stages = True
    rb = itc.readback(cfg)
    assert (rb["alpha"] == alpha and rb["T"] == 155 and rb["ms_scale"] == 0.75 and rb["ms_offset"] == 0.0
            and abs(rb["accept_max_discrepancy"] - 5.0 * itc.lc(code, snr)) < 1e-12), rb
    W = int(cfg.beam_width)
    out = Path(a.out) / "raw" / f"snr{snr:g}"
    out.mkdir(parents=True, exist_ok=True)
    log(f"task {a.row}: BG2 {snr} dB alpha {alpha} (other {other}), {nb} x {bsz} frames ({ROLE})")
    ok, eff, scored, hashes = [], [], [], []
    sv = {k: [] for k in ("gid", "n_prunes", "first_change", "ambiguous")}
    n_prunes = n_changed = 0
    t0 = time.time()
    for b in range(nb):
        cw, llr, L_c = itc.frames(code, G, snr, ROLE, b, bsz)
        hashes.append(dm.batch_hash(cw, llr))
        dec, _conv, _oc, info = itc.ccl.decode_batch(cfg, llr, num_threads=a.num_threads, L_c=L_c,
                                                     oracle_codewords=cw, return_info=True)
        ok.append(np.all(dec == cw, axis=1))
        eff.append(np.asarray(info["effort"]).astype(np.uint32))
        sc = np.asarray(info["scored_candidates"]).astype(np.int64)
        scored.append((sc[:, 0] + sc[:, 1]).astype(np.uint32))
        if "prune_dump" in info:
            assert int(info["prune_dump"]["dropped_frames"]) == 0
            s = survivor_stats(info["prune_dump"], W, alpha, other, b * bsz)
            for k in sv:
                sv[k].append(s[k])
            n_prunes += s["prunes"]
            n_changed += s["changed_prunes"]
        if b % 100 == 0:
            log(f"  batch {b}: FE so far {int(sum((~o).sum() for o in ok))}, {time.time() - t0:.0f}s")
    ok, eff, scored = np.concatenate(ok), np.concatenate(eff), np.concatenate(scored)
    sv = {k: (np.concatenate(v) if v else np.zeros(0)) for k, v in sv.items()}
    tag = f"a{alpha:g}"
    np.savez_compressed(out / f"{tag}.tmp.npz", ok=ok, effort=eff, scored=scored, batch_sha1=np.asarray(hashes),
                        prune_gid=sv["gid"], prune_n=sv["n_prunes"], prune_first_change=sv["first_change"],
                        prune_ambiguous=sv["ambiguous"])
    os.replace(out / f"{tag}.tmp.npz", out / f"{tag}.npz")
    res = dict(stage="alpha_check", task=a.row, code=row["code"], snr=snr, alpha=alpha, alpha_other=other,
               role=ROLE, role_id=itc.ROLE_ID[ROLE], frames=int(len(ok)), batches=[0, nb - 1], batch_size=bsz,
               fe=int((~ok).sum()), effort_mean=float(eff.mean()), scored_mean=float(scored.mean()),
               frames_reaching_prune=int(len(sv["gid"])), prunes=n_prunes, prunes_changed_by_other_alpha=n_changed,
               frames_survivors_changed=int((sv["first_change"] >= 0).sum()) if len(sv["gid"]) else 0,
               frames_ambiguous_ties=int(sv["ambiguous"].sum()) if len(sv["gid"]) else 0,
               seconds=time.time() - t0, manifest_row=row, decoder_row=mrow, readback=rb, provenance=pv,
               slurm=dict(job=os.environ.get("SLURM_JOB_ID"), array_task=os.environ.get("SLURM_ARRAY_TASK_ID")))
    json.dump(res, open(out / f"{tag}.json", "w"), indent=1, default=str)
    log(json.dumps({k: res[k] for k in ("snr", "alpha", "frames", "fe", "effort_mean", "frames_reaching_prune",
                                        "prunes", "frames_survivors_changed", "seconds")}))


if __name__ == "__main__":
    main()
