# pylint: disable=invalid-name
"""Calibration of the explore-then-complete (EC) decimation score.

Today the EC decoder (channel-code-lib2) ranks the decimation candidates by
|L_ch + E / d^alpha| ("extrinsic", alpha = 0.5 guessed), E = sum of the
incoming check messages (LLR_total - L_ch), d = column degree. This script
replaces the guess by data:

  collect  decode random frames with the current best EC config
           (noir_manifest.csv rows {H,Hext}_ec_R8_sg_gi8_normonly_a0.5_extr)
           via ccl.decode_batch with the lib's ORACLE-ONLY decimation event
           dump (lib feature/decim-calibration: Beam_Search_config.
           ec_decim_dump_max_records): on the consistent leaf (the leaf whose
           exploration clamps all match the transmitted codeword) of every
           completion stage, at every decimation step up to and including
           the first wrong clamp, one record per not-yet-clamped VN of every
           type (normal / state / IR): vn, type, degree, L_ch, E, step,
           chosen, true bit, hard decision. The decoder's own decimation stays
           normal_only; the dump records all classes. Decoding itself is
           bit-identical with the dump on (lib ctest).
  fit      per VN class c (normal VNs by degree, state VNs by degree, IR VNs)
           a logistic model of the true bit on the calibrated LLR
           lambda = a_c L_ch + b_c E (signed relative to the true bit, no
           intercept), frame-cluster bootstrap CIs, reliability diagrams,
           out-of-sample log-loss vs the current score, and the ranking
           metric "does the top-k of a decimation step contain a wrong VN"
           for the current score vs the calibrated |lambda| (2-fold
           cross-fitted by frame), plus where the IR VNs would rank.

Selection: only records the lib emits are used = frames where EC was entered
(exploration ran) AND the consistent leaf needed decimation (did not converge
in the settle run), steps 0..first wrong step of that leaf. Every recorded
step >= 1 is conditioned on the previous clamps (current policy) being all
correct -- the situation in which the step's decision still matters; step 0
is the only counterfactually clean comparison and is reported separately.

  .venv-cal/bin/python sweeps/decim_calibration.py collect --pcm H_ext --snr 3.5 \\
      --target-event-frames 2000 --max-wall 7200
  .venv-cal/bin/python sweeps/decim_calibration.py fit
Needs .venv-cal (lib feature/decim-calibration); NOT `uv run`.
"""
import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "sweeps"))
os.chdir(REPO_ROOT)

OUT_ROOT = REPO_ROOT / "RESULTS" / "decim_calibration"
EVENT_DIR = OUT_ROOT / "events"
MANIFEST = REPO_ROOT / "sweeps" / "noir_manifest.csv"
CONFIG_TAG = {"H": "H_ec_R8_sg_gi8_normonly_a0.5_extr", "H_ext": "Hext_ec_R8_sg_gi8_normonly_a0.5_extr"}
NEAR_ZERO = 1e-10
K_INFO, N_TX = 66, 132  # both codes: 66 info bits over the 132 transmitted columns 22..153
EVENT_FIELDS = ("frame", "vn", "vn_type", "degree", "stage", "step", "chosen", "allowed", "truth", "hard",
                "first_wrong_step", "pick_rank", "step_size", "num_unclamped", "l_ch", "ext", "score")
TYPE_NAMES = {0: "normal", 1: "state", 2: "IR"}
SAT = 1e3  # |L_total| above this = saturated by hard-frozen neighbours (excluded from the fit)


# ------------------------------------------------------------------------------------------------
#                                         COLLECT
# ------------------------------------------------------------------------------------------------

def manifest_row(pcm):
    with open(MANIFEST) as f:
        rows = [r for r in csv.DictReader(f) if r["tag"] == CONFIG_TAG[pcm]]
    assert rows, f"{CONFIG_TAG[pcm]} not in {MANIFEST}"
    return rows[0]


def make_decoder_config(pcm, dump_max_records):
    import noir_task_runner as R
    row = manifest_row(pcm)
    code = R.build_code(pcm)
    arch, ec = R.row_architecture(row)
    cfg = R.make_config(code["H"], R.row_beam_width(row), code["vn_type"], *R.row_policies(row), arch, ec)
    cfg.ec_decim_dump_max_records = int(dump_max_records)
    return code, cfg, row


def channel_frames(code, snr, num, rng):
    """Random codewords, BPSK + AWGN (Eb/N0, rate 66/132), exactly Simulation_Env's LLRs:
    transmitted (1 - 2c + noise) * L_c, punctured +-NEAR_ZERO with a random sign."""
    n = code["n"]
    G = np.asarray(code["base"]["G"], dtype=np.int64)[:, :n]
    cw = ((rng.integers(0, 2, (num, G.shape[0])) @ G) % 2).astype(np.uint8)
    sigma = np.sqrt(1.0 / (2.0 * (K_INFO / N_TX) * 10 ** (snr / 10)))
    L_c = 2.0 / sigma ** 2
    llr = ((1.0 - 2.0 * cw) + sigma * rng.standard_normal(cw.shape)) * L_c
    p = np.asarray(code["puncturing"])
    llr[:, p] = np.where(rng.integers(0, 2, (num, len(p))) == 1, -NEAR_ZERO, NEAR_ZERO)
    return cw, llr, L_c


