# pylint: disable=invalid-name
"""Cross-decodes the frames dumped by sweeps/cross_collect_task_runner.py:
for every (decoder A, SNR) point, all of A's failure frames AND its uniformly
sampled success frames are mapped into the other decoder B's indexing
(sweeps/cross_decoders.map_frames) and decoded by B with the library's
replay API (ccl.decode_batch, same B config as B's own collection run; when
B is ec_R6_c16 the transmitted codeword is passed as oracle, so B's oracle
outcome class is recorded too -- decisions unaffected).

Per frame it stores (RESULTS/cross_test/decode/<A>_to_<B>_snr<snr>.npz):
  shard, a_error, a_valid, b_correct, b_valid, corr_truth, corr_a, corr_b,
  a_oracle, b_oracle, combo_fail, b_codeword (B indexing), a_codeword_base,
  truth_base
where corr(x) = sum over the 132 transmitted positions (22..153, identical in
both indexings) of (1 - 2 x_i) * LLR_i -- the log-likelihood ratio of x vs.
the all-flipped word up to a constant, so a larger corr = more likely; and
combo = "run both decoders, output the most likely VALID codeword (by corr)"
-- it fails iff no valid output exists or the chosen one (compared on the
base columns 0..153, which determine ec's IR columns) is not the transmitted
word. Exactly-tied different candidates are counted as combo failures.

Also prints a per-(A, SNR) summary. The paired FER estimates are done by
sweeps/collect_cross_test_results.py.

Usage: .venv/bin/python sweeps/cross_decode.py [--results-root RESULTS] [--num-threads 32]
"""
import argparse
import json
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "sweeps"))
os.chdir(REPO_ROOT)

import channel_code_lib2 as ccl  # noqa: E402
from cross_decoders import (ASCED_TAG, EC_TAG, N_BASE, build_spec, correlation, is_codeword,  # noqa: E402
                            map_frames)

ORACLE_NAMES = ("SUCCESS", "ML_ERROR", "FOUND_NOT_SELECTED", "PRUNED", "SURVIVED_NOT_FOUND",
                "CONS_DECIMATION_WRONG", "CONS_CONVERGED_WRONG", "CONS_NOT_CONVERGED", "INITIAL_BP_WRONG",
                "EC_OTHER")


def oracle_name(v):
    return ORACLE_NAMES[v] if 0 <= v < len(ORACLE_NAMES) else "n/a"


def load_points(results_root):
    """{(tag, snr): dict(results=[result.json...], header=..., arrays=merged, shard=(N,))}"""
    pts = defaultdict(list)
    for rj in sorted((Path(results_root) / "cross_test" / "collect").glob("*/result.json")):
        r = json.load(open(rj))
        (dump_json,) = sorted((rj.parent / "frames").glob("frame_dump_snr*.json"))
        h, a = ccl.load_frame_dump(dump_json)
        pts[(r["tag"], float(r["snr"]))].append((r, h, a))
    out = {}
    for key, items in pts.items():
        arrays = {name: np.concatenate([a[name] for _, _, a in items]) for name in items[0][2]}
        shard = np.concatenate([np.full(a["is_error"].shape[0], int(r["shard"])) for r, _, a in items])
        out[key] = dict(results=[r for r, _, _ in items], headers=[h for _, h, _ in items], arrays=arrays,
                        shard=shard, errors=sum(r["errors"] for r, _, _ in items),
                        trials=sum(r["trials"] for r, _, _ in items))
    return out


def combo_fail(truth_base, cands):
    """cands: list of (valid (N,), corr (N,), base codeword (N, 154)). Returns (fail (N,), tie (N,))."""
    N = truth_base.shape[0]
    best = np.full(N, -np.inf)
    best_ok = np.zeros(N, bool)
    any_valid = np.zeros(N, bool)
    tie = np.zeros(N, bool)
    for valid, corr, cw in cands:
        ok = np.all(cw == truth_base, axis=1)
        better = valid & (corr > best)
        equal = valid & (corr == best) & any_valid
        # an exactly tied candidate that differs from the current choice -> ambiguous
        tie |= equal & (ok != best_ok)
        best = np.where(better, corr, best)
        best_ok = np.where(better, ok, best_ok)
        any_valid |= valid
    tie &= any_valid
    return ~any_valid | ~best_ok | tie, tie


