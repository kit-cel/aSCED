# pylint: disable=invalid-name
"""TODO 7 replay test: IR-VN prior reinforcement in explore-then-complete
(lib feature/ir-prior-reinforcement: Beam_Search_config.ir_prior_llr_fix /
ir_prior_erase_iters / ir_prior_reapply).

The 22 punctured IR VNs of H_ext (columns 154..175) normally keep a
+-NEAR_ZERO prior of random sign. With the feature, EC's root path keeps them
erased (+-NEAR_ZERO, unchanged) for t_erase BP iterations, then sets each
prior to sign(LLR_total) * LLR_fix (t_erase = 0: before the first iteration,
sign of the first check-node message) and continues the initial run.

Modes (stored frames of RESULTS/cross_test/collect/, nothing is simulated):

  fallback  every stored aSCED-48 failure frame (4.0 dB: 383, 4.5 dB: 353)
            through the Fallback decoder (aSCED-48 -> EC, best EC config
            fallback_task_runner.EC_OVERRIDE + the variant), for several
            punctured_sign_seed values (the per-frame hashed coin flips of the
            erased IR priors). Counts fallback failures (output != sent).
  ec        EC alone on EC's OWN stored frames (ec_R6_c16 dumps: failures +
            the uniformly sampled successes). "stored" = the IR LLRs exactly
            as dumped (Simulation_Env's random signs); seed s >= 0 = IR signs
            redrawn with numpy. Counts failures among the stored failures and
            NEW failures among the stored successes.

Variants: "base" (feature off, random signs) and "t{t}_f{fix}[_re]".
Per-frame correctness is saved to <out>.npz, a summary to <out>.json.
Needs .venv-ir (lib feature/ir-prior-reinforcement), NOT `uv run`.

  .venv-ir/bin/python sweeps/ir_prior_replay.py fallback --seeds 0-9 --grid base \\
      --out RESULTS/ir_prior_replay/fallback_base
  .venv-ir/bin/python sweeps/ir_prior_replay.py fallback --seeds 0-4 \\
      --grid 't0,1,2,5:f0.25,0.5,1,2,4' --out RESULTS/ir_prior_replay/fallback_grid
  .venv-ir/bin/python sweeps/ir_prior_replay.py ec --seeds stored,0,1 --grid base,t2_f1 \\
      --out RESULTS/ir_prior_replay/ec
"""
import argparse
import itertools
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
from cross_decoders import (ASCED_TAG, EC_TAG, NEAR_ZERO, build_asced_spec, build_ec_spec,  # noqa: E402
                            is_codeword)
from cross_decode import load_points  # noqa: E402
from fallback_task_runner import EC_OVERRIDE  # noqa: E402

IR_COLS = np.arange(154, 176)


def parse_grid(spec):
    """'base;t2_f1;t0,1:f0.5,1' -> variant names. 'tA,B:fX,Y[_re]' expands to the product; ';' separates."""
    names = []
    for part in spec.split(";"):
        part = part.strip()
        if ":" in part:
            ts, fs = part.split(":")
            reapply = fs.endswith("_re")
            fs = fs[:-3] if reapply else fs
            for t, f in itertools.product(ts.lstrip("t").split(","), fs.lstrip("f").split(",")):
                names.append(f"t{int(t)}_f{float(f):g}" + ("_re" if reapply else ""))
        else:
            names += [p for p in part.split(",") if p]
    return names


def variant_override(name):
    if name == "base":
        return {}
    re_ = name.endswith("_re")
    t, f = name[:-3 if re_ else None].split("_")
    return dict(ir_prior_erase_iters=int(t[1:]), ir_prior_llr_fix=float(f[1:]), ir_prior_reapply=re_)


def parse_seeds(spec):
    out = []
    for p in spec.split(","):
        if p == "stored":
            out.append("stored")
        elif "-" in p:
            a, b = p.split("-")
            out += list(range(int(a), int(b) + 1))
        else:
            out.append(int(p))
    return out


def ec_spec(name):
    return build_ec_spec(oracle_trace=False, ec_override=dict(EC_OVERRIDE, **variant_override(name)))


