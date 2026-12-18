# pylint: disable=invalid-name
"""Collects RESULTS/isit_revision/beam/raw (sweeps/isit_rev_beam_run.py) into summary.json + summary.md:
  points  per (variant, snr), shards merged (disjoint batch ranges asserted): FE, FER + Clopper-Pearson 95% CI,
          effort BP-only / incl. S1 scoring (mean, p50 / p99 / p99.9 / max, exact from the merged histograms),
          peak concurrency (mean, p99, max), split fraction, latency max, scored candidates per prune step
          (frames reaching step s, mean / max candidates), error classes; flags points with < 300 FE (< 200 = bad)
          and prints the batches a top-up shard would need.
  pairs   same frames (common batches of the two variants; per-frame records restricted by batch):
          v00 (B256) vs v10_tc8 at 3.0 dB, v00 vs v02_nostate at 4.0 dB, T105 vs T155 at 3.0 / 4.0 dB,
          union vs its own beam; discordant counts n10 = only-A-wrong, n01 = only-B-wrong, exact McNemar p
          (two-sided binomial on the discordant pairs), FER ratio A/B = (n11 + n10) / (n11 + n01) with an exact
          conditional 95% CI (Clopper-Pearson on n10 | n10 + n01 mapped to the ratio with n11 and n10 + n01 fixed),
          paired effort (BP-only, incl. scoring) on the same frames; the split-frame sets must coincide (same root).
  union   union FE / FER, rescued / new errors, trigger fraction, effort beam BP-only / beam incl. scoring / aSCED /
          total; cross-check: the union run's beam vs the standalone B256 run on the common batches (identical
          error sets and efforts expected: bit-identical builds).
  .venv-isit/bin/python sweeps/isit_rev_beam_collect.py [--root RESULTS/isit_revision/beam]
NOT `uv run`.
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy import stats

PAIRS = [("B256", "v10_tc8", 3.0, "Table I: headline vs tc8"),
         ("B256", "v02_nostate", 4.0, "Table I: headline vs state VNs excluded"),
         ("B256_T105", "B256", 3.0, "T105 vs T155"), ("B256_T105", "B256", 4.0, "T105 vs T155")]
REC_FIELDS = ("gid", "ok", "conv", "outcome", "effort", "scored", "latency", "peak", "n_splits", "n_rounds", "n_prune")


def cp_ci(k, n, a=0.05):
    lo = stats.beta.ppf(a / 2, k, n - k + 1) if k > 0 else 0.0
    hi = stats.beta.ppf(1 - a / 2, k + 1, n - k) if k < n else 1.0
    return float(lo), float(hi)


def pct(h, qs=(50, 99, 99.9)):
    if not h:
        return {}
    keys = np.array(sorted(h), dtype=np.int64)
    cnt = np.array([h[k] for k in sorted(h)], dtype=np.int64)
    cum = np.cumsum(cnt)
    out = {f"p{q:g}": int(keys[min(np.searchsorted(cum, q / 100 * cum[-1], side="left"), keys.size - 1)]) for q in qs}
    out.update(max=int(keys[-1]), mean=float((keys * cnt).sum() / cum[-1]), n=int(cum[-1]))
    return out


def merge_hist(hs):
    out = defaultdict(int)
    for h in hs:
        for k, v in h.items():
            out[int(k)] += int(v)
    return dict(out)


class Point:
    """All shards of one (variant, snr)."""

    def __init__(self, shards):
        self.js = sorted(shards, key=lambda j: j["batches"][0])
        self.variant, self.snr = self.js[0]["variant"], self.js[0]["snr"]
        self.bsz = self.js[0]["batch_size"]
        rng = [tuple(j["batches"]) for j in self.js]
        assert all(j["batch_size"] == self.bsz for j in self.js), "batch sizes differ"
        assert all(rng[i][1] <= rng[i + 1][0] for i in range(len(rng) - 1)), f"overlapping shards {rng}"
        so = {j["provenance"]["so_md5"] for j in self.js}
        assert len(so) == 1, f"{self.variant} {self.snr}: shards from different builds {so}"
        self.batches = np.concatenate([np.arange(a, b) for a, b in rng])
        self._npz = None

    def npz(self):
        if self._npz is None:
            parts = [np.load(j["_path"].with_suffix(".npz")) for j in self.js]
            z = {}
            for k in parts[0].files:
                z[k] = np.concatenate([p[k] for p in parts])
            z["ns_batches"] = self.batches
            self._npz = z
        return self._npz

    def summary(self):
        js = self.js
        s = lambda k: sum(j[k] for j in js)  # noqa: E731
        frames, fe = s("frames"), s("fe")
        hist = {k: merge_hist(j["hist"][k] for j in js) for k in js[0]["hist"]}
        steps = defaultdict(list)
        for j in js:
            for st, d in j["per_step"].items():
                steps[int(st)].append(d["hist"])
        per_step = {}
        for st, hs in sorted(steps.items()):
            h = merge_hist(hs)
            n = sum(h.values())
            per_step[st] = dict(frames=n, frac_of_frames=n / frames, cand_mean=sum(k * c for k, c in h.items()) / n,
                                cand_max=max(h), cand_min=min(h))
        eoc = merge_hist(j["err_outcome_counts"] for j in js)
        out = dict(variant=self.variant, snr=self.snr, shards=len(js), batches=[int(self.batches.min()),
                                                                                 int(self.batches.max()) + 1],
                   batch_size=self.bsz, frames=frames, fe=fe, fer=fe / frames, fer_ci95=cp_ci(fe, frames),
                   fe_flag=("OK" if fe >= 300 else ("LOW(<300)" if fe >= 200 else "BAD(<200)")),
                   effort_mean=s("effort_sum") / frames, effort_incl_mean=(s("effort_sum") + s("scored_sum")) / frames,
                   scored_per_frame=s("scored_sum") / frames, split_fraction=s("split") / frames,
                   wrong_root=s("wrong_root"), no_codeword=s("no_cw"),
                   latency_max=max(j["latency_max"] for j in js), peak_max=max(j["peak_max"] for j in js),
                   effort_pct=pct(hist["effort"]), effort_incl_pct=pct(hist["effort_incl"]), peak_pct=pct(hist["peak"]),
                   latency_pct=pct(hist["latency"]), prune_stages_hist=dict(sorted(hist["n_prune"].items())),
                   per_step=per_step, err_outcome_counts=dict(sorted(eoc.items())),
                   so_md5=js[0]["provenance"]["so_md5"], lib_head=js[0]["provenance"]["lib_head"],
                   lib=js[0]["provenance"]["lib"], seconds=sum(j["seconds"] for j in js),
                   core_h=sum(j["seconds"] * j["num_threads"] for j in js) / 3600)
        if "fe_union" in js[0]:
            ufe = s("fe_union")
            out["union"] = dict(fe=ufe, fer=ufe / frames, fer_ci95=cp_ci(ufe, frames),
                                fe_flag=("OK" if ufe >= 300 else ("LOW(<300)" if ufe >= 200 else "BAD(<200)")),
                                beam_fe=fe, rescued=s("fe_beam_rescued"), new_errors=s("fe_union_new"),
                                trig_fraction=s("n_trig") / frames, asced_fe_on_trig=s("a_fe_trig"),
                                pick_asced=s("union_pick_a"), ties_counted_as_errors=s("union_ties"),
                                effort_beam_bp=s("effort_sum") / frames,
                                effort_beam_incl_scoring=(s("effort_sum") + s("scored_sum")) / frames,
                                effort_asced=s("a_eff_sum") / frames,
                                effort_total_bp=(s("effort_sum") + s("a_eff_sum")) / frames,
                                effort_total_incl_scoring=(s("effort_sum") + s("scored_sum") + s("a_eff_sum")) / frames,
                                asced_effort_on_trig_pct=pct(hist["a_eff_trig"]),
                                total_effort_pct=pct(hist["union_effort"]),
                                total_effort_incl_pct=pct(hist["union_effort_incl"]))
        return out

    def restricted(self, batches):
        """Per-frame view on the given batches: split/error records, error gids, non-split effort sums."""
        z = self.npz()
        sel = np.isin(z["r_gid"] // self.bsz, batches)
        rec = {k: z["r_" + k][sel] for k in REC_FIELDS}
        nsb = np.isin(self.batches, batches)
        ns = z["ns_hist"][nsb]
        ns_eff = int((ns * np.arange(ns.shape[1])).sum())
        err = np.concatenate([[b * self.bsz + i for b, i, _ in j["error_frames"]] for j in self.js]).astype(np.int64) \
            if any(j["error_frames"] for j in self.js) else np.zeros(0, np.int64)
        err = err[np.isin(err // self.bsz, batches)]
        out = dict(rec=rec, err=np.sort(err), frames=int(len(batches) * self.bsz), ns_eff=ns_eff,
                   ns_frames=int(ns.sum()))
        if "u_gid" in z:
            usel = np.isin(z["u_gid"] // self.bsz, batches)
            out["u"] = {k[2:]: z[k][usel] for k in z if k.startswith("u_")}
            uerr = np.concatenate([[b * self.bsz + i for b, i, _ in j["union_error_frames"]] for j in self.js]) \
                if any(j["union_error_frames"] for j in self.js) else np.zeros(0)
            uerr = np.asarray(uerr, dtype=np.int64)
            out["uerr"] = np.sort(uerr[np.isin(uerr // self.bsz, batches)])
        return out


def mcnemar(n10, n01):
    n = n10 + n01
    p = float(stats.binomtest(n10, n, 0.5).pvalue) if n else 1.0
    lo, hi = cp_ci(n10, n) if n else (0.0, 1.0)
    return p, lo, hi


def ratio_ci(n11, n10, n01):
    """FER_A / FER_B = (n11 + n10) / (n11 + n01); exact conditional CI given n11 and D = n10 + n01."""
    D = n10 + n01
    p, lo, hi = mcnemar(n10, n01)
    f = lambda pi: (n11 + D * pi) / (n11 + D * (1 - pi)) if (n11 + D * (1 - pi)) > 0 else float("inf")  # noqa: E731
    return dict(ratio=(n11 + n10) / (n11 + n01) if n11 + n01 else float("inf"), ci95=(f(lo), f(hi)),
                mcnemar_p=p, discordant_ratio=n10 / n01 if n01 else float("inf"))


def pair(pa, pb, label):
    common = np.intersect1d(pa.batches, pb.batches)
    assert pa.bsz == pb.bsz, "pairs need equal batch sizes"
    A, B = pa.restricted(common), pb.restricted(common)
    ea, eb = set(A["err"].tolist()), set(B["err"].tolist())
    n11, n10, n01 = len(ea & eb), len(ea - eb), len(eb - ea)
    # split sets coincide (same 5-it. root on the same frames) -> effort differences live on split frames only
    sa = A["rec"]["gid"][A["rec"]["n_splits"] > 0]
    sb = B["rec"]["gid"][B["rec"]["n_splits"] > 0]
    assert np.array_equal(sa, sb), f"{label}: split-frame sets differ"
    assert A["ns_eff"] == B["ns_eff"] and A["ns_frames"] == B["ns_frames"], f"{label}: non-split frames differ"
    ma = A["rec"]["n_splits"] > 0
    mb = B["rec"]["n_splits"] > 0
    effa, effb = A["rec"]["effort"][ma].astype(np.int64), B["rec"]["effort"][mb].astype(np.int64)
    sca, scb = A["rec"]["scored"][ma].astype(np.int64), B["rec"]["scored"][mb].astype(np.int64)
    N = A["frames"]
    out = dict(label=label, A=pa.variant, B=pb.variant, snr=pa.snr, frames=N, batches=[int(common.min()),
                                                                                    int(common.max()) + 1],
               n_batches=int(common.size), fe_A=len(ea), fe_B=len(eb), both_wrong=n11, only_A_wrong=n10,
               only_B_wrong=n01, fer_A=len(ea) / N, fer_B=len(eb) / N, **ratio_ci(n11, n10, n01),
               effort_A=(A["ns_eff"] + effa.sum()) / N, effort_B=(B["ns_eff"] + effb.sum()) / N,
               effort_incl_A=(A["ns_eff"] + effa.sum() + sca.sum()) / N,
               effort_incl_B=(B["ns_eff"] + effb.sum() + scb.sum()) / N,
               split_frames=int(sa.size), split_frames_effort_differs=int((effa != effb).sum()))
    if {pa.variant, pb.variant} == {"B256_T105", "B256"}:
        a_is_105 = pa.variant == "B256_T105"
        lat155 = (B if a_is_105 else A)["rec"]["latency"][mb if a_is_105 else ma].astype(np.int64)
        e105, e155 = (effa, effb) if a_is_105 else (effb, effa)
        long_ = lat155 > 105
        out.update(frames_latency155_gt105=int(long_.sum()),
                   short_frames_effort_identical=bool(np.array_equal(e105[~long_], e155[~long_])),
                   latency105_max=int((A if a_is_105 else B)["rec"]["latency"].max(initial=0)))
        assert out["short_frames_effort_identical"], f"{label}: T105 differs on frames that stopped before 105"
    return out


def union_check(pu, pb):
    """The union run's beam vs the standalone B256 run on the common batches (bit-identical builds)."""
    common = np.intersect1d(pu.batches, pb.batches)
    if common.size == 0 or pu.bsz != pb.bsz:
        return None
    U, B = pu.restricted(common), pb.restricted(common)
    same_err = np.array_equal(U["err"], B["err"])
    same_rec = all(np.array_equal(U["rec"][k], B["rec"][k]) for k in REC_FIELDS)
    return dict(snr=pu.snr, batches=int(common.size), beam_errors_identical=bool(same_err),
                records_identical=bool(same_rec), ns_identical=U["ns_eff"] == B["ns_eff"])


