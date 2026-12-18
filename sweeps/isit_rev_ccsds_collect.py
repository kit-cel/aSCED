# pylint: disable=invalid-name
"""ISIT revision, CCSDS figure: collects every plotted CCSDS point (old + revision runs) into
RESULTS/isit_revision/ccsds/summary.json.

Series (per point: Eb/N0, FE, frames, FER, effort BP-only, effort incl. S1 scoring where the lib records it,
T, W0 / W, seed, threads, core-h, Slurm job, source dir):
  ccsds128_beam_B256     CCSDS(128,64) beam S1, W0 128 / W 64, T 155. 2.0 dB = isit_revision/ccsds/beam/0001
                         (sweeps/isit_rev_ccsds_manifest.csv row 1); 2.5 dB = isit_extension/raw/0014 (job 607704_14);
                         3.0-5.0 dB = budget_cap/0014-0018 (job 601610_14-18).
  ccsds128_nmsa155 /     NMSA 0.75 flooding, max 155 / 32 it. (same frames). 2.0 dB = isit_revision/ccsds/nmsa155;
  ccsds128_nmsa32        2.5-5.0 dB = isit_baselines/bp155.
  ccsds256_beam_B2048    CCSDS(256,128) beam S1, W0 1024 / W 64, T 155, 2.5-4.0 dB = isit_revision/ccsds/b2048_t155
                         (manifest rows 2-5). The T 1000 runs it replaces (ccsds_S1_followup/0005-0008, job 595422) are
                         listed as ccsds256_beam_B2048_T1000_superseded.
  ccsds256_ec            EC (S1) 2.0-3.5 dB = isit_ec256/raw/0001-0004 (job 609669_1-4); 4.0 dB = POOLED
                         isit_ec256/raw/0005 (job 609669_5, seed 2026121540, 200 FE) + isit_revision/ccsds/ec256_topup/0001
                         (seed 2026121750, independent streams): FE and frames summed, efforts frame-weighted.
Effort = BP iterations / frame (lib average_beam_search_effort; NMSA: mean iterations actually run);
effort_incl_scoring = + S1-scored candidates / frame (oracle prune_stats scored_candidates_{post,pre}_sum).
Missing inputs are reported (status "missing"), not fatal. Points with < 200 FE are flagged LOW_FE.

  .venv-isit/bin/python sweeps/isit_rev_ccsds_collect.py      (plain python3 also works: stdlib only)
"""
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RES = REPO / "RESULTS"
OUT = RES / "isit_revision" / "ccsds" / "summary.json"
LOGS = REPO / "sweeps" / "logs"
LOG_PREFIXES = ("asced_tcap_", "asced_cs1fu_", "isit_ext_", "isit_ec256_", "isit_rev_")
_LOG_CACHE = {}


def find_job(errors, trials):
    """Slurm job_task of the log that printed '(errors/trials)' (runner summary line), else None (local run)."""
    needle = f"({errors}/{trials})"
    if not _LOG_CACHE and LOGS.is_dir():
        for p in LOGS.glob("*.out"):
            if p.name.startswith(LOG_PREFIXES):
                try:
                    _LOG_CACHE[p.name] = p.read_text(errors="replace")
                except OSError:
                    pass
    hits = sorted(n for n, t in _LOG_CACHE.items() if needle in t)
    if not hits:
        return None
    m = re.search(r"_(\d+)_(\d+)\.out$", hits[0])
    return f"{m.group(1)}_{m.group(2)}" if m else hits[0]


def one(root, pattern):
    hits = sorted((RES / root).glob(pattern)) if (RES / root).is_dir() else []
    hits = [h for h in hits if (h / "result.json").exists()]
    return hits[0] if hits else None


def scored_per_frame(r):
    ps = (r.get("oracle") or {}).get("prune_stats") or {}
    post, pre = ps.get("scored_candidates_post_sum"), ps.get("scored_candidates_pre_sum")
    if post is None:
        return None
    return (sum(post.values()) + sum((pre or {}).values())) / r["trials"]


def beam_point(snr, root, pattern, local_note=None):
    d = one(root, pattern)
    if d is None:
        return dict(snr=snr, status="missing", source=f"{root}/{pattern}")
    r = json.load(open(d / "result.json"))
    sc = scored_per_frame(r)
    eff = r["average_beam_search_effort"]
    bo = r.get("beam_options", {})
    job = find_job(r["errors"], r["trials"])
    return dict(snr=snr, status="ok" if r["errors"] >= 200 else "LOW_FE", fe=r["errors"], frames=r["trials"],
                fer=r["fer"], effort_bp=eff, effort_incl_scoring=eff + sc if sc is not None else None,
                scored_per_frame=sc, latency=r.get("average_beam_search_latency"),
                T=r.get("max_iterations") or 1000, W0=bo.get("first_prune_width", r.get("first_prune_width")),
                W=bo.get("beam_width", r.get("beam_width")),
                accept_max_discrepancy=(r.get("stop_options") or {}).get("accept_max_discrepancy"),
                seed=r.get("seed"), seed_note=None if r.get("seed") else "no explicit seed (Simulation_Env default)",
                threads=r.get("num_threads"), core_h=r["wall_seconds"] * (r.get("num_threads") or 1) / 3600,
                job=job or local_note, lib=r.get("lib"), source=str(d.relative_to(RES)))


