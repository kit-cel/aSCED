"""Builds sweeps/plot_data/beam_results.json (read-only on RESULTS)."""
import csv, glob, json, os, datetime, re
from pathlib import Path

WT = Path("/home/pj9034/aSCED/.claude/worktrees/beam_search")
RES = WT / "RESULTS"
MAIN = Path("/home/pj9034/aSCED/RESULTS")
OUT = WT / "sweeps/plot_data/beam_results.json"
MIN_FE = 200

def load(p):
    with open(p) as f:
        return json.load(f)

def mtime(p):
    return datetime.datetime.fromtimestamp(os.path.getmtime(p)).strftime("%Y-%m-%d %H:%M")

def num(v, typ=float):
    if v is None: return None
    if isinstance(v, str):
        v = v.strip()
        if v == "": return None
    return typ(v)

CODE_5G = "5G BG2 Zc=11 (k=66, n=132 transmitted; aSCED-48 code)"
CODE_256 = "CCSDS(256,128)"
CODE_128 = "CCSDS(128,64)"

# ---- library provenance (see beam_inventory.md section 'Provenance') ----
LIB = {
    "waterfall": dict(lib_branch="beam_search", lib_commit="4636e7b", venv=".venv via `uv run` (uv.lock then pinned to beam_search)",
                      lib_evidence="inferred: run 2026-11-09 00:14; decoder_stats has vn_split_counts (added 4636e7b, 11-08 22:06); next commit 4aa5770 landed 11-09 01:06"),
    "phase3": dict(lib_branch="beam_search", lib_commit="95a687a", venv=".venv via `uv run` (uv.lock bumped to 95a687a)",
                   lib_evidence="sweeps/HANDOFF_phase3_beam_search.md (verified by that session); SLURM 562050"),
    "phase3_rerun": dict(lib_branch="beam_search", lib_commit="a2c7aec", venv=".venv via `uv run`",
                         lib_evidence="inferred: rerun SLURM 564855/564878 on 2026-11-13 17:19-17:28, 3 min after a2c7aec (merge of GF2 slice heap-overflow + thread_local fixes, 17:16); uv.lock now pins a2c7aec"),
    "diversity": dict(lib_branch="feature/split-score-policy-interfaces", lib_commit="719d4fb", venv=".venv (since reinstalled)",
                      lib_evidence="inferred: SLURM 575488 ran 2026-11-19 17:36-18:10; runner needs clamp_llr (719d4fb, 17:34); next commit 5e84be4 at 22:19"),
    "oracle": dict(lib_branch="feature/split-score-policy-interfaces", lib_commit="5e84be4", venv=".venv (since reinstalled)",
                   lib_evidence="inferred: SLURM 575652 ran 2026-11-19 22:20; needs oracle_trace (5e84be4, 22:19); prune_timing commit 97a2dd8 came at 23:44"),
    "oracle_prune_timing": dict(lib_branch="feature/split-score-policy-interfaces", lib_commit="97a2dd8", venv=".venv (since reinstalled)",
                                lib_evidence="inferred: SLURM 575781 ran 2026-11-19 23:49; needs prune_timing=after_chunk/unsat_checks (97a2dd8, 23:44); next commit c5dd14d 11-20 00:15"),
    "noir": dict(lib_branch="feature/ec-combined", lib_commit="03f759c", venv=".venv-comb",
                 lib_evidence="sweeps/noir_array.sbatch uses .venv-comb; .venv-comb direct_url = worktrees/ec-combined (@03f759c); SLURM 589072"),
    "noir_smoke": dict(lib_branch="feature/ec-combined", lib_commit="03f759c", venv=".venv-comb (assumed, same runner/day as noir)",
                       lib_evidence="inferred: smoke run 2026-11-25 19:26 before noir SLURM 589072"),
    "split_pct": dict(lib_branch="feature/split-percentile", lib_commit="55185f3", venv=".venv-pct",
                      lib_evidence="sweeps/split_pct_array.sbatch uses .venv-pct (installed 11-25 19:29 from worktrees/split-percentile @55185f3); SLURM 589092"),
    "split_pct_smoke": dict(lib_branch="feature/split-percentile", lib_commit="55185f3", venv=".venv-pct (assumed)",
                            lib_evidence="inferred: smoke run 2026-11-25 19:33, after .venv-pct install 19:29; split_policy needs 55185f3"),
    "beam_rules": dict(lib_branch="feature/beam-split-rules", lib_commit="5bfd6e1", venv=".venv-bsr",
                       lib_evidence="sweeps/beamrules_array.sbatch + beamrules_task_runner.py use .venv-bsr; .venv-bsr direct_url = "
                                    "channel-code-lib2 worktrees/beam-split-rules (installed 2026-11-30 21:50 from that worktree, "
                                    "whose head 5bfd6e1 was committed 21:57; worktree clean now); split_policy max_unsat, split_allowed, "
                                    "split_priority, beam_initial_iters, first_prune_width need 5bfd6e1; SLURM 593156"),
}
# lib epoch: pre/post GF2::Vector_::slice heap-overflow fix (2c9a743, 11-11) and thread_local fix
EPOCH = {"4636e7b": "A (pre-2c9a743 fixes)", "95a687a": "A (pre-2c9a743 fixes)",
         "a2c7aec": "B", "719d4fb": "B", "5e84be4": "B", "97a2dd8": "B", "03f759c": "B", "55185f3": "B",
         "5bfd6e1": "B"}

