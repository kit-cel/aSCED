# pylint: disable=invalid-name
"""RESULTS/bethe_select/: can "ML in the list" (argmin channel discrepancy D over the frozen codewords) and the
early-stop acceptance D <= 5 L_c be replaced by the Bethe free energy / S1 score?

Input: RESULTS/bethe_select/raw/snr*_s*.npz (sweeps/bethesel_replay.py: exact Python replay of the headline beam,
D-accept disabled, every freeze recorded with D, bethe_msg, pm_ch, S1 = bethe_msg + 2 pm_ch on the frozen path's
state). Emulation (exact, the stop rule never alters the trajectory before it fires): stop round =
min(first round with an accepted freeze, first freeze round + 5); list = freezes up to the stop round; output =
first argmin of the selection score in freeze order (lib: strict <). Effort / latency / #splits = cumulative values
at the stop round. Frames that converge in the root chunk (never split) have one codeword: aggregated (unsplit*).
Validation: the replay's emulated headline vs the lib's decode_batch on the first 20k frames of shard 0 (v_*).
"""
import glob
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "RESULTS/bethe_select"


def load(snr):
    fs = sorted(glob.glob(str(OUT / f"raw/snr{snr}_s*.npz")))
    parts = []
    for k, f in enumerate(fs):
        d = np.load(f)
        info = json.loads(str(d["info"]))
        a = {x: d[x] for x in d.files if x != "info"}
        off = k * 10 ** 10  # make gidx unique across shards
        for p in ("f_gidx", "z_gidx", "r_gidx", "v_gidx"):
            if len(a[p]):
                a[p] = a[p].astype(np.int64) + off
        parts.append((info, a))
    A = {x: np.concatenate([p[1][x] for p in parts]) for x in parts[0][1]}
    U = {k: sum(p[0]["unsplit"][k] for p in parts) for k in parts[0][0]["unsplit"]}
    return parts[0][0], U, A, len(fs)


