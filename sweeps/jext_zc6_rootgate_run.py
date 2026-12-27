# pylint: disable=invalid-name
"""Journal Z3 (beam root gate) on ZC6 (78,60): paired transfer vs root-gated beam on IDENTICAL frames.

Lib: channel-code-lib2 feature/bsd-root-gate (worktree .claude/worktrees/root-gate, overlay build/rg-cp313/pkg),
options Beam_Search_config.root_gate* (default off = bit-identical to the transfer lib 06e3651).  When the gate fires
on a root that converged before any split, the root word is kept as a frozen min-D candidate that does NOT count for
the stop rule, the root is re-opened and split on its least reliable VN (children +-L_split 30, warm start).
Two stop semantics for the root WORD (lib option root_gate_refound_counts_for_stop):
  A (lib default): the root word never counts (a child re-finding it is frozen but not counted) -> the beam searches
    for a different codeword (accept / first freeze / TC only from other words);
  B: a child re-finding the root word is an ordinary counted freeze (= the re-opened root behaves exactly like a
    non-converged root that split on that VN; with beta 5 it usually stops one round later).
Gates (fitted on the SEARCH stream, sub-command `fit` -> RESULTS/jext_zc6/z3/gates.json):
  disc: fire iff D(root) > t * L_c;  lin: fire iff w.f + b > 0 (logit on D, conv_it, n_flips, min_post, unsat1,
  flips1; raw units, rho weight 0), thresholds per SNR = weighted (1 - fa) quantile of the correct converged roots
  of the search stream (Z2 npz, weight = 1/subsample rate), fa in 0.1 / 0.3 / 1 / 3 %.
Variants: {disc, lin} x fa x {A, B} at beta 5 / K 5 (vs transfer = beta 5 / K 5) + lin fa 1% x {A, B} at
beta 1.5 / K 2 (vs the transfer at beta 1.5 / K 2, decoded here).
Exactness shortcut (checked per frame): a gated decoder differs from its reference ONLY on frames where the gate
fires (verified: sweeps/jext_zc6_rootgate_check.py), so each variant is decoded only on the frames of its gate
family whose reference-run feature score exceeds the loosest (3 %) threshold (minus 1e-9); every such frame where the
variant did not fire must reproduce the reference output and effort exactly (asserted).  The reference run is the
transfer config with a never-firing linear gate (weights 0, bias -1): identical decoding, + root features.
Sub-commands:
  fit                                   -> RESULTS/jext_zc6/z3/gates.json (no lib needed)
  run --stream S --snr X --b0 B --b1 E  -> RESULTS/jext_zc6/z3/raw/<stream>/snr<X>/b<B>-<E>.{json,npz}
  manifest --core-s-per-mframe JSON     -> sweeps/jext_zc6_rootgate_manifest.csv
  PYTHONPATH=/home/pj9034/channel-code-lib2/.claude/worktrees/root-gate/build/rg-cp313/pkg \
      .venv-isit/bin/python sweeps/jext_zc6_rootgate_run.py run --stream search --snr 5.375 --b0 0 --b1 39
NOT `uv run`.
"""
import argparse
import csv
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

