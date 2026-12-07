# pylint: disable=invalid-name
"""Collects the beam <-> aSCED-48 shared-noise cross-test (sweeps/bacross_run.py shards in
RESULTS/beam_asced_cross/raw/), runs OSD-4 (sweeps/bacross_osd, = sweeps/osd/osd.cpp's exact OSD on given
frames) on every frame where the beam or aSCED-48 errs, and writes RESULTS/beam_asced_cross/summary.json +
tables.md (+ osd_snr<snr>.npz with the per-frame OSD-4 results).

Definitions (all on the SAME frames):
  beam      headline beam, every frame.
  aSCED-48  ungated ensemble; run on every frame where the beam split (root BP-5 not converged), every frame
            where BP-5 converged to a wrong word, and a 1e-3 sanity sample of the rest (assumed = BP-5 word =
            correct there; the sample checks it).
  ML error  of a decoder: its output is a valid codeword != sent with corr >= corr(sent) (the ML decoder errs
            too). ML-certain frame: the beam, aSCED-48 or OSD-4 output is a valid word != sent and more likely.
  union     (ML-select) run both (aSCED-48 only on split frames: gated semantics, BP-5 shares the beam's root
            chunk), output the valid candidate with the larger corr (= min channel discrepancy); exact ties
            between different candidates count as errors.
  fb_beam_first   beam; aSCED-48 only if the beam returns no codeword.
  fb_asced_first  BP-5 gate; split frames: aSCED-48, beam only if aSCED-48 returns no codeword.
Effort (BP iterations / frame, lib counting, S1 scoring cost NOT added: +1 BP-it-equiv per scored candidate):
  beam = sum of the beam's effort; aSCED gated = BP-5 effort on non-split frames + (5 + ensemble effort) on
  split frames; union = beam + ensemble on split frames; fb_beam_first = beam + ensemble where the beam has no
  codeword; fb_asced_first = aSCED gated + (beam effort - 5, the root chunk is shared) where aSCED-48 has no
  codeword on a split frame.
  .venv-qb/bin/python sweeps/bacross_collect.py [--osd-threads 8]
"""
import argparse
import json
import subprocess
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "RESULTS" / "beam_asced_cross"
TX = np.arange(22, 154)
ORACLE = ("SUCCESS", "ML_ERROR", "FOUND_NOT_SELECTED", "PRUNED", "SURVIVED_NOT_FOUND", "CONS_DECIMATION_WRONG",
          "CONS_CONVERGED_WRONG", "CONS_NOT_CONVERGED", "INITIAL_BP_WRONG", "EC_OTHER")
REF = {  # handoff §3 / §4.0: beam S1 W0 128 [PS 0005-08], aSCED-48 pooled, OSD-4 [OSD]
    "beam_ps": {3.0: (4.44e-4, 432, 114), 3.5: (7.28e-5, 447, 29.1), 4.0: (9.43e-6, 319, 7.84), 4.5: (1.06e-6, 300, 3.94)},
    "asced_pooled": {3.0: (3.74e-3, 794), 3.5: (4.67e-4, 725), 4.0: (4.33e-5, 970), 4.5: (2.99e-6, 353)},
    "asced_gated_bpfail": {3.0: 36.8, 3.5: 11.4, 4.0: 5.14, 4.5: 3.64},
    "asced_gated_8it": {3.0: 160, 3.5: 56.5, 4.0: 16.9, 4.5: 5.87},
}


def osd_ref(snr):
    r = json.load(open(ROOT / "RESULTS" / "osd4_5g" / f"snr{snr:.1f}" / "result.json"))
    return dict(fer=r["fer"], errors=r["errors"], trials=r["trials"], ml_lb_fer=r["ml_lower_bound_fer"])


def run_osd(llr, cw, L_c, threads):
    """Exact OSD-4 output on the given frames: returns (out_abs_tx (N,132), ml_certain, osd_error)."""
    n = len(TX)
    y = (llr[:, TX] / L_c) * (1.0 - 2.0 * cw[:, TX])
    with tempfile.TemporaryDirectory() as td:
        fi, fo = Path(td) / "y.f64", Path(td) / "o.bin"
        np.ascontiguousarray(y, dtype=np.float64).tofile(fi)
        subprocess.run([str(ROOT / "sweeps" / "bacross_osd"), "--G", str(ROOT / "sweeps/osd/data/G_tx.txt"), "--H",
                        str(ROOT / "sweeps/osd/data/H_tx.txt"), "--order", "4", "--in", str(fi), "--num",
                        str(len(y)), "--out", str(fo), "--threads", str(threads)], check=True)
        raw = np.fromfile(fo, dtype=np.uint8).reshape(len(y), 18 + n)
    flags = raw[:, 16:18].astype(bool)
    out_rel = raw[:, 18:]
    return out_rel ^ cw[:, TX], flags[:, 1], flags[:, 0]