BASE_5G = dict(cn_update="msa", norm_factor=0.75, scheduling="flooding", early_stopping=True,
               iters_per_round=5, warm_start=True, eligible_vns="all (state + IR VNs eligible)",
               frame_error_scope="all n_ext positions (Simulation_Env 'all'; punctured/IR included)")

def blank_point():
    return dict(source_dir=None, row=None, tag=None, code=None, pcm=None, num_ad_blocks=None,
                n_ext=None, k=None, snr=None, beam_width=None, prune_timing=None, score_policy=None,
                split_policy=None, split_percentile=None, split_top_k=None, split_mask=None, split_priority=None,
                beam_initial_iters=None, first_prune_width=None, split_counts_by_vn_type=None,
                split_share_by_vn_type=None, forbidden_splits=None, target_converged=None,
                keep_alive=None, max_split_rounds=None, clamp_llr=None, hard_clamps=None,
                iters_per_round=None, max_iterations=None, warm_start=None, cn_update=None,
                norm_factor=None, scheduling=None, early_stopping=None, eligible_vns=None,
                frame_error_scope=None, oracle_trace=None,
                fer=None, errors=None, trials=None, effort=None, latency=None, wall_seconds=None,
                num_threads=None, target_errors=None, max_transmissions=None,
                lib_branch=None, lib_commit=None, lib_epoch=None, venv=None, lib_evidence=None,
                slurm_job=None, date=None, comparable_group=None, smoke=False, below_200_fe=None,
                duplicate_of=None, notes=None)

def fill_common(p, lib_key):
    p.update(LIB[lib_key])
    p["lib_epoch"] = EPOCH[p["lib_commit"]]

def group_id(p):
    code = {CODE_5G: "5G", CODE_256: "CCSDS256", CODE_128: "CCSDS128"}[p["code"]]
    pcm = p["pcm"] + (f"_nb{p['num_ad_blocks']}" if p["num_ad_blocks"] else "")
    bp = f"{p['cn_update']}{p['norm_factor'] if p['cn_update']=='msa' else ''}"
    return f"{code}|{pcm}|{bp}|ipr{p['iters_per_round']}"

points = []

def finish(p):
    p["hard_clamps"] = (p["clamp_llr"] is not None and p["clamp_llr"] >= 1e5)
    p["below_200_fe"] = (p["errors"] is not None and p["errors"] < MIN_FE)
    p["comparable_group"] = group_id(p)
    # split-rule options (lib 5bfd6e1); runs before it had no such option and behaved like the defaults below
    if p["split_mask"] is None: p["split_mask"] = "all"
    if p["beam_initial_iters"] is None: p["beam_initial_iters"] = p["iters_per_round"]
    if p["first_prune_width"] is None: p["first_prune_width"] = p["beam_width"]
    points.append(p)