def nmsa_point(snr, path, cap):
    p = RES / path
    if not p.exists():
        return dict(snr=snr, status="missing", source=path)
    r = json.load(open(p))
    c = r["caps"][str(cap)]
    job = f"{r['slurm_job']} (array task {r['slurm_task']})" if r.get("slurm_job") else f"local {r.get('host')}"
    return dict(snr=snr, status="ok" if c["fe"] >= 200 else "LOW_FE", fe=c["fe"], frames=c["frames"], fer=c["fer"],
                fer_undetected=c["fer_undetected"], effort_bp=c["mean_iters"], effort_incl_scoring=c["mean_iters"],
                T=cap, seed=r["seed"], seed_rule=r.get("seed_rule"), threads=r["threads"],
                core_h=r["wall_s"] * r["threads"] / 3600, job=job, source=path)


def ec_point(snr, d, local_note=None):
    r = json.load(open(d / "result.json"))
    return dict(snr=snr, status="ok" if r["errors"] >= 200 else "LOW_FE", fe=r["errors"], frames=r["trials"],
                fer=r["fer"], effort_bp=r["average_beam_search_effort"],
                effort_incl_scoring=r.get("effort_incl_scoring"), latency=r.get("average_beam_search_latency"),
                seed=r.get("seed"), threads=r.get("num_threads"), core_h=r["wall_seconds"] * r["num_threads"] / 3600,
                job=find_job(r["errors"], r["trials"]) or local_note, lib=r.get("lib"),
                ec_config=r.get("applied_ec"), source=str(d.relative_to(RES)))


def pool(parts, snr):
    fr = sum(p["frames"] for p in parts)
    fe = sum(p["fe"] for p in parts)

    def w(k):
        return sum(p[k] * p["frames"] for p in parts) / fr if all(p.get(k) is not None for p in parts) else None

    cfgs = [p.get("ec_config") for p in parts]
    same = all(c == cfgs[0] for c in cfgs)
    if not same:
        print("WARNING: EC parts have different applied_ec configs -- do not pool", flush=True)
    return dict(snr=snr, status=("ok" if fe >= 200 else "LOW_FE") if same else "CONFIG_MISMATCH", pooled=True,
                fe=fe, frames=fr, fer=fe / fr, effort_bp=w("effort_bp"), effort_incl_scoring=w("effort_incl_scoring"),
                latency=w("latency"), seed=[p["seed"] for p in parts], threads=[p["threads"] for p in parts],
                core_h=sum(p["core_h"] for p in parts), job=[p["job"] for p in parts], same_ec_config=same,
                lib=sorted({str(p.get("lib")) for p in parts}), parts=parts)


def main():
    beam128 = [beam_point(2.0, "isit_revision/ccsds/beam", "0001_*_snr2", "local login-1"),
               beam_point(2.5, "isit_extension/raw", "0014_CCSDS128_*_snr2.5")]
    beam128 += [beam_point(s, "budget_cap", f"{row:04d}_CCSDS128_T155_*_snr{s:g}")
                for row, s in zip(range(14, 19), (3.0, 3.5, 4.0, 4.5, 5.0))]
    snrs128 = (2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0)

    def nm(s):
        return ("isit_revision/ccsds/nmsa155" if s == 2.0 else "isit_baselines/bp155") + f"/ccsds_128_snr{s:.2f}.json"

    b2048 = [beam_point(s, "isit_revision/ccsds/b2048_t155", f"{row:04d}_*_snr{s:g}")
             for row, s in zip(range(2, 6), (2.5, 3.0, 3.5, 4.0))]
    t1000 = [beam_point(s, "ccsds_S1_followup", f"{row:04d}_CCSDS256_G_*_snr{s:g}")
             for row, s in zip(range(5, 9), (2.5, 3.0, 3.5, 4.0))]
    ec = []
    for row, s in zip(range(1, 5), (2.0, 2.5, 3.0, 3.5)):
        d = one("isit_ec256/raw", f"{row:04d}_*_snr{s:g}")
        ec.append(ec_point(s, d) if d else dict(snr=s, status="missing"))
    d_old, d_new = one("isit_ec256/raw", "0005_*_snr4"), one("isit_revision/ccsds/ec256_topup", "0001_*_snr4")
    if d_old and d_new:
        ec.append(pool([ec_point(4.0, d_old), ec_point(4.0, d_new, "local")], 4.0))
    elif d_old:
        p = ec_point(4.0, d_old)
        p["status"] = "topup_missing (" + p["status"] + ")"
        ec.append(p)
    summary = dict(
        note="ISIT revision CCSDS figure; see sweeps/isit_rev_ccsds_collect.py docstring for sources",
        series=dict(ccsds128_beam_B256=beam128,
                    ccsds128_nmsa155=[nmsa_point(s, nm(s), 155) for s in snrs128],
                    ccsds128_nmsa32=[nmsa_point(s, nm(s), 32) for s in snrs128],
                    ccsds256_beam_B2048=b2048, ccsds256_beam_B2048_T1000_superseded=t1000, ccsds256_ec=ec))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summary, indent=1))
    for name, pts in summary["series"].items():
        print(name)
        for p in pts:
            if p.get("status") == "missing":
                print(f"  {p['snr']:>4g} dB  MISSING  {p.get('source', '')}")
                continue
            ei = p.get("effort_incl_scoring")
            print(f"  {p['snr']:>4g} dB  FE {p['fe']:>4}  frames {p['frames']:>11.4g}  FER {p['fer']:.4g}  "
                  f"effort {p['effort_bp']:.4g}  incl {ei if ei is None else f'{ei:.4g}'}  T {p.get('T', '-')}  "
                  f"W0/W {p.get('W0', '-')}/{p.get('W', '-')}  seed {p.get('seed')}  job {p.get('job')}  "
                  f"core-h {p['core_h']:.3g}  [{p['status']}]")
    print(f"-> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