def pm(e, N):
    return dict(errors=int(e), fer=e / N, sigma=np.sqrt(e) / N)


def load(snr):
    files = sorted((RES / "raw").glob(f"snr{snr:g}_s*.npz"))
    files = [f for f in files if ".tmp" not in f.name]
    G, I, aggs, infos = defaultdict(list), defaultdict(list), [], []
    for f in files:
        z = np.load(f)
        info = json.loads(str(z["info"]))
        infos.append(info)
        aggs.append(info["agg"])
        for k in z.files:
            if k.startswith("g_"):
                G[k[2:]].append(z[k])
            elif k.startswith("i_"):
                I[k[2:]].append(z[k])
        G["shard"].append(np.full(len(z["g_gidx"]), info["shard"]))
        I["shard"].append(np.full(len(z["i_gidx"]), info["shard"]))
    G = {k: np.concatenate(v) for k, v in G.items()}
    I = {k: np.concatenate(v) for k, v in I.items()}
    agg = {k: sum(a[k] for a in aggs) for k in aggs[0]}
    return G, I, agg, infos


def analyze(snr, threads):
    G, I, agg, infos = load(snr)
    L_c = infos[0]["L_c"]
    N = agg["frames"]
    # join interesting frames to gated flags
    gkey = {(s, g): j for j, (s, g) in enumerate(zip(G["shard"], G["gidx"]))}
    ns = ~I["sample"]
    jj = np.array([gkey[(s, g)] for s, g in zip(I["shard"][ns], I["gidx"][ns])], dtype=np.int64)
    split = G["split"][jj]
    b_ok, b_valid, a_ok, a_valid = G["b_ok"][jj], G["b_valid"][jj], G["a_ok"][jj], G["a_valid"][jj]
    b_eff, a_eff, b_or = G["b_eff"][jj].astype(np.int64), G["a_eff"][jj].astype(np.int64), G["b_oracle"][jj]
    ct, cb, ca = I["corr_truth"][ns], I["corr_b"][ns], I["corr_a"][ns]
    assert np.array_equal(b_ok, np.all(I["b_dec"][ns] == I["cw"][ns], axis=1))
    assert np.array_equal(a_ok, np.all(I["a_dec"][ns] == I["cw"][ns], axis=1))
    # every beam / aSCED error must be in the interesting set
    assert (~G["b_ok"]).sum() == (~b_ok).sum() == agg["err_beam"]
    assert (~G["a_ok"]).sum() == (~a_ok).sum() == agg["err_asced"]

    # OSD-4 on every interesting frame (incl. sanity-sample misses)
    osd_out, osd_mlc, osd_err = run_osd(I["llr"], I["cw"], L_c, threads)
    np.savez_compressed(RES / f"osd_snr{snr:g}.npz", shard=I["shard"], gidx=I["gidx"], sample=I["sample"],
                        osd_out_tx=osd_out, osd_ml_certain=osd_mlc, osd_error=osd_err)
    o_mlc, o_err = osd_mlc[ns], osd_err[ns]
    b_ml = ~b_ok & b_valid & (cb >= ct)
    a_ml = ~a_ok & a_valid & (ca >= ct)
    mlc = b_ml | a_ml | o_mlc

    def cls(mask):
        return dict(n=int(mask.sum()), n_sigma=float(np.sqrt(mask.sum())), fer=mask.sum() / N,
                    beam_ml=int((mask & b_ml).sum()), asced_ml=int((mask & a_ml).sum()),
                    ml_certain=int((mask & mlc).sum()), osd4_wrong=int((mask & o_err).sum()),
                    beam_no_codeword=int((mask & ~b_valid).sum()), asced_no_codeword=int((mask & ~a_valid).sum()),
                    beam_oracle=dict(Counter(ORACLE[int(o)] if o >= 0 else "n/a" for o in b_or[mask])))

    both = ~b_ok & ~a_ok
    overlap = dict(beam_wrong=cls(~b_ok), asced_wrong=cls(~a_ok), both_wrong=cls(both),
                   beam_only_wrong=cls(~b_ok & a_ok), asced_only_wrong=cls(b_ok & ~a_ok),
                   both_wrong_same_output=int((both & np.all(I["b_dec"][ns] == I["a_dec"][ns], axis=1)).sum()),
                   bp5_converged_wrong=int((~split & ~b_ok).sum()),
                   bp5_converged_wrong_asced_ok=int((~split & ~b_ok & a_ok).sum()))

    # combinations (gated: aSCED-48 only on split frames)
    a_val = a_valid & split
    pick_a = a_val & (~b_valid | (ca > cb))
    tie = a_val & b_valid & (ca == cb) & (a_ok != b_ok)
    union_err = ~(np.where(pick_a, a_ok, b_valid & b_ok) & ~tie)
    fbb_err = ~np.where(b_valid, b_ok, a_val & a_ok)
    fba_err = ~np.where(~split, b_ok, np.where(a_valid, a_ok, b_valid & b_ok))
    assert union_err.sum() == agg["err_union"] and fbb_err.sum() == agg["err_fb_beam_first"]
    assert fba_err.sum() == agg["err_fb_asced_first"]
    # aSCED alone under the same BP-5 gate (the gated decoder outputs the BP-5 word when it converged)
    a_gated_err = np.where(split, ~a_ok, ~b_ok)

    # effort
    gs = G["split"]
    Ga_eff, Gb_eff = G["a_eff"].astype(np.int64), G["b_eff"].astype(np.int64)
    n_split = int(gs.sum())
    asced_gated_sum = agg["nongated_b_eff_sum"] + 5 * n_split + int(Ga_eff[gs].sum())
    eff = dict(
        beam=agg["b_eff_sum_all"] / N,
        beam_latency=agg["b_lat_sum_all"] / N,
        asced_gated_bp5=asced_gated_sum / N,
        asced_ungated_est=(Ga_eff[gs].sum() + (agg["sample_a_eff_sum"] / max(agg["sample_frames"], 1))
                           * agg["nongated_frames"]) / N,
        union=(agg["b_eff_sum_all"] + int(Ga_eff[gs].sum())) / N,
        fb_beam_first=(agg["b_eff_sum_all"] + int(Ga_eff[gs & ~G["b_valid"]].sum())) / N,
        fb_asced_first=(asced_gated_sum + int((Gb_eff[gs & ~G["a_valid"]] - 5).sum())) / N,
        asced_ensemble_per_split_frame=float(Ga_eff[gs].mean()),
        beam_per_split_frame=float(Gb_eff[gs].mean()),
        frac_split=n_split / N,
        frac_beam_no_codeword=float((gs & ~G["b_valid"]).sum() / N),
        frac_asced_no_codeword_split=float((gs & ~G["a_valid"]).sum() / N),
    )

    def comb(err):
        d = pm(int(err.sum()), N)
        d.update(ml_certain=int((err & mlc).sum()), decoder_ml=int((err & (b_ml | a_ml)).sum()))
        return d

    # cheaper union: aSCED-48 only on split frames where the beam spent > X BP iterations (beam struggled)
    trig = {}
    for X in (50, 200, 1000, 2000, 5000, 10000, 20000):
        run_a = split & (b_eff > X)
        pa = run_a & a_valid & (~b_valid | (ca > cb))
        ti = run_a & a_valid & b_valid & (ca == cb) & (a_ok != b_ok)
        e = ~(np.where(pa, a_ok, b_valid & b_ok) & ~ti)
        d = comb(e)
        d["effort"] = (agg["b_eff_sum_all"] + int(Ga_eff[gs & (Gb_eff > X)].sum())) / N
        d["frac_asced_run"] = float((gs & (Gb_eff > X)).sum() / N)
        trig[str(X)] = d
    combos = dict(beam=comb(~b_ok), asced_ungated=comb(~a_ok), asced_gated_bp5=comb(a_gated_err),
                  union=comb(union_err), fb_beam_first=comb(fbb_err), fb_asced_first=comb(fba_err),
                  union_ties=int(tie.sum()), ml_certain_any=comb(mlc), union_if_beam_effort_gt=trig)
    out = dict(snr=snr, frames=N, shards=len(infos), L_c=L_c, wall_core_hours=sum(
        i["wall_seconds"] * i["num_threads"] for i in infos) / 3600, final=all(i["final"] for i in infos),
               sanity_sample=dict(frames=agg["sample_frames"], asced_wrong=agg["sample_a_wrong"],
                                  asced_wrong_osd_ml_certain=int((osd_mlc[~ns]).sum())),
               overlap=overlap, combos=combos, effort=eff, osd4_ref=osd_ref(snr),
               reference=dict(beam_ps=REF["beam_ps"][snr], asced_pooled=REF["asced_pooled"][snr],
                              asced_gated_bpfail_effort=REF["asced_gated_bpfail"][snr],
                              asced_gated_8it_effort=REF["asced_gated_8it"][snr]),
               osd4_on_error_frames=dict(frames=int(ns.sum()), osd_wrong=int(o_err.sum()),
                                         osd_ml_certain=int(o_mlc.sum())))
    return out