# ---------------- 1. Phase-2 waterfall (no result.json; run_result.json + stats.json) -------------
WF = RES / "beam_search_ir_vn_waterfall"
for cfg in sorted(WF.glob("beam*")):
    rr = load(cfg / "run_result.json"); st = load(cfg / "stats.json")
    for snr, fer, fe, wall in rr["pts"]:
        key = f"{snr:g}"
        p = blank_point(); p.update(BASE_5G)
        p.update(source_dir=str((cfg).relative_to(WT)), row=None, tag=rr["name"], code=CODE_5G, pcm="H_ext",
                 num_ad_blocks=2, n_ext=176, k=66, snr=snr, beam_width=rr["beam_width"], prune_timing="split_time",
                 score_policy="channel_llr (pre-interface discrepancy_score)", split_policy="min_abs_llr",
                 split_percentile=None, split_top_k=1, target_converged=1, keep_alive=False, max_split_rounds=None,
                 clamp_llr=30.0, max_iterations=rr["max_iterations"], oracle_trace=False,
                 fer=fer, errors=int(st["frame_errors"][key]), trials=int(st["trials"][key]), wall_seconds=wall,
                 num_threads=8, target_errors=200, max_transmissions=3_000_000, slurm_job="interactive",
                 date=mtime(cfg / "run_result.json"))
        assert p["errors"] == fe
        fill_common(p, "waterfall")
        p["notes"] = "Phase-2 waterfall (sweeps/beam_search_ir_vn_waterfall.py); effort/latency not instrumented in this lib"
        finish(p)

# ---------------- 2. phase3 -------------
with open(WT / "sweeps/phase3_manifest.csv") as f:
    p3rows = list(csv.DictReader(f))
for d in sorted((RES / "phase3").glob("*/result.json")):
    r = load(d); row = int(d.parent.name[:4])
    if r["kind"] != "beam": continue
    m = p3rows[row - 1]; assert m["tag"] == r["tag"]
    p = blank_point(); p.update(BASE_5G)
    p.update(source_dir=str(d.parent.relative_to(WT)), row=row, tag=r["tag"], code=CODE_5G, pcm="H_ext",
             num_ad_blocks=r["num_ad_blocks"], n_ext=154 + 11 * r["num_ad_blocks"], k=66, snr=r["snr"],
             beam_width=r["beam_width"], prune_timing="split_time",
             score_policy="channel_llr (pre-interface discrepancy_score)", split_policy="min_abs_llr",
             split_top_k=r["split_top_k"], target_converged=r["target_converged"], keep_alive=False,
             clamp_llr=30.0, max_iterations=r["max_iterations"], oracle_trace=False,
             fer=r["fer"], errors=r["errors"], trials=r["trials"],
             effort=r.get("average_beam_search_effort"), latency=r.get("average_beam_search_latency"),
             wall_seconds=r["wall_seconds"], num_threads=32, target_errors=200, max_transmissions=3_000_000,
             date=mtime(d))
    rerun = p["date"].startswith("2026-11-13")
    fill_common(p, "phase3_rerun" if rerun else "phase3")
    p["slurm_job"] = ("564855/564878" if rerun else "562050")
    p["notes"] = f"phase3 group {r['group']}"
    finish(p)

# ---------------- 3. diversity -------------
for d in sorted((RES / "diversity").glob("*/result.json")):
    r = load(d); row = int(d.parent.name[:4])
    ka = bool(int(r["keep_alive"]))
    p = blank_point(); p.update(BASE_5G)
    p.update(source_dir=str(d.parent.relative_to(WT)), row=row, tag=r["tag"], code=CODE_5G, pcm="H_ext",
             num_ad_blocks=2, n_ext=176, k=66, snr=r["snr"], beam_width=16, prune_timing="split_time",
             score_policy=r["score_policy"], split_policy="min_abs_llr", split_top_k=1,
             target_converged=int(r["target_converged"]), keep_alive=ka,
             max_split_rounds=(int(r["max_split_rounds"]) if ka else None),
             clamp_llr=float(r["clamp_llr"]), max_iterations=1000, oracle_trace=False,
             fer=r["fer"], errors=r["errors"], trials=r["trials"],
             effort=r.get("average_beam_search_effort"), latency=r.get("average_beam_search_latency"),
             wall_seconds=r["wall_seconds"], num_threads=32, target_errors=200, max_transmissions=20_000_000,
             slurm_job="575488", date=mtime(d))
    fill_common(p, "diversity")
    p["notes"] = f"diversity group {r['group']}" + ("; target_converged ignored when keep_alive is on" if ka else "")
    finish(p)