def collect(args):
    import channel_code_lib2 as ccl
    code, cfg, row = make_decoder_config(args.pcm, args.dump_max_records)
    H = code["H"]
    assert not ((code["base"]["G"][:, :code["n"]] @ H.T) % 2).any()
    out = Path(args.out or EVENT_DIR / f"{args.pcm}_snr{args.snr:g}.npz")
    out.parent.mkdir(parents=True, exist_ok=True)
    threads = args.num_threads or int(os.environ.get("SLURM_CPUS_PER_TASK", 8))
    ev = {f: [] for f in EVENT_FIELDS}
    meta = {k: [] for k in ("gframe", "frame_error", "oracle_outcome", "ec_num_candidates", "ec_resolved_stage")}
    tally = dict(frames=0, frame_errors=0, ec_entered=0, initial_converged=0, explored_after_initial=0,
                 event_frames=0, dropped_frames=0, outcome_counts=[0] * 10, batches=0)
    t0, last_save = time.time(), time.time()

    def save(final=False):
        arrays = {f: (np.concatenate(v) if v else np.zeros(0)) for f, v in ev.items()}
        arrays.update({f"meta_{k}": np.asarray(v) for k, v in meta.items()})
        info = dict(pcm=args.pcm, snr=args.snr, seed=args.seed, batch=args.batch, tag=CONFIG_TAG[args.pcm],
                    config_row=row, wall_seconds=time.time() - t0, num_threads=threads, final=final, **tally)
        tmp = out.with_suffix(".tmp.npz")
        np.savez_compressed(tmp, info=json.dumps(info), **arrays)
        os.replace(tmp, out)
        return info

    b = 0
    while True:
        rng = np.random.default_rng([args.seed, int(args.snr * 1000), b])
        cw, llr, L_c = channel_frames(code, args.snr, args.batch, rng)
        dec, _, oc, info = ccl.decode_batch(cfg, llr, num_threads=threads, L_c=L_c, oracle_codewords=cw,
                                            return_info=True)
        fe = (dec != cw).any(axis=1)
        init = info["ec_initial_converged"] == 1
        expl = info["ec_explored_after_initial"] == 1
        tally["frames"] += args.batch
        tally["frame_errors"] += int(fe.sum())
        tally["initial_converged"] += int(init.sum())
        tally["explored_after_initial"] += int(expl.sum())
        tally["ec_entered"] += int((~init | expl).sum())
        for o, c in enumerate(np.bincount(oc[oc >= 0], minlength=10)):
            tally["outcome_counts"][o] += int(c)
        de = info.get("decim_events")
        if de is not None and de["num_records"] > 0:
            for f in EVENT_FIELDS:
                v = np.asarray(de[f])
                ev[f].append(v.astype(np.int64) + b * args.batch if f == "frame" else v)
            fr = np.unique(de["frame"])
            meta["gframe"].append(fr.astype(np.int64) + b * args.batch)
            meta["frame_error"].append(fe[fr])
            meta["oracle_outcome"].append(oc[fr])
            meta["ec_num_candidates"].append(info["ec_num_candidates"][fr])
            meta["ec_resolved_stage"].append(info["ec_resolved_stage"][fr])
            tally["event_frames"] += len(fr)
            tally["dropped_frames"] += int(de["dropped_frames"])
        tally["batches"] = b = b + 1
        el = time.time() - t0
        print(f"[{args.pcm} {args.snr:g} dB] batch {b}: frames={tally['frames']} FE={tally['frame_errors']} "
              f"EC-entered={tally['ec_entered']} event-frames={tally['event_frames']} "
              f"records={sum(len(x) for x in ev['vn'])} wall={el:.0f}s", flush=True)
        done = (tally["event_frames"] >= args.target_event_frames or el >= args.max_wall
                or tally["frames"] >= args.max_frames)
        if done or time.time() - last_save > 600:
            for k in meta:  # compact
                if meta[k]:
                    meta[k] = [np.concatenate(meta[k])]
            for f in ev:
                if ev[f]:
                    ev[f] = [np.concatenate(ev[f])]
            info_out = save(final=done)
            last_save = time.time()
        if done:
            print(json.dumps({k: v for k, v in info_out.items() if k != "config_row"}), flush=True)
            return


# ------------------------------------------------------------------------------------------------
#                                           FIT
# ------------------------------------------------------------------------------------------------

def load_events(path):
    z = np.load(path, allow_pickle=False)
    info = json.loads(str(z["info"]))
    d = {f: z[f] for f in EVENT_FIELDS}
    d.update({k[5:]: z[k] for k in z.files if k.startswith("meta_")})
    return info, d


def class_key(t, deg):
    return f"{TYPE_NAMES[int(t)]}_d{int(deg)}" if t != 2 else "IR"


def nll_and_grad(w, X, wt):
    """-sum wt * log sigmoid(X @ w) and its gradient (X rows signed relative to the true bit)."""
    z = X @ w
    ls = -np.logaddexp(0.0, -z)  # log sigmoid
    p_wrong = np.exp(-np.logaddexp(0.0, z))  # sigmoid(-z)
    return -(wt * ls).sum(), -(X * (wt * p_wrong)[:, None]).sum(0)


def fit_logistic(X, wt=None, w0=None):
    from scipy.optimize import minimize
    wt = np.ones(len(X)) if wt is None else wt
    w0 = np.ones(X.shape[1]) * 0.5 if w0 is None else w0
    r = minimize(nll_and_grad, w0, args=(X, wt), jac=True, method="L-BFGS-B")
    return r.x


