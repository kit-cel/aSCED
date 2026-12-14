# pylint: disable=invalid-name
"""Collect job isit_ec256 (sweeps/isit_ec256_array.sbatch) -> RESULTS/isit_ec256/{summary.json, README.md, ec256.dat}.

Decoder ("#unsat + S1 + completion"): explore-then-complete on CCSDS (256,128), split max_unsat, exploration pruned to
W_e = 128 by S1 (bethe_msg + 2 pm_ch, every exploration prune) over R = 10 rounds (<= 256 leaves), completion as
RESULTS/ccsds_combo row 0011 (settle 10, geometric decimation 2 x 1.5, gate 8, 32 initial it., <= 2 retries),
NMSA 0.75 flooding, random codewords. Effort = BP iterations / frame (lib average_beam_search_effort);
effort_incl = + 1 per candidate scored by S1 (oracle prune_stats scored_candidates_*_sum / frames, D3 convention).
References (read only): beam B256 T155 = RESULTS/budget_cap/0023-0026 + RESULTS/isit_extension/raw/0013 (2.0 dB);
EC R8 unpruned min|L| = RESULTS/ccsds_combo/0009-0012; OSD-4 = RESULTS/isit_osd256/summary.json.

  .venv-isit/bin/python sweeps/isit_ec256_collect.py   (NOT `uv run`)
"""
import glob
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "RESULTS/isit_ec256/raw"
OUT = ROOT / "RESULTS/isit_ec256"
MIN_FE = 200


def load(pattern, code=None):
    d = {}
    for f in sorted(glob.glob(str(ROOT / pattern))):
        r = json.load(open(f))
        if code and r.get("code") != code:
            continue
        d[round(float(r["snr"]), 2)] = (r, str(Path(f).relative_to(ROOT)))
    return d


def main():
    rows = load("RESULTS/isit_ec256/raw/*/result.json")
    beam = load("RESULTS/budget_cap/002[3-6]_*/result.json")
    beam.update(load("RESULTS/isit_extension/raw/0013_*/result.json"))
    ec8 = {k: v for k, v in load("RESULTS/ccsds_combo/*_256_128_ec_R8_sg_msa_gi8_snr*/result.json").items()}
    osd = {}
    sp = ROOT / "RESULTS/isit_osd256/summary.json"
    if sp.exists():
        osd = {round(r["snr"], 2): r for r in json.load(open(sp))["rows"] if r["order"] == 4 and r["ok"]}
    pts = []
    for s, (r, f) in sorted(rows.items()):
        p = dict(snr=s, fer=r["fer"], fe=r["errors"], frames=r["trials"], rel_sigma=1 / math.sqrt(r["errors"]) if r["errors"] else None,
                 effort=r["average_beam_search_effort"], effort_incl=r.get("effort_incl_scoring"),
                 scored_per_frame=r.get("scored_candidates_per_frame"), latency=r.get("average_beam_search_latency"),
                 peak=r.get("peak_active_paths_max"), core_h=r["wall_seconds"] * r["num_threads"] / 3600,
                 seed=r.get("seed"), outcomes=r.get("oracle", {}).get("outcome_counts"), file=f,
                 low_fe=r["errors"] < MIN_FE, cap_hit=r["trials"] >= r["max_transmissions"])
        if s in beam:
            b = beam[s][0]
            p.update(beam_fer=b["fer"], ec_over_beam=r["fer"] / b["fer"],
                     effort_over_beam=r["average_beam_search_effort"] / b["average_beam_search_effort"])
        if s in ec8:
            p.update(ec8_fer=ec8[s][0]["fer"], over_ec8=r["fer"] / ec8[s][0]["fer"],
                     effort_over_ec8=r["average_beam_search_effort"] / ec8[s][0]["average_beam_search_effort"])
        if s in osd:
            p.update(osd4_fer=osd[s]["fer"], over_osd4=r["fer"] / osd[s]["fer"])
        pts.append(p)
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump(dict(points=pts, decoder=__doc__, pending=[s for s in (2.0, 2.5, 3.0, 3.5, 4.0) if s not in rows]),
              open(OUT / "summary.json", "w"), indent=1)
    with open(OUT / "ec256.dat", "w") as fh:
        fh.write("# CCSDS (256,128) EC + max_unsat + S1-pruned exploration (R10, W_e 128), job isit_ec256 "
                 "(sweeps/isit_ec256_collect.py)\n")
        for p in pts:
            fh.write(f"# row ebn0={p['snr']:g}: {p['file']}\n")
        fh.write("ebn0 fer fe effort effort_incl\n")
        for p in pts:
            ei = p["effort_incl"] if p["effort_incl"] is not None else float("nan")
            fh.write(f"{p['snr']:g} {p['fer']:.6g} {p['fe']} {p['effort']:.6g} {ei:.6g}\n")
    f2 = lambda x, fmt=".2f": "–" if x is None else format(x, fmt)  # noqa: E731
    L = ["# EC with max_unsat split + S1-pruned exploration on CCSDS (256,128) (job isit_ec256)", "",
         "Config: explore_complete, split max_unsat, R = 10 exploration rounds, exploration pruned to W_e = 128 by S1",
         "(bethe_msg:1;pm_ch:2, stages all; <= 256 leaves, peak 256 decoders), completion as ccsds_combo ec_R8_sg_msa_gi8",
         "(settle 10, geometric 2×1.5, 5 it/step, hard decimation, 32 initial it., gate > 8 it., <= 2 retries),",
         "NMSA 0.75 flooding (cn_update 'msa', norm 0.75), random codewords. Lib feature/isit-ablation @38c9c66, .venv-isit.",
         "Effort = BP it./frame; incl. = + S1-scored candidates/frame.", "",
         "| Eb/N0 | FER (FE) | frames | effort (incl. scoring) | / beam B256 FER ; effort | / EC R8 FER ; effort | / OSD-4 | core-h | outcomes |",
         "|---|---|---|---|---|---|---|---|---|"]
    for p in pts:
        L.append(f"| {p['snr']:.1f} | {p['fer']:.3e} ({p['fe']}){' LOW FE' if p['low_fe'] else ''} | {p['frames']} | "
                 f"{p['effort']:.1f} ({f2(p['effort_incl'], '.1f')}) | {f2(p.get('ec_over_beam'))} ; "
                 f"{f2(p.get('effort_over_beam'))} | {f2(p.get('over_ec8'))} ; {f2(p.get('effort_over_ec8'))} | "
                 f"{f2(p.get('over_osd4'))} | {p['core_h']:.1f} | {p['outcomes']} |")
    L += ["", f"Pending: {[s for s in (2.0, 2.5, 3.0, 3.5, 4.0) if s not in rows] or 'none'}. 4.0 dB targets 200 FE "
          "(cost; see sweeps/isit_ec256_array.sbatch)."]
    (OUT / "README.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