def fmt(x):
    return f"{x:.3g}"


def tables(res):
    L = ["## Overlap on identical frames (counts, +-1 sigma = sqrt(n))", "",
         "| Eb/N0 | frames | FER beam (FE) | FER aSCED-48 (FE) | both wrong | beam-only wrong | aSCED-only wrong | "
         "ML-certain (any decoder or OSD-4 finds a more likely word) |", "|---|---|---|---|---|---|---|---|"]
    for r in res:
        o, c = r["overlap"], r["combos"]
        L.append(f"| {r['snr']:g} | {r['frames']:.4g} | {fmt(c['beam']['fer'])} ({c['beam']['errors']}) | "
                 f"{fmt(c['asced_ungated']['fer'])} ({c['asced_ungated']['errors']}) | "
                 + " | ".join(f"{o[k]['n']} +- {o[k]['n_sigma']:.0f}" for k in
                              ("both_wrong", "beam_only_wrong", "asced_only_wrong"))
                 + f" | {c['ml_certain_any']['errors']} |")
    L += ["", "## ML shares per class (decoder's own output valid and more likely than sent / ML-certain frame)", "",
          "| Eb/N0 | beam wrong: beam ML / ML-cert. | aSCED wrong: aSCED ML / ML-cert. | both: beam ML / aSCED ML / "
          "ML-cert. | beam-only: beam ML / ML-cert. | aSCED-only: aSCED ML / ML-cert. |", "|---|---|---|---|---|---|"]
    for r in res:
        o = r["overlap"]

        def s(k, *f):
            n = o[k]["n"]
            return " / ".join(f"{o[k][x]} ({100 * o[k][x] / max(n, 1):.0f}%)" for x in f)
        L.append(f"| {r['snr']:g} | {s('beam_wrong', 'beam_ml', 'ml_certain')} | "
                 f"{s('asced_wrong', 'asced_ml', 'ml_certain')} | {s('both_wrong', 'beam_ml', 'asced_ml', 'ml_certain')}"
                 f" | {s('beam_only_wrong', 'beam_ml', 'ml_certain')} | {s('asced_only_wrong', 'asced_ml', 'ml_certain')} |")
    L += ["", "## Combinations (FER (FE) · effort BP it/frame; S1 scoring not added: +1 BP-it-equiv per scored "
              "candidate)", "",
          "| Eb/N0 | beam | aSCED-48 (BP-5 gated) | union / ML-select | fallback beam->aSCED | fallback aSCED->beam | "
          "OSD-4 ref | union/beam | union/aSCED | union/OSD-4 | fbB/beam |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in res:
        c, e, ref = r["combos"], r["effort"], r["osd4_ref"]

        def ce(k, ek):
            return f"{fmt(c[k]['fer'])} ({c[k]['errors']}) · {e[ek]:.3g}"

        def ratio(a, b, fb=None):
            ea, eb = c[a]["errors"], c[b]["errors"] if fb is None else None
            fa = c[a]["fer"]
            fbv = c[b]["fer"] if fb is None else fb
            rel = np.sqrt(1 / ea + (1 / eb if eb else 1 / 300))
            return f"{fa / fbv:.3f} ± {fa / fbv * rel:.3f}"
        L.append(f"| {r['snr']:g} | {ce('beam', 'beam')} | {ce('asced_gated_bp5', 'asced_gated_bp5')} | "
                 f"{ce('union', 'union')} | {ce('fb_beam_first', 'fb_beam_first')} | "
                 f"{ce('fb_asced_first', 'fb_asced_first')} | {fmt(ref['fer'])} ({ref['errors']}) | "
                 f"{ratio('union', 'beam')} | {ratio('union', 'asced_ungated')} | "
                 f"{ratio('union', None, ref['fer'])} | {ratio('fb_beam_first', 'beam')} |")
    L += ["", "## Cheaper union: aSCED-48 only on split frames where the beam spent > X BP it (FER (FE) / effort / "
              "fraction of frames running aSCED-48)", "",
          "| Eb/N0 | " + " | ".join(f"X={x}" for x in res[0]["combos"]["union_if_beam_effort_gt"]) + " |",
          "|---|" + "---|" * len(res[0]["combos"]["union_if_beam_effort_gt"])]
    for r in res:
        L.append(f"| {r['snr']:g} | " + " | ".join(
            f"{fmt(d['fer'])} ({d['errors']}) / {d['effort']:.3g} / {d['frac_asced_run']:.2g}"
            for d in r["combos"]["union_if_beam_effort_gt"].values()) + " |")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--osd-threads", type=int, default=8)
    ap.add_argument("--snrs", default="3.0,3.5,4.0,4.5")
    a = ap.parse_args()
    res = []
    for snr in map(float, a.snrs.split(",")):
        if not list((RES / "raw").glob(f"snr{snr:g}_s*.npz")):
            continue
        r = analyze(snr, a.osd_threads)
        res.append(r)
        print(json.dumps({k: r[k] for k in ("snr", "frames", "final", "wall_core_hours", "sanity_sample")}),
              flush=True)
    json.dump(res, open(RES / "summary.json", "w"), indent=2, default=float)
    t = tables(res)
    (RES / "tables.md").write_text(t)
    print(t)


if __name__ == "__main__":
    main()
