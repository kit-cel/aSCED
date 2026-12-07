# pylint: disable=invalid-name
"""Collects RESULTS/trig_union/raw (sweeps/trigunion_run.py) -> RESULTS/trig_union/summary.json + tables.md.

Per SNR and threshold X in (100, 200, 400) [200 = the a-priori rule, 100/400 = sensitivity], all on the SAME
fresh frames (seed 20261207):
  union FER (FE), beam FER on the same frames, ratio union/beam +-1 sigma (paired, delta method with independent
  Poisson counts c = both wrong, f = fixed by the trigger (beam wrong, union right), br = broken (beam right,
  union wrong)), trigger rate, effort (BP it/frame, lib counting: beam effort on every frame + aSCED-48 ensemble
  effort on triggered frames; S1 scoring NOT added: +1 BP-it-equiv per scored candidate), x OSD-4
  (RESULTS/osd4_5g, independent frames, sigma from both counts), and the post-hoc values of
  RESULTS/beam_asced_cross (X = 200) for comparison.
OSD-4 (sweeps/bacross_osd) on every union-error frame (X = 200) -> ML-certain share.
  .venv-qb/bin/python sweeps/trigunion_collect.py [--osd-threads 8]
"""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from bacross_collect import ORACLE, osd_ref, run_osd

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "RESULTS" / "trig_union"
CROSS = json.load(open(ROOT / "RESULTS" / "beam_asced_cross" / "summary.json"))
TX = np.arange(22, 154)
THRESHOLDS = (100, 200, 400)


def load(snr):
    files = sorted(f for f in (RES / "raw").glob(f"snr{snr:g}_s*.npz") if ".tmp" not in f.name)
    T, I, aggs, infos = defaultdict(list), defaultdict(list), [], []
    for f in files:
        z = np.load(f)
        info = json.loads(str(z["info"]))
        infos.append(info)
        aggs.append(info["agg"])
        for k in z.files:
            if k[:2] in ("t_", "i_"):
                (T if k[0] == "t" else I)[k[2:]].append(z[k])
        T["shard"].append(np.full(len(z["t_gidx"]), info["shard"]))
        I["shard"].append(np.full(len(z["i_gidx"]), info["shard"]))
    T = {k: np.concatenate(v) for k, v in T.items()}
    I = {k: np.concatenate(v) for k, v in I.items()}
    agg = {k: sum(a[k] for a in aggs) for k in aggs[0]}
    return T, I, agg, infos


def ratio_paired(c, f, br):
    B, U = c + f, c + br
    if B == 0:
        return float("nan"), float("nan")
    r = U / B
    var = c * ((f - br) / B ** 2) ** 2 + br * (1 / B) ** 2 + f * (U / B ** 2) ** 2
    return r, float(np.sqrt(var))


def union_err(m, T):
    pick_a = m & T["a_valid"] & (~T["b_valid"] | (T["corr_a"] > T["corr_b"]))
    tie = m & T["a_valid"] & T["b_valid"] & (T["corr_a"] == T["corr_b"]) & (T["a_ok"] != T["b_ok"])
    return ~(np.where(pick_a, T["a_ok"], T["b_valid"] & T["b_ok"]) & ~tie), pick_a, tie


