"""Merges RESULTS/diversity/*/result.json into sweeps/plot_data/diversity_results.json
and prints per-config tables (FER, frame errors, effort, latency, diversity,
clamp-override rate). Flags any point with <200 frame errors."""
import json
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
results = [json.load(open(p)) for p in sorted((REPO_ROOT / "RESULTS" / "diversity").glob("*/result.json"))]

by_tag = defaultdict(list)
for r in results:
    by_tag[r["tag"]].append(r)

out = REPO_ROOT / "sweeps" / "plot_data" / "diversity_results.json"
with open(out, "w") as f:
    json.dump({tag: sorted(rs, key=lambda r: r["snr"]) for tag, rs in by_tag.items()}, f, indent=2)
print(f"Wrote {len(results)} points ({len(by_tag)} configs) to {out}\n")

for tag in sorted(by_tag):
    print(tag)
    print(f"  {'snr':>4} {'FER':>10} {'FE':>5} {'effort':>8} {'latency':>8} {'>1dist':>7} {'ovr/path':>8} {'ovr/clamp':>9}")
    for r in sorted(by_tag[tag], key=lambda r: r["snr"]):
        warn = "  <200 FE!" if r["errors"] < 200 else ""
        print(f"  {r['snr']:>4} {r['fer']:>10.4g} {r['errors']:>5} {r.get('average_beam_search_effort', float('nan')):>8.1f} "
              f"{r.get('average_beam_search_latency', float('nan')):>8.1f} "
              f"{r.get('frac_trials_multiple_distinct_frozen', float('nan')):>7.3f} "
              f"{r.get('frac_converged_with_clamp_override', float('nan')):>8.3f} "
              f"{r.get('frac_lineage_clamps_overridden', float('nan')):>9.3f}{warn}")
    print()
