# pylint: disable=invalid-name
"""Screening / validation tables of Task 2 from RESULTS/sec4c_bsdc/<dir>/raw (sweeps/sec4c_bsdc_run.py output):
per (config, snr): frames, FE, FER, FE ratio vs ordinary BSD of the same B on the same frames, fixed / broken
frames (exact McNemar p), BSD no-codeword failures recovered, triggered frames and the transmitted-path consistency
of the completion input (cons_in), mean effort and its increase over BSD, completion effort per triggered frame,
max / p99.9 latency, peak paths.
  .venv-isit/bin/python sweeps/sec4c_bsdc_screen_report.py --dir RESULTS/sec4c_bsdc/screen --out <json> [--md <md>]
NOT `uv run`.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import isit_ec128_report as er  # noqa: E402  (mcnemar_exact)


def load_point(vdir):
    """Full per-frame arrays of one (config, snr) over every stored batch; frame id = (batch, index)."""
    out = dict(ids=[], fe=[], nocw=[], bsdc=[], effort_sum=0, frames=0, lat_hist=np.zeros(1, np.int64), peak=0,
               batches=[], sha={})
    for sj in sorted(vdir.glob("shard*.json")):
        s = json.load(open(sj))
        out["sha"].update(s["llr_sha1"])
        out["meta"] = s
        for b in s["batches_done"]:
            z = np.load(sj.with_suffix("") / f"b{b:06d}.npz")
            n = int(z["n_frames"])
            idx = z["idx"]
            fe = np.zeros(n, bool)
            fe[idx] = z["fe"]
            nocw = np.zeros(n, bool)
            nocw[idx] = z["fe"] & ~z["conv"].astype(bool)
            bc = np.zeros((n, 9), np.int64)
            bc[:, 7] = -1
            bc[idx] = z["bsdc"]
            out["ids"].append(np.int64(b) * 1_000_000 + np.arange(n))
            out["fe"].append(fe)
            out["nocw"].append(nocw)
            out["bsdc"].append(bc)
            out["effort_sum"] += int(z["effort"].astype(np.int64).sum()) + int(
                (np.arange(len(z["triv_effort_hist"])) * z["triv_effort_hist"]).sum())
            out["frames"] += n
            lh = np.bincount(z["latency"].astype(np.int64))
            th = z["triv_latency_hist"]
            m = max(len(lh), len(th), len(out["lat_hist"]))
            out["lat_hist"] = (np.pad(out["lat_hist"], (0, m - len(out["lat_hist"]))) + np.pad(lh, (0, m - len(lh)))
                               + np.pad(th, (0, m - len(th))))
            out["peak"] = max(out["peak"], int(z["peak"].max(initial=1)))
            out["batches"].append(b)
    for k in ("ids", "fe", "nocw", "bsdc"):
        out[k] = np.concatenate(out[k])
    o = np.argsort(out["ids"])
    for k in ("ids", "fe", "nocw", "bsdc"):
        out[k] = out[k][o]
    return out


def lat_q(h, q):
    c = np.cumsum(h)
    return int(np.searchsorted(c, q * c[-1]))


def table(root):
    raw = Path(root) / "raw"
    pts = {}
    for cdir in sorted(raw.iterdir()):
        for vdir in sorted(cdir.glob("snr*")):
            pts[(cdir.name, float(vdir.name[3:]))] = load_point(vdir)
    rows = []
    for (name, snr), p in sorted(pts.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        B = name.split("_")[0]
        ref = pts.get((f"{B}_off", snr))
        sp = p["meta"]["configs"]["spec"]
        r = dict(config=name, snr=snr, B=int(B[1:]), mode=sp["mode"], R=sp["R"], prune=sp["prune"],
                 settle=sp["settle"], sched=sp["sched"], di=sp["di"], T=sp["T"], frames=p["frames"],
                 fe=int(p["fe"].sum()), fer=float(p["fe"].mean()), nocw_fe=int(p["nocw"].sum()),
                 mean_effort=p["effort_sum"] / p["frames"], lat_max=int(len(p["lat_hist"]) - 1),
                 lat_p999=lat_q(p["lat_hist"], 0.999), lat_mean=float((np.arange(len(p["lat_hist"])) * p["lat_hist"]).sum()
                                                                     / p["frames"]), peak=p["peak"])
        bc = p["bsdc"]
        t = bc[:, 0] == 1
        r.update(triggered=int(t.sum()), trig_cons=int((t & (bc[:, 7] > 0)).sum()), trig_found=int((t & (bc[:, 4] > 0)).sum()),
                 trig_correct=int((t & ~p["fe"]).sum()), comp_effort_per_trig=float(bc[t, 5].mean()) if t.any() else 0.0,
                 comp_effort_per_frame=float(bc[:, 5].sum() / p["frames"]), comp_lat_max=int(bc[:, 6].max(initial=0)),
                 paths_mean=float(bc[t, 2].mean()) if t.any() else 0.0)
        if ref is not None and ref is not p:
            assert np.array_equal(ref["ids"], p["ids"]), (name, snr, "frame sets differ")
            assert all(ref["sha"][k] == v for k, v in p["sha"].items()), (name, snr, "llr_sha1 differ")
            fixed = int((ref["fe"] & ~p["fe"]).sum())
            broken = int((~ref["fe"] & p["fe"]).sum())
            r.update(ref_fe=int(ref["fe"].sum()), ratio=r["fe"] / max(1, int(ref["fe"].sum())), fixed=fixed,
                     broken=broken, mcnemar_p=er.mcnemar_exact(fixed, broken),
                     ref_nocw=int(ref["nocw"].sum()), nocw_recovered=int((ref["nocw"] & ~p["fe"]).sum()),
                     ref_effort=ref["effort_sum"] / ref["frames"],
                     d_effort_pct=100 * (r["mean_effort"] / (ref["effort_sum"] / ref["frames"]) - 1),
                     ref_lat_max=int(len(ref["lat_hist"]) - 1))
        rows.append(r)
    return rows


def md(rows):
    h = ("| config | dB | FE | FER | ratio | fixed | broken | p | nocw rec./BSD nocw | trig | cons_in>0 | found | "
         "eff | Δeff % | comp eff/trig | lat max | p99.9 | peak |")
    out = [h, "|" + "---|" * h.count("|")[:-1] if False else "|" + "---|" * (h.count("|") - 1)]
    for r in rows:
        out.append(f"| {r['config']} | {r['snr']:g} | {r['fe']} | {r['fer']:.2e} | {r.get('ratio', 1):.3f} | "
                   f"{r.get('fixed', '')} | {r.get('broken', '')} | "
                   f"{'' if 'mcnemar_p' not in r else f'{r['mcnemar_p']:.2g}'} | "
                   f"{r.get('nocw_recovered', '')}/{r.get('ref_nocw', r['nocw_fe'])} | {r['triggered']} | {r['trig_cons']} | "
                   f"{r['trig_found']} | {r['mean_effort']:.1f} | {r.get('d_effort_pct', 0):+.1f} | "
                   f"{r['comp_effort_per_trig']:.0f} | {r['lat_max']} | {r['lat_p999']} | {r['peak']} |")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--md", default=None)
    a = ap.parse_args()
    rows = table(a.dir)
    Path(a.out).write_text(json.dumps(rows, indent=1))
    if a.md:
        Path(a.md).write_text(md(rows) + "\n")
    print(md(rows))


if __name__ == "__main__":
    main()