def signed_features(d, idx, punctured):
    s = 1.0 - 2.0 * d["truth"][idx]
    if punctured:
        return (d["ext"][idx] * s)[:, None]
    return np.stack([d["l_ch"][idx] * s, d["ext"][idx] * s], axis=1)


def fit_classes(d, sel, n_boot, rng, frames_fold=None):
    """{class: dict(a, b, ci, n, n_wrong, ...)} fitted on rows `sel` (bool mask)."""
    res = {}
    keys = np.array([class_key(t, g) for t, g in zip(d["vn_type"], d["degree"])])
    for c in sorted(set(keys[sel])):
        idx = np.flatnonzero(sel & (keys == c))
        punct = c.startswith("state") or c == "IR"
        X = signed_features(d, idx, punct)
        w = fit_logistic(X)
        wrong = d["hard"][idx] != d["truth"][idx]
        r = dict(n=int(len(idx)), n_wrong_hard=int(wrong.sum()),
                 n_frames=int(len(np.unique(d["frame"][idx]))),
                 a=None if punct else float(w[0]), b=float(w[-1]))
        if n_boot > 0:
            fr, inv = np.unique(d["frame"][idx], return_inverse=True)
            boots = []
            for _ in range(n_boot):
                cnt = rng.multinomial(len(fr), np.full(len(fr), 1.0 / len(fr)))
                boots.append(fit_logistic(X, cnt[inv].astype(float), w))
            boots = np.array(boots)
            r["b_ci"] = [float(x) for x in np.percentile(boots[:, -1], [2.5, 97.5])]
            if not punct:
                r["a_ci"] = [float(x) for x in np.percentile(boots[:, 0], [2.5, 97.5])]
                ratio = boots[:, 1] / boots[:, 0]
                r["b_over_a_ci"] = [float(x) for x in np.percentile(ratio, [2.5, 97.5])]
        if not punct:
            r["b_over_a"] = r["b"] / r["a"]
            deg = int(c.split("_d")[1])
            if deg > 1 and r["b_over_a"] > 0:
                r["alpha_eff"] = float(-np.log(r["b_over_a"]) / np.log(deg))
        res[c] = r
    return res


def fit_power_law_normal(d, sel):
    """One model for ALL normal VNs: lambda = a * L_ch + c * d^-alpha * E (ML, frames pooled)."""
    from scipy.optimize import minimize
    idx = np.flatnonzero(sel & (d["vn_type"] == 0))
    s = 1.0 - 2.0 * d["truth"][idx]
    xl, xe = d["l_ch"][idx] * s, d["ext"][idx] * s
    lg = np.log(np.maximum(d["degree"][idx], 1).astype(float))

    def f(p):
        a, c, al = p
        dp = np.exp(-al * lg)
        z = a * xl + c * dp * xe
        pw = np.exp(-np.logaddexp(0.0, z))
        g = -np.array([(pw * xl).sum(), (pw * dp * xe).sum(), (pw * c * xe * dp * (-lg)).sum()])
        return np.logaddexp(0.0, -z).sum(), g

    r = minimize(f, np.array([0.6, 0.3, 0.5]), jac=True, method="L-BFGS-B")
    a, c, al = r.x
    return dict(a=float(a), c=float(c), alpha=float(al), n=int(len(idx)), c_over_a=float(c / a))


def per_vn_weights(pcm, fits):
    """Per-VN (a_v, b_v) for Beam_Search_config.ec_decim_ch_weight / ec_decim_ext_weight from class fits
    (punctured classes: a_v = 0 -- their L_ch is +-1e-10 anyway)."""
    import noir_task_runner as R
    code = R.build_code(pcm)
    deg = np.asarray(code["H"]).sum(0)
    a = np.full(code["n"], np.nan)
    b = np.full(code["n"], np.nan)
    for v in range(code["n"]):
        r = fits.get(class_key(code["vn_type"][v], deg[v]))
        if r is not None:
            a[v] = r["a"] if r["a"] is not None else 0.0
            b[v] = r["b"]
    return a, b, np.asarray(code["vn_type"])


def fit_floor_classes(d, sel):
    """Per class the logistic model WITH an error floor eps_c (saturating confidence):
    P(true bit = 0) = eps + (1 - 2 eps) sigmoid(lambda), lambda = a_c L_ch + b_c E.
    The linear model is overconfident at the top for high-degree / state / IR VNs (reliability plots)."""
    from scipy.optimize import minimize
    from scipy.special import expit
    res = {}
    keys = np.array([class_key(t, g) for t, g in zip(d["vn_type"], d["degree"])])
    for c in sorted(set(keys[sel])):
        idx = np.flatnonzero(sel & (keys == c))
        punct = c.startswith("state") or c == "IR"
        X = signed_features(d, idx, punct)
        w0 = fit_logistic(X)

        def f(p):
            eps = 0.5 * expit(p[-1])
            pr = eps + (1 - 2 * eps) * expit(X @ p[:-1])
            return -np.log(np.maximum(pr, 1e-300)).sum()

        r = minimize(f, np.r_[w0 * 1.2, -6.0], method="Nelder-Mead" if len(w0) == 1 else "Powell",
                     options=dict(maxiter=4000, xtol=1e-5, ftol=1e-9))
        p = r.x
        res[c] = dict(a=None if punct else float(p[0]), b=float(p[-2]), eps=float(0.5 * expit(p[-1])),
                      nll_gain_vs_linear=float(nll_and_grad(w0, X, np.ones(len(X)))[0] - r.fun))
    return res


