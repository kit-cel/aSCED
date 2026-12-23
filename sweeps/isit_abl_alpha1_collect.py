# pylint: disable=invalid-name
"""Collects the Table I alpha = 1 row (ISIT review 1, task 3) -> RESULTS/isit_abl_alpha1/summary.{json,md}.

(B) paired, main: RESULTS/isit_abl_alpha1/raw/snr{3,4}/B256_a1__shard0 (sweeps/isit_abl_alpha1_run.py) vs the
    headline RESULTS/isit_revision/beam/raw/snr{3,4}/B256__shard0 (jobs 617202/617203) on the SAME frames (role 5,
    same batches; LLR sha1 chains asserted equal; optional extension tasks 3-4 add shard 1 of BOTH variants
    under RESULTS/isit_abl_alpha1; split-frame sets asserted equal = same 5-it. root). Uses the
    Point / pair / ratio_ci code of sweeps/isit_rev_beam_collect.py unchanged: b = only alpha-1 wrong,
    c = only alpha-2 wrong, both = n11; FER ratio alpha1/alpha2 = (n11 + b) / (n11 + c) with the exact conditional
    95% CI (Clopper-Pearson on b | b + c), exact McNemar p, plus z = (b - c) / sqrt(b + c); effort BP-only and
    incl. S-scoring (one unit per scored candidate, D3) on the same frames, effort ratio with a paired
    normal-approximation 95% CI (per-frame differences; non-split frames differ by 0).
(A) optional, Table I convention: RESULTS/isit_abl_alpha1_tableI/raw/000{1,2}_*/result.json (sweeps/isit_task_runner.py
    on sweeps/isit_abl_alpha1_tableI_manifest.csv = the v00 rows with pm_ch 2 -> 1, same seeds 2026121030/40,
    32 threads) vs RESULTS/isit_ablation/raw v00 (0001 / 0012): FER ratio +- unpaired Poisson sigma
    sqrt(1/FE_a + 1/FE_b) and effort-incl. ratio exactly as in Table I. Skipped if absent.
  .venv-isit/bin/python sweeps/isit_abl_alpha1_collect.py
NOT `uv run`.
"""
import argparse
import glob
import json
import sys
from pathlib import Path

import numpy as np

BEAM_SWEEPS = Path("/home/pj9034/aSCED/.claude/worktrees/beam_search/sweeps")
sys.path.insert(0, str(BEAM_SWEEPS))
import isit_rev_beam_collect as rc  # noqa: E402

ROOT = BEAM_SWEEPS.parent
SNRS = (3.0, 4.0)
ABL_V00 = {3.0: "0001", 4.0: "0012"}


def load_point(roots, variant, snr):
    js = []
    paths = sorted({p for r in roots for p in glob.glob(str(r / "raw" / f"snr{snr:g}" / f"{variant}__shard*.json"))})
    for p in paths:
        j = json.load(open(p))
        j["_path"] = Path(p)
        js.append(j)
    return rc.Point(js) if js else None


def effort_ratio_ci(pa, pb):
    """Paired effort ratio A/B (BP only and incl. scoring) with a normal-approx. 95% CI from per-frame differences
    (records exist for every split frame; non-split frames are identical and contribute d = 0)."""
    common = np.intersect1d(pa.batches, pb.batches)
    A, B = pa.restricted(common), pb.restricted(common)
    N = A["frames"]
    m = A["rec"]["n_splits"] > 0
    assert np.array_equal(A["rec"]["gid"][m], B["rec"]["gid"][B["rec"]["n_splits"] > 0])
    mb = B["rec"]["n_splits"] > 0
    out = {}
    for name, ka in (("bp", ("effort",)), ("incl", ("effort", "scored"))):
        ea = sum(A["rec"][k][m].astype(np.float64) for k in ka)
        eb = sum(B["rec"][k][mb].astype(np.float64) for k in ka)
        d = ea - eb
        mean_b = (B["ns_eff"] + eb.sum()) / N
        md = d.sum() / N
        var = (np.sum(d ** 2) / N - md ** 2) * N / (N - 1)
        se = np.sqrt(var / N)
        out[name] = dict(ratio=1 + md / mean_b, ci95=[1 + (md - 1.96 * se) / mean_b, 1 + (md + 1.96 * se) / mean_b],
                         mean_A=(A["ns_eff"] + ea.sum()) / N, mean_B=mean_b, frames_differ=int((d != 0).sum()))
    return out


def paired(alpha_root, rev_root):
    res = {}
    for snr in SNRS:
        # B256 = revision shard 0 (batches [0, 50) / [0, 200)) + optional extension shard 1 (tasks 3-4, alpha root)
        pa, pb = load_point([alpha_root], "B256_a1", snr), load_point([rev_root, alpha_root], "B256", snr)
        if pa is None:
            continue
        assert [tuple(j["batches"]) for j in pa.js] == [tuple(j["batches"]) for j in pb.js], "batch ranges differ"
        assert [j["llr_sha1_of_batch_sha1s"] for j in pa.js] == [j["llr_sha1_of_batch_sha1s"] for j in pb.js], \
            "LLR sha1 chains differ: not the same frames"
        assert {j["provenance"]["so_md5"] for j in pa.js} == {j["provenance"]["so_md5"] for j in pb.js}, "builds"
        assert all(j["readback"]["alpha"] == 1.0 for j in pa.js) and all(j["readback"]["alpha"] == 2.0 for j in pb.js)
        p = rc.pair(pa, pb, f"Table I: alpha 1 (A) vs headline alpha 2 (B), {snr:g} dB")
        b, c = p["only_A_wrong"], p["only_B_wrong"]
        p["z"] = (b - c) / np.sqrt(b + c) if b + c else 0.0
        p["effort_ratio"] = effort_ratio_ci(pa, pb)
        p["point_A"], p["point_B"] = pa.summary(), pb.summary()
        res[f"{snr:g}"] = p
    return res


