# pylint: disable=invalid-name
"""Collects WP F2A (sweeps/isit_f2a_run.py; ROOT/RESULTS/isit_f2a/raw/snr3) into
  RESULTS/isit_f2a/summary.json + summary.md   per point (score, B): FE / frames / FER + Clopper-Pearson 95 % CI,
      no-codeword (detected) / wrong-codeword (undetected) / oracle classes (ML-type, pruned, survived-not-found,
      found-not-selected), effort BP-only and charged incl. scoring (mean, p50 / p99 / p99.9 / max, exact from the
      merged histograms), theoretical effort / scoring / peak / latency bounds, peak concurrency, parallel BP
      iteration depth (latency), split fraction, core-h; checks (peak max == B, latency <= 155, one build, frames);
      paired comparisons on the common frames (revision collector's pair(): discordant counts, exact McNemar,
      exact conditional 95 % CI of the FER ratio, paired effort) between the scores at equal B and a few cross-B
      pairs; published fig1a_*_snr30 points and the Table I ablation (B 256) vs the common-frame points (different
      samples: unpaired ratio with a log-normal 95 % CI); sacct CPUTimeRAW of the jobs.
  RESULTS/isit_f2a/provenance.json             jobs, nodes, lib, scripts, frames, sacct.
  docs/isit/width_round/f2a/figures/data/      candidate .dat files (published files untouched):
      fig1a_<score>_snr30_cand_tableI256.dat = common-frame points, B 256 row = Table I ablation value (author's rule)
      fig1a_<score>_snr30_cand_common.dat    = all seven B from the common role-5 frames
      + manifest.json
Scoring charge (TASK §3): +1 BP-iteration equivalent per Bethe-scored candidate (S1, genie); none for unsat / qbeam.
  <beam_search>/.venv-isit/bin/python sweeps/isit_f2a_collect.py
NOT `uv run`.
"""
import argparse
import itertools
import json
import math
import os
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BS_ROOT = Path(os.environ.get("ISIT_SWEEPS", "/home/pj9034/aSCED/.claude/worktrees/beam_search/sweeps")).resolve().parent
sys.path.insert(0, str(BS_ROOT / "sweeps"))
import numpy as np  # noqa: E402
import isit_rev_beam_collect as rc  # noqa: E402  (Point, pair, cp_ci, pct, merge_hist; no decoder import)

SCORES = ("unsat", "qbeam", "S1", "genie")
PAPER = {"unsat": "wt(s) (syndrome weight)", "qbeam": "S_Ye", "S1": "S_2 (sim. S1)", "genie": "genie"}
BETHE = {"S1": True, "genie": True, "unsat": False, "qbeam": False}
WIDTHS = (32, 64, 128, 256, 512, 1024, 2048)
T_BUDGET, CHUNK, ROUNDS = 155, 5, 30
ABL = BS_ROOT / "RESULTS" / "isit_ablation" / "raw"
TABLE_I = {"S1": "0001_H_v00_headline", "unsat": "0005_H_v04_score_unsat", "qbeam": "0006_H_v05_score_qbeam",
           "genie": "0023_H_v11_genie"}
FIGDATA = BS_ROOT / "docs" / "isit" / "figures" / "data"
OSD4 = BS_ROOT / "RESULTS" / "osd4_5g" / "snr3.0" / "result.json"
CROSS_PAIRS = [("S1_B64", "unsat_B256", "paper: S1 B 64 ~ wt(s) B 256"),
               ("S1_B128", "unsat_B1024", "paper: S1 B 128 ~ wt(s) B 1024"),
               ("S1_B256", "unsat_B2048", "paper: S1 B 256 vs wt(s) B 2048"),
               ("S1_B2048", "S1_B256", "S1 width: B 2048 vs B 256"),
               ("unsat_B2048", "unsat_B256", "wt(s) width: B 2048 vs B 256"),
               ("qbeam_B2048", "qbeam_B256", "S_Ye width: B 2048 vs B 256"),
               ("genie_B2048", "genie_B256", "genie width: B 2048 vs B 256"),
               ("S1_B2048", "genie_B2048", "S1 vs genie at B 2048")]


