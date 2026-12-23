"""TASK4 (review1): verify the Fig. 1(b) error decomposition (5G (132,66), 3.0 dB, B = 256).

Read-only. Uses
  * the same-noise ablation rows (aggregate counters only, oracle_trace.json was deleted by the runner):
    RESULTS/isit_ablation/raw/{0001,0005..0009,0023}_*_snr3/result.json
  * existing runs of the same decoder WITH per-frame oracle traces (independent noise, T = 1000):
    RESULTS/prune_scores/0005 (S1, W0 128 = B 256), RESULTS/beam_fpw/0005 (#unsat, B 256),
    RESULTS/prune_qbeam/0005 (qbeam, B 256), RESULTS/prune_scores/0029 (genie at every prune, W0 64 = B 128),
    RESULTS/prune_scores/0025 (genie at the first prune only, B 256).

Lib semantics (channel-code-lib2 feature/isit-ablation @38c9c66; Beam_Search dir identical in worktree
isit-ablation @06e3651): see docs/isit/review1/TASK4_fig1b_verification.md.

  .venv-isit/bin/python docs/isit/review1/scripts/task4_fig1b_check.py   [--root <beam_search worktree>]
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(sys.argv[sys.argv.index("--root") + 1]) if "--root" in sys.argv else Path(__file__).resolve().parents[4]
R = ROOT / "RESULTS"
K_EXTRA = 5  # stop_extra_rounds

ABL = [("#unsat", "0005"), ("LLR", "0007"), ("SCL PM", "0008"), ("qbeam", "0006"), ("Bethe", "0009"),
       ("S1", "0001"), ("genie", "0023")]
TRACES = [("S1 B256 [PS 0005]", "prune_scores/0005_*_snr3", 128),
          ("#unsat B256 [FPW 0005]", "beam_fpw/0005_*_snr3", 128),
          ("qbeam B256 [QB 0005]", "prune_qbeam/0005_*_snr3", 128),
          ("genie-all B128 [PS 0029]", "prune_scores/0029_*_snr3", 64),
          ("genie-first B256 [PS 0025]", "prune_scores/0025_*_snr3", 128)]


def one(pattern):
    m = sorted(R.glob(pattern))
    assert len(m) == 1, (pattern, m)
    return m[0]


def ablation():
    print("== A. same-noise ablation, 3.0 dB, aggregate counters ==")
    hdr = ("bar", "FE", "trials", "ML", "SNF", "alive", "frzW", "maxit", "oth", "FNS", "PRUNED", "L_prune",
           "F1", "M_p", "first_lo", "first_hi", "plot_first", "later_lo", "later_hi", "plot_later",
           "lat_max", "at_T_err", "SNF/FE", "alive/FE", "frzW/FE")
    print(" | ".join(hdr))
    out = {}
    for lab, row in ABL:
        d = one(f"isit_ablation/raw/{row}_*_snr3")
        r = json.load(open(d / "result.json"))
        o = r["oracle"]
        oc, sc = o["outcome_counts"], o["survived_not_found_subcause_counts"]
        lc = o["loss_cause_counts"]["error"]
        fe, P = r["errors"], oc["PRUNED"]
        L, F1 = lc["prune"], o["prune_stats"]["prune_loss_first_stage"]["error"]
        Mp = L - P  # error frames with a prune loss that are NOT PRUNED (= ML_ERROR; FNS is 0 everywhere)
        assert oc["FOUND_NOT_SELECTED"] == 0 and Mp >= 0
        assert oc["ML_ERROR"] + oc["SURVIVED_NOT_FOUND"] + P == fe
        assert sum(sc.values()) == oc["SURVIVED_NOT_FOUND"]
        f_lo, f_hi = max(0, F1 - Mp), min(F1, P)
        share = F1 / L if L else 0.0
        ld = r.get("latency_dist", {})
        rec = dict(fe=fe, trials=r["trials"], ml=oc["ML_ERROR"], snf=oc["SURVIVED_NOT_FOUND"],
                   alive=sc["alive_at_convergence_stop"], frozen_wrong=sc["frozen_wrong"], max_iter=sc["max_iter"],
                   other=sc["other"], pruned=P, loss_prune=L, first_stage=F1, ml_with_prune_loss=Mp,
                   first_bounds=[f_lo, f_hi], later_bounds=[P - f_hi, P - f_lo],
                   plotted_first=P * share, plotted_later=P * (1 - share),
                   loss_cause_error=lc, lat_max=ld.get("max"), at_budget=ld.get("frames_at_budget"),
                   fer=r["fer"], wall_s=r["wall_seconds"], threads=r["num_threads"])
        out[lab] = rec
        print(" | ".join(str(x) for x in (
            lab, fe, r["trials"], oc["ML_ERROR"], oc["SURVIVED_NOT_FOUND"], sc["alive_at_convergence_stop"],
            sc["frozen_wrong"], sc["max_iter"], sc["other"], oc["FOUND_NOT_SELECTED"], P, L, F1, Mp, f_lo, f_hi,
            f"{P * share:.1f}", P - f_hi, P - f_lo, f"{P * (1 - share):.1f}", ld.get("max"),
            (ld.get("frames_at_budget") or {}).get("error"), f"{oc['SURVIVED_NOT_FOUND'] / fe:.3f}",
            f"{sc['alive_at_convergence_stop'] / fe:.3f}", f"{sc['frozen_wrong'] / fe:.3f}")))
        print(f"    loss_cause_counts.error = {lc}; wall {r['wall_seconds']:.0f} s x {r['num_threads']} thr "
              f"= {r['wall_seconds'] * r['num_threads'] / 3600:.2f} core-h")
    return out


def stop_cause(rec):
    """Stop cause of a frame that ended by the convergence stop (lib l. 1524-1529).
    Round indexing: a freeze event carries oracle_round = (loop round - 1); the stop breaks before the split, so
    num_rounds = (final loop round - 1). The K-rule fires iff num_rounds >= first_freeze_index + K."""
    fz = rec["freezes"]
    if not fz:
        return "no_freeze"
    f0 = min(f["round"] for f in fz)
    nr = rec["num_rounds"]
    if len(fz) >= 64:
        return "maybe_64_distinct"
    if nr >= f0 + K_EXTRA:
        assert nr == f0 + K_EXTRA, (nr, f0)
        new_in_last = any(f["round"] == nr for f in fz)
        return "K5_rounds_after_1st_freeze(+new freeze in last round, accept possible)" if new_in_last \
            else "K5_rounds_after_1st_freeze"
    return "accept_D<=5Lc"  # stopped before first freeze + K and < 64 freezes: only accept_hit is left


def traces():
    print("\n== B. per-frame oracle traces (independent noise, same decoder, T 1000) ==")
    res = {}
    for lab, pat, w0 in TRACES:
        d = one(pat)
        r = json.load(open(d / "result.json"))
        recs = next(iter(json.load(open(d / "oracle_trace.json")).values()))
        assert len(recs) == r["errors"], (lab, len(recs), r["errors"])
        o = r["oracle"]
        c = Counter()
        snf_alive_stop, snf_fw, ml_loss, ml_alive_stop = Counter(), Counter(), Counter(), Counter()
        lat = []
        for x in recs:
            lat.append(x["iterations_used"])
            assert x["iterations_used"] == 5 * (x["num_rounds"] + 1), (x["iterations_used"], x["num_rounds"])
            out = x["outcome"]
            if out == "ML_ERROR":
                c["ML"] += 1
                ml_loss[x["loss_cause"]] += 1
                if x["loss_cause"] == "max_iter_or_termination":
                    ml_alive_stop[stop_cause(x)] += 1
            elif out == "PRUNED":
                nc = x["rounds"]["num_candidates"]
                first = next(i for i, v in enumerate(nc) if v > w0)
                c["pruned_first" if x["loss_round"] == first else "pruned_later"] += 1
            elif out == "SURVIVED_NOT_FOUND":
                c["SNF_" + x["subcause"]] += 1
                if x["subcause"] == "alive_at_convergence_stop":
                    snf_alive_stop[stop_cause(x)] += 1
                    assert x["cons_alive_at_end"] >= 1
                elif x["subcause"] == "frozen_wrong":
                    fz = [f for f in x["freezes"] if f["consistent"]]
                    assert fz and not any(f["to_oracle"] for f in x["freezes"])
                    snf_fw["cons_froze_wrong_at_round=" + str(fz[0]["round"])] += 1
                    snf_fw["is_also_first_freeze=" + str(fz[0]["round"] == min(f["round"] for f in x["freezes"]))] += 1
            else:
                c[out] += 1
        n1 = o["prune_stats"]["prune_loss_first_stage"]["error"]
        res[lab] = dict(fe=r["errors"], trials=r["trials"], fer=r["fer"], classes=dict(c),
                        snf_alive_stop_cause=dict(snf_alive_stop), ml_loss_cause=dict(ml_loss),
                        ml_alive_stop_cause=dict(ml_alive_stop), snf_frozen_wrong=dict(snf_fw),
                        max_err_latency=max(lat), err_frames_past_155=sum(v > 155 for v in lat),
                        lib_first_stage_error=n1, lib_loss_prune_error=o["loss_cause_counts"]["error"]["prune"],
                        lib_outcomes=o["outcome_counts"], lib_subcauses=o.get("survived_not_found_subcause_counts"),
                        wall_s=r["wall_seconds"], threads=r["num_threads"])
        print(f"-- {lab}: FE {r['errors']} / {r['trials']} frames (FER {r['fer']:.3g}); wall {r['wall_seconds']:.0f} s "
              f"x {r['num_threads']} thr = {r['wall_seconds'] * r['num_threads'] / 3600:.2f} core-h")
        print(f"   classes {dict(c)}")
        print(f"   ML frames by loss_cause {dict(ml_loss)}; ML with cons. alive at stop, by stop cause {dict(ml_alive_stop)}")
        print(f"   lib: prune losses among errors {res[lab]['lib_loss_prune_error']}, of which first stage {n1}")
        print(f"   SNF alive_at_convergence_stop by stop cause {dict(snf_alive_stop)}")
        print(f"   SNF frozen_wrong {dict(sorted(snf_fw.items()))}")
        print(f"   error-frame latency max {max(lat)}, past 155: {sum(v > 155 for v in lat)}")
    return res


if __name__ == "__main__":
    a = ablation()
    t = traces()
    out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else \
        Path(__file__).resolve().parent / "task4_fig1b_check.json"
    json.dump(dict(ablation=a, traces=t), open(out, "w"), indent=1)
    print("\nwrote", out)