def cross_decode_point(A, B, specs, pt, num_threads, rng_seed):
    sa, sb = specs[A], specs[B]
    a = pt["arrays"]
    llr_a, sent_a, dec_a = a["llr"], a["codeword_sent"], a["codeword_decoded"]
    N = llr_a.shape[0]
    cand = specs[EC_TAG].meta["candidate_rows"]
    rng = np.random.default_rng(rng_seed)
    llr_b, sent_b = map_frames(A, B, llr_a, sent_a, cand, rng)
    oracle = sent_b if B == EC_TAG else None
    L_c = pt["headers"][0]["L_c"]
    t0 = time.time()
    dec_b, conv_b, oracle_b = ccl.decode_batch(sb.make_config(), llr_b, num_threads=num_threads, L_c=L_c,
                                               oracle_codewords=oracle)
    wall = time.time() - t0

    a_error = a["is_error"].astype(bool)
    a_valid = is_codeword(sa.H, dec_a)
    b_valid = is_codeword(sb.H, dec_b)
    b_correct = np.all(dec_b == sent_b, axis=1)
    truth_base = sent_a[:, :N_BASE]
    a_base, b_base = dec_a[:, :N_BASE], dec_b[:, :N_BASE]
    llr_base = llr_a[:, :N_BASE]
    corr_truth = correlation(truth_base, llr_base)
    corr_a = correlation(a_base, llr_base)
    corr_b = correlation(b_base, llr_base)
    cfail, ctie = combo_fail(truth_base, [(a_valid, corr_a, a_base), (b_valid, corr_b, b_base)])
    rec = dict(shard=pt["shard"], a_error=a_error, a_valid=a_valid, b_correct=b_correct, b_valid=b_valid,
               corr_truth=corr_truth, corr_a=corr_a, corr_b=corr_b, a_oracle=a["oracle_outcome"],
               b_oracle=oracle_b, b_converged=conv_b, combo_fail=cfail, combo_tie=ctie,
               b_codeword=dec_b, a_codeword_base=a_base, truth_base=truth_base)
    # sanity: A's own correctness flag must match its dump
    assert np.array_equal(~np.all(dec_a == sent_a, axis=1), a_error)
    return rec, wall


def summarize(A, B, rec):
    e = rec["a_error"]
    s = ~e
    bc, bv = rec["b_correct"], rec["b_valid"]
    out = dict(A=A, B=B)
    fail_b = ~bc
    out["a_failures"] = dict(
        n=int(e.sum()),
        a_valid_wrong=int((e & rec["a_valid"]).sum()), a_no_codeword=int((e & ~rec["a_valid"]).sum()),
        a_ml_error=int((e & rec["a_valid"] & (rec["corr_a"] >= rec["corr_truth"])).sum()),
        b_correct=int((e & bc).sum()),
        b_fail_valid_wrong=int((e & fail_b & bv).sum()), b_fail_no_codeword=int((e & fail_b & ~bv).sum()),
        b_ml_error=int((e & fail_b & bv & (rec["corr_b"] >= rec["corr_truth"])).sum()),
        combo_fail=int((e & rec["combo_fail"]).sum()), combo_ties=int((e & rec["combo_tie"]).sum()),
    )
    only_a = e & bc
    out["only_a_fails"] = dict(
        n=int(only_a.sum()),
        a_valid_more_likely_than_truth=int((only_a & rec["a_valid"] & (rec["corr_a"] >= rec["corr_truth"])).sum()),
        a_valid_less_likely_than_truth=int((only_a & rec["a_valid"] & (rec["corr_a"] < rec["corr_truth"])).sum()),
        a_no_codeword=int((only_a & ~rec["a_valid"]).sum()),
    )
    both = e & fail_b
    out["both_fail"] = dict(
        n=int(both.sum()),
        same_output_base=int((both & np.all(rec["a_codeword_base"] == rec["b_codeword"][:, :N_BASE], axis=1)).sum()),
        a_ml_error=int((both & rec["a_valid"] & (rec["corr_a"] >= rec["corr_truth"])).sum()),
        b_ml_error=int((both & bv & (rec["corr_b"] >= rec["corr_truth"])).sum()),
    )
    only_b = s & fail_b
    out["a_success_sample"] = dict(
        n=int(s.sum()), b_correct=int((s & bc).sum()),
        b_fail_valid_wrong=int((only_b & bv).sum()), b_fail_no_codeword=int((only_b & ~bv).sum()),
        b_valid_more_likely_than_truth=int((only_b & bv & (rec["corr_b"] >= rec["corr_truth"])).sum()),
        combo_fail=int((s & rec["combo_fail"]).sum()),
    )
    if A == EC_TAG:
        by = defaultdict(lambda: Counter())
        for o, b_ok, cf in zip(rec["a_oracle"][e], bc[e], rec["combo_fail"][e]):
            by[oracle_name(int(o))].update(n=1, b_correct=int(b_ok), combo_fail=int(cf))
        out["a_failures_by_a_oracle_class"] = {k: dict(v) for k, v in sorted(by.items())}
    if B == EC_TAG:
        out["b_oracle_class_on_a_failures"] = dict(Counter(oracle_name(int(o)) for o in rec["b_oracle"][e]))
        out["b_oracle_class_on_a_successes"] = dict(Counter(oracle_name(int(o)) for o in rec["b_oracle"][s]))
    return out


