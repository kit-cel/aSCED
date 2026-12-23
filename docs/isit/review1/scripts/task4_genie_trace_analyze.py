"""TASK4 (review1): classify the per-frame oracle trace of the local genie re-run (task4_genie_trace_run.py).

  .venv-isit/bin/python docs/isit/review1/scripts/task4_genie_trace_analyze.py <task_dir with result.json + oracle_trace.json>
"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from task4_fig1b_check import stop_cause  # noqa: E402

d = Path(sys.argv[1])
r = json.load(open(d / "result.json"))
recs = next(iter(json.load(open(d / "oracle_trace.json")).values()))
o = r["oracle"]
assert len(recs) == r["errors"], (len(recs), r["errors"])
print(f"FE {r['errors']} / {r['trials']} frames, FER {r['fer']:.4g}, wall {r['wall_seconds']:.0f} s x {r['num_threads']} thr "
      f"({r['wall_seconds'] * r['num_threads'] / r['trials'] * 1e3:.2f} core-ms/frame); latency {r.get('latency_dist', {}).get('max')} max, "
      f"at budget {r.get('latency_dist', {}).get('frames_at_budget')}")
print("lib outcome_counts", o["outcome_counts"], "subcauses", o["survived_not_found_subcause_counts"])
c, stop, fw, ml_alive, outcw = Counter(), Counter(), Counter(), Counter(), Counter()
for x in recs:
    assert x["iterations_used"] == 5 * (x["num_rounds"] + 1)
    key = x["outcome"] + ("/" + x["subcause"] if x["outcome"] == "SURVIVED_NOT_FOUND" else "")
    c[key] += 1
    outcw[(key, x["output_is_codeword"])] += 1
    if x["outcome"] == "SURVIVED_NOT_FOUND" and x["subcause"] == "alive_at_convergence_stop":
        stop[stop_cause(x)] += 1
    if x["outcome"] == "ML_ERROR" and x["loss_cause"] == "max_iter_or_termination":
        ml_alive[stop_cause(x)] += 1
    if x["outcome"] == "SURVIVED_NOT_FOUND" and x["subcause"] == "frozen_wrong":
        cf = [f for f in x["freezes"] if f["consistent"]]
        fw["consistent freeze is the trial's first freeze=" + str(cf[0]["round"] == min(f["round"] for f in x["freezes"]))] += 1
        fw["oracle later found by an inconsistent path=" + str(x["oracle_found"])] += 1
print("classes", dict(c))
print("output is a codeword, by class", dict(outcw))
print("SNF alive_at_convergence_stop by stop cause", dict(stop))
print("ML_ERROR with the consistent path alive at stop, by stop cause", dict(ml_alive))
print("SNF frozen_wrong", dict(fw))
json.dump(dict(fe=r["errors"], trials=r["trials"], fer=r["fer"], classes=dict(c), snf_alive_stop_cause=dict(stop),
               ml_alive_stop_cause=dict(ml_alive), snf_frozen_wrong=dict(fw),
               outcomes=o["outcome_counts"], subcauses=o["survived_not_found_subcause_counts"]),
          open(Path(__file__).resolve().parent / "task4_genie_trace_local.json", "w"), indent=1)