def analyze(snr, threads, H):
    T, I, agg, infos = load(snr)
    seeds = {i["seed"] for i in infos}
    assert len(seeds) == 1 and 20261204 not in seeds, seeds
    assert len({i["shard"] for i in infos}) == len(infos)
    N, B = agg["frames"], agg["err_beam"]
    L_c = infos[0]["L_c"]
    osd = osd_ref(snr)
    cross = next((r for r in CROSS if abs(r["snr"] - snr) < 1e-9), None)
    beff = T["b_eff"].astype(np.int64)
    aeff = T["a_eff"].astype(np.int64)
    out = dict(snr=snr, frames=N, shards=len(infos), seed=infos[0]["seed"], L_c=L_c,
               final=all(i["final"] for i in infos),
               wall_core_hours=sum(i["wall_seconds"] * i["num_threads"] for i in infos) / 3600,
               core_hours_beam=sum(i["agg"]["t_beam"] * i["num_threads"] for i in infos) / 3600,
               core_hours_asced=sum(i["agg"]["t_asced"] * i["num_threads"] for i in infos) / 3600,
               beam=dict(errors=B, fer=B / N, effort=agg["b_eff_sum_all"] / N, latency=agg["b_lat_sum_all"] / N,
                         frac_split=agg["n_split"] / N),
               osd4_ref=osd, thresholds={})
    for X in THRESHOLDS:
        m = beff > X
        ue, pick_a, tie = union_err(m, T)
        fixed = int((m & ~T["b_ok"] & ~ue).sum())
        broken = int((m & T["b_ok"] & ue).sum())
        U = B - fixed + broken
        assert U == agg[f"err_union_{X}"], (X, U, agg[f"err_union_{X}"])
        assert int(m.sum()) == agg[f"n_trig_{X}"]
        r, rs = ratio_paired(B - fixed, fixed, broken)
        fer = U / N
        x_osd = fer / osd["fer"]
        x_osd_s = x_osd * np.sqrt(1 / max(U, 1) + 1 / osd["errors"])
        d = dict(errors=U, fer=fer, sigma=np.sqrt(U) / N, ratio_to_beam=r, ratio_sigma=rs, fixed=fixed,
                 broken=broken, both_wrong=B - fixed, ties=int(tie.sum()),
                 trigger_rate=int(m.sum()) / N, effort=(agg["b_eff_sum_all"] + int(aeff[m].sum())) / N,
                 asced_effort_per_triggered=float(aeff[m].mean()) if m.any() else 0.0,
                 beam_effort_per_triggered=float(beff[m].mean()) if m.any() else 0.0,
                 x_osd4=x_osd, x_osd4_sigma=x_osd_s,
                 fixed_beam_oracle=dict(Counter(ORACLE[int(o)] for o in T["b_oracle"][m & ~T["b_ok"] & ~ue])),
                 remaining_beam_wrong_untriggered=int(B - (m & ~T["b_ok"]).sum()))
        if cross is not None and str(X) in cross["combos"]["union_if_beam_effort_gt"]:
            c = cross["combos"]["union_if_beam_effort_gt"][str(X)]
            z = (fer - c["fer"]) / np.sqrt(fer / N + c["fer"] / cross["frames"])
            d["post_hoc"] = dict(fer=c["fer"], errors=c["errors"], effort=c["effort"], trigger_rate=c["frac_asced_run"],
                                 ratio_to_beam=c["errors"] / cross["combos"]["beam"]["errors"], z_new_minus_old=z)
        out["thresholds"][str(X)] = d
    # OSD-4 on the union errors of the a-priori rule (X = 200): ML-certain share
    X = 200
    tkey = {(s, g): j for j, (s, g) in enumerate(zip(T["shard"], T["gidx"]))}
    jt = np.array([tkey.get((s, g), -1) for s, g in zip(I["shard"], I["gidx"])], dtype=np.int64)
    trig = (jt >= 0) & (I["b_eff"].astype(np.int64) > X)
    ue_t, pick_t, _ = union_err(beff > X, T)
    b_ok_i = np.all(I["b_dec"] == I["cw"], axis=1)
    uerr = np.where(trig, ue_t[np.maximum(jt, 0)], ~b_ok_i)
    pick = trig & pick_t[np.maximum(jt, 0)]
    assert uerr.sum() == out["thresholds"][str(X)]["errors"]
    sel = np.flatnonzero(uerr)
    if sel.size:
        dec = np.where(pick[sel, None], I["a_dec"][sel], I["b_dec"][sel])
        llr, cw = I["llr"][sel], I["cw"][sel]
        valid = ~np.any((dec.astype(np.int64) @ H.T.astype(np.int64)) % 2, axis=1)
        corr = lambda x: ((1.0 - 2.0 * x[:, TX]) * llr[:, TX]).sum(axis=1)  # noqa: E731
        dec_ml = valid & (corr(dec) >= corr(cw))
        _, osd_mlc, osd_err = run_osd(llr, cw, L_c, threads)
        out["union200_errors_ml"] = dict(errors=int(sel.size), decoder_ml=int(dec_ml.sum()),
                                         ml_certain=int((dec_ml | osd_mlc).sum()), osd4_wrong=int(osd_err.sum()),
                                         no_codeword=int((~valid).sum()))
    return out