# ---------------- 4. oracle / oracle_prune_timing / noir / split_pct (+ smokes) -------------
def from_oracle_runner(d, lib_key, slurm, code=CODE_5G, pcm="H_ext", nb=2, smoke=False):
    r = load(d); row = int(d.parent.name[:4])
    p = blank_point(); p.update(BASE_5G)
    n_ext = r.get("n", 176 if pcm == "H_ext" else None)
    if code != CODE_5G:
        p.update(eligible_vns="all", frame_error_scope="all n positions (Simulation_Env 'all')")
    sp = (r.get("split_policy") or "min_abs_llr")
    q = num(r.get("split_percentile"))
    cn = (r.get("cn_update") or "msa") or "msa"
    p.update(source_dir=str(d.parent.relative_to(WT)), row=row, tag=r["tag"], code=code, pcm=pcm,
             num_ad_blocks=nb, n_ext=n_ext, k=r.get("k", 66), snr=r["snr"], beam_width=int(r["beam_width"]),
             prune_timing=r.get("prune_timing", "split_time"), score_policy=r.get("score_policy", "channel_llr"),
             split_policy=sp, split_percentile=q, split_top_k=(num(r.get("split_top_k"), int) or 1),
             target_converged=1, keep_alive=False, clamp_llr=30.0, max_iterations=1000, oracle_trace=True,
             cn_update=cn, norm_factor=(0.75 if cn == "msa" else None),
             fer=r["fer"], errors=r["errors"], trials=r["trials"],
             effort=r.get("average_beam_search_effort"), latency=r.get("average_beam_search_latency"),
             wall_seconds=r["wall_seconds"], num_threads=r.get("num_threads", 32),
             target_errors=r.get("target_errors"), max_transmissions=r.get("max_transmissions"),
             slurm_job=slurm, date=mtime(d), smoke=smoke)
    if p["prune_timing"] is None: p["prune_timing"] = "split_time"
    fill_common(p, lib_key)
    return p

for d in sorted((RES / "oracle").glob("*/result.json")):
    p = from_oracle_runner(d, "oracle", "575652"); p["target_errors"] = 200; p["max_transmissions"] = 20_000_000
    p["notes"] = "oracle trajectory-survival trace on (observational only)"; finish(p)
for d in sorted((RES / "oracle_prune_timing").glob("*/result.json")):
    p = from_oracle_runner(d, "oracle_prune_timing", "575781"); p["target_errors"] = 200; p["max_transmissions"] = 20_000_000
    p["notes"] = "after_chunk: children not pruned at split; next chunk runs on up to 2*beam_width paths, then re-score+prune"; finish(p)
for sub, key, job, smoke in (("noir", "noir", "589072", False), ("noir_smoke", "noir_smoke", "smoke (interactive)", True)):
    for d in sorted((RES / sub).glob("*/result.json")):
        r = load(d)
        if r.get("architecture") != "beam": continue
        pcm = r["pcm"]
        p = from_oracle_runner(d, key, job, pcm=pcm, nb=(2 if pcm == "H_ext" else None), smoke=smoke)
        p["n_ext"] = r["n"]; p["k"] = r["k"]
        if pcm == "H":
            p["eligible_vns"] = "all (incl. 22 punctured state VNs)"
            p["frame_error_scope"] = "all 154 positions (Simulation_Env 'all'; punctured state VNs included)"
        p["notes"] = ("smoke run (target errors below policy)" if smoke else "no-IR control sweep")
        finish(p)
for sub, key, job, smoke in (("split_pct", "split_pct", "589092", False), ("split_pct_smoke", "split_pct_smoke", "smoke (interactive)", True)):
    for d in sorted((RES / sub).glob("*/result.json")):
        r = load(d)
        if r.get("architecture") != "beam": continue
        c = r["code"]
        if c == "5g":
            p = from_oracle_runner(d, key, job, smoke=smoke)
        else:
            code = CODE_256 if c == "CCSDS(256,128)" else CODE_128
            p = from_oracle_runner(d, key, job, code=code, pcm="H", nb=None, smoke=smoke)
            p["n_ext"] = r["n"]; p["k"] = r["k"]; p["prune_timing"] = "split_time"; p["score_policy"] = "channel_llr"
        p["notes"] = ("smoke run" if smoke else "split-percentile sweep") + "; split_policy abs_llr_percentile (q=0 bit-identical to min_abs_llr per lib 55185f3)"
        finish(p)

# ---------------- 5. beam split rules (lib 5bfd6e1, SLURM 593156) -------------
VT_NAMES = ("normal", "state", "ir")
MASK_DESC = {("H", "all"): "all (incl. 22 punctured state VNs)",
             ("H", "normal"): "split_allowed: the 132 normal VNs only (22 state VNs excluded)",
             ("H_ext", "all"): BASE_5G["eligible_vns"],
             ("H_ext", "noState"): "split_allowed: normal + IR VNs (22 state VNs excluded)",
             ("H_ext", "irFirst"): "split_allowed: normal + IR VNs (22 state VNs excluded); split_priority: IR VNs first"}
