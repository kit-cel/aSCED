# pylint: disable=invalid-name
"""TODO 6 replay test: explore-then-complete keeps exploring after a CONVERGED
initial BP (lib feature/ec-keep-exploring: Beam_Search_config.
ec_explore_after_initial = never | always | gated, ec_initial_gate =
discrepancy | norm_discrepancy | iterations, ec_initial_gate_threshold,
ec_explore_start = converged | channel).

Replays EC's OWN stored frames (RESULTS/cross_test/collect/, ec_R6_c16 dumps:
every failure of the old R6c16 config + the uniformly sampled successes) with
the best EC (cross_decoders.EC_PARAMS + fallback_task_runner.EC_OVERRIDE:
settle 10, geometric 2 x 1.5) and a list of variants. The transmitted codeword
is passed as oracle (oracle_trace on, decisions unaffected), so the reference
("never") run labels every INITIAL_BP_WRONG frame.

Per (SNR, variant) it reports: failures on the stored failures, frames fixed
vs. the "never" reference (all / INITIAL_BP_WRONG under never), NEW failures
(ok under never, wrong now) on the stored successes, the fraction of success
frames that explored after a converged initial BP, and the average effort per
frame on the success sample (representative of typical frames) and its
multiplier vs. "never".

Variant names: never | always | always_ch | g<stat>_<thr>[_ch] with stat in
{d (discrepancy), n (norm_discrepancy), i (iterations)}, e.g. gn_4.5, gi_10,
gd_20_ch. Without _ch exploration starts from the converged root
(ec_explore_start=converged), with _ch from the channel LLRs (=lib default).
  .venv-ke/bin/python sweeps/ec_keepexp_replay.py --variants never,always,gn_4 \\
      --out RESULTS/ec_keepexp_replay/run1
Needs .venv-ke (lib feature/ec-keep-exploring), NOT `uv run`.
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
from cross_decoders import EC_TAG, build_ec_spec, is_codeword  # noqa: E402
from cross_decode import ORACLE_NAMES, load_points  # noqa: E402

BEST_EC = {"ec_settle_iters": 10, "ec_decim_schedule": "geometric", "ec_decim_first_step": 2,
           "ec_decim_growth": 1.5}
GATE_STATS = {"d": "discrepancy", "n": "norm_discrepancy", "i": "iterations"}
INITIAL_BP_WRONG = ORACLE_NAMES.index("INITIAL_BP_WRONG")


def variant_override(name):
    """Variant name -> ec_* override (on top of BEST_EC)."""
    ch = name.endswith("_ch")
    base = name[:-3] if ch else name
    o = {"ec_explore_start": "channel" if ch else "converged"}  # explicit: the lib default is "channel"
    if base == "never":
        assert not ch
        return {"ec_explore_after_initial": "never"}
    if base == "always":
        return dict(o, ec_explore_after_initial="always")
    if base[0] == "g" and base[1] in GATE_STATS and "_" in base:
        thr = float(base.split("_", 1)[1])
        return dict(o, ec_explore_after_initial="gated", ec_initial_gate=GATE_STATS[base[1]],
                    ec_initial_gate_threshold=thr)
    raise ValueError(f"bad variant {name!r}")


def decode(name, llr, sent, L_c, num_threads):
    spec = build_ec_spec(oracle_trace=True, ec_override=dict(BEST_EC, **variant_override(name)))
    t0 = time.time()
    out, conv, oracle, info = ccl.decode_batch(spec.make_config(), llr, num_threads=num_threads, L_c=L_c,
                                               oracle_codewords=sent, return_info=True)
    wall = time.time() - t0
    ok = np.all(out == sent, axis=1) & is_codeword(spec.H, out)
    return dict(ok=ok, oracle=oracle, wall=wall, **{k: np.asarray(v) for k, v in info.items()})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", default="never,always")
    ap.add_argument("--snrs", default="4.0,4.5")
    ap.add_argument("--num-threads", type=int, default=16)
    ap.add_argument("--max-success", type=int, default=0, help="0 = all stored success frames")
    ap.add_argument("--out", required=True, help="path prefix for .json / .npz")
    args = ap.parse_args()
    variants = [v for v in args.variants.split(",") if v]
    if variants[0] != "never":
        variants = ["never"] + [v for v in variants if v != "never"]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    points = load_points(REPO_ROOT / "RESULTS")
    store, summary = {}, {}
    for snr in [float(s) for s in args.snrs.split(",")]:
        pt = points[(EC_TAG, snr)]
        a = pt["arrays"]
        L_c = pt["headers"][0]["L_c"]
        err = a["is_error"].astype(bool)
        llr, sent = a["llr"], a["codeword_sent"]
        if args.max_success:
            keep = np.r_[np.flatnonzero(err), np.flatnonzero(~err)[:args.max_success]]
            llr, sent, err = llr[keep], sent[keep], err[keep]
        suc = ~err
        ref = None
        for name in variants:
            r = decode(name, llr, sent, L_c, args.num_threads)
            for k in ("ok", "oracle", "effort", "latency", "ec_initial_converged", "ec_explored_after_initial",
                      "ec_num_candidates", "ec_resolved_stage", "ec_gate_stats"):
                store[f"{snr:g}|{name}|{k}"] = r[k]
            if name == "never":
                ref = r
                ibw = r["oracle"] == INITIAL_BP_WRONG
                store[f"{snr:g}|stored_error"] = err
            fail = ~r["ok"]
            ref_fail = ~ref["ok"]
            eff_s = r["effort"][suc].mean()
            s = dict(snr=snr, variant=name, override=variant_override(name), wall=r["wall"],
                     stored_failures=int(err.sum()), stored_successes=int(suc.sum()),
                     fail_on_stored_failures=int((fail & err).sum()),
                     fail_on_stored_successes=int((fail & suc).sum()),
                     never_failures=int(ref_fail.sum()),
                     never_initial_bp_wrong=int(ibw.sum()),
                     fixed_vs_never=int((ref_fail & ~fail).sum()),
                     fixed_initial_bp_wrong=int((ibw & ~fail).sum()),
                     new_failures_vs_never=int((~ref_fail & fail).sum()),
                     new_failures_on_successes=int((~ref_fail & fail & suc).sum()),
                     explored_on_successes=float(r["ec_explored_after_initial"][suc].clip(0).mean()),
                     explored_on_initial_bp_wrong=int(r["ec_explored_after_initial"][ibw].clip(0).sum()),
                     avg_effort_successes=float(eff_s),
                     effort_multiplier=float(eff_s / ref["effort"][suc].mean()),
                     avg_latency_successes=float(r["latency"][suc].mean()),
                     avg_effort_failures=float(r["effort"][err].mean()),
                     outcome_counts_failures={ORACLE_NAMES[o]: int((r["oracle"][err] == o).sum())
                                              for o in np.unique(r["oracle"][err]) if o >= 0})
            summary[f"{snr:g}/{name}"] = s
            print(f"[{snr:g} dB] {name:>14s}: fail {s['fail_on_stored_failures']:3d}/{s['stored_failures']} "
                  f"stored-fail (never {s['never_failures']}; fixed {s['fixed_vs_never']}, "
                  f"IBW fixed {s['fixed_initial_bp_wrong']}/{s['never_initial_bp_wrong']}, "
                  f"IBW explored {s['explored_on_initial_bp_wrong']}), new fails {s['new_failures_vs_never']} "
                  f"(on successes {s['new_failures_on_successes']}), explored {100 * s['explored_on_successes']:.2f}% "
                  f"of successes, effort {s['avg_effort_successes']:.1f} (x{s['effort_multiplier']:.2f}) "
                  f"{s['wall']:.0f}s", flush=True)
            np.savez_compressed(str(out) + ".npz", **store)
            with open(str(out) + ".json", "w") as f:
                json.dump(dict(best_ec=BEST_EC, runs=summary), f, indent=1)


if __name__ == "__main__":
    main()
