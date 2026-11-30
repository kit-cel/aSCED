"""Merges every RESULTS/phase3/*/result.json (one per manifest row) into
sweeps/plot_data/phase3_results.json, grouped by `group`/`tag` with pts
arrays in the same [snr, fer, errors, wall_seconds] shape the dashboard's
build_results_json.py already expects for `waterfall`-style curves, plus the
new effort/latency fields where present.

Usage: uv run python sweeps/collect_phase3_results.py
"""
import json
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PHASE3_DIR = REPO_ROOT / "RESULTS" / "phase3"
OUT = REPO_ROOT / "sweeps" / "plot_data" / "phase3_results.json"


def main():
    result_files = sorted(PHASE3_DIR.glob("*/result.json"))
    if not result_files:
        raise SystemExit(f"No result.json files found under {PHASE3_DIR}")

    by_tag = defaultdict(list)
    meta_by_tag = {}
    for path in result_files:
        with open(path) as f:
            r = json.load(f)
        by_tag[r["tag"]].append(r)
        meta_by_tag[r["tag"]] = {k: v for k, v in r.items()
                                  if k not in ("snr", "fer", "errors", "trials", "wall_seconds",
                                               "average_beam_search_effort", "average_beam_search_latency",
                                               "average_ensemble_effort", "average_ensemble_latency")}

    groups = defaultdict(dict)
    incomplete = []
    for tag, rows in by_tag.items():
        rows.sort(key=lambda r: r["snr"])
        group = rows[0]["group"]
        kind = rows[0]["kind"]
        under = [r for r in rows if r["errors"] < 200]
        if under:
            incomplete.append((tag, [(r["snr"], r["errors"]) for r in under]))
        entry = {
            "tag": tag, "kind": kind, "config": meta_by_tag[tag],
            "pts": [[r["snr"], r["fer"], r["errors"], r["wall_seconds"]] for r in rows],
        }
        effort_key = "average_beam_search_effort" if kind == "beam" else "average_ensemble_effort"
        latency_key = "average_beam_search_latency" if kind == "beam" else "average_ensemble_latency"
        if all(effort_key in r for r in rows):
            entry["effort_pts"] = [[r["snr"], r[effort_key]] for r in rows]
        if all(latency_key in r for r in rows):
            entry["latency_pts"] = [[r["snr"], r[latency_key]] for r in rows]
        groups[group][tag] = entry

    out = {"groups": groups, "n_result_files": len(result_files)}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(out, f, indent=2)

    print(f"Merged {len(result_files)} task results into {len(by_tag)} tags across {len(groups)} groups -> {OUT}")
    if incomplete:
        print(f"WARNING: {len(incomplete)} tags have a point with <200 frame errors (policy violation):")
        for tag, pts in incomplete:
            print(f"  {tag}: {pts}")
    else:
        print("All points have >=200 frame errors.")


if __name__ == "__main__":
    main()