SWEEPS = Path(__file__).resolve().parent
sys.path.insert(0, str(SWEEPS))
REPO = SWEEPS.parent
OUT = REPO / "RESULTS/jext_zc6/z3"
GATES = OUT / "gates.json"
Z2 = REPO / "RESULTS/jext_zc6/z2"
LIB_WT = Path("/home/pj9034/channel-code-lib2/.claude/worktrees/root-gate")
LIB_COMMIT = "03bffce"
LIB_HEADS_OK = ("03bffce", "ae13880")  # see the provenance check below
RG_SO_MD5 = "cee793189eb8aabcb180d1bfb0153936"
SNRS = (4.875, 5.125, 5.375, 5.625, 5.875, 6.125, 6.375, 6.625)
STREAMS = {"search": "RESULTS/isit_transfer/p1", "valid": "RESULTS/isit_transfer/val"}
ROLE = {"search": "search", "valid": "valid"}
FAS = (0.001, 0.003, 0.01, 0.03)
LIN_FEATS = ("D", "conv_it", "n_flips", "min_post", "unsat1", "flips1")  # Z2 units: D, min_post / L_c
CPP_FEATS = ("D", "conv_it", "n_flips", "rho", "min_post", "unsat1", "flips1")  # lib order (raw units)
BATCH = 20000
CHUNK = 10  # batches per decode call
DUMP_BATCHES = {4.875: 13, 5.125: 21, 5.375: 39, 5.625: 72, 5.875: 121, 6.125: 215, 6.375: 401, 6.625: 375}
# batches per point (>= dump range; 6.625 extended: transfer ~310 FE on the dump frames, gate removes up to ~1/3)
RUN_BATCHES = {**DUMP_BATCHES, 6.625: 600}
STOPS = {"b5K5": (5.0, 5), "b1.5K2": (1.5, 2)}


def fa_tag(fa):
    return f"fa{100 * fa:g}"


def variants():
    """name -> (gate family, fa, semantics, stop)"""
    v = {}
    for g in ("disc", "lin"):
        for fa in FAS:
            for sem in ("A", "B"):
                v[f"{g}_{fa_tag(fa)}_{sem}"] = (g, fa, sem, "b5K5")
    for sem in ("A", "B"):
        v[f"lin_{fa_tag(0.01)}_{sem}_b1.5K2"] = ("lin", 0.01, sem, "b1.5K2")
    return v


VARIANTS = variants()


# ------------------------------------------------------------------------------------------------- fit (numpy)
def load_z2(stream):
    Fs = []
    for s in SNRS:
        F = dict(np.load(Z2 / f"{stream}_snr{s:g}.npz"))
        F["snr"] = np.full(len(F["gid"]), s)
        Fs.append(F)
    F = {k: np.concatenate([f[k] for f in Fs]) for k in Fs[0]}
    F["fix"] = ~F["ok"] & (F["D"] >= F["D_tx"])
    return F


def wquantile_thr(sc, w, fa):
    """Weighted (1 - fa) quantile of sc (Z2 collector rule): fire iff score > thr."""
    o = np.argsort(sc, kind="stable")
    cw = np.cumsum(w[o]) / w.sum()
    return float(sc[o][min(np.searchsorted(cw, 1 - fa), len(o) - 1)])


