# pylint: disable=invalid-name
"""Task 1 (retuned BSD-2048): small summary.json from the frozen selection, the W study and the TEST collection.
Inputs (all under RESULTS/sec4c_rt2048/): selection.json, [w_selection.json], wstudy_*.json, test_summary.json;
core-h from `sacct -X CPUTimeRAW` of the job IDs below.  Writes RESULTS/sec4c_rt2048/summary.json and a copy in
docs/isit/sec4c_ccsds128/rt2048/summary.json.
  python3 sweeps/sec4c_rt2048_summary.py    (stdlib only; no lib needed)
"""
import json
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RES = ROOT / "RESULTS/sec4c_rt2048"
DOCS = ROOT / "docs/isit/sec4c_ccsds128/rt2048"
JOBS = {  # job id -> purpose
    "622884": "verify: lib, bit identity vs stored BSD-2048, exact beta/T replay, pairing",
    "622885": "S1 dump array, FAILED (relative manifest path after import-time chdir; fixed)",
    "622909": "S1 dump array, FAILED (conda activate under set -u; fixed)",
    "622933": "S1 search dumps (12 alpha/scale variants, 3.0 / 3.5 dB, role rt2048_search)",
    "623059": "S2 search dumps (8 variants, 3.0 / 3.5 dB)",
    "623153": "VAL validation dumps (5 variants, 3.0 / 3.5 / 4.0 dB, role rt2048_valid)",
    "623242": "TEST paired group (bsd2048rt, bsd2048b256t on the common paired TEST batches)",
    "623243": "TEST extension group (bsd2048, bsd2048b256t, bsd2048rt to >= 1000 FE at 2.5-4.0 dB)",
    "623244": "W study W 32/128/256 at 3.0 / 3.5 dB (validation frames)",
    "623286": "W study W 512 at 3.0 / 3.5 dB + W 128/256 at 4.0 dB",
    "623302": "W study W 1024 at 3.0 / 3.5 dB + W 512/1024 at 4.0 dB",
}


def core_h(j):
    out = subprocess.run(["sacct", "-j", j, "-X", "-n", "-P", "--format=CPUTimeRAW,State"], capture_output=True,
                         text=True, check=True).stdout.split()
    secs = sum(int(x.split("|")[0]) for x in out if x)
    states = sorted({x.split("|")[1] for x in out if x})
    return round(secs / 3600, 2), states


def last_point_gap(ts, decs):
    """NN-MBS / BP-MBS end at 3.5 dB (FER 1.34e-4 / 2.35e-4): Eb/N0 each of our decoders needs for that FER
    (log10 FER linear between bracketing TEST points) minus 3.5 dB; negative = better than the reference there."""
    import math
    out = {}
    for ref in ("NN-MBS", "BP-MBS"):
        lx, ly = ts["literature"][ref]["x"], ts["literature"][ref]["fer"]
        x0, f0 = lx[-1], ly[-1]
        out[ref] = dict(ebn0=x0, fer=f0, gap_db={})
        for d in decs:
            c = ts["curves"][d]
            xs, fs = c["x"], c["fer"]
            g = None
            for i in range(len(xs) - 1):
                if fs[i] >= f0 >= fs[i + 1]:
                    t = (math.log10(f0) - math.log10(fs[i])) / (math.log10(fs[i + 1]) - math.log10(fs[i]))
                    g = round(xs[i] + t * (xs[i + 1] - xs[i]) - x0, 4)
                    break
            out[ref]["gap_db"][d] = g
    return out


