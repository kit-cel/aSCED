# pylint: disable=invalid-name
"""Collects the ISIT extension runs into RESULTS/isit_extension/{summary.json, tables.md, README.md}:
  B  "Ye et al. as-is" 5G 2.0..4.5 dB         (job isit_ext 607704 rows 1-6,  sweeps/isit_ext_manifest.csv)
  C  5G 2.0 / 2.5 dB headline / peak 64 / 32  (job isit_ext 607704 rows 7-12)
     + effort-triggered union beam + aSCED-48 2.0 / 2.5 / 3.0 dB (job 607705, sweeps/isit_trigunion_run.py,
       RESULTS/isit_extension/trig_union/raw; analysis = sweeps/trigunion_collect.analyze on that directory)
  D  CCSDS T = 155: A on (256,128) 2.0 dB and (128,64) 2.5 dB, G on (256,128) 2.0 dB (rows 13-15)
References for B: headline T = 155 of this batch (C at 2.0 / 2.5 dB, RESULTS/isit_ablation v00 at 3.0 / 4.0 dB) and
RESULTS/beam_cap rows 0010 / 0012 (headline, T = 1000 = identical decoder at 5G, D6) at 3.5 / 4.5 dB; OSD-4 from
RESULTS/osd4_5g (independent frames).
  .venv-isit/bin/python sweeps/isit_ext_collect.py [--osd]   (--osd: OSD-4 on every X = 200 union error, ML share)
"""
import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from isit_abl_collect import JOBS, LIB, ROOT, SW, fmt, load_dir, load_task, ratio, task_table  # noqa: E402

OUT = ROOT / "RESULTS" / "isit_extension"
TU_SNRS = (2.0, 2.5, 3.0)


def osd(snr):
    p = ROOT / "RESULTS" / "osd4_5g" / f"snr{snr:.1f}" / "result.json"
    if not p.exists():
        return None
    r = json.load(open(p))
    return dict(fer=r["fer"], fe=r["errors"], trials=r["trials"])


def headline_ref(snr, ext):
    x = next((x for x in ext if x["group"] == "C" and x["variant"] == "headline" and x["snr"] == snr), None)
    if x:
        return x, "this batch (C, T 155)"
    abl = ROOT / "RESULTS" / "isit_ablation" / "raw"
    d = next(iter(sorted(abl.glob(f"*_v00_headline_*_snr{snr:g}"))), None) if abl.exists() else None
    if d and (d / "result.json").exists():
        return load_task(d), "isit_ablation v00 (T 155, other seed)"
    d = {3.0: "0009", 3.5: "0010", 4.0: "0011", 4.5: "0012"}.get(snr)
    if d:
        dd = next((ROOT / "RESULTS" / "beam_cap").glob(f"{d}_H_c_*"))
        r = json.load(open(dd / "result.json"))
        ps = r["oracle"]["prune_stats"]
        t = r["trials"]
        sc = sum(ps["scored_candidates_post_sum"].values()) / t
        return dict(fer=r["fer"], fe=r["errors"], effort_incl=r["average_beam_search_effort"] + sc,
                    task=dd.name), f"beam_cap {dd.name} (T 1000 = T 155 at 5G, D6)"
    return None, None


def trig_union(do_osd):
    raw = OUT / "trig_union" / "raw"
    if not raw.exists():
        return [], ["trig_union: no raw data"]
    import numpy as np
    import trigunion_collect as tc
    tc.RES = OUT / "trig_union"
    tc.CROSS = []
    tc.osd_ref = lambda snr: (lambda o: dict(fer=o["fer"], errors=o["fe"], trials=o["trials"]))(osd(snr))
    if not do_osd:
        tc.run_osd = lambda llr, cw, L_c, threads: (None, np.zeros(len(llr), bool), np.zeros(len(llr), bool))
    import bacross_common as bc
    H = bc.pc.make(64, 128, 3.0)[0]["H"]
    res, notes = [], []
    for snr in TU_SNRS:
        if not list(raw.glob(f"snr{snr:g}_s*.npz")):
            notes.append(f"trig_union {snr:g} dB: missing")
            continue
        r = tc.analyze(snr, 8, H)
        r["osd_on_union_errors"] = do_osd
        res.append(r)
    return res, notes