def bounds(B, W):
    """Theoretical per-frame bounds (T = 155 = root + 30 rounds of I = 5): children per round 2^r up to the first
    prune (2^r = B, r* = log2 B), then 2 W; the first prune scores B candidates, later prunes 2 W (no prune after the
    last round)."""
    r_star = int(round(math.log2(B)))
    paths = 1 + sum(2 ** r for r in range(1, r_star + 1)) + (ROUNDS - r_star) * 2 * W
    scored = B + (ROUNDS - 1 - r_star) * 2 * W
    return dict(effort_bp=CHUNK * paths, scored=scored, effort_incl=CHUNK * paths + scored, peak=B, latency=T_BUDGET)


def load_points(raw):
    shards = defaultdict(list)
    for p in sorted(raw.glob("*__shard*.json")):
        j = json.loads(p.read_text())
        j["_path"] = p
        shards[j["variant"]].append(j)
    return {v: rc.Point(js) for v, js in shards.items()}


def point_summary(pt):
    s = pt.summary()
    j0 = pt.js[0]
    score, B, W, W0 = j0["score"], j0["B"], j0["W"], j0["W0"]
    hist = {k: rc.merge_hist(j["hist"][k] for j in pt.js) for k in j0["hist"]}
    charged = "effort_incl" if BETHE[score] else "effort"
    eoc = {int(k): v for k, v in s["err_outcome_counts"].items()}
    fe = s["fe"]
    s.update(score=score, paper_name=PAPER[score], B=B, W=W, W0=W0,
             scoring_charge="bethe" if BETHE[score] else "none",
             effort_charged_mean=s["effort_incl_mean"] if BETHE[score] else s["effort_mean"],
             effort_charged_pct=rc.pct(hist[charged]),
             ranked_candidates_per_frame=s["scored_per_frame"],
             no_cw=s["no_codeword"], wrong_cw=fe - s["no_codeword"],
             ml_type=eoc.get(1, 0), found_not_selected=eoc.get(2, 0), pruned=eoc.get(3, 0),
             survived_not_found=eoc.get(4, 0), other_class=eoc.get(0, 0),
             bounds=bounds(B, W), shard_jobs=sorted({(j["slurm"]["array_job"], j["slurm"]["array_task"],
                                                     j["slurm"]["node"]) for j in pt.js}, key=str),
             llr_digests={f"{j['batches'][0]}-{j['batches'][1]}": j["llr_sha1_of_batch_sha1s"] for j in pt.js})
    if not BETHE[score]:
        s["effort_incl_note"] = "effort_incl_* = effort + ranked candidates (NOT charged: no Bethe evaluation)"
    assert s["wrong_cw"] >= 0 and s["ml_type"] + s["found_not_selected"] + s["pruned"] + s["survived_not_found"] \
        + s["other_class"] == fe, (pt.variant, eoc, fe)
    return s


def pair_charged(pa, pb, label, summ):
    d = rc.pair(pa, pb, label)
    sa, sb = summ[pa.variant], summ[pb.variant]
    d["effort_charged_A"] = d["effort_incl_A"] if BETHE[sa["score"]] else d["effort_A"]
    d["effort_charged_B"] = d["effort_incl_B"] if BETHE[sb["score"]] else d["effort_B"]
    d["ci_scope"] = "shared frames (identical for every F2A point: role 5, batches [0, 75) x 20000 unless topped up)"
    return d


def unpaired(fe_a, n_a, fe_b, n_b):
    r = (fe_a / n_a) / (fe_b / n_b)
    se = math.sqrt(1 / fe_a + 1 / fe_b)
    return dict(ratio=r, ci95_lognormal=(r * math.exp(-1.96 * se), r * math.exp(1.96 * se)))


