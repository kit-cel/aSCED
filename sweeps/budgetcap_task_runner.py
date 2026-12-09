# pylint: disable=invalid-name
"""Runs ONE row of sweeps/peak64_manifest.csv or sweeps/budgetcap_manifest.csv (sweeps/generate_budgetcap_manifest.py):
the headline S1 beam exactly as sweeps/beamcap_task_runner.py (5G: prunescore/beamfpw path; CCSDS: ccsdsS1 path;
lib channel-code-lib2 feature/beam-cap @2961076, .venv-cap) plus one manifest column:
  max_iterations   T = per-trial latency budget of the beam (Beam_Search_Decoder: while iterations_used < T,
                   chunk = min(iters_per_round, T - iterations_used)); noir_task_runner.make_config hard-codes 1000,
                   set after it here (this wrapper is the innermost make_config for both the 5G and CCSDS paths).
result.json additionally: max_iterations, and "latency_dist" = the exact per-frame latency distribution from the
oracle round histograms (a frame with R round records has latency 5 (R + 1); checked against
average_beam_search_latency): max, p99, p99.9, number of frames with latency = T (budget reached) by class.
oracle_trace.json is deleted after the run.

  .venv-cap/bin/python sweeps/budgetcap_task_runner.py --manifest sweeps/budgetcap_manifest.csv \\
      --row 1 --results-subdir budget_cap --target-errors 300 --max-transmissions 10000000000
NOT `uv run`.
"""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beamcap_task_runner  # noqa: E402,F401  (installs the S1 / stop / cap options)
import ccsdsS1_task_runner as cs  # noqa: E402
import beamfpw_task_runner as fpw  # noqa: E402
import noir_task_runner as base  # noqa: E402

MAXIT = {"value": 1000, "applied": []}
_orig_make_config = base.make_config  # noir's verbatim config (max_iterations = 1000)


def make_config(*args, **kw):
    cfg = _orig_make_config(*args, **kw)
    cfg.max_iterations = int(MAXIT["value"])
    MAXIT["applied"].append(int(cfg.max_iterations))
    return cfg


base.make_config = make_config  # br.install() / beamscan.row_config wrap or use this one (no _beamrules_orig)


def latency_dist(out, iters=5):
    """Exact latency distribution from oracle round_reached (R records -> latency iters * (R + 1))."""
    o, t = out["oracle"], out["trials"]
    hist = {}
    for c in ("success", "error"):
        rr = o["round_reached"][c]
        for R in range(len(rr)):
            n = rr[R] - (rr[R + 1] if R + 1 < len(rr) else 0)
            if n:
                hist[iters * (R + 2)] = hist.get(iters * (R + 2), 0) + n
    n0 = t - o["round_reached"]["success"][0] - o["round_reached"]["error"][0] if o["round_reached"]["success"] else t
    hist[iters] = hist.get(iters, 0) + n0
    lat = sorted(hist)
    mean = sum(k * v for k, v in hist.items()) / t

    def pct(p):
        acc = 0
        for k in lat:
            acc += hist[k]
            if acc >= p * t:
                return k
        return lat[-1]

    T = out["max_iterations"]
    at_T = {c: (o["round_reached"][c][T // iters - 2] if len(o["round_reached"][c]) > T // iters - 2 else 0)
            for c in ("success", "error")}
    return dict(max=lat[-1], p99=pct(0.99), p999=pct(0.999), mean=mean, frames_at_budget=at_T,
                hist={str(k): hist[k] for k in lat})


def main():
    args = dict(zip(sys.argv[1::2], sys.argv[2::2]))
    if "--results-subdir" not in sys.argv:
        sys.argv += ["--results-subdir", "budget_cap"]
        args["--results-subdir"] = "budget_cap"
    with open(args["--manifest"]) as f:
        row = list(csv.DictReader(f))[int(args["--row"]) - 1]
    MAXIT["value"] = int(base.cell(row, "max_iterations") or 1000)
    print(f"  max_iterations T = {MAXIT['value']}", flush=True)
    if row["pcm"].startswith("CCSDS"):
        cs.main()
    else:
        fpw.main()
    assert MAXIT["applied"] and set(MAXIT["applied"]) == {MAXIT["value"]}, MAXIT
    root = Path(args.get("--results-root", str(base.RESULTS_ROOT))) / args["--results-subdir"]
    task_dir = next(root.glob(f"{int(args['--row']):04d}_*"))
    out = json.load(open(task_dir / "result.json"))
    out["max_iterations"] = MAXIT["value"]
    ld = latency_dist(out)
    assert abs(ld["mean"] - out["average_beam_search_latency"]) < 1e-6 * max(1.0, ld["mean"]), \
        (ld["mean"], out["average_beam_search_latency"])
    assert ld["max"] <= MAXIT["value"], f"max latency {ld['max']} > T {MAXIT['value']}"
    out["latency_dist"] = ld
    with open(task_dir / "result.json", "w") as f:
        json.dump(out, f, indent=2)
    print(f"  T={MAXIT['value']}: latency max={ld['max']} p99={ld['p99']} mean={ld['mean']:.3f} "
          f"frames at budget={ld['frames_at_budget']}", flush=True)
    for p in list(task_dir.glob("oracle_trace.json")) + list(task_dir.glob("*.npz")) + list(task_dir.glob("*.bin")):
        p.unlink()


if __name__ == "__main__":
    main()
