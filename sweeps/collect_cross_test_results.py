# pylint: disable=invalid-name
"""Collects the ec_R6_c16 <-> asced48_tc6 cross-test into
sweeps/plot_data/cross_test_results.json and prints a concise table.

Inputs: RESULTS/cross_test/collect/*/result.json (sweeps/cross_collect_task_runner.py;
shards of one point are merged: errors and trials summed) and
RESULTS/cross_test/decode/*.npz (sweeps/cross_decode.py).

Paired estimators, per SNR (A, B = the two decoders; F_X = FER of X from its
own collection run, E_X = its number of dumped failure frames):

  P(both fail)   est_A = F_A * #{A-failures that B also fails} / E_A   (A's run)
                 est_B = F_B * #{B-failures that A also fails} / E_B   (B's run)
                 -- two independent estimates of the same quantity (a
                 consistency check of the mapping/replay); "both" below = their
                 inverse-variance-weighted mean. This is also the FER of a
                 genie that picks whichever decoder is right.
  combo FER      "run both, output the more likely valid codeword (largest
                 corr over the 132 transmitted positions)". Split the event
                 by A's outcome:
                   P(combo fails) = P(combo fails, A fails) + P(combo fails, A ok)
                 The first term = F_A * #{A-failures where combo fails} / E_A.
                 If A is correct, combo can only fail when B outputs a valid
                 WRONG codeword that is more likely than the truth -- which
                 is a B failure, so the second term = F_B * #{B-failures where
                 A is correct and combo fails} / E_B. Each term is estimated
                 on the decoder's own failure frames (all of them, not a
                 sample), so the estimator is unbiased up to the FER estimates
                 themselves; std errors use rel.var = 1/E + (1-q)/(q E) per
                 term (q = the fraction), and a term with zero count gets a
                 rule-of-three 95% upper bound 3/E * F.
  The uniform success samples give an independent check: P(B fails | A ok)
  should be ~ F_B * P(A ok | B fails) / (1 - F_A).

Usage: .venv/bin/python sweeps/collect_cross_test_results.py [--results-root RESULTS] [--out ...]
"""
import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "sweeps"))

from cross_decoders import ASCED_TAG, EC_TAG  # noqa: E402

REFERENCE_FER = {  # paper / previously measured
    (ASCED_TAG, 4.0): 4.43e-5, (ASCED_TAG, 4.5): 2.79e-6,
    (EC_TAG, 4.0): 3.23e-5, (EC_TAG, 4.5): 3.70e-6,
}
ORACLE_SUMMARY_KEYS = ("a_failures", "only_a_fails", "both_fail", "a_success_sample",
                       "a_failures_by_a_oracle_class", "b_oracle_class_on_a_failures")


def merged_points(root):
    pts = defaultdict(lambda: dict(errors=0, trials=0, shards=0, wall=0.0, fps=[]))
    for rj in sorted((root / "cross_test" / "collect").glob("*/result.json")):
        r = json.load(open(rj))
        p = pts[(r["tag"], float(r["snr"]))]
        p["errors"] += r["errors"]
        p["trials"] += r["trials"]
        p["shards"] += 1
        p["wall"] = max(p["wall"], r["wall_seconds"])
        p["fps"].append(r["frames_per_second"])
        for fld in ("average_ensemble_effort", "average_beam_search_effort"):
            if fld in r:
                p[fld] = r[fld]
    return pts