def read_dat(path):
    rows = []
    for line in path.read_text().splitlines():
        if line.startswith("#") or not line.strip():
            continue
        parts = line.split()
        if parts[0] == "B":
            cols = parts
            continue
        rows.append(dict(zip(cols, [float(x) for x in parts])))
    return rows


def table_i():
    out = {}
    for score, pre in TABLE_I.items():
        d = next(ABL.glob(f"{pre}*_snr3"))
        r = json.loads((d / "result.json").read_text())
        psx = r["oracle"]["prune_stats"]
        n, fe = int(r["trials"]), int(r["errors"])
        eff = (psx["effort_sum"]["error"] + psx["effort_sum"]["success"]) / n
        sc = (psx["scored_candidates_post_sum"]["error"] + psx["scored_candidates_post_sum"]["success"]) / n
        oc = r["oracle"]["outcome_counts"]
        out[score] = dict(source=str(d.relative_to(BS_ROOT) / "result.json"), variant=r["variant"], frames=n, fe=fe,
                          fer=fe / n, fer_ci95=rc.cp_ci(fe, n), effort_bp=eff, scored_per_frame=sc,
                          effort_charged=eff + sc if BETHE[score] else eff,
                          avg_effort_lib=r["average_beam_search_effort"], peak_max=psx["peak_active_paths_max"],
                          latency_max=r["latency_dist"]["max"], latency_p99=r["latency_dist"]["p99"],
                          latency_p999=r["latency_dist"]["p999"], seed=r["seed"], T=r["max_iterations"],
                          W=r["beam_width"], W0=int(r["first_prune_width"]), prune_genie=r["prune_genie"],
                          prune_score=r["prune_score"], ml_type=oc["ML_ERROR"], pruned=oc["PRUNED"],
                          survived_not_found=oc["SURVIVED_NOT_FOUND"], found_not_selected=oc["FOUND_NOT_SELECTED"],
                          sampler="lib Simulation_Env (simulate), 32 threads, stop at >= 300 FE", lib=r.get("lib"))
        assert abs(out[score]["effort_bp"] - r["average_beam_search_effort"]) < 1e-9, score
    return out


def sacct(jobs):
    if not jobs:
        return {}
    try:
        txt = subprocess.run(["sacct", "-j", ",".join(sorted(jobs)), "-X", "-P", "-n", "--format",
                              "JobID,State,Elapsed,CPUTimeRAW,AllocCPUS,NodeList,ExitCode"],
                             capture_output=True, text=True, check=True).stdout
    except Exception as e:  # pragma: no cover
        return dict(error=str(e))
    rows = [dict(zip(("job", "state", "elapsed", "cputime_raw_s", "cpus", "node", "exit"), ln.split("|")))
            for ln in txt.strip().splitlines()]
    tot = sum(int(r["cputime_raw_s"] or 0) for r in rows)
    return dict(rows=rows, total_core_h=tot / 3600,
                states={s: sum(r["state"] == s for r in rows) for s in {r["state"] for r in rows}})


def write_dat(path, name, rows, header):
    with open(path, "w") as f:
        f.write(f"# {name}: generated by sweeps/isit_f2a_collect.py (WP F2A, width round 2027-01-01) -- CANDIDATE, "
                "not plotted; do not edit\n")
        for h in header:
            f.write(f"# {h}\n")
        f.write("B fer fe effort frames fer_lo fer_hi effort_charged W W0\n")
        for r in rows:
            f.write(f"{r['B']} {r['fer']:.6g} {r['fe']} {r['effort']:.6g} {r['frames']} {r['lo']:.6g} {r['hi']:.6g} "
                    f"{r['effort_charged']:.6g} {r['W']} {r['W0']}\n")


