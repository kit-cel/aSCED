# pylint: disable=invalid-name
"""Collect the alpha = 1.9 vs 2 paired check (sweeps/isit_transfer_alpha_run.py) on BG2 (132,66).

Per snr: pairing check (identical frame count + per-batch sha1 of both runs), FER of each alpha, discordant pairs
(McNemar): n_corrected = frames wrong with alpha 2 but right with 1.9, n_lost = right with 2 but wrong with 1.9,
exact two-sided McNemar p; FER ratio 1.9 / 2 with a paired 95% CI (log-ratio, delta method for paired
proportions: var = (b + c) / (x_1.9 x_2)); mean-effort ratio (BP only and incl. one iteration per scored
candidate) with a paired delta-method 95% CI; survivor-set changes: frames reaching a prune, frames whose survivor
set at some prune differs under the other alpha (computed from each run's own prune dump; the two counts must
agree because both runs are identical up to the first differing prune), ambiguous boundary ties, and the
consistency check 'frames whose output / effort differ must have a survivor change'.
Writes RESULTS/isit_transfer/alpha_check/summary.json (+ prints a table).  NOT `uv run`.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
from scipy import stats

import isit_transfer_common as itc  # noqa: F401  (chdir to the repo root via the runner chain)

Z = 1.959963984540054


def ratio_ci_paired_means(x, y):
    """mean(x) / mean(y) with a paired delta-method 95% CI."""
    x = x.astype(np.float64)
    y = y.astype(np.float64)
    n = len(x)
    r = x.mean() / y.mean()
    d = x - r * y
    se = d.std(ddof=1) / math.sqrt(n) / y.mean()
    return dict(ratio=r, lo=r - Z * se, hi=r + Z * se, mean_a=x.mean(), mean_b=y.mean())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="RESULTS/isit_transfer/alpha_check")
    out = Path(ap.parse_args().out)
    res = []
    for d in sorted(out.glob("raw/snr*")):
        f = {k: (d / f"{k}.npz", d / f"{k}.json") for k in ("a1.9", "a2")}
        if not all(x.exists() for v in f.values() for x in v):
            print(d.name, "incomplete")
            continue
        a, b = np.load(f["a1.9"][0]), np.load(f["a2"][0])
        ja, jb = json.load(open(f["a1.9"][1])), json.load(open(f["a2"][1]))
        paired = len(a["ok"]) == len(b["ok"]) and list(a["batch_sha1"]) == list(b["batch_sha1"])
        oka, okb = a["ok"], b["ok"]
        n = len(oka)
        x19, x2 = int((~oka).sum()), int((~okb).sum())
        n_corr = int((oka & ~okb).sum())  # wrong with 2, right with 1.9
        n_lost = int((~oka & okb).sum())  # right with 2, wrong with 1.9
        m = n_corr + n_lost
        p_mcn = float(stats.binomtest(n_corr, m, 0.5).pvalue) if m else 1.0
        if x19 and x2:
            r = x19 / x2
            se = math.sqrt(m / (x19 * x2)) if m else 0.0
            fer_ratio = dict(ratio=r, lo=r * math.exp(-Z * se), hi=r * math.exp(Z * se))
        else:
            fer_ratio = dict(ratio=None, lo=None, hi=None)
        ea, eb = a["effort"].astype(np.int64), b["effort"].astype(np.int64)
        eff = ratio_ci_paired_means(ea, eb)
        effi = ratio_ci_paired_means(ea + a["scored"], eb + b["scored"])
        # survivor-set changes (each run's own dump) and consistency
        ch_a = set(a["prune_gid"][a["prune_first_change"] >= 0].tolist())
        ch_b = set(b["prune_gid"][b["prune_first_change"] >= 0].tolist())
        amb = set(a["prune_gid"][a["prune_ambiguous"]].tolist()) | set(b["prune_gid"][b["prune_ambiguous"]].tolist())
        reach_a, reach_b = set(a["prune_gid"].tolist()), set(b["prune_gid"].tolist())
        differ = np.flatnonzero((oka != okb) | (ea != eb))
        unexplained = [int(g) for g in differ if g not in ch_a and g not in amb]
        row = dict(snr=ja["snr"], frames=n, paired=paired, fe_alpha1_9=x19, fe_alpha2=x2,
                   fer_alpha1_9=x19 / n, fer_alpha2=x2 / n, fer_ratio_1_9_over_2=fer_ratio,
                   discordant=dict(corrected_by_1_9=n_corr, lost_by_1_9=n_lost, mcnemar_exact_p=p_mcn),
                   effort_ratio_bp=eff, effort_ratio_incl_scoring=effi,
                   frames_reaching_prune=len(reach_b), frames_reaching_prune_equal=reach_a == reach_b,
                   prunes_alpha2_run=jb["prunes"], prunes_changed_alpha2_run=jb["prunes_changed_by_other_alpha"],
                   frames_survivors_changed=len(ch_b), survivor_change_sets_agree=ch_a == ch_b,
                   frames_ambiguous_ties=len(amb), frames_output_or_effort_differ=int(len(differ)),
                   frames_differ_without_survivor_change=len(unexplained),
                   provenance=dict(lib=jb["provenance"]["lib_head"], so_md5=jb["provenance"]["so_md5"],
                                   asced=jb["provenance"]["asced_head"]),
                   ok_min_300fe_better=min(x19, x2) >= 300)
        res.append(row)
        fr = fer_ratio
        print(f"{row['snr']} dB  n={n}  paired={paired}  FE 1.9/2 = {x19}/{x2}  "
              f"FER ratio {fr['ratio'] if fr['ratio'] is None else round(fr['ratio'], 3)} "
              f"[{fr['lo'] and round(fr['lo'], 3)}, {fr['hi'] and round(fr['hi'], 3)}]  "
              f"corrected {n_corr} lost {n_lost} (McNemar p {p_mcn:.3g})  effort ratio {eff['ratio']:.4f} "
              f"[{eff['lo']:.4f}, {eff['hi']:.4f}]  prune frames {len(reach_b)}, survivors changed {len(ch_b)} "
              f"(agree {ch_a == ch_b}; unexplained diffs {len(unexplained)})")
    json.dump(dict(points=res), open(out / "summary.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