with open(WT / "sweeps/beamrules_manifest.csv") as f:
    brrows = list(csv.DictReader(f))
for d in sorted((RES / "beam_rules").glob("*/result.json")):
    r = load(d); row = int(d.parent.name[:4])
    m = brrows[row - 1]; assert m["tag"] == r["tag"] and float(m["snr"]) == r["snr"], (d, m)
    pcm = r["pcm"]; bo = r["beam_options"]; rec = r["oracle_recorded_options"]
    p = from_oracle_runner(d, "beam_rules", "593156", pcm=pcm, nb=(2 if pcm == "H_ext" else None))
    p["n_ext"] = r["n"]; p["k"] = r["k"]
    if pcm == "H":
        p["frame_error_scope"] = "all 154 positions (Simulation_Env 'all'; punctured state VNs included)"
    assert bo["split_policy"] == r["split_policy"] == rec["split_policy"] and bo["mask"] == r["mask"]
    cnt = r["split_counts_by_vn_type"]; tot = sum(cnt)
    assert cnt == r["oracle_all_splits_by_vn_type"] and r["forbidden_splits"] == 0, d
    p.update(split_mask=bo["mask"], eligible_vns=MASK_DESC[(pcm, bo["mask"])],
             split_priority=("IR VNs first (priority IR 0, normal 1)" if bo["split_priority_set"] else None),
             beam_initial_iters=int(rec["beam_initial_iters"]), first_prune_width=int(rec["first_prune_width"]),
             split_counts_by_vn_type=dict(zip(VT_NAMES, cnt)),
             split_share_by_vn_type=dict(zip(VT_NAMES, [c / tot for c in cnt])),
             forbidden_splits=r["forbidden_splits"])
    p["notes"] = ("beam split-rule sweep (sweeps/beamrules_task_runner.py on the noir beam_bw16 decoder); "
                  "split counts = every split event on every path over all frames (decoder_stats vn_split_counts); "
                  "beam_initial_iters / first_prune_width are the effective values (0 in the manifest = iters_per_round / beam_width)")
    finish(p)

# ---------------- duplicates (identical config, different run) -------------
def cfgkey(p):
    return tuple(p[k] for k in ("code", "pcm", "num_ad_blocks", "beam_width", "prune_timing", "split_top_k",
                                "target_converged", "keep_alive", "max_split_rounds", "clamp_llr", "max_iterations",
                                "iters_per_round", "cn_update", "snr")) + (
        (p["split_percentile"] or 0.0), p["score_policy"].split(" ")[0],
        p["split_policy"] if p["split_policy"].startswith("max_unsat") else "min_abs_llr",
        p["split_mask"], p["beam_initial_iters"], p["first_prune_width"])
from collections import defaultdict
byk = defaultdict(list)
for p in points:
    if not p["smoke"]:
        byk[cfgkey(p)].append(p)
for k, ps in byk.items():
    if len(ps) > 1:
        for p in ps:
            p["duplicate_of"] = [q["source_dir"] for q in ps if q is not p]

# ---------------- references -------------
refs = []
def ref(label, kind, code, snr, fer, errors, trials, effort, latency, source, date, notes, pcm=None):
    refs.append(dict(reference=True, label=label, kind=kind, code=code, pcm=pcm, snr=snr, fer=fer, errors=errors,
                     trials=trials, effort=effort, latency=latency, source=source, date=date,
                     below_200_fe=(errors is not None and errors < MIN_FE), notes=notes))

# aSCED-48 own simulator: fixed_sequential mpg16 tc6
for d in sorted((RES / "phase3").glob("*mpg_sequential_tc6*/result.json")):
    r = load(d)
    ref("aSCED-48 (fixed_sequential, mpg16, tc6; own simulator)", "aSCED-48", CODE_5G, r["snr"], r["fer"], r["errors"],
        r["trials"], r.get("average_ensemble_effort"), r.get("average_ensemble_latency"), str(d.parent.relative_to(WT)),
        mtime(d), "phase3 mpg_comparison; base H 88x154", pcm="H (aSCED-48 ensemble on base H)")