def fmt(x, nd=3):
    return f"{x:.{nd}e}" if isinstance(x, float) and (abs(x) < 1e-2 and x != 0) else (
        f"{x:.{nd + 1}g}" if isinstance(x, float) else str(x))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT / "RESULTS" / "isit_f2a"))
    ap.add_argument("--data-out", default=str(ROOT / "docs" / "isit" / "width_round" / "f2a" / "figures" / "data"))
    a = ap.parse_args()
    root = Path(a.root)
    pts = load_points(root / "raw" / "snr3")
    summ = {v: point_summary(p) for v, p in sorted(pts.items())}
    grid = {(s, B): f"{s}_B{B}" for s in SCORES for B in WIDTHS}
    missing = [v for v in grid.values() if v not in summ]
    # checks
    frames = {v: s["frames"] for v, s in summ.items()}
    checks = dict(missing=missing, peak_equals_B={v: s["peak_max"] == s["B"] for v, s in summ.items()},
                  latency_le_T={v: s["latency_max"] <= T_BUDGET for v, s in summ.items()},
                  one_build=sorted({s["so_md5"] for s in summ.values()}), frames=frames,
                  common_batches=sorted({tuple(s["batches"]) for s in summ.values()}),
                  fe_below_300=sorted(v for v, s in summ.items() if s["fe"] < 300),
                  max_observed_le_bounds={v: (s["effort_pct"]["max"] <= s["bounds"]["effort_bp"]
                                              and s["effort_incl_pct"]["max"] <= s["bounds"]["effort_incl"])
                                          for v, s in summ.items()})
    # pairs: scores at equal B, then cross-B
    pairs = []
    for B in WIDTHS:
        for sa, sb in itertools.combinations(("S1", "unsat", "qbeam", "genie"), 2):
            va, vb = f"{sa}_B{B}", f"{sb}_B{B}"
            if va in pts and vb in pts:
                pairs.append(dict(kind="equal_B", width=B,
                                  **pair_charged(pts[va], pts[vb], f"{sa} vs {sb} @ B {B}", summ)))
    for va, vb, label in CROSS_PAIRS:
        if va in pts and vb in pts:
            pairs.append(dict(kind="cross_B", **pair_charged(pts[va], pts[vb], label, summ)))
    # published points and Table I (different samples)
    tab = table_i()
    published = {}
    for score in SCORES:
        f = FIGDATA / f"fig1a_{score}_snr30.dat"
        rows = read_dat(f)
        lines = [ln for ln in f.read_text().splitlines() if ln.startswith("# row B=")]
        for r in rows:
            B = int(r["B"])
            src = next((ln.split(": ", 1)[1] for ln in lines if ln.startswith(f"# row B={B}:")), "")
            n_pub = r["fe"] / r["fer"]
            d = dict(score=score, B=B, fer=r["fer"], fe=int(r["fe"]), frames_est=round(n_pub), effort_bp=r["effort"],
                     source=src, fer_ci95=rc.cp_ci(int(r["fe"]), int(round(n_pub))))
            v = grid[(score, B)]
            if v in summ:
                s = summ[v]
                d.update(common_fer=s["fer"], common_fe=s["fe"], common_frames=s["frames"],
                         common_effort_bp=s["effort_mean"],
                         same_frames_as_common=bool("isit_revision" in src),
                         **{"pub_over_common_" + k: x for k, x in
                            unpaired(int(r["fe"]), n_pub, s["fe"], s["frames"]).items()})
            published[f"{score}_B{B}"] = d
    genie_note = ("published genie B 128 (prune_scores 0029 'GA') = genie with the OTHER survivors ranked by wt(s) "
                  "(prune_score ''); the F2A genie (= Table I v11) ranks them by S1 at every B -> different "
                  "configuration, published point kept untouched")
    if "genie_B128" in published:
        published["genie_B128"]["config_match"] = False
        published["genie_B128"]["note"] = genie_note
    tabcmp = {}
    for score, t in tab.items():
        v = grid[(score, 256)]
        if v in summ:
            s = summ[v]
            tabcmp[score] = dict(tableI_fer=t["fer"], tableI_fe=t["fe"], tableI_frames=t["frames"],
                                 common_fer=s["fer"], common_fe=s["fe"], common_frames=s["frames"],
                                 **{"tableI_over_common_" + k: x for k, x in
                                    unpaired(t["fe"], t["frames"], s["fe"], s["frames"]).items()})
    fig3 = None
    if "S1_B256" in pts:  # Fig. 3 sample at 3 dB = revision B256 = shard 0 of S1_B256
        j0 = next(j for j in pts["S1_B256"].js if j["batches"] == [0, 50])
        fig3 = dict(source="RESULTS/isit_revision/beam/summary.json points['B256@3'] (jobs 617202/617203)",
                    frames=j0["frames"], fe=j0["fe"], fer=j0["fe"] / j0["frames"],
                    fer_ci95=rc.cp_ci(j0["fe"], j0["frames"]), effort_bp=j0["effort_mean"],
                    effort_incl=j0["effort_incl_mean"], equals_f2a_S1_B256_shard0=True,
                    tableI_over_fig3=unpaired(tab["S1"]["fe"], tab["S1"]["frames"], j0["fe"], j0["frames"]))
    osd4 = json.loads(OSD4.read_text()) if OSD4.exists() else {}
    osd4 = dict(source=str(OSD4.relative_to(BS_ROOT)), fer=osd4.get("fer"), fe=osd4.get("errors"),
                frames=osd4.get("trials"), note="OSD-4 reference line (existing fig1a_osd4_snr30.dat; not ML, no "
                                                "new runs)") if osd4 else None
    # candidate .dat files
    dout = Path(a.data_out)
    dout.mkdir(parents=True, exist_ok=True)
    dat_manifest = {}
    for score in SCORES:
        common, tabrows = [], []
        for B in WIDTHS:
            v = grid[(score, B)]
            if v not in summ:
                continue
            s = summ[v]
            r = dict(B=B, fer=s["fer"], fe=s["fe"], effort=s["effort_mean"], frames=s["frames"], lo=s["fer_ci95"][0],
                     hi=s["fer_ci95"][1], effort_charged=s["effort_charged_mean"], W=s["W"], W0=s["W0"])
            common.append(r)
            if B == 256:
                t = tab[score]
                tabrows.append(dict(B=B, fer=t["fer"], fe=t["fe"], effort=t["effort_bp"], frames=t["frames"],
                                    lo=t["fer_ci95"][0], hi=t["fer_ci95"][1], effort_charged=t["effort_charged"],
                                    W=t["W"], W0=t["W0"]))
            else:
                tabrows.append(r)
        cfg = (f"5G BG2 Zc11 R1/2, Eb/N0 3.0 dB; curve {PAPER[score]}; W0 = B/2, W = min(W0, 64); T 155, I 5, "
               f"esD5K5, max_unsat, prune after chunk, NMSA 0.75; ablation row {TABLE_I[score].split('_H_')[1]}"
               + (" (genie = S1 ranking + transmitted path kept first at every prune)" if score == "genie" else ""))
        eff = ("effort = BP iterations (BP only); effort_charged = + 1 per Bethe-scored candidate"
               if BETHE[score] else "effort = BP iterations; effort_charged = effort (no Bethe evaluation)")
        frames_note = ("common frames: stream role 5 'revision' (MASTER_SEED 20261215), batches "
                       f"{sorted({tuple(summ[grid[(score, B)]]['batches']) for B in WIDTHS if grid[(score, B)] in summ})}"
                       " x 20000, decode_batch, identical for every score and B (paired); lib isit-ablation @06e3651")
        fer_note = "fer_lo / fer_hi = Clopper-Pearson 95 %; B = peak concurrent decoders (observed max == B asserted)"
        n1 = f"fig1a_{score}_snr30_cand_tableI256"
        write_dat(dout / f"{n1}.dat", n1, tabrows,
                  [cfg, frames_note, f"row B=256: Table I ablation value ({tab[score]['source']}, simulate seed "
                   f"{tab[score]['seed']}, {tab[score]['frames']} frames): other sample than the other rows (author's "
                   "rule: Table I values at B 256 for both panels)", eff, fer_note])
        n2 = f"fig1a_{score}_snr30_cand_common"
        write_dat(dout / f"{n2}.dat", n2, common,
                  [cfg, frames_note, "all rows incl. B=256 from the common frames (pure paired curve)", eff, fer_note])
        dat_manifest[n1] = dict(file=f"data/{n1}.dat", points=len(tabrows), b256_source=tab[score]["source"])
        dat_manifest[n2] = dict(file=f"data/{n2}.dat", points=len(common), b256_source="common frames")
    with open(dout / "manifest.json", "w") as f:
        json.dump(dict(generator="sweeps/isit_f2a_collect.py", note="CANDIDATES for Fig. 2(a) (data name fig1a_*); "
                       "the published docs/isit/figures/data/fig1a_* files are unchanged", files=dat_manifest),
                  f, indent=1)
    # jobs / sacct
    jobs = {j["slurm"]["array_job"] for p in pts.values() for j in p.js if j["slurm"]["array_job"]}
    sa = sacct(jobs)
    prov = dict(stage="ISIT_F2A", mirror_root=str(ROOT), beam_search_root=str(BS_ROOT), jobs=sorted(jobs),
                sacct=sa, lib=dict(head=next(iter(summ.values()))["lib_head"], so_md5=checks["one_build"]),
                scripts=next(iter(pts.values())).js[0]["provenance"]["script_md5"],
                asced_head=next(iter(pts.values())).js[0]["provenance"]["asced_head"],
                stream=dict(role="revision", role_id=5, master_seed=20261215, snr=3.0, batch_size=20000),
                bitid_files=[str(p.relative_to(ROOT)) for p in sorted(root.glob("bitid_*.json"))])
    out = dict(points=summ, checks=checks, pairs=pairs, published=published, table_I=tab, table_I_vs_common=tabcmp,
               fig3_sample=fig3, osd4=osd4, genie_definition=genie_note, provenance=prov)
    with open(root / "summary.json", "w") as f:
        json.dump(out, f, indent=1, default=str)
    with open(root / "provenance.json", "w") as f:
        json.dump(prov, f, indent=1, default=str)
    write_md(root / "summary.md", out)
    print(f"points {len(summ)}/28, missing {missing}, FE<300 {checks['fe_below_300']}, "
          f"peak!=B {[v for v, ok in checks['peak_equals_B'].items() if not ok]}, builds {checks['one_build']}, "
          f"core-h (sacct) {sa.get('total_core_h')}")


