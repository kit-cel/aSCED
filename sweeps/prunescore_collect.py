# pylint: disable=invalid-name
"""Collects the prune-score study into RESULTS/prune_scores/prune_scores.json + PNGs + printed markdown tables:
  offline  RESULTS/prune_scores/offline_pooled.json (sweeps/prunescore_analyze.py --pooled)
  FER      RESULTS/prune_scores/NNNN_* (sweeps/prunescore_manifest.csv, job 594161), baseline fpw scan
           RESULTS/beam_fpw/fpw_scan.json (job 593950), OSD-4 RESULTS/osd4_5g/snr*/result.json
  .venv-psc/bin/python sweeps/prunescore_collect.py
"""
import csv
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beamfpw_collect as fc  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "RESULTS/prune_scores"
SNRS = (3.0, 3.5, 4.0, 4.5)
C = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
GRAY = "#52514e"
LABEL = {"base": "unsat_checks (baseline)", "S1": "S1 Bethe+2PM_ch", "S1F": "S1, first prune only",
         "S2": "S2 clogit-3", "S3": "S3 clogit-24", "G1": "genie, first prune", "GA": "genie, every prune"}
OFF_SCORES = [("unsat_checks", GRAY, "-", "o"), ("channel_llr", C[7], ":", "x"), ("pm_tot", C[3], ":", "v"),
              ("pm_ch", C[4], "--", "^"), ("ss_v2c", C[2], "--", "s"), ("bethe_msg", C[6], "--", "D"),
              ("bethe_msg+2pm_ch", C[0], "-", "o"), ("clogit_3", C[1], "-", "s"), ("clogit", C[5], "-", "^"),
              ("gbt", "#000000", ":", "+"), ("mlp", "#8a8a85", ":", "x")]


def fer_points():
    rows = list(csv.DictReader(open(ROOT / "sweeps/prunescore_manifest.csv")))
    pts, missing = [], []
    for i, row in enumerate(rows, 1):
        d = next(OUT.glob(f"{i:04d}_*"), None)
        if d is None or not (d / "result.json").exists():
            missing.append(i)
            continue
        p = fc.point(i, row, json.load(open(d / "result.json")))
        p["label"] = row["tag"].rsplit("_", 1)[1]
        pts.append(p)
    return pts, missing


def osd4():
    out = {}
    for s in SNRS:
        f = ROOT / f"RESULTS/osd4_5g/snr{s:g}/result.json"
        if f.exists():
            out[s] = json.load(open(f))["fer"]
    return out


def find(pts, label, bw, fpw, snr):
    for p in pts:
        if p["label"] == label and p["bw"] == bw and p["fpw"] == fpw and abs(p["snr"] - snr) < 1e-9:
            return p
    return None