def fmt(x, nd=3):
    return f"{x:.{nd}g}" if isinstance(x, float) else str(x)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="RESULTS/isit_revision/beam")
    a = ap.parse_args()
    root = Path(a.root)
    groups = defaultdict(list)
    for p in sorted((root / "raw").glob("snr*/*__shard*.json")):
        j = json.load(open(p))
        j["_path"] = p
        groups[(j["variant"], j["snr"])].append(j)
    pts = {k: Point(v) for k, v in groups.items()}
    summ = {f"{v}@{s:g}": p.summary() for (v, s), p in sorted(pts.items(), key=lambda kv: (kv[0][1], kv[0][0]))}
    pairs = [pair(pts[(x, s)], pts[(y, s)], lab) for x, y, s, lab in PAIRS if (x, s) in pts and (y, s) in pts]
    ucheck = [union_check(pts[("union", s)], pts[("B256", s)]) for (v, s) in pts if v == "union" and ("B256", s) in pts]
    upairs = []
    for (v, s), p in pts.items():
        if v != "union":
            continue
        U = p.restricted(p.batches)
        eb, eu = set(U["err"].tolist()), set(U["uerr"].tolist())
        n11, n10, n01 = len(eu & eb), len(eu - eb), len(eb - eu)
        upairs.append(dict(label="union vs its beam (same run)", snr=s, frames=U["frames"], fe_union=len(eu),
                           fe_beam=len(eb), both_wrong=n11, only_union_wrong=n10, only_beam_wrong=n01,
                           **ratio_ci(n11, n10, n01)))
    topup = []
    for k, sm in summ.items():
        fe = sm["union"]["fe"] if "union" in sm else sm["fe"]
        if fe < 300:
            fer = max(fe, 1) / sm["frames"]
            need = int(np.ceil((345 - fe) / fer / sm["batch_size"]))
            topup.append(dict(point=k, fe=fe, extra_batches=need, next_batch0=sm["batches"][1]))
    out = dict(points=summ, pairs=pairs, union_pairs=upairs, union_beam_crosscheck=ucheck, topup=topup)
    with open(root / "summary.json", "w") as f:
        json.dump(out, f, indent=1, default=str)
    L = ["# ISIT revision: BSD-B on 5G (132,66) -- collected by sweeps/isit_rev_beam_collect.py", "",
         "## Points", "",
         "| point | frames | FE | FER [95% CI] | flag | effort BP / +scoring | eff p50/p99/p99.9/max (BP) | "
         "incl. scoring p50/p99/p99.9/max | peak mean/p99/max | split | lat max | step 1/2/3 cand mean (max) |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, sm in summ.items():
        e, ei, pk = sm["effort_pct"], sm["effort_incl_pct"], sm["peak_pct"]
        st = " / ".join(f"{d['cand_mean']:.1f} ({d['cand_max']})" for s_, d in list(sm["per_step"].items())[:3])
        L.append(f"| {k} | {sm['frames']:.4g} | {sm['fe']} | {sm['fer']:.3e} [{sm['fer_ci95'][0]:.2e}, "
                 f"{sm['fer_ci95'][1]:.2e}] | {sm['fe_flag']} | {sm['effort_mean']:.3f} / {sm['effort_incl_mean']:.3f} | "
                 f"{e.get('p50')}/{e.get('p99')}/{e.get('p99.9')}/{e.get('max')} | {ei.get('p50')}/{ei.get('p99')}/"
                 f"{ei.get('p99.9')}/{ei.get('max')} | {pk.get('mean', 0):.3f}/{pk.get('p99')}/{pk.get('max')} | "
                 f"{sm['split_fraction']:.4f} | {sm['latency_max']} | {st} |")
    L += ["", "## Pairs (same frames)", "",
          "| pair | snr | frames | FE A / B | only-A / only-B / both | FER ratio A/B [exact cond. 95% CI] | McNemar p |"
          " effort A / B (BP) | incl. scoring A / B |", "|---|---|---|---|---|---|---|---|---|"]
    for p in pairs:
        L.append(f"| {p['A']} vs {p['B']} ({p['label']}) | {p['snr']:g} | {p['frames']:.4g} | {p['fe_A']} / {p['fe_B']} | "
                 f"{p['only_A_wrong']} / {p['only_B_wrong']} / {p['both_wrong']} | {p['ratio']:.3f} "
                 f"[{p['ci95'][0]:.3f}, {p['ci95'][1]:.3f}] | {p['mcnemar_p']:.3g} | {p['effort_A']:.3f} / "
                 f"{p['effort_B']:.3f} | {p['effort_incl_A']:.3f} / {p['effort_incl_B']:.3f} |")
    L += ["", "## Union (beam B256 + aSCED-48 iff beam BP effort > 200)", "",
          "| snr | frames | union FE | FER [95% CI] | beam FE | rescued / new | trig | effort beam BP / +scoring | "
          "aSCED | total BP / +scoring |", "|---|---|---|---|---|---|---|---|---|---|"]
    for k, sm in summ.items():
        if "union" not in sm:
            continue
        u = sm["union"]
        L.append(f"| {sm['snr']:g} | {sm['frames']:.4g} | {u['fe']} ({u['fe_flag']}) | {u['fer']:.3e} "
                 f"[{u['fer_ci95'][0]:.2e}, {u['fer_ci95'][1]:.2e}] | {u['beam_fe']} | {u['rescued']} / "
                 f"{u['new_errors']} | {u['trig_fraction']:.2e} | {u['effort_beam_bp']:.3f} / "
                 f"{u['effort_beam_incl_scoring']:.3f} | {u['effort_asced']:.3f} | {u['effort_total_bp']:.3f} / "
                 f"{u['effort_total_incl_scoring']:.3f} |")
    L += ["", f"union beam vs standalone B256 (common batches): {ucheck}", "", f"top-up needed: {topup}"]
    (root / "summary.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
