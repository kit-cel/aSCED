# pylint: disable=invalid-name
"""Collect sweeps/isit_ec128_bigB_run.py outputs (BSD-1024 / -2048 on the EC-study frames of CCSDS (128,64)):
per point and decoder FER / effort over all decoded batches and over the PAIRED batches only (= the batches of
RESULTS/isit_ec128 group "main", job 620252), and per-frame paired 2x2 tables vs ec / bsd256 / bsd256rt of the EC
study (same (snr, batch, index); llr_sha1 and n_frames asserted equal).  Reads RESULTS/isit_ec128 read-only; writes
<out>/summary.json only.
  .venv-isit/bin/python sweeps/isit_ec128_bigB_collect.py --out RESULTS/isit_ec128_bigB [--ref RESULTS/isit_ec128]
NOT `uv run`.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import isit_ec128_collect as cc  # noqa: E402

REF_DECODERS = ("ec", "bsd256", "bsd256rt")


def npz_of(root, group, snr):
    return {int(p.stem[1:]): p for p in (root / "raw" / group / f"snr{snr:g}").glob("shard*/b*.npz")}


def paired_fer(files, batches, dec):
    fe = fr = 0
    for b in batches:
        z = np.load(files[b])
        fe += int(z[f"{dec}__fe"].sum())
        fr += int(z["n_frames"])
    return dict(fe=fe, frames=fr, fer=fe / max(fr, 1), batches=len(batches))


def paired_tab(fa, dec_a, fb, dec_b, batches):
    tab = np.zeros((2, 2), dtype=np.int64)  # [a error][b error]
    for b in batches:
        za, zb = np.load(fa[b]), np.load(fb[b])
        assert str(za["llr_sha1"]) == str(zb["llr_sha1"]) and int(za["n_frames"]) == int(zb["n_frames"]), b
        ea, eb = cc.full_fe(za, dec_a), cc.full_fe(zb, dec_b)
        for i in (0, 1):
            for j in (0, 1):
                tab[i, j] += int(((ea == i) & (eb == j)).sum())
    return dict(a=dec_a, b=dec_b, batches=len(batches), both_ok=int(tab[0, 0]), a_only_err=int(tab[1, 0]),
                b_only_err=int(tab[0, 1]), both_err=int(tab[1, 1]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="RESULTS/isit_ec128_bigB")
    ap.add_argument("--ref", default="RESULTS/isit_ec128")
    ap.add_argument("--manifest", default="sweeps/isit_ec128_bigB_manifest.csv")
    a = ap.parse_args()
    out, ref = Path(a.out), Path(a.ref)
    pts = cc.load_points(out)
    summary = {}
    print("| group | Eb/N0 | decoder | FER all (FE / frames) | FER paired (FE / frames) | BP it./fr | incl. scoring | "
          "lat. mean/max | peak | no cw | wrong cw ML / non-ML |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for (g, snr), shards in sorted(pts.items()):
        tot = cc.merge(shards)
        mine, theirs = npz_of(out, g, snr), npz_of(ref, "main", snr)
        common = sorted(set(mine) & set(theirs))
        ent = dict(group=g, snr=snr, shards=len(shards), batches=sorted(mine), paired_batches=len(common),
                   ref_batches=len(theirs), missing_paired=sorted(set(theirs) - set(mine)), totals=tot,
                   paired_fer={}, paired=[])
        for d, m in tot.items():
            pf = paired_fer(mine, common, d)
            ent["paired_fer"][d] = pf
            print(f"| {g} | {snr:g} | {d} | {m['fer']:.3e} ({m['fe']} / {m['frames']}) | {pf['fer']:.3e} ({pf['fe']} / "
                  f"{pf['frames']}) | {m['effort_per_frame']:.1f} | {m['effort_incl_scoring']:.1f} | "
                  f"{m['latency_mean']:.1f} / {m['latency_max']} | {m['peak_max']} | {m['no_cw']} | "
                  f"{m['wrong_cw_ml']} / {m['wrong_cw_nonml']} |")
            for r in REF_DECODERS:
                ent["paired"].append(paired_tab(mine, d, theirs, r, common))
        for r in REF_DECODERS:
            ent["paired_fer"]["ref:" + r] = paired_fer(theirs, common, r)
        for p in ent["paired"]:
            print(f"  paired {g} {snr:g}: {p}")
        summary[f"{g}_{snr:g}"] = ent
    if Path(a.manifest).exists():
        need = {}
        for r in csv.DictReader(open(a.manifest)):
            key = (r["group"], float(r["snr"]))
            need.setdefault(key, [int(r["target_fe"]), set()])[1] |= set(r["stop_decoders"].split(";"))
        for (g, snr), (target, decs) in sorted(need.items()):
            ent = summary.get(f"{g}_{snr:g}", {})
            fe = {d: ent.get("totals", {}).get(d, {}).get("fe", 0) for d in decs}
            miss = len(ent.get("missing_paired", [])) if ent else None
            ok = min(fe.values()) >= target and miss == 0
            print(f"status {g} {snr:g} dB: FE {fe} target {target}, paired batches missing {miss} -> "
                  f"{'OK' if ok else 'INCOMPLETE'}")
    json.dump(summary, open(out / "summary.json", "w"), indent=1)


if __name__ == "__main__":
    main()