def floor_confidence(d, fits):
    """P(hard decision correct) under the floored model (NaN for classes without a fit)."""
    from scipy.special import expit
    keys = np.array([class_key(t, g) for t, g in zip(d["vn_type"], d["degree"])])
    conf = np.full(len(keys), np.nan)
    hs = 1.0 - 2.0 * d["hard"]
    for c, r in fits.items():
        m = keys == c
        lam = (r["a"] or 0.0) * d["l_ch"][m] + r["b"] * d["ext"][m]
        conf[m] = r["eps"] + (1 - 2 * r["eps"]) * expit(lam * hs[m])
    return conf


def calibrated_lambda(d, fits, rows=None):
    """Calibrated LLR lambda = a_c L_ch + b_c E per record (classes without a fit -> NaN)."""
    keys = np.array([class_key(t, g) for t, g in zip(d["vn_type"], d["degree"])])
    lam = np.full(len(keys), np.nan)
    for c, r in fits.items():
        m = keys == c
        a = r["a"] if r["a"] is not None else 0.0
        lam[m] = a * d["l_ch"][m] + r["b"] * d["ext"][m]
    return lam


def logloss(lam_signed):
    return float(np.mean(np.logaddexp(0.0, -lam_signed)))


def step_groups(d):
    """Sorted record order + group boundaries of the (frame, stage, step) groups."""
    order = np.lexsort((d["vn"], d["step"], d["stage"], d["frame"]))
    f, st, sp = d["frame"][order], d["stage"][order], d["step"][order]
    brk = np.flatnonzero((np.diff(f) != 0) | (np.diff(st) != 0) | (np.diff(sp) != 0)) + 1
    return order, np.r_[0, brk], np.r_[brk, len(order)]


def ranking_metrics(d, keyed_scores, cand_masks, valid):
    """Per (frame, stage, step) group: does the top-k (k = the decoder's step size) of score s
    among candidates m contain a VN whose hard decision is wrong? keyed_scores: {name: (score,
    cand_mask_name)}. Returns {name: dict(steps, contains_wrong, by_step...)} + IR rank stats."""
    order, lo, hi = step_groups(d)
    wrong = (d["hard"] != d["truth"])[order]
    step = d["step"][order]
    k_all = d["step_size"][order]
    out = {name: dict(n=0, hit=0, wrong_picks=0, picks=0, by_step={}, only_this_wrong=0, only_ref_wrong=0)
           for name in keyed_scores}
    ref_name = next(iter(keyed_scores))  # paired comparison against the first entry (the decoder's choice)
    for g0, g1 in zip(lo, hi):
        if not valid[order[g0]]:
            continue
        k = int(k_all[g0])
        s_step = int(step[g0])
        sk = f"{min(s_step, 9):02d}"
        hits = {}
        for name, (score, mname) in keyed_scores.items():
            m = cand_masks[mname][order[g0:g1]]
            sc = score[order[g0:g1]][m]
            w = wrong[g0:g1][m]
            top = np.argsort(-sc, kind="stable")[:k]
            hit = bool(w[top].any())
            o = out[name]
            o["n"] += 1
            o["hit"] += hit
            o["wrong_picks"] += int(w[top].sum())
            o["picks"] += len(top)
            bs = o["by_step"].setdefault(sk, [0, 0])
            bs[0] += 1
            bs[1] += hit
            hits[name] = hit
        for name in keyed_scores:
            out[name]["only_this_wrong"] += hits[name] and not hits[ref_name]
            out[name]["only_ref_wrong"] += hits[ref_name] and not hits[name]
    from scipy.stats import binomtest
    for o in out.values():
        disc = o["only_this_wrong"] + o["only_ref_wrong"]
        o["mcnemar_p_vs_current"] = float(binomtest(o["only_this_wrong"], disc, 0.5).pvalue) if disc else 1.0
        o["p_contains_wrong"] = o["hit"] / max(o["n"], 1)
        o["wrong_pick_rate"] = o["wrong_picks"] / max(o["picks"], 1)
        o["by_step"] = {s: dict(steps=v[0], p_contains_wrong=v[1] / max(v[0], 1)) for s, v in sorted(o["by_step"].items())}
    return out


def ir_rank_stats(d, lam_conf, valid):
    """Where the IR VNs rank under the calibrated confidence among ALL unclamped VNs of a step."""
    order, lo, hi = step_groups(d)
    t = d["vn_type"][order]
    wrong = (d["hard"] != d["truth"])[order]
    k_all = d["step_size"][order]
    best_pct, in_topk, ir_topk_wrong, ir_topk_n, norm_topk_wrong, norm_topk_n, steps = [], 0, 0, 0, 0, 0, 0
    ir_pct_all, norm_pct_all = [], []
    for g0, g1 in zip(lo, hi):
        if not valid[order[g0]]:
            continue
        tt = t[g0:g1]
        if not (tt == 2).any():
            continue
        steps += 1
        sc = lam_conf[order[g0:g1]]
        rank = np.empty(len(sc), dtype=int)
        rank[np.argsort(-sc, kind="stable")] = np.arange(len(sc))
        pct = rank / max(len(sc) - 1, 1)
        best_pct.append(pct[tt == 2].min())
        ir_pct_all.extend(pct[tt == 2])
        norm_pct_all.extend(pct[tt == 0])
        k = int(k_all[g0])
        top = rank < k
        in_topk += bool((top & (tt == 2)).any())
        ir_topk_n += int((top & (tt == 2)).sum())
        ir_topk_wrong += int((top & (tt == 2) & wrong[g0:g1]).sum())
        norm_topk_n += int((top & (tt == 0)).sum())
        norm_topk_wrong += int((top & (tt == 0) & wrong[g0:g1]).sum())
    if steps == 0:
        return None
    best_pct = np.asarray(best_pct)
    return dict(steps=steps, frac_steps_ir_in_topk=in_topk / steps,
                ir_picks_in_topk=ir_topk_n, ir_wrong_in_topk=ir_topk_wrong,
                normal_picks_in_topk=norm_topk_n, normal_wrong_in_topk=norm_topk_wrong,
                best_ir_rank_pct_quantiles={q: float(np.quantile(best_pct, q)) for q in (0.1, 0.25, 0.5, 0.75, 0.9)},
                mean_ir_rank_pct=float(np.mean(ir_pct_all)), mean_normal_rank_pct=float(np.mean(norm_pct_all)),
                best_ir_rank_pct=best_pct.tolist())