def plot_offline(off, path):
    fig, axs = plt.subplots(2, 3, figsize=(15, 8.5), sharex=True)
    for j, dn in enumerate(("dump_fpw1024_snr3", "dump_fpw1024_snr3.5", "dump_fpw1024_snr4")):
        sc = off["dumps"][dn]["scores"]
        for i, bw in enumerate((64, 16)):
            ax = axs[i, j]
            for name, col, ls, mk in OFF_SCORES:
                if name not in sc:
                    continue
                Fs = [F for F in (16, 32, 64, 128, 256, 512, 1024) if F >= bw]
                y = [sc[name][f"F{F}_bw{bw}"]["loss_rate"] for F in Fs]
                ax.plot(Fs, [max(v, 1e-9) for v in y], ls, color=col, marker=mk, ms=5, lw=1.6, label=name)
            ax.set_xscale("log", base=2)
            ax.set_yscale("log")
            ax.set_title(f"{dn.split('_snr')[1]} dB, bw {bw}", fontsize=10)
            ax.grid(True, which="both", color="#e6e5e0", lw=0.6)
            if j == 0:
                ax.set_ylabel("P(consistent path lost at the first prune)\nper frame")
            if i == 1:
                ax.set_xlabel("first_prune_width F")
    axs[0, 0].legend(fontsize=7.5, ncol=2)
    fig.suptitle("Offline: first-prune loss of the consistent path vs fpw, per score "
                 "(learned scores: 2-fold cross-fit by frame)", fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def plot_fer_fpw(base, pts, path):
    fig, axs = plt.subplots(1, 4, figsize=(17, 4.6))
    for ax, s in zip(axs, SNRS):
        for bw, col in ((64, GRAY), (16, "#a5a49c")):
            b = sorted((p for p in base if p["bw"] == bw and p["rule"] == "esD5K5" and p["snr"] == s),
                       key=lambda p: p["fpw"])
            ax.plot([p["fpw"] for p in b], [p["fer"] for p in b], "-o", color=col, ms=4, lw=1.6,
                    label=f"baseline bw{bw}")
        for lab, col, mk in (("S1", C[0], "o"), ("S2", C[1], "s"), ("S3", C[5], "^"), ("G1", C[3], "v"),
                             ("GA", C[7], "D"), ("S1F", C[6], "x")):
            for bw, fill in ((64, True), (16, False)):
                q = sorted((p for p in pts if p["label"] == lab and p["bw"] == bw and p["snr"] == s),
                           key=lambda p: p["fpw"])
                if q:
                    ax.plot([p["fpw"] for p in q], [p["fer"] for p in q], "--" if bw == 16 else "-",
                            marker=mk, color=col, ms=6, mfc=col if fill else "none", lw=1.4,
                            label=f"{LABEL[lab]} bw{bw}")
        ax.set_xscale("log", base=2)
        ax.set_yscale("log")
        ax.set_title(f"{s:g} dB")
        ax.set_xlabel("first_prune_width")
        ax.grid(True, which="both", color="#e6e5e0", lw=0.6)
    axs[0].set_ylabel("FER")
    axs[0].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def plot_fer_snr(base, pts, osd, asced, path):
    fig, ax = plt.subplots(figsize=(7.5, 5.5))
    ser = [("aSCED-48", [(s, asced[str(s)]) for s in SNRS], "#a5a49c", ":", "x"),
           ("baseline bw64 fpw64", [(p["snr"], p["fer"]) for p in base if p["bw"] == 64 and p["fpw"] == 64
                                    and p["rule"] == "esD5K5"], GRAY, "--", "o"),
           ("baseline bw64 fpw1024", [(p["snr"], p["fer"]) for p in base if p["bw"] == 64 and p["fpw"] == 1024
                                      and p["rule"] == "esD5K5"], GRAY, "-", "s"),
           ("S1 bw64 fpw64", [(p["snr"], p["fer"]) for p in pts if p["label"] == "S1" and p["bw"] == 64
                              and p["fpw"] == 64], C[0], "-", "o"),
           ("S1 bw64 fpw128", [(p["snr"], p["fer"]) for p in pts if p["label"] == "S1" and p["bw"] == 64
                               and p["fpw"] == 128], C[2], "-", "^"),
           ("S1 bw16 fpw16", [(p["snr"], p["fer"]) for p in pts if p["label"] == "S1" and p["bw"] == 16
                              and p["fpw"] == 16], C[1], "-", "v"),
           ("S2 clogit-3 bw64 fpw64", [(p["snr"], p["fer"]) for p in pts if p["label"] == "S2"], C[6], "-.", "D"),
           ("genie every prune bw64 fpw64", [(p["snr"], p["fer"]) for p in pts if p["label"] == "GA"], C[7], ":",
            "*"),
           ("OSD-4 (~ML)", sorted(osd.items()), "#000000", "-", "+")]
    for lab, xy, col, ls, mk in ser:
        xy = sorted(xy)
        if xy:
            ax.plot([a for a, _ in xy], [b for _, b in xy], ls, color=col, marker=mk, ms=6, lw=1.8, label=lab)
    ax.set_yscale("log")
    ax.set_xlabel("Eb/N0 [dB]")
    ax.set_ylabel("FER")
    ax.grid(True, which="both", color="#e6e5e0", lw=0.6)
    ax.legend(fontsize=8)
    ax.set_title("5G BG2 Zc=11 (k=66, n=132), plain H, esD5K5")
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def equiv_fpw(base, snr, fer):
    """baseline bw64 fpw that reaches this FER (log-log interpolation over fpw 64..1024)."""
    import math
    b = sorted((p for p in base if p["bw"] == 64 and p["rule"] == "esD5K5" and p["snr"] == snr),
               key=lambda p: p["fpw"])
    if not b:
        return None
    if fer >= b[0]["fer"]:
        return f"<={b[0]['fpw']}"
    if fer <= b[-1]["fer"]:
        return f">={b[-1]['fpw']}"
    for p, q in zip(b, b[1:]):
        if q["fer"] <= fer <= p["fer"] or p["fer"] <= fer <= q["fer"]:
            if p["fer"] == q["fer"]:
                return f"{p['fpw']}"
            t = (math.log(p["fer"]) - math.log(fer)) / (math.log(p["fer"]) - math.log(q["fer"]))
            return f"{2 ** (math.log2(p['fpw']) + t * (math.log2(q['fpw']) - math.log2(p['fpw']))):.0f}"
    return "n/a"


def main():
    off = json.load(open(OUT / "offline_pooled.json"))
    fs = json.load(open(ROOT / "RESULTS/beam_fpw/fpw_scan.json"))
    base = fs["points"]
    pts, missing = fer_points()
    osd = osd4()
    plot_offline(off, OUT / "recall_vs_fpw.png")
    plot_fer_fpw(base, pts, OUT / "fer_vs_fpw.png")
    plot_fer_snr(base, pts, osd, fs["asced48_fer"], OUT / "fer_vs_ebn0.png")
    # ---- tables ----
    print("## offline loss / events (AUC) at the first prune\n")
    keys = ("F16_bw16", "F64_bw16", "F64_bw64", "F128_bw64", "F256_bw64", "F1024_bw64")
    for dn in ("dump_fpw1024_snr3", "dump_fpw1024_snr3.5", "dump_fpw1024_snr4"):
        sc = off["dumps"][dn]["scores"]
        print(f"\n### {dn} ({off['dumps'][dn]['meta']['frames']} frames)\n")
        print("| score | " + " | ".join(keys) + " |")
        print("|---|" + "---|" * len(keys))
        for name, *_ in OFF_SCORES:
            if name in sc:
                print(f"| {name} | " + " | ".join(
                    f"{sc[name][k]['lost']:.0f}/{sc[name][k]['events']} ({sc[name][k]['auc']:.3f})" for k in keys)
                    + " |")
    sc = off["dumps"]["dump_bw64_fpw64_all_snr3"]["scores"]
    print("\n### later prunes (bw64 fpw64 3.0 dB actual run, 300k frames): lost/events first | later\n")
    for name, *_ in OFF_SCORES:
        if name in sc:
            print(f"| {name} | {sc[name]['first']['lost']:.0f}/{sc[name]['first']['events']} | "
                  f"{sc[name]['later']['lost']:.0f}/{sc[name]['later']['events']} |")
    print("\n## FER\n")
    print("| config | bw | fpw | SNR | FER | FE | baseline same fpw | baseline fpw1024 | P(elim) first/later | "
          "effort | peak max | = baseline bw64 fpw |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    bl = {(p["bw"], p["fpw"], p["snr"]): p for p in base if p["rule"] == "esD5K5"}
    for p in sorted(pts, key=lambda p: (p["row"])):
        b = bl.get((p["bw"], p["fpw"], p["snr"]))
        b1 = bl.get((64, 1024, p["snr"]))
        print(f"| {p['label']} | {p['bw']} | {p['fpw']} | {p['snr']:g} | {p['fer']:.3g} | {p['errors']} | "
              f"{b['fer']:.3g} | {b1['fer']:.3g} | {p.get('p_elim_first', 0):.2g}/{p.get('p_elim_later', 0):.2g} | "
              f"{p['effort']:.1f} | {p.get('peak_active_max')} | {equiv_fpw(base, p['snr'], p['fer'])} |")
        p["equiv_baseline_bw64_fpw"] = equiv_fpw(base, p["snr"], p["fer"])
    print("\nmissing rows:", missing)
    json.dump(dict(description=__doc__, offline=off, fer_points=pts, missing_rows=missing, osd4=osd,
                   baseline_points=[p for p in base if p["rule"] == "esD5K5"], asced48_fer=fs["asced48_fer"]),
              open(OUT / "prune_scores.json", "w"), indent=1)


if __name__ == "__main__":
    main()
