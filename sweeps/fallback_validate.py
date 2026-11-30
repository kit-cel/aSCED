# pylint: disable=invalid-name
"""Validates the library's Fallback_config (aSCED-48 -> explore-then-complete)
against the shared-sample cross-test: replays every stored aSCED-48 frame
(failures + uniformly sampled successes, RESULTS/cross_test/collect/, 4.0 and
4.5 dB) through the fallback decoder with ccl.decode_batch and compares with
RESULTS/cross_test/decode_ec_s10_geo_f2_g1.5/ (the same EC variant run on the
same frames, with numpy-drawn random signs for the 22 punctured IR LLRs).

Also re-decodes the triggered frames with the EC decoder alone on the EXACT
IR-LLR signs of the cross-test (regenerated from its seed) to separate
sign effects from any other difference.

  .venv-ec/bin/python sweeps/fallback_validate.py [--num-threads 16] [--max-success 0]
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "sweeps"))
os.chdir(REPO_ROOT)

import channel_code_lib2 as ccl  # noqa: E402
from cross_decoders import ASCED_TAG, EC_TAG, N_BASE, is_codeword, map_frames  # noqa: E402
from cross_decode import load_points  # noqa: E402
from fallback_task_runner import build_fallback  # noqa: E402

CROSS_DIR = REPO_ROOT / "RESULTS" / "cross_test" / "decode_ec_s10_geo_f2_g1.5"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--num-threads", type=int, default=16)
    ap.add_argument("--max-success", type=int, default=0, help="0 = all stored success frames")
    ap.add_argument("--sign-seed", type=int, default=0)
    ap.add_argument("--fixed-positive", action="store_true",
                    help="feed the IR columns as +NEAR_ZERO (punctured_random_sign=False) instead of a random sign")
    ap.add_argument("--quiet", action="store_true", help="only print the headline numbers")
    ap.add_argument("--out", default=None, help="optional JSON summary path")
    args = ap.parse_args()

    mk0, asced, ec = build_fallback(punctured_sign_seed=args.sign_seed)

    def mk():
        cfg = mk0()
        cfg.punctured_random_sign = not args.fixed_positive
        return cfg

    points = load_points(REPO_ROOT / "RESULTS")
    summary = json.load(open(CROSS_DIR / "summary.json"))
    report = []
    for snr in (4.0, 4.5):
        pt = points[(ASCED_TAG, snr)]
        a = pt["arrays"]
        llr, sent, dec_a = a["llr"], a["codeword_sent"], a["codeword_decoded"]
        err = a["is_error"].astype(bool)
        L_c = pt["headers"][0]["L_c"]
        cross = np.load(CROSS_DIR / f"{ASCED_TAG}_to_{EC_TAG}_snr{snr:g}.npz")
        sm = next(s for s in summary if s["A"] == ASCED_TAG and abs(s["snr"] - snr) < 1e-9)
        assert np.array_equal(cross["a_error"], err)

        idx_err = np.flatnonzero(err)
        idx_suc = np.flatnonzero(~err)
        if args.max_success:
            idx_suc = idx_suc[:args.max_success]
        sel = np.r_[idx_err, idx_suc]
        t0 = time.time()
        out, conv, _ = ccl.decode_batch(mk(), llr[sel], num_threads=args.num_threads, L_c=L_c)
        wall = time.time() - t0
        fb_correct = np.all(out == sent[sel], axis=1)
        fb_valid = is_codeword(asced.H, out)
        a_valid = is_codeword(asced.H, dec_a[sel])
        triggered = ~a_valid
        ne = len(idx_err)
        e = slice(0, ne)
        s = slice(ne, None)

        # Non-triggered frames must reproduce aSCED-48's dumped output bit-exactly.
        nt_mismatch = int((~triggered & ~np.all(out == dec_a[sel], axis=1)).sum())
        # Triggered frames: compare with the cross-test EC result (b_correct / b_codeword base part).
        b_correct = cross["b_correct"][sel]
        b_valid = cross["b_valid"][sel]
        b_base = cross["b_codeword"][sel][:, :N_BASE]
        trig_e = triggered[e]
        cross_fb_correct = np.where(triggered, b_correct & b_valid, ~cross["a_error"][sel])
        disagree = np.flatnonzero(triggered & (fb_correct != cross_fb_correct))

        # EC alone on the cross-test's exact IR signs (regenerated: same rng seed and draw order).
        rng = np.random.default_rng(int(snr * 1000) + 2)
        llr_b_all, _ = map_frames(ASCED_TAG, EC_TAG, llr, sent, ec.meta["candidate_rows"], rng)
        trig_idx = sel[triggered]
        ec_out, _, _ = ccl.decode_batch(ec.make_config(), llr_b_all[trig_idx], num_threads=args.num_threads,
                                        L_c=L_c)
        ec_same_as_cross = int(np.all(ec_out == cross["b_codeword"][trig_idx], axis=1).sum())
        # Same frames, fallback-style signs -> EC alone (should equal the fallback's output on valid frames).
        fb_on_trig = out[triggered]
        ec_out_valid = is_codeword(ec.H, ec_out)
        exact_sign_fail = int((~(ec_out_valid & np.all(ec_out[:, :N_BASE] == sent[trig_idx], axis=1))).sum())

        r = dict(
            snr=snr, replay_wall_seconds=wall, frames_replayed=int(len(sel)),
            aSCED_failures=int(ne), aSCED_failures_no_codeword_triggered=int(trig_e.sum()),
            aSCED_failures_valid_wrong=int((~trig_e).sum()),
            fallback_failures_on_aSCED_failures=int((~fb_correct[e]).sum()),
            expected_from_cross_test=int(sm["a_failures"]["n"] - sm["only_a_fails"]["a_no_codeword"]),
            fallback_fail_triggered_secondary_valid_wrong=int((~fb_correct[e] & triggered[e] & fb_valid[e]).sum()),
            fallback_fail_triggered_no_codeword=int((~fb_correct[e] & triggered[e] & ~fb_valid[e]).sum()),
            fallback_fail_not_triggered=int((~fb_correct[e] & ~triggered[e]).sum()),
            triggered_frames_disagreeing_with_cross_test=int(len(disagree)),
            disagreeing_frames=[dict(frame=int(sel[i]), fallback_correct=bool(fb_correct[i]),
                                     cross_test_correct=bool(cross_fb_correct[i])) for i in disagree],
            exact_cross_signs_ec_alone=dict(frames=int(len(trig_idx)), identical_to_cross_test=ec_same_as_cross,
                                            failures=exact_sign_fail),
            success_frames_replayed=int(len(idx_suc)),
            success_frames_triggered=int(triggered[s].sum()),
            success_frames_output_equal_aSCED=int(np.all(out[s] == dec_a[sel][s], axis=1).sum()),
            non_triggered_output_mismatch=nt_mismatch,
            converged_flag_equals_valid=bool(np.array_equal(conv, fb_valid)),
        )
        report.append(r)
        if args.quiet:
            print(f"[{snr:g} dB] sign_seed={args.sign_seed} fixed_positive={args.fixed_positive}: fallback fails "
                  f"{r['fallback_failures_on_aSCED_failures']} / {ne} (cross-test {r['expected_from_cross_test']}); "
                  f"{len(disagree)} triggered frames disagree; success frames equal aSCED "
                  f"{r['success_frames_output_equal_aSCED']}/{len(idx_suc)}")
            continue
        print(json.dumps({kk: v for kk, v in r.items() if kk != "disagreeing_frames"}, indent=1))
        if len(disagree):
            print("  disagreeing frames:", r["disagreeing_frames"])
        del fb_on_trig
    if args.out:
        json.dump(report, open(args.out, "w"), indent=2)


if __name__ == "__main__":
    main()
