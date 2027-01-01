# pylint: disable=invalid-name
"""W5G collector: RESULTS/isit_w5g (sweeps/isit_w5g_run.py) + the reused stored B256 results of
RESULTS/isit_revision/beam (beam_search, read-only) -> summary.json, summary.md, provenance.json and candidate
.dat files (docs/isit/width_round/w5g/figures/data/).

points  per (variant, snr) over stream "revision" (role 5): shards merged (disjoint batch ranges asserted, one build);
        FE, frames, FER + Clopper-Pearson 95 %; error split no codeword / wrong codeword / ML-type (oracle class 1 =
        output valid and corr(output) >= corr(sent), i.e. ML would fail too) + all oracle classes; effort BP only and
        incl. scoring (1 BP-iteration equivalent per S1-scored candidate): mean, p50 / p99 / p99.9 / max (exact, merged
        histograms); peak concurrent decoders (mean / p99 / max, frames at the bound 2 W0); parallel BP depth =
        latency (mean / p99.9 / max, frames at T = 155); theoretical per-frame bounds next to the observed maxima.
pairs   same frames (common batches): discordant counts, exact McNemar p, FER ratio A/B with the exact conditional 95 %
        CI (as sweeps/isit_rev_beam_collect.py), paired effort (mean and percentiles on the common frames; split-frame
        sets and non-split effort asserted identical, as the 5-it. root is shared).
gains   Eb/N0 at FER 1e-3 / 1e-4 / 1e-5 (log10 FER linear between the bracketing measured points; only if bracketed by
        both curves): paired (common frames) with a Poisson bootstrap of the 2x2 cells; vs OSD-4 (fig5g_osd4, own
        independent sample; OSD-4 is the 5G reference, not ML) and vs the published BSD-256 curve (fig5g_beam256)
        with independent Poisson bootstraps.
f2a     optional bit-identity check: F2A's S1 B 2048 / W 64 3.0 dB shard vs B2048_W64 on the common batches.
  .venv-isit/bin/python sweeps/isit_w5g_collect.py        (run via sbatch: loads ~1e7 records per 4.0 dB point)
NOT `uv run`.
"""
import argparse
import datetime
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BS = Path("/home/pj9034/aSCED/.claude/worktrees/beam_search")
REV = BS / "RESULTS/isit_revision/beam"
FIGDATA = BS / "docs/isit/figures/data"
OUT = ROOT / "RESULTS/isit_w5g"
DOC = ROOT / "docs/isit/width_round/w5g"
VARIANTS = ("B256", "B256_W128", "B2048_W64", "B2048_W1024")
WIDTHS = {"B256": (64, 128), "B256_W128": (128, 128), "B2048_W64": (64, 1024), "B2048_W1024": (1024, 1024)}
LABEL = {"B256": "BSD-256, W 64 (W0 128; headline)", "B256_W128": "BSD-256, W 128 (= W0)",
         "B2048_W64": "BSD-2048, W 64 (W0 1024)", "B2048_W1024": "BSD-2048, W 1024 (= W0)"}
PRIMARY = [("B256_W128", "B256", "B 256: W 128 vs W 64"), ("B2048_W1024", "B2048_W64", "B 2048: W 1024 vs W 64")]
SECONDARY = [("B2048_W64", "B256", "W 64: B 2048 vs B 256"), ("B2048_W1024", "B256", "B 2048 W 1024 vs headline"),
             ("B2048_W1024", "B256_W128", "W = W0: B 2048 vs B 256")]
TARGETS = (1e-3, 1e-4, 1e-5)
REC = ("gid", "ok", "conv", "outcome", "effort", "scored", "latency", "peak", "n_splits", "n_rounds", "n_prune")
T, I = 155, 5
NBOOT, SEED = 20000, 20270101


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


_H = {}


def code_H():
    """Parity-check matrix of 5G BG2 (132,66) Z_c 11 (n 154 incl. punctured) via isit_transfer_common (read-only)."""
    if "H" not in _H:
        sys.path.insert(0, str(BS / "sweeps"))
        import isit_transfer_common as itc  # pylint: disable=import-outside-toplevel
        H = np.asarray(itc.build_code("BG2_132_66")["H"], dtype=np.int64)
        assert H.shape == (88, 154), H.shape
        _H["H"] = H
    return _H["H"]