def cmd_fit(_a):
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    tr, va = load_z2("search"), load_z2("valid")
    m = tr["fix"] | tr["ok"]
    X = np.column_stack([tr[k] for k in LIN_FEATS]).astype(float)[m]
    mu, sd = X.mean(0), X.std(0) + 1e-12
    clf = LogisticRegression(C=1.0, max_iter=5000).fit((X - mu) / sd, tr["fix"][m], sample_weight=tr["weight"][m])
    coef = (clf.coef_[0] / sd).tolist()  # raw Z2 units (D, min_post in units of L_c); intercept irrelevant
    score = {"disc": lambda F: F["D"].astype(float),
             "lin": lambda F: np.column_stack([F[k] for k in LIN_FEATS]).astype(float) @ np.asarray(coef)}
    out = dict(features_lin=LIN_FEATS, coef_lin_z2_units=dict(zip(LIN_FEATS, coef)), fas=FAS, snrs=SNRS,
               rule="thr = weighted (1-fa) quantile of the score over correct converged roots (Z2 search npz, "
                    "weight); fire iff score > thr; disc score = D / L_c; lin score = sum coef * f (Z2 units)",
               thr={}, check={})
    for g in ("disc", "lin"):
        for s in SNRS:
            for fa in FAS:
                F = tr
                sel = (F["snr"] == s) & F["ok"]
                thr = wquantile_thr(score[g](F)[sel], F["weight"][sel], fa)
                out["thr"][f"{g}|{s:g}|{fa:g}"] = thr
                row = {}
                for st, F in (("search", tr), ("valid", va)):
                    ms = F["snr"] == s
                    sc = score[g](F)
                    cr, fx = ms & F["ok"], ms & F["fix"]
                    fire = sc > thr
                    row[st] = dict(fa=float(F["weight"][cr & fire].sum() / F["weight"][cr].sum()),
                                   fix_total=int(fx.sum()), fix_caught=int((fx & fire).sum()),
                                   wrong_root_total=int((ms & ~F["ok"]).sum()),
                                   wrong_root_fired=int((ms & ~F["ok"] & fire).sum()),
                                   correct_fired_w=float(F["weight"][cr & fire].sum()))
                out["check"][f"{g}|{s:g}|{fa:g}"] = row
        for st, F in (("search", tr), ("valid", va)):
            mm = F["fix"] | F["ok"]
            out["check"][f"{g}|auc|{st}"] = {f"{s:g}": float(roc_auc_score(
                F["fix"][mm & (F["snr"] == s)], score[g](F)[mm & (F["snr"] == s)],
                sample_weight=F["weight"][mm & (F["snr"] == s)])) for s in SNRS}
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(GATES, "w"), indent=1)
    print(f"wrote {GATES}; lin coef (Z2 units): {out['coef_lin_z2_units']}")
    for g in ("disc", "lin"):
        print(g, "valid AUC", out["check"][f"{g}|auc|valid"])
        for s in SNRS:
            print(f"  {g} {s:g}: " + "  ".join(
                f"fa{100 * fa:g}%: thr {out['thr'][f'{g}|{s:g}|{fa:g}']:.3f} valid fa "
                f"{100 * out['check'][f'{g}|{s:g}|{fa:g}']['valid']['fa']:.2f}% fix "
                f"{out['check'][f'{g}|{s:g}|{fa:g}']['valid']['fix_caught']}/"
                f"{out['check'][f'{g}|{s:g}|{fa:g}']['valid']['fix_total']}" for fa in FAS))


# ------------------------------------------------------------------------------------------------- run (lib)
def _md5(path):
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


def _git(repo, *args):
    try:
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception as e:  # pragma: no cover
        return f"ERROR {e}"


def provenance(itc):
    so = itc.loaded_so()
    pv = dict(lib_worktree=str(LIB_WT), lib_head=_git(LIB_WT, "rev-parse", "HEAD"),
              lib_branch=_git(LIB_WT, "rev-parse", "--abbrev-ref", "HEAD"),
              lib_tracked_dirty=_git(LIB_WT, "status", "--porcelain", "--untracked-files=no"),
              so_path=str(so), so_md5=_md5(so) if so else None, asced_head=_git(REPO, "rev-parse", "HEAD"),
              runner_md5=_md5(__file__), gates_md5=_md5(GATES))
    # The binary is what decodes: require the exact rg-cp313 .so (built from 03bffce).  The worktree may sit at
    # 03bffce or at ae13880 (only flips the header default of root_gate_refound_counts_for_stop to B; this runner
    # sets the flag explicitly per variant, and the rg-cp313 binary is not rebuilt).
    if not (pv["so_md5"] == RG_SO_MD5 and any(pv["lib_head"].startswith(c) for c in LIB_HEADS_OK)
            and not pv["lib_tracked_dirty"]):
        raise SystemExit(f"wrong decoder library (need feature/bsd-root-gate overlay build/rg-cp313/pkg): {pv}")
    return pv


def gate_params(G, g, s, fa, L_c):
    """(lib options, python score function on lib features (raw units), lib-unit threshold) for gate g."""
    thr = G["thr"][f"{g}|{s:g}|{fa:g}"]
    if g == "disc":
        return dict(root_gate="discrepancy", root_gate_threshold=thr * L_c), (lambda F: F[:, 0]), thr * L_c
    c = G["coef_lin_z2_units"]
    w = [c["D"] / L_c, c["conv_it"], c["n_flips"], 0.0, c["min_post"] / L_c, c["unsat1"], c["flips1"]]
    return (dict(root_gate="linear", root_gate_weights=w, root_gate_bias=-thr),
            (lambda F, w=np.asarray(w): F @ w), thr)