for d in sorted((RES / "phase3").glob("*mpg_sequential_tc1*/result.json")):
    r = load(d)
    ref("aSCED-48 (fixed_sequential, mpg16, tc1; own simulator)", "aSCED-48 tc1", CODE_5G, r["snr"], r["fer"], r["errors"],
        r["trials"], r.get("average_ensemble_effort"), r.get("average_ensemble_latency"), str(d.parent.relative_to(WT)),
        mtime(d), "phase3 mpg_comparison (target_num_converged=1 variant)", pcm="H (aSCED-48 ensemble on base H)")
for d in sorted((RES / "fallback").glob("*_asced48_*/result.json")):
    r = load(d)
    ref("aSCED-48 (fixed_sequential, mpg16, tc6; own simulator)", "aSCED-48", CODE_5G, r["snr"], r["fer"], r["errors"],
        r["trials"], r.get("average_ensemble_effort"), r.get("average_ensemble_latency"), str(d.parent.relative_to(WT)),
        mtime(d), "fallback sweep aSCED-48-only rows (SLURM 576846)", pcm="H (aSCED-48 ensemble on base H)")
# cross_test aSCED-48 shards: merge per SNR
ct = defaultdict(list)
for d in sorted((RES / "cross_test/collect").glob("*_asced48_*/result.json")):
    r = load(d); ct[r["snr"]].append((d, r))
for snr, lst in sorted(ct.items()):
    e = sum(r["errors"] for _, r in lst); t = sum(r["trials"] for _, r in lst)
    eff = sum(r["average_ensemble_effort"] * r["trials"] for _, r in lst) / t
    lat = sum(r["average_ensemble_latency"] * r["trials"] for _, r in lst) / t
    ref("aSCED-48 (fixed_sequential, mpg16, tc6; own simulator)", "aSCED-48", CODE_5G, snr, e / t, e, t, eff, lat,
        "; ".join(str(d.parent.relative_to(WT)) for d, _ in lst), max(mtime(d) for d, _ in lst),
        f"cross_test collect (SLURM 576561), {len(lst)} shard(s) merged", pcm="H (aSCED-48 ensemble on base H)")
# TCOM-paper aSCED-48 (main checkout)
P = MAIN / "fig_x_zc11_r4n=132/aSCED_48_split1_batch2"
st = load(P / "stats.json")
for k in st["trials"]:
    fe, tr = int(st["frame_errors"][k]), int(st["trials"][k])
    ref("aSCED-48 (TCOM paper run, full_parallel, 48 paths)", "aSCED-48 paper", CODE_5G, float(k), fe / tr, fe, tr,
        None, None, str(P), mtime(P / "stats.json"), "main checkout; full_parallel selector (not fixed_sequential); target 1000 FE",
        pcm="H (aSCED-48 ensemble on base H)")
# plain BP (NMSA 0.75, 32 it) on base H
st = load(WF / "nmsa_fresh/stats.json"); ds = load(WF / "nmsa_fresh/decoder_stats.json")
for k in st["trials"]:
    fe, tr = int(st["frame_errors"][k]), int(st["trials"][k])
    ref("Plain BP: NMSA 0.75, 32 it, flooding (fresh, waterfall run)", "plain BP", CODE_5G, float(k), fe / tr, fe, tr,
        ds["avg_iterations"].get(k), ds["avg_iterations"].get(k), str((WF / "nmsa_fresh").relative_to(WT)),
        mtime(WF / "nmsa_fresh/stats.json"), "base H 88x154", pcm="H")
P = MAIN / "fig_x_zc11_r4n=132/nmsa"
st = load(P / "stats.json")
ds = load(P / "decoder_stats.json") if (P / "decoder_stats.json").exists() else {}
for k in st["trials"]:
    fe, tr = int(st["frame_errors"][k]), int(st["trials"][k])
    av = ds.get("avg_iterations", {}).get(k)
    ref("Plain BP: NMSA 0.75, 32 it (TCOM paper run)", "plain BP", CODE_5G, float(k), fe / tr, fe, tr, av, av, str(P),
        mtime(P / "stats.json"), "main checkout; base H", pcm="H")
# EC R8 + gate best (5G)
def ec_ref(globpat, label, pcm, note):
    for d in sorted(RES.glob(globpat)):
        r = load(d)
        ref(label, "EC R8+gate", CODE_5G, r["snr"], r["fer"], r["errors"], r["trials"], r.get("average_beam_search_effort"),
            r.get("average_beam_search_latency"), str(d.parent.relative_to(WT)), mtime(d), note, pcm=pcm)
