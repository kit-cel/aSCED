# pylint: disable=invalid-name
"""Journal Z3 collector: RESULTS/jext_zc6/z3/raw/<stream>/snr<X>/b*.{json,npz} (sweeps/jext_zc6_rootgate_run.py,
tasks of sweeps/jext_zc6_rootgate_manifest.csv) -> RESULTS/jext_zc6/z3/z3_summary.json + printed tables.

Per (stream, SNR, variant): N, FE, FER, effort ratio vs its transfer reference (same frames, same stop rule), paired
b (transfer wrong, gate right) / c (reverse) / z = (c - b) / sqrt(b + c), fired frames (rate per frame and per
converged root), output changed, and the fraction of the Z2 root_fix frames (RESULTS/jext_zc6/z2: wrong converged
root with D(root) >= D(tx); dump frames only) that the variant decodes correctly ("fixed") / fires on.
Per (stream, variant): dB gain at FER 1e-3 / 1e-4 vs the transfer curve (log10 FER linear in SNR between the two
bracketing points; NaN outside the range).
Checks: the in-run transfer reference at beta 5 / K 5 on the dump frames == the dump JSON at_beta5_T155 (FE and
effort, exact); --replay-check also replays the dumps at beta 1.5 / K 2 (jext_zc6_beta_replay.ReplayerK) and
compares with the in-run beta 1.5 / K 2 reference (exact).
  .venv-isit/bin/python sweeps/jext_zc6_rootgate_collect.py [--partial] [--replay-check]
NOT `uv run`.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

SWEEPS = Path(__file__).resolve().parent
sys.path.insert(0, str(SWEEPS))
REPO = SWEEPS.parent
from jext_zc6_rootgate_run import DUMP_BATCHES, OUT, SNRS, STREAMS, VARIANTS, Z2  # noqa: E402

TARGETS = (1e-3, 1e-4)


def snr_at(snrs, fers, target):
    """SNR where FER crosses target (log10 FER linear in SNR between the bracketing points)."""
    s, f = np.asarray(snrs, float), np.asarray(fers, float)
    with np.errstate(divide="ignore"):
        lf = np.log10(f)
    for i in range(len(s) - 1):
        a, b = lf[i], lf[i + 1]
        lt = np.log10(target)
        if np.isfinite(a) and np.isfinite(b) and (a - lt) * (b - lt) <= 0 and a != b:
            return float(s[i] + (lt - a) * (s[i + 1] - s[i]) / (b - a))
    return float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--partial", action="store_true", help="skip missing task outputs")
    ap.add_argument("--replay-check", action="store_true")
    a = ap.parse_args()
    rows = list(csv.DictReader(open(SWEEPS / "jext_zc6_rootgate_manifest.csv")))
    agg, missing = {}, []
    for r in rows:
        st, s, b0, b1 = r["stream"], float(r["snr"]), int(r["b0"]), int(r["b1"])
        stem = OUT / "raw" / st / f"snr{s:g}" / f"b{b0:04d}-{b1:04d}"
        if not stem.with_suffix(".json").exists():
            missing.append(int(r["task"]))
            continue
        J = json.load(open(stem.with_suffix(".json")))
        A = dict(np.load(stem.with_suffix(".npz")))
        assert J["b0"] == b0 and J["b1"] == b1 and J["stream"] == st
        g = agg.setdefault((st, s), dict(tasks=0, core_s=0.0, res={}, arr={}, provenance=set()))
        g["tasks"] += 1
        g["core_s"] += J["core_s"]
        g["provenance"].add((J["provenance"]["lib_head"], J["provenance"]["so_md5"], J["provenance"]["gates_md5"]))
        for k, d in J["results"].items():
            acc = g["res"].setdefault(k, {})
            for kk, vv in d.items():
                acc[kk] = acc.get(kk, 0) + vv
        for k, v in A.items():
            g["arr"].setdefault(k, []).append(v)
    if missing and not a.partial:
        raise SystemExit(f"missing task outputs: {missing} (use --partial)")
    summary = dict(points=[], gains=[], checks=[], missing_tasks=missing)
    for (st, s), g in sorted(agg.items()):
        arr = {k: np.concatenate(v) for k, v in g["arr"].items()}
        res = g["res"]
        assert len(g["provenance"]) == 1, g["provenance"]
        # --- reference checks vs the dumps
        dj = json.load(open(REPO / STREAMS[st] / "raw/ZC6_78_60" / f"snr{s:g}" / "a2_s0.75.json"))["at_beta5_T155"]
        rr = res["ref_b5K5"]
        full_dump = all(any(int(x["b0"]) <= b < int(x["b1"]) and x["stream"] == st and float(x["snr"]) == s
                            and int(x["task"]) not in missing for x in rows) for b in range(DUMP_BATCHES[s]))
        chk = dict(stream=st, snr=s, dump_frames=dj["frames"], dump_fe=dj["fe"], dump_effort=dj["effort_sum"],
                   ref_fe_dump=rr["err_dump"], ref_effort_dump=rr["effort_dump"], complete=full_dump)
        if full_dump:
            chk["ref_eq_dump"] = rr["err_dump"] == dj["fe"] and rr["effort_dump"] == dj["effort_sum"]
            assert chk["ref_eq_dump"], chk
        if a.replay_check and full_dump:
            from jext_zc6_beta_replay import ReplayerK
            R = ReplayerK(dict(np.load(REPO / STREAMS[st] / "raw/ZC6_78_60" / f"snr{s:g}" / "a2_s0.75.npz")))
            ok, eff = R.frame_level_k(1.5, 2)
            r2 = res["ref_b1.5K2"]
            chk["replay_b1.5K2"] = dict(fe=int((~ok).sum()), effort=int(eff.sum()) + R.root_eff_sum)
            chk["ref_b1.5K2_eq_replay"] = (r2["err_dump"] == chk["replay_b1.5K2"]["fe"]
                                           and r2["effort_dump"] == chk["replay_b1.5K2"]["effort"])
            assert chk["ref_b1.5K2_eq_replay"], chk
        # --- Z2 root_fix frames (dump range)
        z = np.load(Z2 / f"{st}_snr{s:g}.npz")
        fix_g = np.asarray(z["gid"])[~z["ok"] & (z["D"] >= z["D_tx"])]
        chk["z2_fix"] = int(len(fix_g))
        chk["z2_fix_in_ref_err"] = int(np.isin(fix_g, arr["ref_b5K5.err"]).sum()) if full_dump else None
        chk["ref_err_rootconv"] = int(len(arr["ref_b5K5.err_rootconv"]))
        summary["checks"].append(chk)
        for stop in ("b5K5", "b1.5K2"):
            r = res[f"ref_{stop}"]
            summary["points"].append(dict(stream=st, snr=s, variant=f"transfer_{stop}", stop=stop, N=r["N"],
                                          fe=r["fe"], fer=r["fe"] / r["N"], effort_per_frame=r["effort"] / r["N"],
                                          effort_ratio=1.0, root_conv=r["root_conv"], core_h=g["core_s"] / 3600))
        for name, (gate, fa, sem, stop) in VARIANTS.items():
            v, r = res[name], res[f"ref_{stop}"]
            b, c = len(arr[f"{name}.b"]), len(arr[f"{name}.c"])
            ok_fix = ~np.isin(fix_g, arr[f"{name}.err"])
            summary["points"].append(dict(
                stream=st, snr=s, variant=name, gate=gate, fa=fa, semantics=sem, stop=stop, N=v["N"], fe=v["fe"],
                fer=v["fe"] / v["N"], effort_per_frame=v["effort"] / v["N"], effort_ratio=v["effort"] / r["effort"],
                ref_fe=r["fe"], b=b, c=c, z=(c - b) / np.sqrt(b + c) if b + c else 0.0,
                fired=v["fired"], fired_rate=v["fired"] / v["N"], fired_per_root_conv=v["fired"] / r["root_conv"],
                blocked=v["blocked"], output_changed=v["changed"], fire_mismatch=v["fire_mismatch"],
                z2_fix=int(len(fix_g)), z2_fix_fixed=int(ok_fix.sum()) if full_dump else None,
                z2_fix_fixed_frac=float(ok_fix.mean()) if full_dump and len(fix_g) else None,
                z2_fix_fired=int(np.isin(fix_g, arr[f"{name}.fired_refwrong"]).sum()) if full_dump else None))
    P = summary["points"]
    for st in STREAMS:
        names = [f"transfer_{x}" for x in ("b5K5", "b1.5K2")] + list(VARIANTS)
        curves = {}
        for n in names:
            pts = sorted((p["snr"], p["fer"], p["effort_ratio"]) for p in P if p["stream"] == st and p["variant"] == n)
            if len(pts) >= 2:  # partial runs: whatever SNRs are present (row["snrs"] records them)
                curves[n] = pts
        for n, pts in curves.items():
            stop = n.split("_")[-1] if n.startswith("transfer") else VARIANTS[n][3]
            ref = curves.get(f"transfer_{stop}")
            if ref is None:
                continue
            row = dict(stream=st, variant=n, stop=stop, snrs=[x[0] for x in pts],
                       mean_effort_ratio=float(np.mean([e for _, _, e in pts])),
                       max_effort_ratio=float(np.max([e for _, _, e in pts])))
            for t in TARGETS:
                s_ref = snr_at([x[0] for x in ref], [x[1] for x in ref], t)
                s_v = snr_at([x[0] for x in pts], [x[1] for x in pts], t)
                row[f"snr_at_{t:g}"] = s_v
                row[f"gain_db_at_{t:g}"] = s_ref - s_v
            summary["gains"].append(row)
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump(summary, open(OUT / "z3_summary.json", "w"), indent=1, default=float)
    # --- print
    for c in summary["checks"]:
        print(f"check {c['stream']} {c['snr']:g}: ref==dump {c.get('ref_eq_dump')} "
              f"b1.5K2==replay {c.get('ref_b1.5K2_eq_replay')} z2_fix {c['z2_fix']} in ref err {c['z2_fix_in_ref_err']}")
    for st in STREAMS:
        print(f"\n=== {st}: FE (eff ratio) [b/c] per SNR ===")
        print(f"{'variant':22s} " + " ".join(f"{s:>20g}" for s in SNRS))
        for n in [f"transfer_{x}" for x in ("b5K5", "b1.5K2")] + list(VARIANTS):
            cells = []
            for s in SNRS:
                p = next((p for p in P if p["stream"] == st and p["snr"] == s and p["variant"] == n), None)
                cells.append("-" if p is None else (f"{p['fe']} ({p['effort_per_frame']:.3f})" if n.startswith(
                    "transfer") else f"{p['fe']} ({p['effort_ratio']:.3f}) [{p['b']}/{p['c']}]"))
            print(f"{n:22s} " + " ".join(f"{x:>20s}" for x in cells))
        print(f"\n{'variant':22s} {'gain@1e-3':>10s} {'gain@1e-4':>10s} {'eff mean':>9s} {'eff max':>8s} "
              f"{'fix frac (pooled)':>18s}")
        for row in (r for r in summary["gains"] if r["stream"] == st):
            pts = [p for p in P if p["stream"] == st and p["variant"] == row["variant"] and p.get("z2_fix_fixed")
                   is not None]
            ff = (sum(p["z2_fix_fixed"] for p in pts) / max(1, sum(p["z2_fix"] for p in pts))) if pts else float("nan")
            print(f"{row['variant']:22s} {row['gain_db_at_0.001']:10.3f} {row['gain_db_at_0.0001']:10.3f} "
                  f"{row['mean_effort_ratio']:9.3f} {row['max_effort_ratio']:8.3f} {ff:18.3f}")
    print(f"\nwrote {OUT / 'z3_summary.json'}; missing tasks: {missing}")


if __name__ == "__main__":
    main()