def cmd_run(a):
    import isit_transfer_common as itc  # noqa: E402  (chdirs to the repo root)
    pv = provenance(itc)
    G = json.load(open(GATES))
    code = itc.build_code("ZC6_78_60")
    Gm = itc.generator(code)
    s = float(a.snr)
    L_c = itc.lc(code, s)

    def cfg(stop, **opt):
        _, c = itc.config_from_row(itc.make_row(code, s, itc.TRANSFER))
        beta, K = STOPS[stop]
        c.accept_max_discrepancy = beta * L_c
        c.stop_extra_rounds = K
        for k, v in opt.items():
            setattr(c, k, v)
        assert getattr(c, "root_gate") == opt.get("root_gate", "none")
        return c

    never = dict(root_gate="linear", root_gate_weights=[0.0] * 7, root_gate_bias=-1.0)
    stops = sorted({v[3] for v in VARIANTS.values()})
    refcfg = {st: cfg(st, **never) for st in stops}
    assert refcfg["b5K5"].accept_max_discrepancy == float(itc.make_row(code, s, itc.TRANSFER)["accept_max_discrepancy"])
    assert int(refcfg["b5K5"].stop_extra_rounds) == 5 and int(refcfg["b5K5"].max_iterations) == 155
    vinfo = {}
    for name, (g, fa, sem, st) in VARIANTS.items():
        opt, fscore, thr = gate_params(G, g, s, fa, L_c)
        _, fsup, thr_sup = gate_params(G, g, s, max(FAS), L_c)
        vinfo[name] = dict(cfg=cfg(st, root_gate_refound_counts_for_stop=(sem == "B"), **opt), stop=st,
                           fscore=fscore, thr=thr, fsup=fsup, thr_sup=thr_sup)
    acc = {f"ref_{st}": dict(N=0, fe=0, effort=0, root_conv=0, err=[], err_rootconv=[], err_dump=0, effort_dump=0)
           for st in stops}
    for name in VARIANTS:
        acc[name] = dict(N=0, fe=0, effort=0, fired=0, blocked=0, changed=0, refound_frames=0, n_decoded=0,
                         fire_mismatch=0, err=[], b=[], c=[], fired_refwrong=[], fe_dump=0, effort_dump=0)
    t0 = time.time()
    n_dump = DUMP_BATCHES[s]
    for c0 in range(a.b0, a.b1, CHUNK):
        bl = list(range(c0, min(c0 + CHUNK, a.b1)))
        fr = [itc.frames(code, Gm, s, ROLE[a.stream], b, BATCH) for b in bl]
        cw = np.concatenate([f[0] for f in fr])
        llr = np.concatenate([f[1] for f in fr])
        gid = np.concatenate([b * BATCH + np.arange(BATCH, dtype=np.int64) for b in bl])
        indump = np.concatenate([np.full(BATCH, b < n_dump) for b in bl])
        refs = {}
        for st in stops:
            dec, conv, outcome, info = itc.ccl.decode_batch(refcfg[st], llr, num_threads=a.num_threads, L_c=L_c,
                                                            oracle_codewords=cw, return_info=True)
            ok = np.all(dec == cw, axis=1)
            eff = np.asarray(info["effort"], dtype=np.int64)
            rg = info["root_gate"]
            state = np.asarray(rg["state"])
            assert not (state == 1).any() and not (state == 2).any()
            F = np.asarray(rg["features"])
            assert list(rg["feature_names"]) == list(CPP_FEATS)
            refs[st] = dict(dec=dec, ok=ok, eff=eff, ev=state == 0, F=F)
            r = acc[f"ref_{st}"]
            r["N"] += len(ok)
            r["fe"] += int((~ok).sum())
            r["effort"] += int(eff.sum())
            r["root_conv"] += int((state == 0).sum())
            r["err"].append(gid[~ok])
            r["err_rootconv"].append(gid[~ok & (state == 0)])
            r["err_dump"] += int((~ok & indump).sum())
            r["effort_dump"] += int(eff[indump].sum())
        # root features do not depend on the stop rule
        if len(stops) > 1:
            assert np.array_equal(refs[stops[0]]["ev"], refs[stops[1]]["ev"])
            ev0 = refs[stops[0]]["ev"]
            assert np.array_equal(refs[stops[0]]["F"][ev0], refs[stops[1]]["F"][ev0])
        for name, vi in vinfo.items():
            R = refs[vi["stop"]]
            v = acc[name]
            F = np.where(R["ev"][:, None], R["F"], 0.0)
            sup = R["ev"] & (vi["fsup"](F) > vi["thr_sup"] - 1e-9 * (1.0 + abs(vi["thr_sup"])))
            pred = R["ev"] & (vi["fscore"](F) > vi["thr"])
            ok_v, eff_v = R["ok"].copy(), R["eff"].copy()
            idx = np.flatnonzero(sup)
            if len(idx):
                dec, conv, outcome, info = itc.ccl.decode_batch(vi["cfg"], llr[idx], num_threads=a.num_threads,
                                                                L_c=L_c, oracle_codewords=cw[idx], return_info=True)
                rg = info["root_gate"]
                st_v = np.asarray(rg["state"])
                assert np.array_equal(st_v >= 0, np.ones(len(idx), bool))  # every superset frame is evaluated
                Fv = np.asarray(rg["features"])  # "discrepancy" mode leaves unsat1 / flips1 = NaN
                fin = np.isfinite(Fv)
                assert fin[:, :5].all() and np.array_equal(Fv[fin], R["F"][idx][fin])
                fired = st_v == 1
                e = np.asarray(info["effort"], dtype=np.int64)
                nf = ~fired
                assert np.array_equal(dec[nf], R["dec"][idx][nf]) and np.array_equal(e[nf], R["eff"][idx][nf]), name
                ok_v[idx] = np.all(dec == cw[idx], axis=1)
                eff_v[idx] = e
                v["fired"] += int(fired.sum())
                v["blocked"] += int((st_v == 2).sum())
                v["changed"] += int((np.asarray(rg["output_changed"]) == 1).sum())
                v["refound_frames"] += int((np.asarray(rg["refound"])[fired] > 0).sum())
                v["n_decoded"] += len(idx)
                v["fire_mismatch"] += int((fired != pred[idx]).sum())
                v["fired_refwrong"].append(gid[idx][fired & ~R["ok"][idx]])
            assert not (pred & ~sup).any()
            v["N"] += len(ok_v)
            v["fe"] += int((~ok_v).sum())
            v["effort"] += int(eff_v.sum())
            v["err"].append(gid[~ok_v])
            v["b"].append(gid[~R["ok"] & ok_v])
            v["c"].append(gid[R["ok"] & ~ok_v])
            v["fe_dump"] += int((~ok_v & indump).sum())
            v["effort_dump"] += int(eff_v[indump].sum())
        print(f"{a.stream} {s:g} batches [{bl[0]},{bl[-1]}] ref FE {acc['ref_b5K5']['fe']} "
              f"{time.time() - t0:.1f}s", flush=True)
    wall = time.time() - t0
    od = OUT / "raw" / a.stream / f"snr{s:g}"
    od.mkdir(parents=True, exist_ok=True)
    stem = od / f"b{a.b0:04d}-{a.b1:04d}"
    arrays, scal = {}, {}
    for k, d in acc.items():
        scal[k] = {kk: vv for kk, vv in d.items() if not isinstance(vv, list)}
        for kk, vv in d.items():
            if isinstance(vv, list):
                arrays[f"{k}.{kk}"] = np.concatenate(vv) if vv else np.zeros(0, np.int64)
    np.savez_compressed(stem.with_suffix(".npz"), **arrays)
    meta = dict(stream=a.stream, snr=s, b0=a.b0, b1=a.b1, batch=BATCH, frames=(a.b1 - a.b0) * BATCH,
                dump_batches=n_dump, L_c=L_c, num_threads=a.num_threads, wall_s=wall,
                core_s=wall * a.num_threads, variants={k: list(v) for k, v in VARIANTS.items()}, stops=STOPS,
                gates={k: dict(thr=vi["thr"], opt={kk: getattr(vi["cfg"], kk) for kk in (
                    "root_gate", "root_gate_threshold", "root_gate_bias", "root_gate_refound_counts_for_stop",
                    "root_gate_candidate_counts_for_stop", "accept_max_discrepancy", "stop_extra_rounds")},
                    weights=list(vi["cfg"].root_gate_weights)) for k, vi in vinfo.items()},
                results=scal, provenance=pv)
    json.dump(meta, open(stem.with_suffix(".json"), "w"), indent=1, default=str)
    print(f"wrote {stem}.json  wall {wall:.1f}s ({wall * a.num_threads / 3600:.3f} core-h)")
    for k, d in scal.items():
        if k.startswith("ref"):
            print(f"  {k:22s} N {d['N']} FE {d['fe']} effort/frame {d['effort'] / d['N']:.4f} root_conv {d['root_conv']}")
        else:
            rs = scal[f"ref_{VARIANTS[k][3]}"]
            print(f"  {k:22s} FE {d['fe']} fired {d['fired']} ({d['n_decoded']} dec, mismatch {d['fire_mismatch']}) "
                  f"b {len(arrays[k + '.b'])} c {len(arrays[k + '.c'])} eff ratio {d['effort'] / rs['effort']:.4f}")


