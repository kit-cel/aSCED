# pylint: disable=invalid-name
"""Runs ONE row of sweeps/isit_ec256_manifest.csv: explore-then-complete (EC) with max_unsat split and S1-pruned
exploration on CCSDS (256,128) ("#unsat + S1 + completion"; ISIT, job isit_ec256 -> RESULTS/isit_ec256/raw/).

= sweeps/ccsds_ec_task_runner.py (code loading, Simulation_Env, random codewords, result.json; NMSA = cn_update "msa"
with norm_factor 0.75, flooding, 5 it per exploration round, clamp 30, oracle_trace on) with the completion /
gate / retry settings of RESULTS/ccsds_combo row 0011 (ec_R8_sg_msa_gi8: settle 10, geometric decimation 2 x 1.5,
5 it per step, hard decimation, 32 initial it., gate "explore if the initial BP needed > 8 it.", channel start,
<= 2 retries) plus these columns, set on Beam_Search_config:
  split_policy       max_unsat (lib feature/isit-ablation; the ccsds_combo rows used min_abs_llr)
  ec_explore_rounds  10, ec_explore_width 128: every exploration round with > 128 paths keeps the 128 best after
                     its BP chunk (= beam after_chunk timing) -> <= 256 leaves enter completion ([ECPS] R10_W128_S1)
  prune_score linear, prune_score_weights "bethe_msg:1;pm_ch:2" (= S1), prune_score_stages all
  seed               Simulation_Env.seed (fresh)
Lib channel-code-lib2 feature/isit-ablation @38c9c66 (contains feature/ec-prune-score d19b0b0), venv .venv-isit.

  .venv-isit/bin/python sweeps/isit_ec256_run.py --manifest sweeps/isit_ec256_manifest.csv --row 1 \\
      --results-subdir isit_ec256/raw --target-errors 300 --max-transmissions 10000000000
NOT `uv run`.
"""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ccsds_ec_task_runner as cer  # noqa: E402

LIB = "channel-code-lib2 feature/isit-ablation @38c9c66 (.venv-isit)"
FEATS = ("unsat", "disc", "total_llr", "pm_tot", "pm_ch", "pm_ext", "ss_minabs", "soft_syn", "ss_v2c", "bethe",
         "bethe_msg", "unsat_pre", "unsat_min", "unsat_it1", "unsat_it2", "unsat_it3", "unsat_it4", "unsat_it5",
         "n_clamps", "n_clamp_agree", "n_clamp_punct", "min_abs", "mean_abs", "n_weak", "num_flips", "hash")
OPT = {"applied": [], "sims": []}


def parse_weights(s):
    w = [0.0] * len(FEATS)
    for item in filter(None, (s or "").split(";")):
        k, v = item.split(":")
        w[FEATS.index(k.strip())] = float(v)
    return w


_make_config = cer.make_config


def make_config(H, row):
    cfg, ec = _make_config(H, row)
    assert cfg.split_policy == row["split_policy"] == "max_unsat"
    cfg.ec_explore_width = int(row["ec_explore_width"])
    cfg.prune_score = row["prune_score"]
    cfg.prune_score_weights = parse_weights(row["prune_score_weights"])
    cfg.prune_score_stages = row["prune_score_stages"]
    assert cfg.cn_update_type == "msa" and abs(cfg.norm_factor - 0.75) < 1e-12
    ec.update(split_policy=cfg.split_policy, ec_explore_width=int(cfg.ec_explore_width), prune_score=cfg.prune_score,
              prune_score_weights=row["prune_score_weights"], prune_score_stages=cfg.prune_score_stages)
    OPT["applied"].append(dict(ec))
    return cfg, ec


cer.make_config = make_config
_SimEnv = cer.ccl.Simulation_Env


def seeded_sim_env(*a, **kw):
    sim = _SimEnv(*a, **kw)
    sim.seed = int(OPT["seed"])
    OPT["sims"].append(sim)
    return sim


cer.ccl.Simulation_Env = seeded_sim_env


def main():
    args = dict(zip(sys.argv[1::2], sys.argv[2::2]))
    row = list(csv.DictReader(open(args["--manifest"])))[int(args["--row"]) - 1]
    OPT["seed"] = int(row["seed"])
    assert OPT["seed"] != 0
    cer.main()
    assert len(OPT["applied"]) == 1 and [int(s.seed) for s in OPT["sims"]] == [OPT["seed"]]
    root = cer.REPO_ROOT / "RESULTS" / args["--results-subdir"]
    d = next(root.glob(f"{int(args['--row']):04d}_*_snr{float(row['snr']):g}"))
    out = json.load(open(d / "result.json"))
    ps = out.get("oracle", {}).get("prune_stats", {})
    sc = sum(ps.get("scored_candidates_post_sum", {}).values()) + sum(ps.get("scored_candidates_pre_sum", {}).values())
    eff = out["average_beam_search_effort"]
    out.update(seed=OPT["seed"], lib=LIB, applied_ec=OPT["applied"][0],
               scored_candidates_per_frame=sc / out["trials"] if ps else None,
               effort_incl_scoring=eff + sc / out["trials"] if ps else None,
               peak_active_paths_max=ps.get("peak_active_paths_max"),
               ec_config_recorded=out.get("explore_complete", {}).get("config"))
    json.dump(out, open(d / "result.json", "w"), indent=2)
    print(f"  seed {OPT['seed']} scored/frame {out['scored_candidates_per_frame']} effort incl. scoring "
          f"{out['effort_incl_scoring']} peak {out['peak_active_paths_max']}", flush=True)


if __name__ == "__main__":
    main()