def run_fallback(args, variants, seeds, snrs, store, summary):
    points = load_points(REPO_ROOT / "RESULTS")
    asced = build_asced_spec()
    for snr in snrs:
        pt = points[(ASCED_TAG, snr)]
        a = pt["arrays"]
        L_c = pt["headers"][0]["L_c"]
        err = a["is_error"].astype(bool)
        llr, sent = a["llr"][err], a["codeword_sent"][err]
        trig = ~is_codeword(asced.H, a["codeword_decoded"][err])
        for name in variants:
            ec = ec_spec(name)
            for seed in seeds:
                cfg = ccl.Fallback_config(asced.H, asced.make_config(), ec.H, ec.make_config())
                cfg.punctured_sign_seed = int(seed)
                t0 = time.time()
                out, _, _ = ccl.decode_batch(cfg, llr, num_threads=args.num_threads, L_c=L_c)
                wall = time.time() - t0
                ok = np.all(out == sent, axis=1)
                key = f"fallback/{snr:g}/{name}/{seed}"
                store[key] = ok
                summary[key] = dict(mode="fallback", snr=snr, variant=name, seed=seed, frames=int(len(ok)),
                                    triggered=int(trig.sum()), failures=int((~ok).sum()),
                                    failures_triggered=int((~ok & trig).sum()), wall=wall)
                print(f"[fallback {snr:g} dB] {name:>12s} seed {seed}: {int((~ok).sum())} / {len(ok)} fail "
                      f"({int((~ok & trig).sum())} of {int(trig.sum())} triggered) {wall:.0f}s", flush=True)
                save(args.out, store, summary)


def run_ec(args, variants, seeds, snrs, store, summary):
    points = load_points(REPO_ROOT / "RESULTS")
    for snr in snrs:
        pt = points[(EC_TAG, snr)]
        a = pt["arrays"]
        L_c = pt["headers"][0]["L_c"]
        err = a["is_error"].astype(bool)
        llr0, sent = a["llr"], a["codeword_sent"]
        assert np.all(np.abs(llr0[:, IR_COLS]) == NEAR_ZERO)
        if args.max_success:
            keep = np.r_[np.flatnonzero(err), np.flatnonzero(~err)[:args.max_success]]
            llr0, sent, err = llr0[keep], sent[keep], err[keep]
        for seed in seeds:
            llr = llr0.copy()
            if seed != "stored":
                rng = np.random.default_rng(int(seed) + 7919 * int(round(snr * 10)))
                llr[:, IR_COLS] = np.where(rng.integers(0, 2, size=(len(llr), len(IR_COLS))) == 1,
                                           -NEAR_ZERO, NEAR_ZERO)
            for name in variants:
                ec = ec_spec(name)
                t0 = time.time()
                out, _, _ = ccl.decode_batch(ec.make_config(), llr, num_threads=args.num_threads, L_c=L_c)
                wall = time.time() - t0
                ok = np.all(out == sent, axis=1) & is_codeword(ec.H, out)
                key = f"ec/{snr:g}/{name}/{seed}"
                store[key] = ok
                summary[key] = dict(mode="ec", snr=snr, variant=name, seed=seed,
                                    stored_failures=int(err.sum()), stored_successes=int((~err).sum()),
                                    fail_on_stored_failures=int((~ok & err).sum()),
                                    fail_on_stored_successes=int((~ok & ~err).sum()), wall=wall)
                print(f"[ec {snr:g} dB] {name:>12s} signs {seed}: fails {int((~ok & err).sum())}/{int(err.sum())} "
                      f"stored failures, {int((~ok & ~err).sum())}/{int((~err).sum())} stored successes "
                      f"{wall:.0f}s", flush=True)
                save(args.out, store, summary)


def save(out, store, summary):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(str(out) + ".npz", **{k.replace("/", "|"): v for k, v in store.items()})
    with open(str(out) + ".json", "w") as f:
        json.dump(dict(ec_override=EC_OVERRIDE, runs=summary), f, indent=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("fallback", "ec"))
    ap.add_argument("--grid", default="base")
    ap.add_argument("--seeds", default="0")
    ap.add_argument("--snrs", default="4.0,4.5")
    ap.add_argument("--num-threads", type=int, default=16)
    ap.add_argument("--max-success", type=int, default=0, help="ec mode: 0 = all stored success frames")
    ap.add_argument("--out", required=True, help="path prefix for .json / .npz")
    args = ap.parse_args()
    variants = parse_grid(args.grid)
    seeds = parse_seeds(args.seeds)
    snrs = [float(s) for s in args.snrs.split(",")]
    print(f"variants {variants}\nseeds {seeds}", flush=True)
    store, summary = {}, {}
    (run_fallback if args.mode == "fallback" else run_ec)(args, variants, seeds, snrs, store, summary)


if __name__ == "__main__":
    main()
