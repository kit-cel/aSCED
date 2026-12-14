# pylint: disable=invalid-name
"""Runs ONE row of sweeps/isit_abl_manifest.csv or sweeps/isit_ext_manifest.csv (sweeps/generate_isit_manifests.py):
the ISIT leave-one-out ablation (Table I) and the low-SNR / CCSDS / "Ye et al. as-is" extension of the headline beam.

Exactly sweeps/budgetcap_task_runner.py (5G: prunescore/beamfpw path; CCSDS: ccsdsS1 path; per-trial latency budget
T = max_iterations column; result.json latency_dist; oracle prune_stats incl. the scored-candidate counters) with
lib channel-code-lib2 feature/isit-ablation (off feature/beam-cap @2961076; venv .venv-isit), plus these columns:
  seed        Simulation_Env.seed (!= 0: thread t of the run draws its frames from mt19937(seed_seq{seed, t}),
              so two rows with the same seed and the same num_threads see identical per-thread frame streams =
              paired noise up to the shorter run). Applied on both the 5G and the CCSDS path.
  clamp_llr   prior magnitude of a split clamp (blank = 30, the headline; 1e6 = Ye et al.'s masking)
  split_policy additionally accepts "min_abs_sum_llr" (Ye et al. branching rule; lib feature/isit-ablation)
  prune_timing "split_time" now also works with prune_score (lib feature/isit-ablation: features on the
              post-split, pre-run state, as the beam-cap pre-run prune)
result.json additionally: seed, clamp_llr, lib, variant, group.

  .venv-isit/bin/python sweeps/isit_task_runner.py --manifest sweeps/isit_abl_manifest.csv \\
      --row 1 --results-subdir isit_ablation/raw --target-errors 300 --max-transmissions 10000000000
NOT `uv run`.
"""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import budgetcap_task_runner as bct  # noqa: E402  (installs S1 / stop / cap / max_iterations options)
import beamrules_task_runner as br  # noqa: E402
import noir_task_runner as base  # noqa: E402

LIB = "channel-code-lib2 feature/isit-ablation (off feature/beam-cap @2961076), .venv-isit"
br.SPLIT_POLICIES = tuple(br.SPLIT_POLICIES) + ("min_abs_sum_llr",)
OPT = {"seed": 0, "clamp_llr": 30.0, "applied_clamp": [], "sims": []}

_inner_make_config = base.make_config  # = budgetcap's wrapper (sets max_iterations T)


def make_config(*args, **kw):
    cfg = _inner_make_config(*args, **kw)
    cfg.clamp_llr = float(OPT["clamp_llr"])
    OPT["applied_clamp"].append(float(cfg.clamp_llr))
    return cfg


base.make_config = make_config  # br.install() wraps the current base.make_config (no _beamrules_orig here)

_SimEnv = base.ccl.Simulation_Env


def seeded_sim_env(*args, **kw):
    sim = _SimEnv(*args, **kw)
    if OPT["seed"]:
        sim.seed = int(OPT["seed"])
    OPT["sims"].append(sim)
    return sim


base.ccl.Simulation_Env = seeded_sim_env  # noir.run (5G) and beamscan.run_ccsds (CCSDS) both call ccl.Simulation_Env


def main():
    args = dict(zip(sys.argv[1::2], sys.argv[2::2]))
    with open(args["--manifest"]) as f:
        row = list(csv.DictReader(f))[int(args["--row"]) - 1]
    OPT["seed"] = int(base.cell(row, "seed") or 0)
    OPT["clamp_llr"] = float(base.cell(row, "clamp_llr") or 30.0)
    assert OPT["seed"] != 0, "every ISIT row has an explicit seed"
    print(f"  variant {row.get('variant')} group {row.get('group')} seed {OPT['seed']} clamp_llr {OPT['clamp_llr']}",
          flush=True)
    bct.main()
    assert OPT["applied_clamp"] and set(OPT["applied_clamp"]) == {OPT["clamp_llr"]}, OPT
    root = Path(args.get("--results-root", str(base.RESULTS_ROOT))) / args["--results-subdir"]
    task_dir = next(root.glob(f"{int(args['--row']):04d}_*"))
    out = json.load(open(task_dir / "result.json"))
    sim_seeds = sorted({int(s.seed) for s in OPT["sims"]})
    assert sim_seeds == [OPT["seed"]], (sim_seeds, OPT["seed"])
    out.update(seed=OPT["seed"], clamp_llr=OPT["clamp_llr"], lib=LIB, variant=row.get("variant"),
               group=row.get("group"), sim_seed=sim_seeds[0])
    o = out["oracle"]
    if o.get("split_policy") and o["split_policy"] != (base.cell(row, "split_policy") or "min_abs_llr"):
        raise SystemExit(f"split_policy mismatch: lib {o['split_policy']} vs row {row['split_policy']}")
    if o.get("prune_timing") and o["prune_timing"] != (base.cell(row, "prune_timing") or "split_time"):
        raise SystemExit(f"prune_timing mismatch: lib {o['prune_timing']} vs row {row['prune_timing']}")
    with open(task_dir / "result.json", "w") as f:
        json.dump(out, f, indent=2)
    ps = o["prune_stats"]
    tot = lambda d: d["success"] + d["error"]  # noqa: E731
    print(f"  oracle outcomes {o['outcome_counts']}; prune loss first {ps['prune_loss_first_stage']} "
          f"scored/frame {(tot(ps['scored_candidates_post_sum']) + tot(ps['scored_candidates_pre_sum'])) / out['trials']:.4g} "
          f"peak {ps['peak_active_paths_max']}", flush=True)


if __name__ == "__main__":
    main()