def worst_case(W, W0):
    """Per-frame bound: every path splits every round, none converges, T = 155 = root + 30 child rounds of I = 5."""
    R = T // I - 1
    active, eff, sc, pruned, peak = 1, I, 0, False, 1
    for r in range(1, R + 1):
        ch = 2 * active
        eff += I * ch
        peak = max(peak, ch)
        if r < R and ch > (W if pruned else W0):
            sc, active, pruned = sc + ch, W, True
        else:
            active = ch
    return dict(effort=eff, scored=sc, effort_incl=eff + sc, peak=peak, latency=T)


class Point:
    """All shards of one (variant, snr) on stream "revision" (stored revision shards + W5G shards)."""

    def __init__(self, shards):
        self.js = sorted(shards, key=lambda j: j["batches"][0])
        self.variant, self.snr, self.bsz = self.js[0]["variant"], float(self.js[0]["snr"]), self.js[0]["batch_size"]
        rng = [tuple(j["batches"]) for j in self.js]
        assert all(j["batch_size"] == self.bsz for j in self.js), "batch sizes differ"
        assert all(j.get("role", "revision") == "revision" for j in self.js)
        assert all(rng[i][1] <= rng[i + 1][0] for i in range(len(rng) - 1)), f"overlapping shards {rng}"
        so = {j["provenance"]["so_md5"] for j in self.js}
        assert so == {"26032045a3a0721e2de570a79ba45a33"}, f"{self.variant} {self.snr}: builds {so}"
        assert all(j["widths"] == dict(W=WIDTHS[self.variant][0], W0=WIDTHS[self.variant][1]) for j in self.js)
        self.batches = np.concatenate([np.arange(a, b) for a, b in rng])
        self._z = None

    def npz(self):
        if self._z is None:
            parts = [np.load(Path(j["_path"]).with_suffix(".npz")) for j in self.js]
            self._z = {k: np.concatenate([p[k] for p in parts]) for k in parts[0].files}
        return self._z

    def sources(self):
        return [dict(path=j["_src"], batches=j["batches"], stage=j["stage"], job=j["slurm"].get("job"),
                     array_job=j["slurm"].get("array_job"), array_task=j["slurm"].get("array_task"),
                     node=j["slurm"].get("node"), so_md5=j["provenance"]["so_md5"],
                     lib_head=j["provenance"]["lib_head"], asced_head=j["provenance"].get("asced_head"),
                     llr_sha1_of_batch_sha1s=j["llr_sha1_of_batch_sha1s"], seconds=j["seconds"],
                     num_threads=j["num_threads"]) for j in self.js]

    def summary(self):
        js = self.js
        s = lambda k: sum(j[k] for j in js)  # noqa: E731
        frames, fe = s("frames"), s("fe")
        hist = {k: merge_hist(j["hist"][k] for j in js) for k in ("effort", "effort_incl", "peak", "latency")}
        z = self.npz()
        err = ~z["r_ok"]
        no_cw = int((err & ~z["r_conv"]).sum())
        wrong_cw = int((err & z["r_conv"]).sum())
        assert no_cw + wrong_cw == fe and no_cw == s("no_cw"), (self.variant, self.snr)
        oc = z["r_outcome"]
        ml = int((err & (oc == 1)).sum())
        assert not (err & (oc == 1) & ~z["r_conv"]).any(), "ML-type error without a codeword"
        eoc = merge_hist(j["err_outcome_counts"] for j in js)
        # independent check on the stored error frames: wrong codeword <=> H x = 0; ML-type <=> also
        # corr(output) >= corr(sent) with corr(x) = sum (1 - 2 x_i) L_i (oracle class 1 definition)
        H = code_H()
        dec, cw, llr = z["e_dec"].astype(np.int64), z["e_cw"].astype(np.int64), z["e_llr"]
        valid = ~((dec @ H.T) % 2).any(axis=1)
        corr = lambda x: ((1 - 2 * x) * llr).sum(axis=1)  # noqa: E731
        ml_direct = int((valid & (corr(dec) >= corr(cw))).sum())
        egid_conv = dict(zip(z["r_gid"][err].tolist(), z["r_conv"][err].tolist()))
        conv_e = np.array([egid_conv[g] for g in z["e_gid"].tolist()], bool)
        assert dec.shape[0] == fe and np.array_equal(valid, conv_e), "conv flag != H x = 0 on the error frames"
        W, W0 = WIDTHS[self.variant]
        wc = worst_case(W, W0)
        pk, lat = hist["peak"], hist["latency"]
        return dict(variant=self.variant, label=LABEL[self.variant], W=W, W0=W0, snr=self.snr,
                    batches=[int(self.batches.min()), int(self.batches.max()) + 1], n_batches=int(self.batches.size),
                    contiguous=bool(np.array_equal(self.batches, np.arange(self.batches.min(), self.batches.max() + 1))),
                    batch_size=self.bsz, frames=frames, fe=fe, fer=fe / frames, fer_ci95=cp_ci(fe, frames),
                    fe_flag=("OK" if fe >= 300 else ("LOW(<300)" if fe >= 200 else "BAD(<200)")),
                    no_codeword=no_cw, wrong_codeword=wrong_cw, ml_type=ml, ml_type_direct_check=ml_direct,
                    err_outcome_counts={int(k): v for k, v in sorted(eoc.items())},
                    wrong_root=s("wrong_root"), split_fraction=s("split") / frames,
                    effort_mean=s("effort_sum") / frames, effort_incl_mean=(s("effort_sum") + s("scored_sum")) / frames,
                    scored_per_frame=s("scored_sum") / frames,
                    effort=pct(hist["effort"]), effort_incl=pct(hist["effort_incl"]),
                    peak=dict(pct(pk), frames_at_bound=int(pk.get(2 * W0, 0)), bound=2 * W0),
                    latency=dict(pct(lat), frames_at_T=int(lat.get(T, 0)), bound=T),
                    theoretical_worst_case=wc,
                    seconds=s("seconds"), core_h_inproc=sum(j["seconds"] * j["num_threads"] for j in js) / 3600)

    def restricted(self, batches):
        z = self.npz()
        sel = np.isin(z["r_gid"] // self.bsz, batches)
        rec = {k: z["r_" + k][sel] for k in REC}
        ns = z["ns_hist"][np.isin(self.batches, batches)]
        return dict(rec=rec, err=np.sort(rec["gid"][~rec["ok"]]), frames=int(len(batches) * self.bsz),
                    ns_counts=ns.sum(axis=0).astype(np.int64))


def mcnemar(n10, n01):
    n = n10 + n01
    p = float(stats.binomtest(n10, n, 0.5).pvalue) if n else 1.0
    lo, hi = cp_ci(n10, n) if n else (0.0, 1.0)
    return p, lo, hi


def ratio_ci(n11, n10, n01):
    """FER_A / FER_B = (n11 + n10) / (n11 + n01); exact conditional CI given n11 and D = n10 + n01."""
    D = n10 + n01
    p, lo, hi = mcnemar(n10, n01)
    f = lambda q: (n11 + D * q) / (n11 + D * (1 - q)) if (n11 + D * (1 - q)) > 0 else float("inf")  # noqa: E731
    return dict(ratio=(n11 + n10) / (n11 + n01) if n11 + n01 else float("inf"), ci95=(f(lo), f(hi)), mcnemar_p=p)


def eff_hist(R, key):
    """Exact per-frame histogram of effort (key 'effort') or effort incl. scoring ('incl') on the restricted frames."""
    h = {int(v): int(c) for v, c in enumerate(R["ns_counts"]) if c}
    m = R["rec"]["n_splits"] > 0
    e = R["rec"]["effort"][m].astype(np.int64)
    if key == "incl":
        e = e + R["rec"]["scored"][m].astype(np.int64)
    v, c = np.unique(e, return_counts=True)
    for x, y in zip(v.tolist(), c.tolist()):
        h[x] = h.get(x, 0) + y
    assert sum(h.values()) == R["frames"]
    return h


def pair(pa, pb, label):
    common = np.intersect1d(pa.batches, pb.batches)
    assert pa.bsz == pb.bsz and common.size
    A, B = pa.restricted(common), pb.restricted(common)
    ea, eb = set(A["err"].tolist()), set(B["err"].tolist())
    n11, n10, n01 = len(ea & eb), len(ea - eb), len(eb - ea)
    sa = A["rec"]["gid"][A["rec"]["n_splits"] > 0]
    sb = B["rec"]["gid"][B["rec"]["n_splits"] > 0]
    assert np.array_equal(sa, sb), f"{label}: split-frame sets differ"
    assert np.array_equal(A["ns_counts"], B["ns_counts"]), f"{label}: non-split frames differ"
    N = A["frames"]
    ha, hb = eff_hist(A, "effort"), eff_hist(B, "effort")
    hia, hib = eff_hist(A, "incl"), eff_hist(B, "incl")
    ma, mb = A["rec"]["n_splits"] > 0, B["rec"]["n_splits"] > 0
    ea_, eb_ = A["rec"]["effort"][ma].astype(np.int64), B["rec"]["effort"][mb].astype(np.int64)
    ia_ = ea_ + A["rec"]["scored"][ma].astype(np.int64)
    ib_ = eb_ + B["rec"]["scored"][mb].astype(np.int64)
    out = dict(label=label, A=pa.variant, B=pb.variant, snr=pa.snr, frames=N,
               batches=[int(common.min()), int(common.max()) + 1], n_batches=int(common.size),
               covers_full_A=bool(common.size == pa.batches.size), covers_full_B=bool(common.size == pb.batches.size),
               fe_A=len(ea), fe_B=len(eb), both_wrong=n11, only_A_wrong=n10, only_B_wrong=n01,
               fer_A=len(ea) / N, fer_B=len(eb) / N, **ratio_ci(n11, n10, n01),
               effort_A=pct(ha), effort_B=pct(hb), effort_incl_A=pct(hia), effort_incl_B=pct(hib),
               split_frames=int(sa.size), split_frames_A_costlier=int((ia_ > ib_).sum()),
               split_frames_B_costlier=int((ia_ < ib_).sum()))
    out["effort_ratio"] = out["effort_A"]["mean"] / out["effort_B"]["mean"]
    out["effort_incl_ratio"] = out["effort_incl_A"]["mean"] / out["effort_incl_B"]["mean"]
    out["A_costs_more"] = bool(out["effort_incl_ratio"] > 1.0)
    return out


def required(snrs, fers, target):
    """Eb/N0 at `target` (log10 FER linear between the first bracketing pair), None if not bracketed."""
    for i in range(len(snrs) - 1):
        f0, f1 = fers[i], fers[i + 1]
        if f0 >= target >= f1 and f0 > 0 and f1 > 0 and f0 != f1:
            return snrs[i] + (np.log10(f0) - np.log10(target)) / (np.log10(f0) - np.log10(f1)) * (snrs[i + 1] - snrs[i])
    return None


def required_boot(snrs, F, target):
    """Vectorised `required` over bootstrap rows F (draws x snrs); NaN where not bracketed."""
    out = np.full(F.shape[0], np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        L = np.log10(F)
        lt = np.log10(target)
        for i in range(len(snrs) - 1):
            ok = np.isnan(out) & (F[:, i] >= target) & (F[:, i + 1] <= target) & (F[:, i + 1] > 0) & \
                (F[:, i] != F[:, i + 1])
            x = snrs[i] + (L[:, i] - lt) / (L[:, i] - L[:, i + 1]) * (snrs[i + 1] - snrs[i])
            out[ok] = x[ok]
    return out


def q95(x):
    x = x[np.isfinite(x)]
    return [float(np.quantile(x, 0.025)), float(np.quantile(x, 0.975))] if x.size else None


def gains_paired(prs, rng):
    """Paired horizontal gain of A over B (positive = A needs less Eb/N0), Poisson bootstrap of the 2x2 cells."""
    prs = sorted(prs, key=lambda p: p["snr"])
    snrs = [p["snr"] for p in prs]
    fa = [p["fer_A"] for p in prs]
    fb = [p["fer_B"] for p in prs]
    N = np.array([p["frames"] for p in prs], float)
    c = {k: np.array([p[k] for p in prs], float) for k in ("both_wrong", "only_A_wrong", "only_B_wrong")}
    d = {k: rng.poisson(v, size=(NBOOT, v.size)) for k, v in c.items()}
    FA = (d["both_wrong"] + d["only_A_wrong"]) / N
    FB = (d["both_wrong"] + d["only_B_wrong"]) / N
    out = {}
    for t in TARGETS:
        ra, rb = required(snrs, fa, t), required(snrs, fb, t)
        if ra is None or rb is None:
            out[f"{t:g}"] = dict(bracketed=False, req_A=ra, req_B=rb)
            continue
        g = required_boot(snrs, FB, t) - required_boot(snrs, FA, t)
        out[f"{t:g}"] = dict(bracketed=True, req_A=ra, req_B=rb, gain_dB=rb - ra, ci95=q95(g),
                             boot_valid=int(np.isfinite(g).sum()))
    return out


def gains_indep(snr_a, fer_a, fe_a, snr_b, fer_b, fe_b, rng):
    """Horizontal gain of A over B from independent samples, independent Poisson bootstrap (FE scaled)."""
    out = {}
    fea, feb = np.array(fe_a, float), np.array(fe_b, float)
    FA = rng.poisson(fea, size=(NBOOT, fea.size)) / fea * np.array(fer_a) if fea.size else None
    FB = rng.poisson(feb, size=(NBOOT, feb.size)) / feb * np.array(fer_b) if feb.size else None
    for t in TARGETS:
        ra, rb = required(snr_a, fer_a, t), required(snr_b, fer_b, t)
        if ra is None or rb is None:
            out[f"{t:g}"] = dict(bracketed=False, req_A=ra, req_B=rb)
            continue
        g = required_boot(snr_b, FB, t) - required_boot(snr_a, FA, t)
        out[f"{t:g}"] = dict(bracketed=True, req_A=ra, req_B=rb, gain_dB=rb - ra, ci95=q95(g))
    return out


def read_dat(name):
    rows, hdr = [], None
    for line in (FIGDATA / f"{name}.dat").read_text().splitlines():
        if line.startswith("#") or not line.strip():
            continue
        if hdr is None:
            hdr = line.split()
            continue
        rows.append(dict(zip(hdr, map(float, line.split()))))
    return rows


def sacct_core_h(jobs):
    jobs = sorted({str(j) for j in jobs if j})
    if not jobs:
        return {}
    try:
        txt = subprocess.run(["sacct", "-j", ",".join(jobs), "-X", "-n", "-P", "-o", "JobID,State,CPUTimeRAW,Elapsed"],
                             capture_output=True, text=True, check=True).stdout
    except Exception as e:  # pragma: no cover
        return dict(error=str(e))
    per, states = defaultdict(float), defaultdict(lambda: defaultdict(int))
    for line in txt.strip().splitlines():
        jid, st, cpu, _el = line.split("|")
        base = jid.split("_")[0]
        per[base] += int(cpu or 0) / 3600
        states[base][st.split()[0]] += 1
    return {j: dict(core_h=per[j], states=dict(states[j])) for j in per}


def f2a_check(pts, path):
    """F2A's S1 B 2048 / W 64 shard vs B2048_W64 on the common batches (bit identity expected)."""
    p = Path(path)
    if not p.exists():
        return dict(available=False, path=str(p))
    j = json.load(open(p))
    j["_path"], j["_src"] = p, str(p)
    mine = pts.get(("B2048_W64", float(j["snr"])))
    if mine is None or j.get("role") != "revision" or j["batch_size"] != mine.bsz or j["widths"] != dict(W=64, W0=1024):
        return dict(available=True, comparable=False, path=str(p))
    z = dict(np.load(p.with_suffix(".npz")))
    b0, b1 = j["batches"]
    common = np.intersect1d(np.arange(b0, b1), mine.batches)
    M = mine.restricted(common)
    sel = np.isin(z["r_gid"] // j["batch_size"], common)
    res = {k: bool(np.array_equal(z["r_" + k][sel], M["rec"][k])) for k in REC}
    res["ns_hist"] = bool(np.array_equal(z["ns_hist"][np.isin(np.arange(b0, b1), common)].sum(0), M["ns_counts"]))
    mj = [x for x in mine.js if x["batches"] == [b0, b1]]
    if mj:
        res["llr_sha1"] = mj[0]["llr_sha1_of_batch_sha1s"] == j["llr_sha1_of_batch_sha1s"]
        res["fe_and_effort_sums"] = (mj[0]["fe"], mj[0]["effort_sum"], mj[0]["scored_sum"]) == \
            (j.get("fe"), j.get("effort_sum"), j.get("scored_sum"))
    return dict(available=True, comparable=True, path=str(p), f2a_job=j["slurm"].get("job"), batches=[b0, b1],
                common_batches=int(common.size), fe_f2a=j["fe"], fields=res, identical=all(res.values()))


def load(root_w5g):
    groups = defaultdict(list)
    for p in sorted((root_w5g / "raw" / "revision").glob("snr*/*__b*.json")):
        j = json.load(open(p))
        j["_path"], j["_src"] = p, str(p.relative_to(ROOT))
        groups[(j["variant"], float(j["snr"]))].append(j)
    reused = []
    for snr in sorted({s for (_v, s) in groups}):
        for p in sorted((REV / "raw" / f"snr{snr:g}").glob("B256__shard*.json")):
            j = json.load(open(p))
            j["_path"], j["_src"] = p, "beam_search:" + str(p.relative_to(BS))
            j["widths"] = dict(W=64, W0=128)
            groups[("B256", snr)].append(j)
            reused.append(j["_src"])
    return groups, reused


def fmt_pct(d):
    return f"{d['mean']:.2f} / {d['p99']} / {d['p99.9']} / {d['max']}"


def write_dat(path, name, note, rows, cols, sources):
    L = [f"# {name}: generated by sweeps/isit_w5g_collect.py -- do not edit (candidate data, not a plotted curve)",
         f"# note: {note}"] + [f"# source: {s}" for s in sources] + [" ".join(cols)]
    for r in rows:
        L.append(" ".join(f"{r[c]:.6g}" if isinstance(r[c], float) else str(r[c]) for c in cols))
    path.write_text("\n".join(L) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--f2a", default=str(ROOT / "RESULTS/isit_f2a/raw/snr3/S1_B2048__shard0.json"))
    ap.add_argument("--extra-jobs", default="623418", help="comma-separated job ids to include in the sacct total")
    a = ap.parse_args()
    groups, reused = load(OUT)
    pts = {k: Point(v) for k, v in groups.items()}
    snrs = sorted({s for (_v, s) in pts})
    summ = {f"{v}@{s:g}": pts[(v, s)].summary() for s in snrs for v in VARIANTS if (v, s) in pts}
    pairs = {}
    for A, B, lab in PRIMARY + SECONDARY:
        for s in snrs:
            if (A, s) in pts and (B, s) in pts:
                pairs[f"{A}_vs_{B}@{s:g}"] = pair(pts[(A, s)], pts[(B, s)], lab)
    rng = np.random.default_rng(SEED)
    gains = {}
    for A, B, lab in PRIMARY + SECONDARY:
        prs = [p for p in pairs.values() if p["A"] == A and p["B"] == B]
        if len(prs) >= 2:
            gains[f"{A}_vs_{B}"] = dict(label=lab, kind="paired (common role-5 frames at every SNR)",
                                        snrs=[p["snr"] for p in sorted(prs, key=lambda p: p["snr"])],
                                        targets=gains_paired(prs, rng))
    osd = read_dat("fig5g_osd4")
    pub = read_dat("fig5g_beam256")
    curves = {v: sorted([sm for sm in summ.values() if sm["variant"] == v], key=lambda x: x["snr"]) for v in VARIANTS}
    for v, cv in curves.items():
        if len(cv) < 2:
            continue
        sa, fa, ea = [c["snr"] for c in cv], [c["fer"] for c in cv], [c["fe"] for c in cv]
        gains[f"{v}_vs_OSD4"] = dict(label=f"{v} vs OSD-4 (own, fig5g_osd4; independent samples; reference, not ML)",
                                     kind="full curves, independent",
                                     targets=gains_indep(sa, fa, ea, [r["ebn0"] for r in osd], [r["fer"] for r in osd],
                                                         [r["fe"] for r in osd], rng))
        if v != "B256":
            gains[f"{v}_vs_published_B256"] = dict(
                label=f"{v} vs the published BSD-256 curve (fig5g_beam256; 2.0/2.5 dB other sample, 3.0-4.5 dB a "
                      "subset of the role-5 frames)", kind="full curves, independent (approximation)",
                targets=gains_indep(sa, fa, ea, [r["ebn0"] for r in pub], [r["fer"] for r in pub],
                                    [r["fe"] for r in pub], rng))
    # BSD-256: published point vs the role-5 sample (matched control / extended sample)
    b256 = []
    for r in pub:
        s = r["ebn0"]
        sm = summ.get(f"B256@{s:g}")
        src = ("lib-internal simulation RESULTS/isit_extension (0007 / 0010), frames not regenerable"
               if s < 3 else "role 5 stored RESULTS/isit_revision/beam (subset of the W5G paired range)")
        e = dict(snr=s, published_fer=r["fer"], published_fe=int(r["fe"]), published_sample=src)
        if sm:
            k1, k2 = int(r["fe"]), sm["fe"]
            n1 = k1 / r["fer"]
            e.update(role5_fer=sm["fer"], role5_fe=k2, role5_frames=sm["frames"], role5_batches=sm["batches"],
                     ratio_role5_over_published=sm["fer"] / r["fer"])
            if s < 3:  # independent samples: two-sided exact conditional (binomial) test of equal rates
                e["equal_rate_p"] = float(stats.binomtest(k2, k1 + k2, sm["frames"] / (sm["frames"] + n1)).pvalue)
        b256.append(e)
    # coverage (TASK section 2 rule) per new variant
    coverage = {}
    for v in VARIANTS[1:]:
        cv = curves[v]
        first = next((c for c in cv if c["fer"] <= 1e-5), None)
        coverage[v] = dict(snrs=[c["snr"] for c in cv], fe=[c["fe"] for c in cv],
                           first_at_or_below_1e5=(first["snr"] if first else None),
                           first_ci_upper=(first["fer_ci95"][1] if first else None),
                           clear_of_threshold=bool(first and first["fer_ci95"][1] < 1e-5),
                           all_fe_ge_300=all(c["fe"] >= 300 for c in cv))
    topup = [dict(point=k, fe=sm["fe"], frames=sm["frames"], next_batch0=sm["batches"][1],
                  extra_batches=int(np.ceil((360 - sm["fe"]) / max(sm["fer"], 1e-12) / sm["batch_size"])))
             for k, sm in summ.items() if sm["fe"] < 300]
    f2a = f2a_check(pts, a.f2a)
    jobs = {x["slurm"].get("array_job") or x["slurm"].get("job") for p in pts.values() for x in p.js
            if x["stage"] == "ISIT_W5G"}
    jobs |= {j for j in a.extra_jobs.split(",") if j}
    cost = sacct_core_h(jobs)
    cost_total = sum(c["core_h"] for c in cost.values() if isinstance(c, dict) and "core_h" in c)
    out = dict(generated=datetime.datetime.now().isoformat(timespec="seconds"), points=summ, pairs=pairs,
               gains=gains, b256_samples=b256, coverage=coverage, topup=topup, f2a_bit_identity=f2a,
               cost=dict(per_job=cost, total_core_h=cost_total), reused_stored=reused,
               theoretical_worst_case={v: worst_case(*WIDTHS[v]) for v in VARIANTS})
    with open(OUT / "summary.json", "w") as f:
        json.dump(out, f, indent=1, default=str)
    prov = dict(generated=out["generated"], collector="sweeps/isit_w5g_collect.py", reused_stored=reused,
                verification="RESULTS/isit_w5g/verify/verdict.json (job 623418)",
                figure_refs={"OSD-4": "beam_search:docs/isit/figures/data/fig5g_osd4.dat",
                             "published BSD-256": "beam_search:docs/isit/figures/data/fig5g_beam256.dat"},
                points={k: pts[(sm["variant"], sm["snr"])].sources() for k, sm in summ.items()}, cost=out["cost"])
    with open(OUT / "provenance.json", "w") as f:
        json.dump(prov, f, indent=1, default=str)
    # candidate .dat files
    dd = DOC / "figures" / "data"
    dd.mkdir(parents=True, exist_ok=True)
    fcols = ["ebn0", "fer", "fe", "frames", "fer_lo95", "fer_hi95"]
    ecols = ["ebn0", "effort", "effort_incl", "effort_p99", "effort_p999", "effort_max", "effort_incl_p99",
             "effort_incl_p999", "effort_incl_max", "peak_mean", "peak_max", "latency_mean", "latency_max"]
    for v in VARIANTS:
        cv = curves[v]
        if not cv:
            continue
        name = "w5g_B256_role5" if v == "B256" else f"w5g_{v}"
        note = (f"{LABEL[v]}; 5G BG2 (132,66) Zc 11; NMSA 0.75, S1 alpha 2, beta 5, K 5 / 64 distinct, T 155, I 5, "
                f"L_split 30, max_unsat, prune after the chunk, no completion; stream role 5 (revision), paired frames")
        if v == "B256":
            note += ("; W5G matched control / extended role-5 sample of the headline, NOT the plotted fig5g_beam256 "
                     "(2.0/2.5 dB there = lib-internal sample; 3.0-4.5 dB there = stored subset of these frames)")
        srcs = [f"{c['snr']:g} dB: batches [{c['batches'][0]},{c['batches'][1]}) x {c['batch_size']}; RESULTS/isit_w5g/summary.json "
                f"points['{v}@{c['snr']:g}']" for c in cv]
        rows = [dict(ebn0=c["snr"], fer=c["fer"], fe=c["fe"], frames=c["frames"], fer_lo95=c["fer_ci95"][0],
                     fer_hi95=c["fer_ci95"][1]) for c in cv]
        write_dat(dd / f"{name}.dat", name, note, rows, fcols, srcs)
        rows = [dict(ebn0=c["snr"], effort=c["effort_mean"], effort_incl=c["effort_incl_mean"],
                     effort_p99=c["effort"]["p99"], effort_p999=c["effort"]["p99.9"], effort_max=c["effort"]["max"],
                     effort_incl_p99=c["effort_incl"]["p99"], effort_incl_p999=c["effort_incl"]["p99.9"],
                     effort_incl_max=c["effort_incl"]["max"], peak_mean=c["peak"]["mean"], peak_max=c["peak"]["max"],
                     latency_mean=c["latency"]["mean"], latency_max=c["latency"]["max"]) for c in cv]
        wc = worst_case(*WIDTHS[v])
        write_dat(dd / f"{name}_effort.dat", f"{name}_effort",
                  note + f"; effort = BP it./frame over all paths (BP only); effort_incl = + 1 per S1-scored candidate; "
                  f"observed p99 / p99.9 / max; theoretical per-frame bound {wc['effort']} BP it. / {wc['effort_incl']} "
                  f"incl. scoring, peak {wc['peak']}, latency {wc['latency']}", rows, ecols, srcs)
    # markdown summary
    L = ["# W5G summary (sweeps/isit_w5g_collect.py)", "", f"generated {out['generated']}", "", "## Points", "",
         "| point | frames | FE | FER [95 % CI] | no cw / wrong cw (ML-type) | effort BP mean/p99/p99.9/max | "
         "incl. scoring mean/p99/p99.9/max | peak mean/max (at bound) | latency mean/p99.9/max | flag |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for k, sm in summ.items():
        L.append(f"| {k} | {sm['frames']:.4g} | {sm['fe']} | {sm['fer']:.3e} [{sm['fer_ci95'][0]:.2e}, "
                 f"{sm['fer_ci95'][1]:.2e}] | {sm['no_codeword']} / {sm['wrong_codeword']} ({sm['ml_type']}; direct {sm['ml_type_direct_check']}) | "
                 f"{fmt_pct(sm['effort'])} | {fmt_pct(sm['effort_incl'])} | {sm['peak']['mean']:.2f} / "
                 f"{sm['peak']['max']} ({sm['peak']['frames_at_bound']}) | {sm['latency']['mean']:.2f} / "
                 f"{sm['latency']['p99.9']} / {sm['latency']['max']} | {sm['fe_flag']} |")
    L += ["", "## Pairs (common frames)", "",
          "| pair | snr | frames | FE A / B | only A / only B / both | FER ratio A/B [95 % CI] | McNemar p | "
          "effort A/B (BP) | incl. scoring A/B | A costs more |", "|---|---|---|---|---|---|---|---|---|---|"]
    for k, p in pairs.items():
        L.append(f"| {p['A']} vs {p['B']} | {p['snr']:g} | {p['frames']:.4g} | {p['fe_A']} / {p['fe_B']} | "
                 f"{p['only_A_wrong']} / {p['only_B_wrong']} / {p['both_wrong']} | {p['ratio']:.3f} "
                 f"[{p['ci95'][0]:.3f}, {p['ci95'][1]:.3f}] | {p['mcnemar_p']:.2g} | {p['effort_ratio']:.3f} | "
                 f"{p['effort_incl_ratio']:.3f} | {'YES' if p['A_costs_more'] else 'no'} |")
    L += ["", "## Gains (dB; positive = A needs less Eb/N0)", ""]
    for k, g in gains.items():
        L.append(f"- {k} ({g['kind']}): " + "; ".join(
            f"{t}: " + (f"{d['gain_dB']:+.3f} [{d['ci95'][0]:+.3f}, {d['ci95'][1]:+.3f}]" if d["bracketed"] and d.get("ci95")
                        else ("not bracketed" if not d["bracketed"] else f"{d['gain_dB']:+.3f}"))
            for t, d in g["targets"].items()))
    L += ["", f"coverage: {json.dumps(coverage)}", "", f"top-up: {topup}", "", f"F2A bit identity: {f2a}", "",
          f"BSD-256 samples: {json.dumps(b256)}", "", f"cost (sacct): {json.dumps(out['cost'])}"]
    (OUT / "summary.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