ec_ref("oracle_ec_combo/*_ec_R8_sg_gi8_normonly_a0.5_extr_snr*/result.json",
       "EC R8 + gate(>8 it) + normal-only + degree norm a0.5 extr (best EC)", "H_ext", "oracle_ec_combo SLURM 577110, lib 03f759c")
ec_ref("noir/0018_Hext_ec_R8_sg_gi8_normonly_a0.5_extr_snr3/result.json",
       "EC R8 + gate(>8 it) + normal-only + degree norm a0.5 extr (best EC)", "H_ext", "noir SLURM 589072 (3.0 dB point missing from oracle_ec_combo)")
ec_ref("noir/*_H_ec_R8_sg_gi8_normonly_a0.5_extr_snr*/result.json",
       "EC R8 + gate(>8 it) + normal-only + degree norm a0.5 extr (best EC), plain H", "H", "noir SLURM 589072")
ec_ref("oracle_ec_combo/*_ec_R8_sg_gi8_snr*/result.json", "EC R8 + gate(>8 it)", "H_ext", "oracle_ec_combo SLURM 577110")
ec_ref("noir/0017_Hext_ec_R8_sg_gi8_snr3/result.json", "EC R8 + gate(>8 it)", "H_ext", "noir SLURM 589072")
# CCSDS EC R8+gate: best of 4 settings per SNR
for code, pat, cname in (("256_128", "ccsds_combo/*_256_128_*/result.json", CODE_256), ("128_64", "ccsds_combo/*_128_64_*/result.json", CODE_128)):
    best = {}
    for d in sorted(RES.glob(pat)):
        r = load(d)
        if r["snr"] not in best or r["fer"] < best[r["snr"]][1]["fer"]:
            best[r["snr"]] = (d, r)
    for snr, (d, r) in sorted(best.items()):
        ref("EC R8 + gate (best of 4 settings per SNR)", "EC R8+gate", cname, snr, r["fer"], r["errors"], r["trials"],
            r.get("average_beam_search_effort"), r.get("average_beam_search_latency"), str(d.parent.relative_to(WT)), mtime(d),
            f"ccsds_combo SLURM 580264; setting at this SNR: {r['tag']}", pcm="H")
# CCSDS(256,128) baselines (main checkout fig_4_random_cw)
for name, kind in (("SPA", "plain BP"), ("aSCED31", "aSCED-31"), ("AED", "AED")):
    P = MAIN / "fig_4_random_cw" / name
    st = load(P / "stats.json"); ds = load(P / "decoder_stats.json")
    for k in st["trials"]:
        fe, tr = int(st["frame_errors"][k]), int(st["trials"][k])
        e = ds.get("average_ensemble_effort", ds.get("avg_iterations", {})).get(k)
        ref(f"CCSDS(256,128) {name} (fig_4_random_cw)", kind, CODE_256, float(k), fe / tr, fe, tr, e, None, str(P),
            mtime(P / "stats.json"), "main checkout; SPA BP", pcm="H")
# CCSDS(128,64): constructed aSCED-31 + user-figure BP32/AED-16/ML
for P in sorted((RES / "ccsds128_asced31").glob("snr*")):
    if not (P / "stats.json").exists(): continue
    st = load(P / "stats.json"); ds = load(P / "decoder_stats.json")
    for k in st["trials"]:
        fe, tr = int(st["frame_errors"][k]), int(st["trials"][k])
        ref("CCSDS(128,64) aSCED-31 (constructed)", "aSCED-31", CODE_128, float(k), fe / tr, fe, tr,
            ds.get("average_ensemble_effort", {}).get(k), ds.get("average_ensemble_latency", {}).get(k),
            str(P.relative_to(WT)), mtime(P / "stats.json"), "SLURM 588144", pcm="H")
b = load(WT / "sweeps/plot_data/ccsds128_baselines.json")
for name, cur in b["curves"].items():
    for snr, fer in cur:
        ref(f"CCSDS(128,64) {name} (user TikZ figure)", "plain BP" if name == "BP32" else name, CODE_128, float(snr), fer,
            (50 if name == "ML" else None), None, None, None, "sweeps/plot_data/ccsds128_baselines.json", None,
            b["source"] + ("" if name == "ML" else "; frame-error count not recorded"), pcm="H")