def term(F, E_F, k, n):
    """F * k/n with a std error; zero count -> rule-of-three upper bound."""
    if n == 0:
        return dict(value=None, count=k, n=n)
    q = k / n
    if k == 0:
        return dict(value=0.0, count=0, n=n, upper95=F * 3.0 / n)
    rel_var = 1.0 / max(E_F, 1) + (1.0 - q) / k
    return dict(value=F * q, count=k, n=n, stderr=F * q * math.sqrt(rel_var))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-root", default=str(REPO_ROOT / "RESULTS"))
    ap.add_argument("--out", default=str(REPO_ROOT / "sweeps" / "plot_data" / "cross_test_results.json"))
    args = ap.parse_args()
    root = Path(args.results_root)
    pts = merged_points(root)
    dec_dir = root / "cross_test" / "decode"
    summaries = {(s["A"], float(s["snr"])): s for s in json.load(open(dec_dir / "summary.json"))} \
        if (dec_dir / "summary.json").exists() else {}

    out = dict(points={}, pairs={})
    for (tag, snr), p in sorted(pts.items()):
        fer = p["errors"] / p["trials"]
        out["points"][f"{tag}@{snr:g}"] = dict(
            tag=tag, snr=snr, fer=fer, errors=p["errors"], trials=p["trials"], shards=p["shards"],
            reference_fer=REFERENCE_FER.get((tag, snr)), max_shard_wall_seconds=p["wall"],
            frames_per_second_per_shard=p["fps"],
            **{k: v for k, v in p.items() if k.startswith("average_")})

    for snr in sorted({s for _, s in pts}):
        if not all((t, snr) in pts for t in (EC_TAG, ASCED_TAG)):
            continue
        pair = dict(snr=snr)
        recs = {}
        for A, B in ((EC_TAG, ASCED_TAG), (ASCED_TAG, EC_TAG)):
            f = dec_dir / f"{A}_to_{B}_snr{snr:g}.npz"
            if f.exists():
                recs[A] = dict(np.load(f))
        F = {t: pts[(t, snr)]["errors"] / pts[(t, snr)]["trials"] for t in (EC_TAG, ASCED_TAG)}
        E = {t: pts[(t, snr)]["errors"] for t in (EC_TAG, ASCED_TAG)}
        pair["fer"] = F
        if len(recs) == 2:
            both, combo1, combo2 = {}, {}, {}
            for A, B in ((EC_TAG, ASCED_TAG), (ASCED_TAG, EC_TAG)):
                r = recs[A]
                e = r["a_error"].astype(bool)
                nA = int(e.sum())
                both[A] = term(F[A], E[A], int((e & ~r["b_correct"]).sum()), nA)
                combo1[A] = term(F[A], E[A], int((e & r["combo_fail"]).sum()), nA)
                combo2[A] = term(F[A], E[A], int((e & r["b_correct"] & r["combo_fail"]).sum()), nA)
                s = ~e
                pair[f"{A}_success_sample"] = dict(
                    n=int(s.sum()), other_fails=int((s & ~r["b_correct"]).sum()),
                    other_fail_rate=float((s & ~r["b_correct"]).sum() / max(1, s.sum())))
            pair["p_both_fail_estimates"] = both
            vals = [(b["value"], b.get("stderr")) for b in both.values() if b.get("stderr")]
            if vals:
                w = [1 / se ** 2 for _, se in vals]
                pair["p_both_fail"] = sum(v * wi for (v, _), wi in zip(vals, w)) / sum(w)
                pair["p_both_fail_stderr"] = 1 / math.sqrt(sum(w))
            # combo: term1 from EC's run + term2 from aSCED's run, and vice versa
            for A, B in ((EC_TAG, ASCED_TAG), (ASCED_TAG, EC_TAG)):
                t1, t2 = combo1[A], combo2[B]
                v = (t1["value"] or 0.0) + (t2["value"] or 0.0)
                se = math.sqrt(t1.get("stderr", 0.0) ** 2 + t2.get("stderr", 0.0) ** 2)
                pair[f"combo_fer_split_on_{A}"] = dict(value=v, stderr=se, term_A_fails=t1, term_A_ok_B_fails=t2)
            pair["combo_fer"] = pair[f"combo_fer_split_on_{EC_TAG}"]["value"]
            for A in recs:
                pair[f"{A}_failures_other_decodes"] = 1.0 - both[A]["count"] / max(1, both[A]["n"])
        for A in (EC_TAG, ASCED_TAG):
            if (A, snr) in summaries:
                pair[f"{A}_as_A"] = {k: summaries[(A, snr)][k] for k in ORACLE_SUMMARY_KEYS
                                     if k in summaries[(A, snr)]}
        out["pairs"][f"{snr:g}"] = pair

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w") as f:
        json.dump(out, f, indent=2)

    print(f"{'point':22s} {'FER':>10s} {'errors':>7s} {'trials':>12s} {'ref FER':>9s}")
    for k, p in out["points"].items():
        ref = f"{p['reference_fer']:.3g}" if p["reference_fer"] else "-"
        print(f"{k:22s} {p['fer']:10.3g} {p['errors']:7d} {p['trials']:12d} {ref:>9s}")
    for s, pair in out["pairs"].items():
        if "p_both_fail_estimates" not in pair:
            continue
        print(f"\n[{s} dB]")
        for A in (EC_TAG, ASCED_TAG):
            b = pair["p_both_fail_estimates"][A]
            other = ASCED_TAG if A == EC_TAG else EC_TAG
            print(f"  {A} failures: {b['n']:4d}; {other} decodes {b['n'] - b['count']:4d} "
                  f"({100 * (b['n'] - b['count']) / max(1, b['n']):.0f}%), both fail {b['count']:4d} "
                  f"-> P(both) = {b['value']:.3g}" + (f" +- {b['stderr']:.2g}" if "stderr" in b else ""))
            ss = pair[f"{A}_success_sample"]
            print(f"    {A} success sample: {ss['n']}, {other} fails on {ss['other_fails']}")
        if "p_both_fail" in pair:
            print(f"  P(both fail) (genie union) = {pair['p_both_fail']:.3g} +- {pair['p_both_fail_stderr']:.2g}")
        for A in (EC_TAG, ASCED_TAG):
            c = pair[f"combo_fer_split_on_{A}"]
            print(f"  combo FER (split on {A}) = {c['value']:.3g} +- {c['stderr']:.2g}  "
                  f"[A-fails term {c['term_A_fails']['count']}/{c['term_A_fails']['n']}, "
                  f"A-ok term {c['term_A_ok_B_fails']['count']}/{c['term_A_ok_B_fails']['n']}]")
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
