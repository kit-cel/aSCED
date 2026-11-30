# pylint: disable=invalid-name
"""Merges the result.json files of sweeps/fallback_task_runner.py (one per
manifest row / shard) into one point per (row_type, snr) and writes
sweeps/plot_data/fallback_results.json:

  points["<row_type>@<snr>"] = {row_type, snr, shards, errors, trials, fer,
      fer_lo/fer_hi (95% Wilson), cpu_seconds (= sum wall*threads),
      cpu_ms_per_frame (= sum(wall*threads)/sum(trials) * 1e3), max_shard_wall_hours,
      frames_per_second_per_shard, hosts, below_200_fe flag,
      fallback: {triggered, triggered_fraction, valid, valid_fraction_of_triggered,
                 truncation_invalid, primary_cpu_seconds, secondary_cpu_seconds,
                 secondary_cpu_share, secondary_cpu_ms_per_triggered_frame}}
  ratios["<snr>"] = fallback vs asced48 (same run) FER and CPU-ms/frame ratios.

  .venv-ec/bin/python sweeps/fallback_collect.py [--results-subdir fallback]
"""
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MIN_FE = 200


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - h), min(1.0, c + h)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-root", default=str(REPO_ROOT / "RESULTS"))
    ap.add_argument("--results-subdir", default="fallback")
    ap.add_argument("--out", default=str(REPO_ROOT / "sweeps" / "plot_data" / "fallback_results.json"))
    args = ap.parse_args()

    groups = defaultdict(list)
    for rj in sorted((Path(args.results_root) / args.results_subdir).glob("*/result.json")):
        r = json.load(open(rj))
        r["_dir"] = rj.parent.name
        groups[(r["row_type"], float(r["snr"]))].append(r)
    if not groups:
        raise SystemExit(f"no result.json under {Path(args.results_root) / args.results_subdir}")

    points = {}
    for (rt, snr), rs in sorted(groups.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        shards = sorted(int(r["shard"]) for r in rs)
        num_shards = int(rs[0]["num_shards"])
        errors = sum(int(r["errors"]) for r in rs)
        trials = sum(int(r["trials"]) for r in rs)
        cpu = sum(float(r["wall_seconds"]) * int(r["num_threads"]) for r in rs)
        lo, hi = wilson(errors, trials)
        p = dict(row_type=rt, snr=snr, shards=len(rs), num_shards_expected=num_shards,
                 missing_shards=sorted(set(range(num_shards)) - set(shards)), errors=errors, trials=trials,
                 fer=errors / trials, fer_lo=lo, fer_hi=hi, cpu_seconds=cpu, cpu_ms_per_frame=1e3 * cpu / trials,
                 max_shard_wall_hours=max(float(r["wall_seconds"]) for r in rs) / 3600,
                 frames_per_second_per_shard=[float(r["frames_per_second"]) for r in rs],
                 hosts=sorted({r.get("hostname") for r in rs}), below_200_fe=errors < MIN_FE,
                 dirs=[r["_dir"] for r in rs])
        if rt == "fallback":
            fbs = [r["fallback"] for r in rs]
            trig = sum(f["fallback_triggered"] for f in fbs)
            valid = sum(f["fallback_valid"] for f in fbs)
            t_p = sum(f["primary_cpu_seconds"] for f in fbs)
            t_s = sum(f["secondary_cpu_seconds"] for f in fbs)
            p["fallback"] = dict(
                frames=sum(f["frames"] for f in fbs), triggered=trig, triggered_fraction=trig / trials,
                valid=valid, valid_fraction_of_triggered=valid / trig if trig else None,
                truncation_invalid=sum(f["truncation_invalid"] for f in fbs),
                primary_cpu_seconds=t_p, secondary_cpu_seconds=t_s,
                secondary_cpu_share=t_s / (t_p + t_s) if (t_p + t_s) else None,
                secondary_cpu_ms_per_triggered_frame=1e3 * t_s / trig if trig else None)
            if p["fallback"]["frames"] != trials:
                print(f"WARNING {rt}@{snr:g}: fallback frames {p['fallback']['frames']} != trials {trials}")
        flag = "  ** <200 FE **" if p["below_200_fe"] else ""
        miss = f"  ** missing shards {p['missing_shards']} **" if p["missing_shards"] else ""
        extra = ""
        if rt == "fallback":
            f = p["fallback"]
            extra = (f"; triggered {f['triggered_fraction']:.3g}, valid {f['valid']}/{f['triggered']}, "
                     f"secondary CPU share {f['secondary_cpu_share'] or 0:.3g}")
        print(f"{rt:9s} {snr:4.1f} dB: FER {p['fer']:.3e} [{lo:.2e}, {hi:.2e}] ({errors}/{trials}, "
              f"{len(rs)} shard(s)), {p['cpu_ms_per_frame']:.3f} CPU-ms/frame, max shard "
              f"{p['max_shard_wall_hours']:.2f} h{extra}{flag}{miss}")
        points[f"{rt}@{snr:g}"] = p

    ratios = {}
    for snr in sorted({p["snr"] for p in points.values()}):
        fb, ref = points.get(f"fallback@{snr:g}"), points.get(f"asced48@{snr:g}")
        if fb and ref:
            ratios[f"{snr:g}"] = dict(fer_ratio=fb["fer"] / ref["fer"],
                                      cpu_ms_per_frame_ratio=fb["cpu_ms_per_frame"] / ref["cpu_ms_per_frame"],
                                      note="same-sweep asced48 reference; CPU comparable only on the same node "
                                           "class (see hosts)")
    out = dict(source=f"RESULTS/{args.results_subdir}", min_fe=MIN_FE, points=points, ratios=ratios)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w") as f:
        json.dump(out, f, indent=2)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