# ---------------- text-only diagnostics (no result files on disk) -------------
text_only = [
    dict(label="diag 2026-11-18 bw sweep tc6 (branch diag/target-converged-check @a2c7aec)", beam_width=bw, target_converged=6,
         snr=snr, fer=fer, errors=None, trials=None, source="sweeps/build_plotting_style_data.py ('CONFIRMED 2026-11-18')",
         notes="'1000 trials/point' per the text; FE not recorded, far below 200 FE; no files on disk")
    for snr, bw, fer in ((3.0, 16, 0.01285), (3.0, 64, 0.006948), (3.0, 256, 0.003698),
                         (4.0, 16, 0.000333), (4.0, 64, 0.0001454), (4.0, 256, 5.673e-05))
] + [
    dict(label="diag 2026-11-13 warm_start=false (cold restart), tc6, bw16", beam_width=16, target_converged=6, snr=None,
         fer=None, errors=None, trials=None, source="sweeps/build_plotting_style_data.py ('Why is independent multi-path convergence so rare?')",
         notes="only reported as '16-58x worse FER' than warm_start=true; no numbers, no files"),
    dict(label="smoke 2026-11-19 keep-alive max_split_rounds=5 (pre-sweep)", beam_width=16, target_converged=None, snr=3.0, fer=0.01555,
         errors=None, trials=None, source="sweeps/build_plotting_style_data.py ('LANDED 2026-11-19: keep_alive')", notes="NOT 200-FE grade; superseded by RESULTS/diversity"),
    dict(label="smoke 2026-11-19 keep-alive max_split_rounds=5 (pre-sweep)", beam_width=16, target_converged=None, snr=4.0, fer=4.70e-4,
         errors=None, trials=None, source="sweeps/build_plotting_style_data.py", notes="NOT 200-FE grade; superseded by RESULTS/diversity"),
    dict(label="INVALID total_llr (pre-719d4fb lineage bug), tc6 bw16", beam_width=16, target_converged=6, snr=3.0, fer=0.0201,
         errors=None, trials=None, source="sweeps/build_plotting_style_data.py ('RERUN 2026-11-20')", notes="invalid metric (bug); superseded by RESULTS/diversity sc_total_llr rows"),
    dict(label="INVALID total_llr (pre-719d4fb lineage bug), tc6 bw16", beam_width=16, target_converged=6, snr=4.0, fer=0.003603,
         errors=None, trials=None, source="sweeps/build_plotting_style_data.py", notes="invalid metric (bug)"),
]

out = dict(
    generated=datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
    description="Every beam-architecture (split/score/prune) FER point of the aSCED beam-search work, normalised. "
                "Explore-then-complete, fallback and aSCED-only rows are excluded except as references. "
                "snr = Eb/N0 in dB (Simulation_Env default 'Eb/N0', rate k/n_transmitted). effort = average total BP "
                "iterations per frame over all paths; latency = average sequential BP depth. null = not applicable/unknown.",
    min_fe_policy=MIN_FE,
    comparable_group_key="code|pcm[_nb<num_ad_blocks>]|cn_update+norm|iters_per_round. All lib commits used (4636e7b .. 55185f3) claim bit-identical default beam behaviour, and the 6 independent runs of the default bw16 config (and 3 of bw32) across epochs A (4636e7b/95a687a, before the 11-11 GF2 slice / thread_local fixes) and B (a2c7aec and later) agree within statistics (beam_inventory.md, section 1); lib_epoch is kept per point so a page can still split by it. "
                         "RESULTS/beam_rules (lib 5bfd6e1, SLURM 593156) shares these groups: its std_minllr_all rows (split_time, channel_llr, "
                         "min_abs_llr, all VNs, bw16) are the default config again and agree with the earlier runs of the same PCM "
                         "(H_ext: 7th run of bw16 default; H: 2nd run after noir), so they may be pooled; source_dir / slurm_job keep them apart.",
    split_rule_fields="split_policy (min_abs_llr | abs_llr_percentile | max_unsat), split_mask (all | normal | noState | irFirst; "
                      "'all' for every run before lib 5bfd6e1), split_priority, beam_initial_iters (BP iterations before the first split; "
                      "= iters_per_round when not set), first_prune_width (beam grows to this width before the first prune; = beam_width "
                      "when not set), split_counts_by_vn_type / split_share_by_vn_type (normal / state / IR; all split events on all paths "
                      "over all frames; beam_rules only), forbidden_splits (splits on a VN outside split_allowed; must be 0).",
    points=points, references=refs, text_only_diagnostics=text_only)
OUT.parent.mkdir(parents=True, exist_ok=True)
with open(OUT, "w") as f:
    json.dump(out, f, indent=1)
print(len(points), "points;", len(refs), "references;", len(text_only), "text-only")
