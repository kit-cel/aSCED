# pylint: disable=invalid-name
"""Print the markdown tables of docs/isit/width_round/wcc/REPORT.md from RESULTS/isit_wcc/summary.json
(written by sweeps/isit_wcc_collect.py).  Plain python3 (json only).
  python3 sweeps/isit_wcc_tables.py > /tmp/tables.md
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
S = json.load(open(ROOT / "RESULTS/isit_wcc/summary.json"))
SHORT = {"bsd2048rt": "W 64, β 5 (`bsd2048rt`)", "bsd2048rt_b6.5": "W 64, β 6.5 (`bsd2048rt_b6.5`, new)",
         "bsd2048rtW_b5": "W 1024, β 5 (`bsd2048rtW_b5`, new)", "bsd2048rtW": "W 1024, β 6.5 (`bsd2048rtW`)",
         "bsd2048": "transfer (`bsd2048`)", "bsd2048b256t": "BSD-256* par. (`bsd2048b256t`)",
         "bsd2048rt_B": "W 64 retune (`bsd2048rt`)"}


def e(x):
    return f"{x:.3e}"


def stat_row(lbl, p, snr=None):
    o = p["frames_by_origin"]
    org = " + ".join(f"{k} {v / 1e6:g}M" for k, v in o.items())
    pre = f"| {snr} " if snr is not None else ""
    return (f"{pre}| {lbl} | {p['fe']} / {p['frames']} ({org}) | {e(p['fer'])} [{e(p['fer_ci95'][0])}, "
            f"{e(p['fer_ci95'][1])}] | {p['no_cw']} / {p['wrong_cw']} ({p['wrong_cw_ml']}) | "
            f"{p['effort']:.1f} / {p['effort_p99']} / {p['effort_p999']} / {p['effort_max']} | "
            f"{p['effort_incl_scoring']:.1f} / {p['effort_incl_p99']} / {p['effort_incl_p999']} / {p['effort_incl_max']} | "
            f"{p['latency_mean']:.1f} / {p['latency_p99']} / {p['latency_p999']} / {p['latency_max']} | "
            f"{p['peak_max']} / {p['peak_mean']:.1f} |")


HDR = ("| FE / frames (origin) | FER [95 % CP CI] | no cw / wrong cw (ML-type) | BP it./fr mean / p99 / p99.9 / max | "
       "incl. scoring mean / p99 / p99.9 / max | latency mean / p99 / p99.9 / max | peak max / mean |")


def main():
    print("## Goal A cells on the shared frames\n")
    for snr, g in S["goal_a"].items():
        print(f"### {snr} dB: {g['common_batches']} batches, {g['common_frames']} frames "
              f"({', '.join(f'{k} {v}' for k, v in g['frames_by_origin'].items())})\n")
        print("| cell " + HDR)
        print("|---" * 8 + "|")
        for d, p in g["cells"].items():
            print(stat_row(SHORT[d], p))
        print()
        print("| comparison (a vs b) | only a fails / only b fails / both | FER a / FER b | ratio a/b [95 % CI] | "
              "McNemar p |")
        print("|---|---|---|---|---|")
        for k, c in g["comparisons"].items():
            if "a" not in c:
                continue
            ci = c["fer_ratio_ci95"]
            print(f"| {k}: {c['a']} vs {c['b']} | {c['a_only_err']} / {c['b_only_err']} / {c['both_err']} | "
                  f"{e(c['fer_a'])} / {e(c['fer_b'])} | {c['fer_ratio_a_over_b']:.3f} [{ci[0]:.3f}, {ci[1]:.3f}] | "
                  f"{c['mcnemar_p']:.2e} |")
        for k in ("interaction_Weffect_b6.5_over_b5", "interaction_beta_effect_W1024_over_W64"):
            c = g["comparisons"][k]
            print(f"\n{k}: {c['value']:.3f} {c.get('ci95_batch_bootstrap', '')}")
        print()
    print("## Per decoder and SNR (full data)\n")
    print("| Eb/N0 | decoder " + HDR)
    print("|---" * 9 + "|")
    for d in ("bsd2048", "bsd2048b256t", "bsd2048rt", "bsd2048rtW", "bsd2048rt_b6.5", "bsd2048rtW_b5"):
        for snr, p in sorted(S["per_snr"][d].items(), key=lambda kv: float(kv[0])):
            print(stat_row(SHORT[d], p, snr))
    print("\n## Paired tables\n")
    print("| pair | Eb/N0 | frames | only a / only b / both | ratio a/b [95 % CI] | McNemar p |")
    print("|---|---|---|---|---|---|")
    for k, v in S["paired"].items():
        for snr, c in sorted(v.items(), key=lambda kv: float(kv[0])):
            ci = c["fer_ratio_ci95"]
            print(f"| {k} | {snr} | {c['frames']} | {c['a_only_err']} / {c['b_only_err']} / {c['both_err']} | "
                  f"{c['fer_ratio_a_over_b']:.3f} [{ci[0]:.3f}, {ci[1]:.3f}] | {c['mcnemar_p']:.2e} |")
    print("\n## Required Eb/N0 at 1e-5\n")
    for k, v in S["required_ebn0_1e5"].items():
        print(f"- {k}: {v if v is None else round(v, 3)}")
    print("\n## Gains at 1e-5\n")
    for d, v in S["gains_1e5"].items():
        for r, g in v.items():
            pc = g.get("paired_common_frames", {})
            print(f"- {d} vs {r}: {g['gain']:+.3f} indep {g.get('ci95_independent')} | paired {pc.get('gain')} "
                  f"{pc.get('ci95')}")
    print("\n## Bounds\n")
    print(json.dumps(S["bounds"]))
    print("\n## BSD-256* effort sample (job 620252)\n")
    print("| Eb/N0 " + HDR)
    print("|---" * 8 + "|")
    for snr, p in S["bsd256star"]["effort_sample_ec128"].items():
        print(stat_row("", p, snr).replace("|  |", "|", 1))
    print("\njobs:", json.dumps(S["jobs"]), "core-h", round(S["core_h_total"], 1))


if __name__ == "__main__":
    main()
