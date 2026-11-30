"""Merges RESULTS/oracle/*/result.json (sweeps/oracle_task_runner.py) into
sweeps/plot_data/oracle_results.json and prints per-config tables:

  1. frame-error outcome breakdown (% of frame errors): ML_ERROR /
     FOUND_NOT_SELECTED / PRUNED / SURVIVED_NOT_FOUND (+ its sub-causes)
  2. loss-round stats of the correct trajectory (frame errors, prune losses)
  3. prune losses by type of the VN the consistent child had just split on,
     normalised by how often a consistent child split on that type faced a
     prune (hazard) and by its share of consistent splits
  4. rank of the consistent child at the prune that lost it
  5. prune-timing / score comparison: FER, effort, PRUNED share, per-prune
     loss hazard of the consistent path (losses / prunes it faced), median
     rank at loss / at survival, share of frame errors whose output is a
     valid (wrong) codeword ("FE=cw", from oracle_trace.json)

Every point carries prune_timing / score_policy (results written before
those options existed default to split_time / channel_llr).

Flags any point with <200 frame errors.

  .venv/bin/python sweeps/collect_oracle_results.py --preset ec
      = RESULTS/oracle (baseline split_time/channel_llr bw16/bw64)
        + RESULTS/oracle_prune_timing (after_chunk/unsat_checks bw16/bw64 only)
        + RESULTS/oracle_ec (explore-then-complete, architecture=explore_complete)
        -> sweeps/plot_data/oracle_ec_results.json
      (for sweeps/plot_oracle_results.py --preset ec). explore_complete points get their
      own tables: [EC1] FER/effort/latency + frame-error outcomes incl. the decimation
      classes, [EC2] resolution stage, [EC3] first wrong decimation clamp of the
      consistent leaf, [EC4] comparison against the baselines.

  .venv/bin/python sweeps/collect_oracle_results.py [--results-dir DIR ...] [--out FILE]
  .venv/bin/python sweeps/collect_oracle_results.py --preset prune_timing
      = --results-dir RESULTS/oracle RESULTS/oracle_prune_timing
        --out sweeps/plot_data/oracle_prune_timing_results.json
      (baseline split_time/channel_llr + the after_chunk sweep, for
      sweeps/plot_oracle_results.py --preset prune_timing)
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
MIN_ERRORS = 200
ERR_OUTCOMES = ("ML_ERROR", "FOUND_NOT_SELECTED", "PRUNED", "SURVIVED_NOT_FOUND")
SUBCAUSES = ("alive_at_convergence_stop", "frozen_wrong", "max_iter", "other")
VN_TYPES = ("normal", "state", "ir")


def hist_stats(hist):
    """mean / median / p10 / p90 / min / max of an integer histogram (list of counts)."""
    h = np.asarray(hist, dtype=float)
    tot = h.sum()
    if tot == 0:
        return None
    x = np.arange(len(h))
    cdf = np.cumsum(h) / tot
    q = lambda p: int(x[np.searchsorted(cdf, p)])  # noqa: E731
    nz = np.flatnonzero(h)
    return dict(n=int(tot), mean=float((x * h).sum() / tot), median=q(0.5), p10=q(0.1), p90=q(0.9),
                min=int(nz[0]), max=int(nz[-1]))


PRESETS = {
    "oracle": dict(dirs=[REPO_ROOT / "RESULTS" / "oracle"],
                   out=REPO_ROOT / "sweeps" / "plot_data" / "oracle_results.json"),
    "prune_timing": dict(dirs=[REPO_ROOT / "RESULTS" / "oracle", REPO_ROOT / "RESULTS" / "oracle_prune_timing"],
                         out=REPO_ROOT / "sweeps" / "plot_data" / "oracle_prune_timing_results.json"),
    # explore-then-complete vs the baseline and the best previous beam config
    "ec": dict(dirs=[REPO_ROOT / "RESULTS" / "oracle", REPO_ROOT / "RESULTS" / "oracle_prune_timing",
                     REPO_ROOT / "RESULTS" / "oracle_ec"],
               out=REPO_ROOT / "sweeps" / "plot_data" / "oracle_ec_results.json",
               tags={"bw16", "bw64", "ac_unsat_bw16", "ac_unsat_bw64"}),  # beam tags kept; all ec tags kept
}
EC_OUTCOMES = ("ML_ERROR", "INITIAL_BP_WRONG", "CONSISTENT_DECIMATION_WRONG", "CONSISTENT_CONVERGED_WRONG",
               "CONSISTENT_NOT_CONVERGED", "FOUND_NOT_SELECTED", "EC_OTHER")
EC_SHORT = ("ML", "INIT_W", "DEC_W", "CONV_W", "NOT_CONV", "FOUND_NS", "OTHER")


def is_ec(r):
    return r.get("architecture") == "explore_complete"


def ec_tables(by_tag, base_tags):
    """Tables for explore_complete points (see module doc)."""
    ec_tags = [t for t, rs in by_tag.items() if is_ec(rs[0])]
    if not ec_tags:
        return []
    low = []
    for tag in ec_tags:
        rs = by_tag[tag]
        c = rs[0]["explore_complete"]["config"]
        print(f"=== {tag} (explore_complete: k={c['split_top_k']} R={c['ec_explore_rounds']} "
              f"chunks={c['ec_chunks']} decim_iters={c['ec_decim_iters']} initial={c['ec_initial_iters']} "
              f"retries={c['ec_max_retries']} hard={c['ec_hard_decimation']}) ===")
        print("  [EC1] FER / effort / latency; frame-error outcomes (% of FE); FE=cw = output is a valid "
              "(wrong) codeword")
        print(f"  {'snr':>4} {'FER':>10} {'FE':>5} {'trials':>9} {'effort':>8} {'latency':>7} "
              + " ".join(f"{s:>8}" for s in EC_SHORT) + f" {'FE=cw':>6}  checks")
        for r in rs:
            o = r["oracle"]
            fe = o["frame_errors"]
            oc = o["outcome_counts"]
            pct = lambda x: 100.0 * x / fe if fe else float("nan")  # noqa: E731
            e = o["ec"]
            checks = []
            if fe != r["errors"]:
                checks.append(f"FE mismatch sim={r['errors']}")
            if sum(oc.get(k, 0) for k in EC_OUTCOMES) != fe:
                checks.append("outcomes!=FE")
            if e["cons_leaf_count_violations"]:
                checks.append(f"cons-leaf!=1 x{e['cons_leaf_count_violations']}")
            if oc.get("FOUND_NOT_SELECTED", 0):
                checks.append("FOUND_NOT_SELECTED>0 (ML selection?)")
            if o["invalid_oracle_codewords"]:
                checks.append("invalid oracle")
            if fe < MIN_ERRORS:
                checks.append(f"<{MIN_ERRORS} FE!")
                low.append((tag, r["snr"], fe))
            fecw = 100.0 * e["output_is_codeword"]["error"] / fe if fe else float("nan")
            print(f"  {r['snr']:>4} {r['fer']:>10.4g} {fe:>5} {r['trials']:>9} "
                  f"{r.get('average_beam_search_effort', float('nan')):>8.1f} "
                  f"{r.get('average_beam_search_latency', float('nan')):>7.1f} "
                  + " ".join(f"{pct(oc.get(k, 0)):>7.1f}%" for k in EC_OUTCOMES)
                  + f" {fecw:>5.1f}%  {'; '.join(checks) if checks else 'ok'}")

        print("  [EC2] resolution stage (stage of the output codeword): % of all trials | % of frame errors")
        names = rs[0]["explore_complete"]["stage_names"]
        print(f"  {'snr':>4} " + " ".join(f"{n:>11}" for n in names) + " | "
              + " ".join(f"{n:>11}" for n in names) + f" {'cands/tr':>8} {'retries/tr':>10}")
        for r in rs:
            x = r["explore_complete"]
            err = r["oracle"]["ec"]["resolved_stage_counts"]["error"]
            fe = max(sum(err), 1)
            err = list(err) + [0] * (len(names) - len(err))
            print(f"  {r['snr']:>4} " + " ".join(f"{100 * f:>10.3g}%" for f in x["frac_trials_resolved"]) + " | "
                  + " ".join(f"{100 * v / fe:>10.1f}%" for v in err)
                  + f" {x['avg_candidates_per_trial']:>8.3f} {x['avg_retries_per_trial']:>10.4f}")

        print("  [EC3] consistent leaf (last completion stage) in frame errors: completion result; first WRONG "
              "decimation clamp: step, rank decile within the step's picks (0 = most reliable), VN type, |LLR|")
        print(f"  {'snr':>4} {'oracle':>6} {'wrongcw':>7} {'notconv':>7} | {'n':>4} {'step mean':>9} {'med':>4} "
              f"{'p90':>4} {'max':>4} {'rank-dec med':>12} {'normal/state/ir':>16} {'|LLR| mean':>10} "
              f"{'avg steps/leaf':>14} {'decim ovr':>9}")
        for r in rs:
            e = r["oracle"]["ec"]
            cr = e["cons_leaf_result_counts"]["error"]
            st = hist_stats(e["first_wrong_step_hist"]["error"])
            rd = hist_stats(e["first_wrong_rank_decile_hist"]["error"])
            vt = "/".join(str(v) for v in e["first_wrong_vn_type"]["error"])
            x = r["explore_complete"]
            if st:
                stp = f"{st['n']:>4} {st['mean']:>9.2f} {st['median']:>4} {st['p90']:>4} {st['max']:>4}"
            else:
                stp = f"{0:>4} {'-':>9} {'-':>4} {'-':>4} {'-':>4}"
            print(f"  {r['snr']:>4} {cr['oracle']:>6} {cr['wrong_codeword']:>7} {cr['not_converged']:>7} | {stp} "
                  f"{rd['median'] if rd else '-':>12} {vt:>16} {e['first_wrong_mean_abs_llr']['error']:>10.2f} "
                  f"{x['avg_decim_steps_per_leaf']:>14.2f} {x['decim_clamp_override_rate']:>9.4f}")
        print()

    print("=== [EC4] explore_complete vs baselines (FER, effort, latency) ===")
    order = [t for t in base_tags if t in by_tag] + ec_tags
    snrs = sorted({r["snr"] for t in order for r in by_tag[t]})
    print(f"  {'tag':>18} " + " ".join(f"{s:>24g}" for s in snrs))
    for t in order:
        pts = {r["snr"]: r for r in by_tag[t]}
        cells = []
        for s in snrs:
            r = pts.get(s)
            cells.append(f"{r['fer']:>9.3g} {r.get('average_beam_search_effort', float('nan')):>7.1f} "
                         f"{r.get('average_beam_search_latency', float('nan')):>6.1f}" if r else f"{'-':>24}")
        print(f"  {t:>18} " + " ".join(cells))
    print("  (cells: FER effort latency)\n")
    return low


def prune_hazard(o):
    """(lost, faced) prunes of the consistent path, all trials. Older summaries have no
    consistent_prunes_faced/lost; for split_top_k=1 the per-VN-type counters sum to the same."""
    if "consistent_prunes_faced" in o:
        return o["consistent_prunes_lost"], o["consistent_prunes_faced"]
    lost = o["loss_cause_counts"]["error"]["prune"] + o["loss_cause_counts"]["success"]["prune"]
    return lost, sum(o["consistent_prunes_by_vn_type"])


def rank_loss_all(o):
    """rank_at_prune_loss summed over error + success trials."""
    a, b = o["rank_at_prune_loss"]["error"], o["rank_at_prune_loss"]["success"]
    n = max(len(a), len(b))
    return [(a[i] if i < len(a) else 0) + (b[i] if i < len(b) else 0) for i in range(n)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", choices=sorted(PRESETS), default="oracle")
    ap.add_argument("--results-dir", nargs="+", default=None, help="overrides the preset's result dirs")
    ap.add_argument("--out", default=None, help="overrides the preset's output file")
    args = ap.parse_args()
    dirs = [Path(d) for d in (args.results_dir or PRESETS[args.preset]["dirs"])]
    args.out = args.out or str(PRESETS[args.preset]["out"])
    keep_tags = PRESETS[args.preset].get("tags") if not args.results_dir else None

    results = []
    for d in dirs:
        for p in sorted(d.glob("*/result.json")):
            r = json.load(open(p))
            r.setdefault("prune_timing", "split_time")
            r.setdefault("score_policy", "channel_llr")
            r.setdefault("architecture", "beam")
            if keep_tags is not None and not is_ec(r) and r["tag"] not in keep_tags:
                continue
            # Share of (saved) frame-error records whose output is a valid codeword, i.e. an
            # undetected error (converged to a wrong codeword) rather than a decoding failure.
            tr = p.parent / "oracle_trace.json"
            if tr.exists():
                recs = next(iter(json.load(open(tr)).values()), [])
                if recs:
                    r["frac_fe_output_codeword"] = sum(x["output_is_codeword"] for x in recs) / len(recs)
            results.append(r)
    by_tag = defaultdict(list)
    for r in results:
        by_tag[r["tag"]].append(r)
    by_tag = {t: sorted(rs, key=lambda r: r["snr"]) for t, rs in sorted(by_tag.items())}

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w") as f:
        json.dump(by_tag, f, indent=2)
    print(f"Wrote {len(results)} points ({len(by_tag)} configs) to {out}\n")

    low = []
    for tag, rs in by_tag.items():
        if is_ec(rs[0]):
            continue  # own tables below
        bw = rs[0]["beam_width"]
        print(f"=== {tag} (beam_width={bw}) ===")

        print("  [1] frame-error outcomes (% of frame errors)")
        print(f"  {'snr':>4} {'FER':>10} {'FE':>5} {'trials':>9} {'ML_ERR':>7} {'FOUND_NS':>8} {'PRUNED':>7} "
              f"{'SURV_NF':>7} | SURV_NF sub: {' / '.join(SUBCAUSES)}  checks")
        for r in rs:
            o = r["oracle"]
            fe = o["frame_errors"]
            oc = o["outcome_counts"]
            pct = lambda c: 100.0 * c / fe if fe else float("nan")  # noqa: E731
            sub = o["survived_not_found_subcause_counts"]
            checks = []
            if fe != r["errors"]:
                checks.append(f"FE mismatch sim={r['errors']}")
            if sum(oc[k] for k in ERR_OUTCOMES) != fe:
                checks.append("outcomes!=FE")
            if o["split_invariant_violations"]:
                checks.append(f"split-invariant x{o['split_invariant_violations']}")
            if o["trials_round0_one_consistent"] != o["trials_with_round0"]:
                checks.append("round0 cons!=1")
            if o["invalid_oracle_codewords"]:
                checks.append("invalid oracle")
            if fe < MIN_ERRORS:
                checks.append(f"<{MIN_ERRORS} FE!")
                low.append((tag, r["snr"], fe))
            print(f"  {r['snr']:>4} {r['fer']:>10.4g} {fe:>5} {r['trials']:>9} {pct(oc['ML_ERROR']):>6.1f}% "
                  f"{pct(oc['FOUND_NOT_SELECTED']):>7.1f}% {pct(oc['PRUNED']):>6.1f}% "
                  f"{pct(oc['SURVIVED_NOT_FOUND']):>6.1f}% | {' / '.join(str(sub[s]) for s in SUBCAUSES)}  "
                  f"{'; '.join(checks) if checks else 'ok'}")

        print("  [2] loss round of the correct trajectory (frame errors, prune losses)")
        print(f"  {'snr':>4} {'n':>5} {'mean':>6} {'med':>4} {'p10':>4} {'p90':>4} {'min':>4} {'max':>4}  "
              f"first full-beam prune round")
        first_full = int(np.ceil(np.log2(bw)))  # k=1: round r has 2^(r+1) candidates -> first prune at r=log2(bw)
        for r in rs:
            s = hist_stats(r["oracle"]["loss_round_hist"]["error"]["prune"])
            if s is None:
                print(f"  {r['snr']:>4}     0")
                continue
            print(f"  {r['snr']:>4} {s['n']:>5} {s['mean']:>6.2f} {s['median']:>4} {s['p10']:>4} {s['p90']:>4} "
                  f"{s['min']:>4} {s['max']:>4}  {first_full}")

        print("  [3] prune losses by split-VN type: losses (all trials) / prunes a consistent child faced "
              "(hazard); share of frame-error losses vs share of consistent splits")
        for r in rs:
            o = r["oracle"]
            loss = np.asarray(o["prune_loss_by_vn_type"]["error"], float)
            loss_all = loss + np.asarray(o["prune_loss_by_vn_type"]["success"], float)
            faced = np.asarray(o["consistent_prunes_by_vn_type"], float)
            csplit = np.asarray(o["consistent_splits_by_vn_type"], float)
            parts = []
            for t, name in enumerate(VN_TYPES):
                hz = loss_all[t] / faced[t] if faced[t] else float("nan")
                ls = loss[t] / loss.sum() if loss.sum() else float("nan")
                ss = csplit[t] / csplit.sum() if csplit.sum() else float("nan")
                parts.append(f"{name}: {int(loss_all[t])}/{int(faced[t])}={hz:.2f} (err-loss {ls:.0%} vs split {ss:.0%})")
            print(f"  {r['snr']:>4}  " + " | ".join(parts))

        print("  [4] rank of consistent child at the prune that lost it (frame errors)")
        print(f"  {'snr':>4} {'n':>5} {'min':>4} {'med':>4} {'mean':>6} {'max':>4} {'med/bw':>6} "
              f"{'<bw (ties)':>10} {'surv med':>8}")
        for r in rs:
            o = r["oracle"]
            s = hist_stats(o["rank_at_prune_loss"]["error"])
            sv = hist_stats(o["rank_at_prune_survival"])
            if s is None:
                print(f"  {r['snr']:>4}     0")
                continue
            below = int(sum(o["rank_at_prune_loss"]["error"][:bw]))
            print(f"  {r['snr']:>4} {s['n']:>5} {s['min']:>4} {s['median']:>4} {s['mean']:>6.1f} {s['max']:>4} "
                  f"{s['median'] / bw:>6.2f} {below:>10} {sv['median'] if sv else '-':>8}")
        print()

    print("=== [5] prune-timing / score comparison (hazard = consistent-path prune losses / prunes it faced, "
          "all trials; ranks pooled over error+success trials) ===")
    print(f"  {'tag':>16} {'timing':>11} {'score':>12} {'bw':>3} {'snr':>4} {'FER':>10} {'FE':>5} {'effort':>8} "
          f"{'PRUNED':>7} {'hazard':>14} {'med rank loss':>13} {'med rank surv':>13} {'FE=cw':>8}")
    beam_items = [(t, rs) for t, rs in by_tag.items() if not is_ec(rs[0])]
    for tag, rs in sorted(beam_items, key=lambda kv: (kv[1][0]["beam_width"], kv[1][0]["prune_timing"] != "split_time",
                                                      kv[1][0]["score_policy"])):
        for r in rs:
            o = r["oracle"]
            fe = o["frame_errors"]
            lost, faced = prune_hazard(o)
            sl, sv = hist_stats(rank_loss_all(o)), hist_stats(o["rank_at_prune_survival"])
            hz = f"{lost}/{faced}={lost / faced:.4f}" if faced else "-"
            pr = 100.0 * o["outcome_counts"]["PRUNED"] / fe if fe else float("nan")
            print(f"  {tag:>16} {r['prune_timing']:>11} {r['score_policy']:>12} {r['beam_width']:>3} {r['snr']:>4} "
                  f"{r['fer']:>10.4g} {fe:>5} {r.get('average_beam_search_effort', float('nan')):>8.1f} {pr:>6.1f}% "
                  f"{hz:>14} {sl['median'] if sl else '-':>13} {sv['median'] if sv else '-':>13} "
                  f"{100 * r.get('frac_fe_output_codeword', float('nan')):>7.1f}%")
    print()

    low += ec_tables(by_tag, [t for t, rs in by_tag.items() if not is_ec(rs[0])])

    if low:
        print("WARNING: points with <200 frame errors:")
        for tag, snr, fe in low:
            print(f"  {tag} snr={snr}: {fe} FE")


if __name__ == "__main__":
    main()