def analyse(name, d, info, n_boot, rng, plots):
    """Fit + metrics of one dataset (one code, one or more SNRs)."""
    ltot = d["l_ch"] + d["ext"]
    sat = np.abs(ltot) > SAT
    fit_rows = ~sat
    res = dict(name=name, records=int(len(ltot)), saturated_records=int(sat.sum()),
               saturated_wrong=int((sat & (d["hard"] != d["truth"])).sum()),
               frames=int(len(np.unique(d["frame"]))), steps=int(len(step_groups(d)[1])))
    # Full-data fit (with bootstrap) -- the reported coefficients.
    res["fit_all_steps"] = fit_classes(d, fit_rows, n_boot, rng)
    res["fit_step0"] = fit_classes(d, fit_rows & (d["step"] == 0), 0, rng)
    res["fit_normal_power_law"] = fit_power_law_normal(d, fit_rows)
    # 2-fold cross-fitting by frame for out-of-sample comparisons.
    fold = (d["frame"] * 2654435761 % 2**32) % 2
    lam_cv = np.full(len(ltot), np.nan)
    floor_cv = np.full(len(ltot), np.nan)
    for f in (0, 1):
        fits = fit_classes(d, fit_rows & (fold != f), 0, rng)
        lam_f = calibrated_lambda(d, fits)
        lam_cv[fold == f] = lam_f[fold == f]
        fl = floor_confidence(d, fit_floor_classes(d, fit_rows & (fold != f)))
        floor_cv[fold == f] = fl[fold == f]
    res["fit_floor"] = fit_floor_classes(d, fit_rows)
    sgn = 1.0 - 2.0 * d["truth"]
    hard_s = 1.0 - 2.0 * d["hard"]
    ok = fit_rows & np.isfinite(lam_cv)
    # current score as an LLR (sign of the hard decision), with one global fitted scale (fair log-loss)
    cur_signed = d["score"] * hard_s * sgn
    tot_signed = ltot * sgn
    sc_cur = fit_logistic(cur_signed[ok][:, None])[0]
    sc_tot = fit_logistic(tot_signed[ok][:, None])[0]
    res["logloss_oos"] = dict(calibrated_per_class=logloss(lam_cv[ok] * sgn[ok]),
                              current_score_global_scale=logloss(sc_cur * cur_signed[ok]),
                              current_score_scale=float(sc_cur),
                              raw_total_llr_global_scale=logloss(sc_tot * tot_signed[ok]),
                              raw_total_llr_scale=float(sc_tot),
                              raw_total_llr_unscaled=logloss(tot_signed[ok]))
    okf = fit_rows & np.isfinite(floor_cv)
    p_truth = np.where(d["hard"][okf] == d["truth"][okf], floor_cv[okf], 1.0 - floor_cv[okf])
    res["logloss_oos"]["calibrated_with_floor"] = float(-np.mean(np.log(np.maximum(p_truth, 1e-300))))
    # Ranking: confidence of the HARD decision (what the decimation clamps to).
    conf_cal = np.where(sat, np.inf, lam_cv * hard_s)        # signed toward the hard decision
    abs_cal = np.where(sat, np.inf, np.abs(lam_cv))          # what the lib's weighted score |a L + b E| ranks by
    res["frac_sign_lambda_ne_hard"] = float(np.mean((lam_cv[ok] * hard_s[ok]) < 0))
    allowed_now = d["allowed"] == 1
    t = d["vn_type"]
    masks = dict(normal=allowed_now, all=np.ones(len(t), bool), normal_ir=(t != 1))
    scores = {"current (chosen set)": (np.where(d["chosen"] == 1, 1.0, 0.0), "normal"),
              "current score recomputed": (d["score"], "normal"),
              "calibrated |lambda|, normal only": (abs_cal, "normal"),
              "calibrated lambda*sign(hard), normal only": (conf_cal, "normal"),
              "calibrated |lambda|, normal+IR": (abs_cal, "normal_ir"),
              "calibrated |lambda|, all classes": (abs_cal, "all"),
              "calibrated + error floor, normal only": (np.where(sat, np.inf, floor_cv), "normal"),
              "calibrated + error floor, all classes": (np.where(sat, np.inf, floor_cv), "all")}
    valid = np.ones(len(t), bool)
    rank = ranking_metrics(d, scores, masks, valid)
    res["ranking"] = rank
    res["ir_rank"] = ir_rank_stats(d, abs_cal, valid) if (t == 2).any() else None
    plots.append((name, d, lam_cv, ok, res))
    return res


SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]


def _style():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from cycler import cycler
    plt.rcParams.update({"axes.prop_cycle": cycler(color=SERIES), "lines.linewidth": 2, "lines.markersize": 5,
                         "axes.grid": True, "grid.color": "0.9", "grid.linewidth": 0.6, "axes.edgecolor": "0.6",
                         "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False})
    return plt


def reliability_plot(path, title, d, lam, ok):
    plt = _style()
    keys = np.array([class_key(t, g) for t, g in zip(d["vn_type"], d["degree"])])
    classes = sorted(set(keys[ok]), key=lambda c: (c == "IR", c.startswith("state"), int(c.split("_d")[1]) if "_d" in c else 0))
    ncol = 4
    nrow = int(np.ceil(len(classes) / ncol))
    fig, axs = plt.subplots(nrow, ncol, figsize=(3.2 * ncol, 3.0 * nrow), squeeze=False)
    hard_s = 1.0 - 2.0 * d["hard"]
    correct = d["hard"] == d["truth"]
    ltot = d["l_ch"] + d["ext"]
    edges = np.array([0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.98, 0.99, 0.995, 0.999, 1.0 + 1e-12])
    for ax, c in zip(axs.flat, classes):
        m = ok & (keys == c)
        for lab, conf, col in (("calibrated", lam[m] * hard_s[m], SERIES[0]),
                               ("raw LLR_total", np.abs(ltot[m]), SERIES[1])):
            p = 1.0 / (1.0 + np.exp(-conf))
            p = np.clip(p, 0.0, 1.0)
            # predicted P(hard correct) < 0.5 possible for calibrated (sign disagreement) -> fold
            xs, ys, ns = [], [], []
            lo_edges = np.r_[0.0, edges[:-1]]
            for e0, e1 in zip(lo_edges, edges):
                b = (p >= e0) & (p < e1)
                if b.sum() >= 20:
                    xs.append(p[b].mean())
                    ys.append(correct[m][b].mean())
                    ns.append(b.sum())
            if xs:
                xs, ys = np.array(xs), np.array(ys)
                px = -np.log10(1 - np.minimum(xs, 1 - 1e-6))
                zero = ys >= 1.0
                ax.plot(px[~zero], -np.log10(1 - ys[~zero]), "o-", ms=3, color=col, label=lab)
                if zero.any():  # bins without a single wrong record: hollow marker at the top
                    ax.plot(px[zero], np.full(zero.sum(), 4.0), "^", ms=5, mfc="none", color=col)
        lim = 4.2
        ax.plot([0, lim], [0, lim], color="0.6", lw=0.8, ls="--")
        ax.set_xlim(0, lim)
        ax.set_ylim(0, lim)
        ax.set_title(f"{c}  (n={m.sum()}, wrong={int((~correct[m]).sum())})", fontsize=8)
        ax.tick_params(labelsize=7)
    for ax in list(axs.flat)[len(classes):]:
        ax.axis("off")
    axs.flat[0].legend(fontsize=7, loc="upper left")
    fig.supxlabel("predicted  -log10 P(hard decision wrong)", fontsize=9)
    fig.supylabel("empirical  -log10 P(hard decision wrong)  (hollow ^ at 4 = no wrong in bin)", fontsize=9)
    fig.suptitle(title, fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def weights_plot(path, results):
    plt = _style()
    fig, axs = plt.subplots(1, 2, figsize=(10, 3.8))
    markers = {"H": "o", "H_ext": "s"}
    for res in results:
        if not res["name"].endswith("pooled"):
            continue
        code = res["name"].split()[0]
        f = res["fit_all_steps"]
        norm = sorted((int(c.split("_d")[1]), r) for c, r in f.items() if c.startswith("normal"))
        x = np.array([dg for dg, _ in norm])
        ratio = np.array([r["b_over_a"] for _, r in norm])
        err = np.array([r.get("b_over_a_ci", [np.nan, np.nan]) for _, r in norm])
        axs[0].errorbar(x + (0.08 if code == "H_ext" else -0.08), ratio,
                        yerr=[ratio - err[:, 0], err[:, 1] - ratio], fmt=markers[code], capsize=2, label=f"{code}")
        a = np.array([r["a"] for _, r in norm])
        axs[1].plot(x, a, markers[code] + "-", label=f"{code} a_c (normal)")
        axs[1].plot(x, np.array([r["b"] for _, r in norm]), markers[code] + "--", label=f"{code} b_c (normal)")
        for c, r in f.items():
            if not c.startswith("normal"):
                dg = int(c.split("_d")[1]) if "_d" in c else 1
                axs[1].plot([dg], [r["b"]], markers[code], mfc="none", ms=9, label=f"{code} b {c}")
    dd = np.linspace(1, 8, 50)
    axs[0].plot(dd, dd ** -0.5, color="0.5", ls="--", lw=1, label="d^-0.5 (current)")
    axs[0].plot(dd, np.ones_like(dd), color="0.75", ls=":", lw=1, label="1 (no norm)")
    axs[0].set_xlabel("VN degree d")
    axs[0].set_ylabel("b_c / a_c  (relative extrinsic weight)")
    axs[0].set_title("normal VNs: fitted extrinsic weight vs degree")
    axs[0].legend(fontsize=7)
    axs[1].set_xlabel("VN degree d")
    axs[1].set_ylabel("weight")
    axs[1].set_title("absolute weights (state/IR: b only, L_ch = 0)")
    axs[1].legend(fontsize=6, ncol=2)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def ranking_plot(path, results):
    plt = _style()
    rs = [r for r in results if not r["name"].endswith("pooled")]
    names = ["current (chosen set)", "calibrated |lambda|, normal only", "calibrated |lambda|, normal+IR",
             "calibrated |lambda|, all classes"]
    fig, axs = plt.subplots(1, len(rs), figsize=(3.6 * len(rs), 3.6), squeeze=False, sharey=True)
    for ax, r in zip(axs.flat, rs):
        steps = sorted(r["ranking"][names[0]]["by_step"])
        w = 0.8 / len(names)
        for i, nm in enumerate(names):
            bs = r["ranking"][nm]["by_step"]
            ax.bar(np.arange(len(steps)) + i * w, [bs[s]["p_contains_wrong"] for s in steps], w, label=nm,
                   edgecolor="white", linewidth=1)
        ax.set_xticks(np.arange(len(steps)) + 0.4 - w / 2)
        ax.set_xticklabels([str(int(s)) if s != "09" else ">=9" for s in steps], fontsize=7)
        ax.set_xlabel("decimation step", fontsize=8)
        ax.set_title(r["name"], fontsize=9)
    axs.flat[0].set_ylabel("P(top-k of the step contains a wrong VN)")
    axs.flat[0].legend(fontsize=6)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def ir_rank_plot(path, results):
    plt = _style()
    rs = [r for r in results if r.get("ir_rank") and not r["name"].endswith("pooled")]
    if not rs:
        return
    fig, ax = plt.subplots(figsize=(5, 3.5))
    for r in rs:
        ax.hist(r["ir_rank"]["best_ir_rank_pct"], bins=40, range=(0, 1), histtype="step", density=True,
                label=r["name"])
    ax.set_xlabel("best IR VN rank percentile under calibrated |lambda| (0 = most reliable)")
    ax.set_ylabel("density over decimation steps")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def merge(datasets):
    """Concatenate event dicts, re-keying frames to be unique across files."""
    out, off = {}, 0
    for d in datasets:
        for f in EVENT_FIELDS:
            v = d[f] + off if f == "frame" else d[f]
            out.setdefault(f, []).append(v)
        off += int(d["frame"].max()) + 1 if len(d["frame"]) else 0
    return {f: np.concatenate(v) for f, v in out.items()}


def fit(args):
    rng = np.random.default_rng(args.seed)
    files = sorted(Path(args.events_dir).glob("*.npz"))
    files = [f for f in files if not f.name.endswith(".tmp.npz")]
    by_code = {}
    for f in files:
        info, d = load_events(f)
        by_code.setdefault(info["pcm"], []).append((info, d))
    results, plots = [], []
    for pcm in sorted(by_code):
        items = sorted(by_code[pcm], key=lambda x: x[0]["snr"])
        for info, d in items:
            r = analyse(f"{pcm} {info['snr']:g} dB", d, info, args.n_boot_snr, rng, plots)
            r["collection"] = {k: v for k, v in info.items() if k != "config_row"}
            results.append(r)
            print(f"done {r['name']}", flush=True)
        if len(items) > 1:
            d = merge([x[1] for x in items])
            r = analyse(f"{pcm} pooled", d, None, args.n_boot, rng, plots)
            results.append(r)
            print(f"done {r['name']}", flush=True)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name, d, lam, ok, _ in plots:
        reliability_plot(out / f"reliability_{name.replace(' ', '_')}.png", f"reliability: {name}", d, lam, ok)
    weights_plot(out / "weights_vs_degree.png", results)
    ranking_plot(out / "ranking_topk_contains_wrong.png", results)
    ir_rank_plot(out / "ir_rank_percentile.png", results)
    slim = []
    for r in results:
        r = dict(r)
        if r.get("ir_rank"):
            r["ir_rank"] = {k: v for k, v in r["ir_rank"].items() if k != "best_ir_rank_pct"}
        slim.append(r)
    for r in results:
        if r["name"].endswith("pooled") or len(by_code[r["name"].split()[0]]) == 1:
            pcm = r["name"].split()[0]
            a, b, vt = per_vn_weights(pcm, r["fit_all_steps"])
            np.savez(out / f"weights_{pcm}.npz", ec_decim_ch_weight=a, ec_decim_ext_weight=b, vn_type=vt)
    with open(out / "calibration_results.json", "w") as f:
        json.dump(slim, f, indent=1)
    write_tables(out / "tables.md", slim)
    print(f"wrote {out}")


def write_tables(path, results):
    L = []
    for r in results:
        L.append(f"## {r['name']}\n")
        L.append(f"records {r['records']} (saturated |L_total|>{SAT:g}: {r['saturated_records']}, "
                 f"wrong among them {r['saturated_wrong']}), frames {r['frames']}, steps {r['steps']}\n")
        L.append("| class | n | wrong hard | frames | a_c | b_c | b_c/a_c | alpha_eff | b/a 95% CI | step-0 b/a |")
        L.append("|---|---|---|---|---|---|---|---|---|---|")
        f0 = r["fit_step0"]
        for c, x in r["fit_all_steps"].items():
            a = "-" if x["a"] is None else f"{x['a']:.3f}"
            ba = f"{x['b_over_a']:.3f}" if "b_over_a" in x else "-"
            al = f"{x['alpha_eff']:.2f}" if "alpha_eff" in x else "-"
            ci = (f"[{x['b_over_a_ci'][0]:.3f}, {x['b_over_a_ci'][1]:.3f}]" if "b_over_a_ci" in x
                  else (f"b [{x['b_ci'][0]:.3f}, {x['b_ci'][1]:.3f}]" if "b_ci" in x else "-"))
            s0 = f0.get(c, {})
            s0ba = f"{s0['b_over_a']:.3f}" if "b_over_a" in s0 else (f"b {s0['b']:.3f}" if s0 else "-")
            L.append(f"| {c} | {x['n']} | {x['n_wrong_hard']} | {x['n_frames']} | {a} | {x['b']:.3f} | {ba} | {al} "
                     f"| {ci} | {s0ba} |")
        pl = r["fit_normal_power_law"]
        L.append(f"\nnormal VNs, one power-law model lambda = a L_ch + c d^-alpha E: a={pl['a']:.3f}, "
                 f"c={pl['c']:.3f} (c/a={pl['c_over_a']:.3f}), alpha={pl['alpha']:.3f} (n={pl['n']})")
        ll = r["logloss_oos"]
        if "fit_floor" in r:
            L.append("\nwith error floor (P(bit=0) = eps + (1-2eps) sigmoid(lambda)): " + "; ".join(
                f"{c}: eps={x['eps']:.2g} a={'-' if x['a'] is None else format(x['a'], '.3f')} b={x['b']:.3f} "
                f"(dNLL {x['nll_gain_vs_linear']:.0f})" for c, x in r["fit_floor"].items()))
        L.append(f"\nout-of-sample log-loss (2-fold by frame, nats/record): calibrated per class "
                 f"{ll['calibrated_per_class']:.4f} (with floor {ll.get('calibrated_with_floor', float('nan')):.4f}); current score x {ll['current_score_scale']:.3f} "
                 f"{ll['current_score_global_scale']:.4f}; raw LLR_total x {ll['raw_total_llr_scale']:.3f} "
                 f"{ll['raw_total_llr_global_scale']:.4f} (unscaled {ll['raw_total_llr_unscaled']:.4f}); "
                 f"sign(lambda) != hard on {100 * r['frac_sign_lambda_ne_hard']:.2f}% of records\n")
        L.append("| ranking (top-k, k = decoder's step size) | steps | P(contains wrong) | wrong-pick rate "
                 "| only this wrong / only current wrong (McNemar p) | by step (step: P (steps); 09 = >=9) |")
        L.append("|---|---|---|---|---|---|")
        for nm, x in r["ranking"].items():
            bs = ", ".join(f"{s}: {v['p_contains_wrong']:.3f} ({v['steps']})" for s, v in x["by_step"].items())
            L.append(f"| {nm} | {x['n']} | {x['p_contains_wrong']:.4f} | {x['wrong_pick_rate']:.4f} "
                     f"| {x['only_this_wrong']} / {x['only_ref_wrong']} ({x['mcnemar_p_vs_current']:.2g}) | {bs} |")
        if r.get("ir_rank"):
            x = r["ir_rank"]
            q = x["best_ir_rank_pct_quantiles"]
            L.append(f"\nIR ranking under calibrated |lambda| (all unclamped VNs): steps {x['steps']}, "
                     f"P(>=1 IR VN in top-k) {x['frac_steps_ir_in_topk']:.3f}, IR picks in top-k "
                     f"{x['ir_picks_in_topk']} ({x['ir_wrong_in_topk']} wrong) vs normal picks "
                     f"{x['normal_picks_in_topk']} ({x['normal_wrong_in_topk']} wrong); best-IR rank percentile "
                     f"median {q[0.5] if 0.5 in q else q['0.5']:.3f} (10/90%: {q[0.1] if 0.1 in q else q['0.1']:.3f}/"
                     f"{q[0.9] if 0.9 in q else q['0.9']:.3f}); mean rank pct IR {x['mean_ir_rank_pct']:.3f} vs normal "
                     f"{x['mean_normal_rank_pct']:.3f}")
        L.append("")
    Path(path).write_text("\n".join(L) + "\n")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--pcm", choices=("H", "H_ext"), required=True)
    c.add_argument("--snr", type=float, required=True)
    c.add_argument("--target-event-frames", type=int, default=2000)
    c.add_argument("--max-frames", type=int, default=10**9)
    c.add_argument("--max-wall", type=float, default=7200.0)
    c.add_argument("--batch", type=int, default=50000)
    c.add_argument("--dump-max-records", type=int, default=50_000_000, help="per decode_batch call")
    c.add_argument("--num-threads", type=int, default=None)
    c.add_argument("--seed", type=int, default=20261130)
    c.add_argument("--out", default=None)
    f = sub.add_parser("fit")
    f.add_argument("--events-dir", default=str(EVENT_DIR))
    f.add_argument("--out-dir", default=str(OUT_ROOT))
    f.add_argument("--n-boot", type=int, default=200, help="frame-cluster bootstrap reps (pooled fits)")
    f.add_argument("--n-boot-snr", type=int, default=50, help="bootstrap reps for per-SNR fits")
    f.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()
    collect(args) if args.cmd == "collect" else fit(args)


if __name__ == "__main__":
    main()