def write_md(path, o):
    L = ["# WP F2A: Fig. 2(a) width grid at 3.0 dB -- collected by sweeps/isit_f2a_collect.py", "",
         "## Points (common frames)", "",
         "| score | B | W/W0 | frames | FE | FER [95% CI] | no-cw / wrong-cw | ML / pruned / SNF / FNS | effort BP mean / p99 / p99.9 / max | charged mean / p99 / p99.9 / max | peak mean / p99 / max | depth mean / p99 / p99.9 / max | bounds effort / charged |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for v, s in sorted(o["points"].items(), key=lambda kv: (SCORES.index(kv[1]["score"]), kv[1]["B"])):
        e, c, p, la = s["effort_pct"], s["effort_charged_pct"], s["peak_pct"], s["latency_pct"]
        lo, hi = s["fer_ci95"]
        L.append(f"| {s['score']} | {s['B']} | {s['W']}/{s['W0']} | {s['frames']:.3g} | {s['fe']} | "
                 f"{s['fer']:.3e} [{lo:.2e}, {hi:.2e}] | {s['no_cw']} / {s['wrong_cw']} | "
                 f"{s['ml_type']} / {s['pruned']} / {s['survived_not_found']} / {s['found_not_selected']} | "
                 f"{e['mean']:.2f} / {e['p99']} / {e['p99.9']} / {e['max']} | "
                 f"{c['mean']:.2f} / {c['p99']} / {c['p99.9']} / {c['max']} | "
                 f"{p['mean']:.2f} / {p['p99']} / {p['max']} | {la['mean']:.2f} / {la['p99']} / {la['p99.9']} / "
                 f"{la['max']} | {s['bounds']['effort_bp']} / "
                 f"{s['bounds']['effort_incl'] if s['scoring_charge'] == 'bethe' else s['bounds']['effort_bp']} |")
    L += ["", "SNF = survived-not-found, FNS = found-not-selected (oracle classes). Depth = parallel BP iteration "
          "depth (latency), bound 155. Charged = + 1 per Bethe-scored candidate (S1, genie); = BP for wt(s), S_Ye.",
          "", "## Paired comparisons (same frames)", "",
          "| pair | frames | FE A / B | only-A / only-B / both | FER ratio A/B [95% CI] | McNemar p | charged effort A / B |",
          "|---|---|---|---|---|---|---|"]
    for d in o["pairs"]:
        L.append(f"| {d['label']} | {d['frames']:.3g} | {d['fe_A']} / {d['fe_B']} | {d['only_A_wrong']} / "
                 f"{d['only_B_wrong']} / {d['both_wrong']} | {d['ratio']:.3f} [{d['ci95'][0]:.3f}, {d['ci95'][1]:.3f}]"
                 f" | {d['mcnemar_p']:.2g} | {d['effort_charged_A']:.2f} / {d['effort_charged_B']:.2f} |")
    L += ["", "## Published fig1a_*_snr30 points vs common frames (different samples unless noted)", "",
          "| point | published FER (FE) | common FER (FE) | pub/common [95% CI] | same frames | source |",
          "|---|---|---|---|---|---|"]
    for v, d in o["published"].items():
        if "common_fer" in d:
            ci = d["pub_over_common_ci95_lognormal"]
            L.append(f"| {v} | {d['fer']:.3e} ({d['fe']}) | {d['common_fer']:.3e} ({d['common_fe']}) | "
                     f"{d['pub_over_common_ratio']:.3f} [{ci[0]:.3f}, {ci[1]:.3f}] | {d['same_frames_as_common']} | "
                     f"{d['source'][:90]} |")
    L += ["", "## B 256: Table I ablation vs common frames", "",
          "| score | Table I FER (FE / frames) | common FER (FE / frames) | ratio [95% CI] |", "|---|---|---|---|"]
    for sc, d in o["table_I_vs_common"].items():
        ci = d["tableI_over_common_ci95_lognormal"]
        L.append(f"| {sc} | {d['tableI_fer']:.3e} ({d['tableI_fe']} / {d['tableI_frames']}) | {d['common_fer']:.3e} "
                 f"({d['common_fe']} / {d['common_frames']}) | {d['tableI_over_common_ratio']:.3f} "
                 f"[{ci[0]:.3f}, {ci[1]:.3f}] |")
    if o["fig3_sample"]:
        f3 = o["fig3_sample"]
        L += ["", f"Fig. 3 sample at 3 dB: {f3['fer']:.3e} ({f3['fe']} / {f3['frames']}), = F2A S1_B256 shard 0; Table I / "
              f"Fig. 3 = {f3['tableI_over_fig3']['ratio']:.3f} [{f3['tableI_over_fig3']['ci95_lognormal'][0]:.3f}, "
              f"{f3['tableI_over_fig3']['ci95_lognormal'][1]:.3f}]"]
    c = o["checks"]
    L += ["", "## Checks", "", f"- missing: {c['missing']}", f"- FE < 300: {c['fe_below_300']}",
          f"- peak != B: {[v for v, ok in c['peak_equals_B'].items() if not ok]}",
          f"- latency > 155: {[v for v, ok in c['latency_le_T'].items() if not ok]}",
          f"- observed max > bound: {[v for v, ok in c['max_observed_le_bounds'].items() if not ok]}",
          f"- builds: {c['one_build']}; batch ranges: {c['common_batches']}",
          f"- sacct: {o['provenance']['sacct'].get('total_core_h')} core-h, states {o['provenance']['sacct'].get('states')}"]
    path.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