# ------------------------------------------------------------------------------------------------- manifest
def cmd_manifest(a):
    """Tasks = (stream, snr, batch shard); shards split at the dump range; est_core_h from a smoke timing JSON
    {snr: core-seconds per 1e6 frames} (local, 4 threads)."""
    rate = {float(k): v for k, v in json.load(open(a.core_s_per_mframe)).items() if not k.startswith("_")}
    rows, t = [], 0
    for stream in STREAMS:
        for s in SNRS:
            cs = rate[s]
            per = max(1, int(a.task_core_h * 3600 / (cs * BATCH / 1e6)))  # batches per task
            for lo, hi in ((0, DUMP_BATCHES[s]), (DUMP_BATCHES[s], RUN_BATCHES[s])):
                if hi <= lo:
                    continue
                n_sh = -(-(hi - lo) // per)  # balanced shards, split at the dump range
                edges = [lo + round(i * (hi - lo) / n_sh) for i in range(n_sh + 1)]
                for b0, b1 in zip(edges[:-1], edges[1:]):
                    t += 1
                    rows.append(dict(task=t, stream=stream, snr=f"{s:g}", b0=b0, b1=b1, frames=(b1 - b0) * BATCH,
                                     est_core_h=round(cs * (b1 - b0) * BATCH / 1e6 / 3600, 3)))
    with open(SWEEPS / "jext_zc6_rootgate_manifest.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} tasks, est {sum(r['est_core_h'] for r in rows):.2f} core-h")


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("fit")
    r = sp.add_parser("run")
    r.add_argument("--stream", choices=list(STREAMS), required=True)
    r.add_argument("--snr", type=float, required=True)
    r.add_argument("--b0", type=int, required=True)
    r.add_argument("--b1", type=int, required=True)
    r.add_argument("--num-threads", type=int, default=8)
    m = sp.add_parser("manifest")
    m.add_argument("--core-s-per-mframe", required=True)
    m.add_argument("--task-core-h", type=float, default=0.75)
    a = ap.parse_args()
    {"fit": cmd_fit, "run": cmd_run, "manifest": cmd_manifest}[a.cmd](a)


if __name__ == "__main__":
    main()