def print_summary(snr, sm, pt, wall):
    f = sm["a_failures"]
    print(f"\n[{snr:g} dB] A={sm['A']} -> B={sm['B']}: A FER={pt['errors'] / pt['trials']:.3g} "
          f"({pt['errors']}/{pt['trials']}), replay {wall:.1f}s")
    print(f"  A failures: {f['n']} (A valid-wrong {f['a_valid_wrong']}, no-codeword {f['a_no_codeword']}, "
          f"A ML-errors {f['a_ml_error']})")
    print(f"    B decodes correctly: {f['b_correct']}; B fails: valid-wrong {f['b_fail_valid_wrong']} "
          f"(of which ML {f['b_ml_error']}), no-codeword {f['b_fail_no_codeword']}; combo fails {f['combo_fail']}")
    o = sm["only_a_fails"]
    print(f"    only A fails ({o['n']}): A output more likely than truth {o['a_valid_more_likely_than_truth']}, "
          f"valid but less likely {o['a_valid_less_likely_than_truth']}, no codeword {o['a_no_codeword']}")
    if "a_failures_by_a_oracle_class" in sm:
        print("    by A oracle class: " + ", ".join(
            f"{k}: {v['n']} (B ok {v.get('b_correct', 0)})" for k, v in sm["a_failures_by_a_oracle_class"].items()))
    if "b_oracle_class_on_a_failures" in sm:
        print(f"    B oracle class on A failures: {sm['b_oracle_class_on_a_failures']}")
    s = sm["a_success_sample"]
    print(f"  A success sample: {s['n']}; B correct {s['b_correct']}, B valid-wrong {s['b_fail_valid_wrong']} "
          f"(more likely than truth {s['b_valid_more_likely_than_truth']}), B no-codeword "
          f"{s['b_fail_no_codeword']}; combo fails {s['combo_fail']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-root", default=str(REPO_ROOT / "RESULTS"))
    ap.add_argument("--num-threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 16)))
    ap.add_argument("--ec-override", default=None,
                    help="JSON dict merged over cross_decoders.EC_PARAMS for the EC decoder (e.g. a newer EC "
                         "variant replaying the stored aSCED-48 failure frames)")
    ap.add_argument("--only-a", default=None, help="only replay frames collected by this decoder tag")
    ap.add_argument("--out-subdir", default="decode", help="RESULTS/cross_test/<out-subdir>/")
    args = ap.parse_args()
    ec_override = json.loads(args.ec_override) if args.ec_override else None

    points = load_points(args.results_root)
    specs = {t: build_spec(t, ec_override=ec_override) for t in (EC_TAG, ASCED_TAG)}
    out_dir = Path(args.results_root) / "cross_test" / args.out_subdir
    out_dir.mkdir(parents=True, exist_ok=True)
    summaries = []
    for (A, snr), pt in sorted(points.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        if args.only_a and A != args.only_a:
            continue
        B = ASCED_TAG if A == EC_TAG else EC_TAG
        seed = int(snr * 1000) + (1 if A == EC_TAG else 2)
        rec, wall = cross_decode_point(A, B, specs, pt, args.num_threads, seed)
        np.savez_compressed(out_dir / f"{A}_to_{B}_snr{snr:g}.npz", **rec)
        sm = summarize(A, B, rec)
        sm.update(snr=snr, a_errors_total=pt["errors"], a_trials_total=pt["trials"], replay_wall_seconds=wall,
                  shards=len(pt["results"]), num_frames=int(rec["a_error"].shape[0]))
        print_summary(snr, sm, pt, wall)
        if ec_override:
            sm["ec_override"] = ec_override
        summaries.append(sm)
    with open(out_dir / "summary.json", "w") as f:
        json.dump(summaries, f, indent=2)
    print(f"\nwrote {out_dir / 'summary.json'}")


if __name__ == "__main__":
    main()