def tablei(abl_root, alpha_root):
    res = {}
    for i, snr in enumerate(SNRS, 1):
        fa = glob.glob(str(alpha_root / "raw" / f"{i:04d}_*" / "result.json"))
        fb = glob.glob(str(abl_root / "raw" / f"{ABL_V00[snr]}_*" / "result.json"))
        if not fa:
            continue
        a, h = json.load(open(fa[0])), json.load(open(fb[0]))
        assert a["seed"] == h["seed"] and a["num_threads"] == h["num_threads"] == 32 and a["snr"] == h["snr"] == snr

        def eff(d):
            ps = d["oracle"]["prune_stats"]
            t = lambda x: x["success"] + x["error"]  # noqa: E731
            sc = (t(ps["scored_candidates_post_sum"]) + t(ps["scored_candidates_pre_sum"])) / d["trials"]
            return d["average_beam_search_effort"], d["average_beam_search_effort"] + sc

        (ea, eia), (eh, eih) = eff(a), eff(h)
        r = a["fer"] / h["fer"]
        res[f"{snr:g}"] = dict(fe=a["errors"], frames=a["trials"], fer=a["fer"], fe_v00=h["errors"], fer_v00=h["fer"],
                               fer_ratio=r, sigma=r * np.sqrt(1 / a["errors"] + 1 / h["errors"]),
                               effort=ea, effort_incl=eia, effort_incl_v00=eih, effort_incl_ratio=eia / eih,
                               note="unpaired Poisson sigma, Table I convention (same seed, per-thread streams)")
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--alpha-root", default=str(ROOT / "RESULTS/isit_abl_alpha1"))
    ap.add_argument("--rev-root", default=str(ROOT / "RESULTS/isit_revision/beam"))
    ap.add_argument("--abl-root", default=str(ROOT / "RESULTS/isit_ablation"))
    ap.add_argument("--tablei-root", default=str(ROOT / "RESULTS/isit_abl_alpha1_tableI"))
    a = ap.parse_args()
    out = dict(paired=paired(Path(a.alpha_root), Path(a.rev_root)),
               tableI_unpaired=tablei(Path(a.abl_root), Path(a.tablei_root)),
               p_rank_3dB=dict(alpha1=None, alpha2=None, source="RESULTS/prune_scores/offline_pooled.json dumps."
                               "dump_fpw1024_snr3.scores.{bethe_msg+pm_ch, bethe_msg+2pm_ch}.F128_bw64.auc"))
    pooled = json.load(open(ROOT / "RESULTS/prune_scores/offline_pooled.json"))["dumps"]["dump_fpw1024_snr3"]["scores"]
    out["p_rank_3dB"].update(alpha1=pooled["bethe_msg+pm_ch"]["F128_bw64"]["auc"],
                             alpha2=pooled["bethe_msg+2pm_ch"]["F128_bw64"]["auc"],
                             events=pooled["bethe_msg+pm_ch"]["F128_bw64"]["events"])
    Path(a.alpha_root).mkdir(parents=True, exist_ok=True)
    with open(Path(a.alpha_root) / "summary.json", "w") as f:
        json.dump(out, f, indent=1, default=str)
    L = ["# Table I alpha = 1 row (sweeps/isit_abl_alpha1_collect.py)", "",
         "## (B) paired vs headline (alpha 2), same frames (revision role 5)", "",
         "| Eb/N0 | frames | FE a1 / a2 | b (only a1) / c (only a2) | z | FER ratio a1/a2 [95% CI] | McNemar p | "
         "effort incl. a1 / a2 | effort ratio [95% CI] |", "|---|---|---|---|---|---|---|---|---|"]
    for s, p in out["paired"].items():
        e = p["effort_ratio"]["incl"]
        L.append(f"| {s} dB | {p['frames']:.3g} | {p['fe_A']} / {p['fe_B']} | {p['only_A_wrong']} / {p['only_B_wrong']} "
                 f"| {p['z']:.2f} | {p['ratio']:.3f} [{p['ci95'][0]:.3f}, {p['ci95'][1]:.3f}] | {p['mcnemar_p']:.3g} | "
                 f"{e['mean_A']:.3f} / {e['mean_B']:.3f} | {e['ratio']:.4f} [{e['ci95'][0]:.4f}, {e['ci95'][1]:.4f}] |")
    if out["tableI_unpaired"]:
        L += ["", "## (A) Table I convention (same seed as v00, unpaired sigma)", "",
              "| Eb/N0 | FER (FE) | ratio +- 1 sigma | effort incl. ratio |", "|---|---|---|---|"]
        for s, t in out["tableI_unpaired"].items():
            L.append(f"| {s} dB | {t['fer']:.3e} ({t['fe']}) | {t['fer_ratio']:.2f} +- {t['sigma']:.2f} | "
                     f"{t['effort_incl_ratio']:.3f} |")
    pr = out["p_rank_3dB"]
    L += ["", f"P_rank (AUC, F128_bw64, 3.0 dB, {pr['events']} events): alpha 1 {pr['alpha1']:.3f}, "
          f"alpha 2 {pr['alpha2']:.3f} ({pr['source']})"]
    (Path(a.alpha_root) / "summary.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