README = """# ISIT extension runs: "Ye et al. as-is", low-SNR 5G points, CCSDS low-SNR points

Lib: {lib}. Target 300 FE per point (frame cap 1e10, safety only), 32 threads, fresh seeds (B: 20261211NN,
C: 20261212NN, D: 20261213NN with NN = 10*EbN0; trigger union: 20261214). Jobs: isit_ext {job} (15 tasks,
sweeps/isit_ext_manifest.csv), isit_ext {jobtu} (3 tasks, trigger union, sweeps/isit_tu_manifest.csv).
Scripts: sweeps/generate_isit_manifests.py, sweeps/isit_task_runner.py, sweeps/isit_array.sbatch,
sweeps/isit_trigunion_run.py, sweeps/isit_tu_array.sbatch, sweeps/isit_ext_collect.py.

## B. Published beam search applied as-is (Ye, Wecker, Delfosse, arXiv:2512.07057 v2, Sec. II + App. B Alg. 3)

| element | paper | here (lib option) |
|---|---|---|
| root | standard BP for initial_iters, return if it converges | NMSA BP 5 it (root gate 5, = headline) |
| split rule | VN with min abs(sum_t LLR_j(t)) over the round's BP iterations (Alg. 3 l. 9, 26), all unmasked VNs | split_policy min_abs_sum_llr (NEW lib option), all 154 VNs incl. punctured |
| clamp | masked BP: node fixed, its messages removed, syndrome adjusted | clamp_llr 1e6 (hard prior; under min-sum the clamped VN only contributes its sign = masking) |
| per-round BP | iters_per_round masked BP, warm start from the parent's messages | 5 NMSA it per chunk, warm start |
| score / prune | sum over unmasked VNs of abs(sum_t LLR_j(t)) / iters; keep the beam_width largest after the children ran (l. 27, 30) | prune_score qbeam at every prune, after_chunk |
| width | beam_width; next set = 2 x beam_width children, all run BP before the prune | W = W0 = 128 -> peak 256 concurrent decoders (= headline B) |
| stop | num_results = 1 (their main configs): return the first valid solution | target_converged 1 (no esD5K5) |
| budget | initial_iters + max_rounds x iters_per_round | T = 155 = 5 + 30 x 5 |

Deviations forced by the lib / setting: (1) BP is our NMSA 0.75 flooding, not their min-sum variant, and 5 it per
round (their configs use 20-30) so that T = 155 as for every decoder here. (2) Their tc1 returns the first child
that converges in their exploration order (paths sorted by score); the lib finishes the round and outputs the
min-D codeword among the paths that converged in that round (equal to theirs unless >= 2 distinct codewords appear
in the same round; slightly favours them). (3) Masking via a 1e6 prior instead of removing the node (same signs
under min-sum; a clamp can in principle be overridden only if the c2v sum exceeds 1e6). (4) Output on failure: the
best active path (a frame error either way). (5) Score / split sums use LLR_total = channel + c2v (their posterior).

## C. Low-SNR 5G extension: headline (B 256), fixed peak 64 (W = W0 = 32), fixed peak 32 (W = W0 = 16), T = 155,
same seed per SNR across the three; trigger union (headline beam with T = 155 + aSCED-48 on frames with beam
effort > X = 200, a priori; 100 / 400 sensitivity) at 2.0 / 2.5 / 3.0 dB, fixed frame budgets 2e5 / 1e6 / 2e6
(no stopping-rule bias), analysis code = sweeps/trigunion_collect.analyze.

## D. CCSDS at T = 155: A = S1 W0 128 (peak 256) on (256,128) 2.0 dB and (128,64) 2.5 dB; G = S1 W0 1024 (peak
2048) on (256,128) 2.0 dB (same seed as A on that code).
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--osd", action="store_true")
    a = ap.parse_args()
    ext, missing = load_dir(OUT / "raw", SW / "isit_ext_manifest.csv")
    L, summary = [], dict(lib=LIB, jobs=JOBS, tasks=ext, missing=missing)
    # B
    L += ["## B. Ye et al. as-is vs headline", "",
          "| Eb/N0 | Ye as-is FER (FE) | headline FER (FE) [source] | Ye / headline ±1σ | x OSD-4 | effort incl. "
          "scoring (headline) | peak | lost 1st / later prune / SNF / ML (frac. FE) | flag |",
          "|---|---|---|---|---|---|---|---|---|"]
    summary["B"] = []
    for x in sorted((x for x in ext if x["group"] == "B"), key=lambda x: x["snr"]):
        ref, src = headline_ref(x["snr"], ext)
        r, s = ratio(x["fer"], x["fe"], ref["fer"], ref["fe"]) if ref else (float("nan"),) * 2
        o = osd(x["snr"])
        xo = x["fer"] / o["fer"] if o else float("nan")
        f = x["err_frac"]
        L.append(f"| {x['snr']:g} | {fmt(x['fer'])} ({x['fe']}) | "
                 f"{fmt(ref['fer']) if ref else '–'} ({ref['fe'] if ref else '–'}) [{src}] | {fmt(r)} ± {fmt(s, 2)} "
                 f"| {fmt(xo)} | {fmt(x['effort_incl'])} ({fmt(ref['effort_incl']) if ref else '–'}) | "
                 f"{x['peak_max']} | {f['lost_first_prune']:.2f} / {f['lost_later_prune']:.2f} / "
                 f"{f['SURVIVED_NOT_FOUND']:.2f} / {f['ML_ERROR']:.2f} | {x['flag']} |")
        summary["B"].append(dict(snr=x["snr"], task=x["task"], ratio_to_headline=r, sigma=s, headline_source=src,
                                 x_osd4=xo))
    L.append("")
    # C
    L += ["## C. Low-SNR 5G (ratios vs headline B 256, same seed)", ""]
    for snr in (2.0, 2.5):
        rs = [x for x in ext if x["group"] == "C" and x["snr"] == snr]
        ref = next((x for x in rs if x["variant"] == "headline"), None)
        if rs:
            L += [f"### {snr:g} dB", ""] + task_table(rs, ref, "headline") + [""]
    tu, notes = trig_union(a.osd)
    summary["trig_union"] = tu
    if tu:
        L += ["### Effort-triggered union (X = 200 a priori; fresh frames, seed 20261214)", "",
              "| Eb/N0 | frames | union FER (FE) | beam FER (FE), same frames | union / beam (paired) | fixed / broken |"
              " trigger rate | effort union (beam) | x OSD-4 | X = 100 / 400 union FE | core-h |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in tu:
            d, b = r["thresholds"]["200"], r["beam"]
            L.append(f"| {r['snr']:g} | {r['frames']:.3g} | {fmt(d['fer'])} ({d['errors']}) | {fmt(b['fer'])} "
                     f"({b['errors']}) | {d['ratio_to_beam']:.3f} ± {d['ratio_sigma']:.3f} | {d['fixed']} / "
                     f"{d['broken']} | {d['trigger_rate']:.3g} | {fmt(d['effort'])} ({fmt(b['effort'])}) | "
                     f"{fmt(d['x_osd4'])} ± {fmt(d['x_osd4_sigma'], 2)} | {r['thresholds']['100']['errors']} / "
                     f"{r['thresholds']['400']['errors']} | {r['wall_core_hours']:.1f}"
                     f"{'' if r['final'] else ' (NOT FINAL)'} |")
        L.append("")
    L += [f"- {n}" for n in notes]
    # D
    rs = [x for x in ext if x["group"] == "D"]
    if rs:
        L += ["## D. CCSDS, T = 155", ""] + task_table(rs, None, "–") + [""]
        a_ = next((x for x in rs if x["pcm"] == "CCSDS256" and x["variant"].startswith("A")), None)
        g_ = next((x for x in rs if x["variant"].startswith("G")), None)
        if a_ and g_:
            r, s = ratio(g_["fer"], g_["fe"], a_["fer"], a_["fe"])
            L += [f"CCSDS(256,128) 2.0 dB: G / A FER = {r:.3f} ± {s:.3f} (same seed), effort incl. scoring "
                  f"{fmt(g_['effort_incl'])} vs {fmt(a_['effort_incl'])}", ""]
            summary["D_G_over_A"] = dict(ratio=r, sigma=s)
    if missing:
        L += ["Missing tasks: " + ", ".join(f"{m['row']} {m['variant']} {m['pcm']} {m['snr']:g} dB"
                                            for m in missing), ""]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "tables.md").write_text("\n".join(L) + "\n")
    json.dump(summary, open(OUT / "summary.json", "w"), indent=1, default=float)
    (OUT / "README.md").write_text(README.format(lib=LIB, job=JOBS["isit_ext"], jobtu=JOBS["isit_ext_trigunion"])
                                   + "\n## Results\n(generated by sweeps/isit_ext_collect.py; also tables.md, "
                                   "summary.json)\n\n" + "\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