def fmt(x):
    return f"{x:.3g}"


def tables(res):
    L = ["## Effort-triggered union, fresh frames (seed 20261207), a-priori threshold X = 200", "",
         "| Eb/N0 | frames | union FER (FE) | beam FER (FE), same frames | union/beam | fixed / broken | trigger rate "
         "| effort union (beam alone) | x OSD-4 | post-hoc (cross study) FER (FE), union/beam |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for r in res:
        d, b = r["thresholds"]["200"], r["beam"]
        ph = d.get("post_hoc")
        L.append(f"| {r['snr']:g} | {r['frames']:.3g} | {fmt(d['fer'])} ({d['errors']}) | {fmt(b['fer'])} "
                 f"({b['errors']}) | {d['ratio_to_beam']:.3f} ± {d['ratio_sigma']:.3f} | {d['fixed']} / "
                 f"{d['broken']} | {d['trigger_rate']:.2e} | {d['effort']:.3g} ({b['effort']:.3g}, "
                 f"+{100 * (d['effort'] / b['effort'] - 1):.0f}%) | {d['x_osd4']:.2f} ± {d['x_osd4_sigma']:.2f} | "
                 + (f"{fmt(ph['fer'])} ({ph['errors']}), {ph['ratio_to_beam']:.3f}; z = {ph['z_new_minus_old']:+.2f}"
                    if ph else "-") + " |")
    L += ["", "## Threshold sensitivity (same frames): union FER (FE) / union/beam / fixed-broken / trigger rate / "
          "effort", "", "| Eb/N0 | " + " | ".join(f"X = {x}" for x in THRESHOLDS) + " |",
          "|---|" + "---|" * len(THRESHOLDS)]
    for r in res:
        L.append(f"| {r['snr']:g} | " + " | ".join(
            f"{fmt(d['fer'])} ({d['errors']}) / {d['ratio_to_beam']:.3f} ± {d['ratio_sigma']:.3f} / "
            f"{d['fixed']}-{d['broken']} / {d['trigger_rate']:.2e} / {d['effort']:.3g}"
            for d in (r["thresholds"][str(x)] for x in THRESHOLDS)) + " |")
    L += ["", "## Bookkeeping", "", "| Eb/N0 | shards | final | core-h (beam / aSCED-48) | split rate | beam latency "
          "| aSCED-48 eff./triggered frame (X=200) | union errors X=200: decoder-ML / ML-certain / OSD-4 wrong / no codeword |",
          "|---|---|---|---|---|---|---|---|"]
    for r in res:
        d, m = r["thresholds"]["200"], r.get("union200_errors_ml", {})
        L.append(f"| {r['snr']:g} | {r['shards']} | {r['final']} | {r['wall_core_hours']:.1f} "
                 f"({r['core_hours_beam']:.1f} / {r['core_hours_asced']:.1f}) | {r['beam']['frac_split']:.4f} | "
                 f"{r['beam']['latency']:.3g} | {d['asced_effort_per_triggered']:.0f} | "
                 f"{m.get('decoder_ml', '-')} / {m.get('ml_certain', '-')} / {m.get('osd4_wrong', '-')} / "
                 f"{m.get('no_codeword', '-')} |")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--osd-threads", type=int, default=8)
    ap.add_argument("--snrs", default="3.5,4.0,4.5")
    a = ap.parse_args()
    import bacross_common as bc  # noqa: E402  pylint: disable=import-outside-toplevel  (chdir's to the repo root)
    H = bc.beam_config(4.0)[0]["H"]
    res = []
    for snr in map(float, a.snrs.split(",")):
        if not list((RES / "raw").glob(f"snr{snr:g}_s*.npz")):
            continue
        res.append(analyze(snr, a.osd_threads, H))
        print(json.dumps({k: res[-1][k] for k in ("snr", "frames", "final", "wall_core_hours")}), flush=True)
    json.dump(res, open(RES / "summary.json", "w"), indent=2, default=float)
    t = tables(res)
    (RES / "tables.md").write_text(t)
    print(t)


if __name__ == "__main__":
    main()