class Emu:
    def __init__(self, A):
        self.A = A
        fg, zg, rg = A["f_gidx"], A["z_gidx"], A["r_gidx"]
        assert np.all(np.diff(fg) > 0) and np.all(np.diff(zg) >= 0) and np.all(np.diff(rg) >= 0)
        self.N = len(fg)
        self.zf = np.searchsorted(fg, zg)  # frame index of each freeze
        self.zs = np.searchsorted(zg, fg, "left")
        self.ze = np.searchsorted(zg, fg, "right")
        self.rs = np.searchsorted(rg, fg, "left")
        self.re = np.searchsorted(rg, fg, "right")
        self.C = A["f_Csum"][self.zf]
        self.has = self.ze > self.zs

    def run(self, acc, sel):
        A, N = self.A, self.N
        INF = 10 ** 9
        ar = np.where(acc, A["z_round"], INF)
        acc_round = np.full(N, INF)
        np.minimum.at(acc_round, self.zf, ar)
        stop = np.minimum(A["f_first_freeze"] + 5, acc_round)
        last = A["r_round"][np.maximum(self.re - 1, 0)]  # recording ended early: all paths frozen / budget
        stop = np.where(self.has, np.minimum(stop, last), 0)
        inc = A["z_round"] <= stop[self.zf]
        sc = np.where(inc, sel, np.inf)
        mn = np.full(N, np.inf)
        np.minimum.at(mn, self.zf, sc)
        is_min = inc & (sc == mn[self.zf])
        first = np.full(N, -1)
        idx = np.nonzero(is_min)[0]
        # first in freeze order per frame
        fidx = self.zf[idx]
        u, k = np.unique(fidx, return_index=True)
        first[u] = idx[k]
        ok = np.zeros(N, bool)
        ok[self.has] = A["z_correct"][first[self.has]]
        ridx = np.where(self.has, self.rs + stop - 1, self.re - 1)
        assert np.all(A["r_round"][ridx] == np.where(self.has, stop, A["r_round"][ridx]))
        eff = A["r_cum_effort"][ridx]
        lat = A["r_cum_latency"][ridx]
        nsp = A["r_cum_nsplit"][ridx]
        nd = np.zeros(N, np.int64)
        # distinct codewords in the list
        key = self.zf.astype(np.int64) * 1000 + A["z_did"]
        uk = np.unique(key[inc])
        np.add.at(nd, (uk // 1000).astype(np.int64), 1)
        chosen_D = np.where(self.has, A["z_D"][np.maximum(first, 0)], np.nan)
        minD = np.full(N, np.inf)
        np.minimum.at(minD, self.zf, np.where(inc, A["z_D"], np.inf))
        chosen_did = np.where(self.has, A["z_did"][np.maximum(first, 0)], -1)
        return dict(ok=ok, eff=eff, lat=lat, nsplit=nsp, stop=stop, nd=nd, chosen_D=chosen_D, minD=minD,
                    chosen_did=chosen_did, first=first)


def main():
    res = {}
    L = []
    for snr in ("3.0", "3.5", "4.0"):
        if not glob.glob(str(OUT / f"raw/snr{snr}_s*.npz")):
            continue
        info, U, A, nsh = load(snr)
        tau = info["tau"]
        E = Emu(A)
        frames = U["frames"]
        D, B, pm, s1, C = A["z_D"], A["z_bethe"], A["z_pm_ch"], A["z_s1"], E.C
        ovr = A["z_overridden"]
        # ---- validation vs lib ----
        base = E.run(D <= tau, D)
        val = {}
        if len(A["v_gidx"]):
            vi = {int(g): i for i, g in enumerate(A["v_gidx"])}
            sel = np.array([g in vi for g in A["f_gidx"].tolist()])
            k = np.array([vi[int(g)] for g in A["f_gidx"][sel]])
            val = dict(split_frames_compared=int(sel.sum()), lib_frames=int(len(A["v_gidx"])),
                       effort_eq=float(np.mean(base["eff"][sel] == A["v_eff"][k])),
                       latency_eq=float(np.mean(base["lat"][sel] == A["v_lat"][k])),
                       nsplit_eq=float(np.mean(base["nsplit"][sel] == A["v_nsplit"][k])),
                       ok_eq=float(np.mean(base["ok"][sel] == A["v_ok"][k])),
                       has_eq=float(np.mean(E.has[sel] == A["v_conv"][k])),
                       Dout_eq=float(np.mean(np.isclose(np.where(E.has[sel], base["chosen_D"][sel], 0),
                                                         np.where(A["v_conv"][k], A["v_Dout"][k], 0), atol=1e-6))))
        # ---- theory check: (bethe_msg + pm_ch) - C(y) vs D on every frozen path ----
        dev = (B + pm - C) - D
        th = {}
        for name, m in (("no_override", ovr == 0), ("override>=1", ovr >= 1)):
            if m.any():
                th[name] = dict(n=int(m.sum()), pct_1_10_50_90_99=np.percentile(dev[m], [1, 10, 50, 90, 99]).round(2).tolist(),
                                mean_abs=float(np.mean(np.abs(dev[m]))))
        th["frac_override"] = float(np.mean(ovr >= 1))
        th["corr_D_vs_bethe+pm-C"] = float(np.corrcoef(D, B + pm - C)[0, 1])
        th["corr_D_vs_S1-C"] = float(np.corrcoef(D, s1 - C)[0, 1])
        # ---- selection rules under the headline stop rule (D accept) ----
        n_err_unsplit = U["unsplit_wrong"]
        sels = {"D (headline)": D, "S1": s1, "bethe_msg": B, "bethe_msg+pm_ch": B + pm,
                "S1, ties/near-ties by D": None}
        selres = {}
        multi = base["nd"] >= 2
        for name, sc in sels.items():
            if sc is None:
                continue
            r = E.run(D <= tau, sc)
            err = int((~r["ok"]).sum()) + n_err_unsplit
            agree = float(np.mean(r["chosen_did"][multi] == base["chosen_did"][multi])) if multi.any() else None
            fixed = int(np.sum(~base["ok"] & r["ok"]))
            broken = int(np.sum(base["ok"] & ~r["ok"]))
            selres[name] = dict(FE=err, FER=err / frames, agree_with_D_on_multi=agree, fixed=fixed, broken=broken)
        # ---- accept rules (with D selection and with S1 selection) ----
        accs = {"D <= 5Lc (headline)": D <= tau,
                "(bethe_msg+pm_ch) - C <= 5Lc": (B + pm - C) <= tau,
                "S1 - C <= 5Lc": (s1 - C) <= tau}
        # raw S1 threshold calibrated to the headline's mean effort (bisection on theta)
        base_eff = (base["eff"].sum() + U["unsplit_eff"]) / frames
        lo, hi = float(np.min(s1)) - 1, float(np.max(s1)) + 1
        for _ in range(40):
            th_ = 0.5 * (lo + hi)
            r = E.run(s1 <= th_, D)
            if (r["eff"].sum() + U["unsplit_eff"]) / frames > base_eff:
                lo = th_
            else:
                hi = th_
        theta = hi
        accs[f"S1 <= theta (theta = {theta:.1f}, matched effort)"] = s1 <= theta
        accres = {}
        for an, am in accs.items():
            for sn, sc in (("D", D), ("S1", s1)):
                r = E.run(am, sc)
                err = int((~r["ok"]).sum()) + n_err_unsplit
                accres[f"{an}; select {sn}"] = dict(
                    FE=err, FER=err / frames, effort=(r["eff"].sum() + U["unsplit_eff"]) / frames,
                    latency=(r["lat"].sum() + 5 * U["unsplit"]) / frames,
                    fixed=int(np.sum(~base["ok"] & r["ok"])), broken=int(np.sum(base["ok"] & ~r["ok"])))
        res[snr] = dict(frames=frames, shards=nsh, unsplit=U, split_frames=E.N, tau=tau, validation=val, theory=th,
                        multi_distinct_frames=int(multi.sum()), frac_multi=float(multi.sum() / frames),
                        D_argmin_is_ML_in_list=True, selection=selres, accept=accres, theta=theta)
    (OUT / "summary.json").write_text(json.dumps(res, indent=1))
    for snr, r in res.items():
        L.append(f"\n## {float(snr):g} dB: {r['frames']:.3g} frames ({r['split_frames']} split), tau = 5 L_c = {r['tau']:.2f}; "
                 f">= 2 distinct codewords in the list (headline stop): {r['multi_distinct_frames']} frames ({r['frac_multi']:.2e})\n")
        v = r["validation"]
        if v:
            L.append(f"Validation vs lib (first {v['lib_frames']} frames, {v['split_frames_compared']} split): effort / latency / #splits / "
                     f"correct / converged / D_out identical in {v['effort_eq']:.4f} / {v['latency_eq']:.4f} / {v['nsplit_eq']:.4f} / "
                     f"{v['ok_eq']:.4f} / {v['has_eq']:.4f} / {v['Dout_eq']:.4f} of the split frames.\n")
        t = r["theory"]
        L.append("Theory check, every frozen path: dev = (bethe_msg + pm_ch) - C(y) - D, C(y) = sum_i softplus(-|L_i|)")
        for k in ("no_override", "override>=1"):
            if k in t:
                L.append(f"- {k}: n = {t[k]['n']}, dev 1/10/50/90/99% = {t[k]['pct_1_10_50_90_99']}, mean |dev| = {t[k]['mean_abs']:.2f}")
        L.append(f"- corr(D, bethe_msg + pm_ch - C) = {t['corr_D_vs_bethe+pm-C']:.3f}; corr(D, S1 - C) = {t['corr_D_vs_S1-C']:.3f}; "
                 f"frozen paths with >= 1 overridden clamp: {t['frac_override']:.3f}\n")
        L.append("| selection (headline stop rule) | FE | FER | agreement with argmin D (multi-codeword frames) | fixed / broken vs D |")
        L.append("|---|---|---|---|---|")
        for k, s in r["selection"].items():
            L.append(f"| {k} | {s['FE']} | {s['FER']:.3e} | {s['agree_with_D_on_multi']:.4f} | {s['fixed']} / {s['broken']} |")
        L.append("\n| accept rule / selection | FE | FER | effort | latency | fixed / broken vs headline |")
        L.append("|---|---|---|---|---|---|")
        for k, s in r["accept"].items():
            L.append(f"| {k} | {s['FE']} | {s['FER']:.3e} | {s['effort']:.3f} | {s['latency']:.3f} | {s['fixed']} / {s['broken']} |")
    (OUT / "tables.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