def main():
    extra = json.load(open(RES / "extra_jobs.json")) if (RES / "extra_jobs.json").exists() else {}
    jobs = dict(JOBS, **extra)
    ch = {j: dict(purpose=p, **dict(zip(("core_h", "states"), core_h(j)))) for j, p in jobs.items()}
    sel = json.load(open(RES / "selection.json"))
    ts = json.load(open(RES / "test_summary.json"))
    wsel = json.load(open(RES / "w_selection.json")) if (RES / "w_selection.json").exists() else None
    ws = {p.stem: json.load(open(p)) for p in sorted(RES.glob("wstudy_*.json"))}
    decs = [d for d in ("bsd2048rt", "bsd2048rtW", "bsd2048b256t", "bsd2048", "ec", "bsd256", "bsd256rt")
            if d in ts["per_snr"]]
    test = {d: {s: {k: ts["per_snr"][d][s][k] for k in ("fe", "frames", "fer", "fer_ci95", "no_cw", "wrong_cw",
                                                         "effort", "effort_incl_scoring", "latency_mean",
                                                         "latency_max", "peak_max")}
                for s in ts["per_snr"][d]} for d in decs}
    gains = {}
    for T, g in ts["gains"].items():
        gains[T] = {}
        for d, refs in g.items():
            gains[T][d] = {r: dict(gain_db=round(e["gain"], 4),
                                   ci95_independent=e.get("ci95_independent"),
                                   paired=(None if "paired_common_frames" not in e else
                                           dict(gain_db=e["paired_common_frames"]["gain"],
                                                ci95=e["paired_common_frames"]["ci95"])))
                           for r, e in refs.items()}
    summ = dict(
        created=time.strftime("%Y-%m-%d %H:%M:%S %Z"), study="ISIT Sec. IV-C Task 1: retuned BSD-2048, CCSDS (128,64)",
        lib=dict(repo="channel-code-lib2", branch="feature/isit-transfer-noms", commit="06e3651",
                 so_md5="26032045a3a0721e2de570a79ba45a33"),
        architecture=dict(B=2048, W0=1024, W=64, I_root=5, I_child=5, split="max_unsat", inherit_messages=True,
                          prune_score="S_alpha = bethe_msg + alpha * pm_ch", L_split=30, completion=False,
                          stop="esD5K5 (64 distinct)"),
        configs=dict(transfer=dict(alpha=2.0, ms_scale=0.75, beta=5.0, T=155),
                     b256_tuned=dict(alpha=1.0, ms_scale=0.675, beta=5.0, T=130),
                     retuned={k: sel["retuned"][k] for k in ("alpha", "ms_scale", "beta", "T")}),
        selection=dict(frozen_at=sel["frozen_at"], rule=sel.get("rule"), retuned=sel["retuned"],
                       unconstrained=sel.get("unconstrained_lowest_fer"), b256t_on_validation=sel.get("b256t_on_validation"),
                       transfer_on_validation=sel.get("transfer_on_validation"), paired_gm_ci=sel.get("paired_gm_ci")),
        w_study=dict(files=list(ws), w_selection=wsel,
                     rows={k: {W: dict(constrained=v["constrained"], fixed_point=v["fixed_point"],
                                       meaningful=v["meaningful"]) for W, v in w["rows"].items()}
                           for k, w in ws.items()}),
        test=test, required_ebn0=ts["required_ebn0"], gains=gains,
        gap_to_nnmbs_db={T: {d: (None if ts["required_ebn0"][T].get("NN-MBS") is None or
                                 ts["required_ebn0"][T].get(d) is None else
                                 round(ts["required_ebn0"][T][d] - ts["required_ebn0"][T]["NN-MBS"], 4))
                             for d in decs} for T in ts["required_ebn0"]},
        gap_to_nnmbs_at_its_last_point=last_point_gap(ts, decs),
        jobs=ch, core_h_total=round(sum(v["core_h"] for v in ch.values()), 1),
        sources=dict(selection="RESULTS/sec4c_rt2048/selection.json", test="RESULTS/sec4c_rt2048/test_summary.json",
                     w_study=[f"RESULTS/sec4c_rt2048/{k}.json" for k in ws], test_inputs=ts["sources"]))
    for p in (RES / "summary.json", DOCS / "summary.json"):
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w") as f:
            json.dump(summ, f, indent=1, default=str)
            f.write("\n")
    print("core-h", summ["core_h_total"], {j: v["core_h"] for j, v in ch.items()})
    print("gap to NN-MBS", json.dumps(summ["gap_to_nnmbs_db"]))


if __name__ == "__main__":
    main()
