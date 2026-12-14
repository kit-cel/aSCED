# pylint: disable=invalid-name
"""OSD reference curve for the ISIT CCSDS (256,128) plot -> RESULTS/isit_osd256/{summary.json, README.md, osd256.dat}.

Pools every part of every (order, Eb/N0) point of
  [CS1]  RESULTS/ccsds_S1/osd/ccsds256_osd{3,4}/snr*_part*/result.json   (job osd_ccsds, seeds 5010-5017)
  [NEW]  RESULTS/isit_osd256/raw/ccsds256_osd{3,4}/snr*_part*/result.json (job isit_osd256, seeds 6001+)
(sweeps/osd/osd_w4 = sweeps/osd/osd.cpp -DOSD_W=4, genie mode, all-zero codeword, BPSK/AWGN, Eb/N0 with R = 1/2).
Parts are independent seeds -> trials / errors / ML-certain errors / core-seconds are summed.
"ML-certain" = OSD found a codeword with smaller correlation discrepancy than the transmitted one (ML errs too),
so ML FER >= ml_lb_fer. Points with < 200 FE or an incomplete part are flagged; the "highest order" curve takes,
per Eb/N0, the highest order whose point is complete with >= 200 FE.

  .venv-isit/bin/python sweeps/isit_osd256_collect.py      (NOT `uv run`)
"""
import json
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = {"CS1": ROOT / "RESULTS/ccsds_S1/osd", "NEW": ROOT / "RESULTS/isit_osd256/raw"}
OUT = ROOT / "RESULTS/isit_osd256"
BEAM_DAT = ROOT / "docs/isit/figures/data/figccsds256_beam256.dat"  # read only (figure agent's file)
GRID = (2.0, 2.5, 3.0, 3.5, 4.0)
MIN_FE = 200


def load_beam():
    if not BEAM_DAT.exists():
        return {}
    out = {}
    for line in BEAM_DAT.read_text().splitlines():
        p = line.split()
        if p and not line.startswith("#") and p[0] != "ebn0":
            out[round(float(p[0]), 2)] = float(p[1])
    return out


def main():
    pts = defaultdict(lambda: dict(trials=0, errors=0, ml_lb_errors=0, core_seconds=0.0, parts=[], complete=True))
    for tag, base in SRC.items():
        for f in sorted(base.glob("ccsds256_osd*/snr*_part*/result.json")):
            r = json.loads(f.read_text())
            assert r["k"] == 128 and r["n_transmitted"] == 256 and r["mode"] == "genie" and r["rate"] == 0.5
            key = (int(r["order"]), round(float(r["snr"]), 2))
            p = pts[key]
            p["trials"] += int(r["trials"])
            p["errors"] += int(r["errors"])
            p["ml_lb_errors"] += int(r["ml_lower_bound_errors"])
            p["core_seconds"] += float(r["wall_seconds"]) * int(r["threads"])
            p["complete"] &= bool(r["complete"])
            p["parts"].append(dict(source=tag, file=str(f.relative_to(ROOT)), seed=r["seed"], trials=r["trials"],
                                   errors=r["errors"], complete=r["complete"],
                                   avg_patterns=r["avg_patterns_evaluated"],
                                   core_s_per_frame=r["core_seconds_per_frame"]))
    beam = load_beam()
    rows = []
    for (order, snr), p in sorted(pts.items()):
        fer = p["errors"] / p["trials"]
        rows.append(dict(order=order, snr=snr, fer=fer, fe=p["errors"], trials=p["trials"],
                         rel_sigma=1 / math.sqrt(p["errors"]) if p["errors"] else None,
                         ml_lb_errors=p["ml_lb_errors"], ml_lb_fer=p["ml_lb_errors"] / p["trials"],
                         core_h=p["core_seconds"] / 3600, complete=p["complete"],
                         ok=p["complete"] and p["errors"] >= MIN_FE,
                         beam256_over_osd=(beam[snr] / fer) if snr in beam and fer > 0 else None,
                         parts=p["parts"]))
    best = {}
    for r in rows:
        if r["ok"] and (r["snr"] not in best or r["order"] > best[r["snr"]]["order"]):
            best[r["snr"]] = r
    missing = [s for s in GRID if s not in best]
    summary = dict(code="CCSDS (256,128)", rows=rows,
                   highest_order_curve=[dict(snr=s, order=best[s]["order"], fer=best[s]["fer"], fe=best[s]["fe"])
                                        for s in sorted(best)],
                   grid=GRID, missing_grid_points=missing, min_fe=MIN_FE,
                   beam256_source=str(BEAM_DAT.relative_to(ROOT)) if beam else None)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1))
    with open(OUT / "osd256.dat", "w") as f:
        f.write("# CCSDS (256,128): highest complete OSD order per Eb/N0 with >= 200 FE (sweeps/isit_osd256_collect.py)\n")
        for s in sorted(best):
            f.write(f"# row ebn0={s}: " + ", ".join(p["file"] for p in best[s]["parts"]) + "\n")
        f.write("ebn0 fer fe order ml_lb_fer\n")
        for s in sorted(best):
            b = best[s]
            f.write(f"{s:g} {b['fer']:.6g} {b['fe']} {b['order']} {b['ml_lb_fer']:.6g}\n")
    L = ["# OSD reference, CCSDS (256,128) (ISIT plot, job isit_osd256)", "",
         "Binary `sweeps/osd/osd_w4` (osd.cpp, -DOSD_W=4), genie mode (exact OSD-w error / ML-certain decisions),",
         "all-zero codeword, BPSK/AWGN, Eb/N0 with R = 1/2. Sources: [CS1] `RESULTS/ccsds_S1/osd/` (job osd_ccsds),",
         "[NEW] `RESULTS/isit_osd256/raw/` (job isit_osd256). Parts pooled. ML-LB = ML-certain errors (ML FER >= ML-LB).",
         "", "| order | Eb/N0 | FER | FE | frames | ±1σ | ML-LB FE | core-h | complete | beam B256 / OSD | sources |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        src = "+".join(sorted({p["source"] for p in r["parts"]}))
        bo = f"{r['beam256_over_osd']:.2f}" if r["beam256_over_osd"] else "–"
        flag = "" if r["ok"] else " (<200 FE / incomplete)"
        L.append(f"| OSD-{r['order']} | {r['snr']:.1f} | {r['fer']:.3e}{flag} | {r['fe']} | {r['trials']} | "
                 f"{100 * r['rel_sigma']:.0f}% | {r['ml_lb_errors']} | {r['core_h']:.1f} | {r['complete']} | {bo} | {src} |"
                 if r["fe"] else f"| OSD-{r['order']} | {r['snr']:.1f} | 0 FE | 0 | {r['trials']} | – | 0 | "
                 f"{r['core_h']:.1f} | {r['complete']} | – | {src} |")
    L += ["", "Highest complete order with >= 200 FE per Eb/N0 (`osd256.dat`): " +
          ", ".join(f"{b['snr']:.1f} dB OSD-{b['order']} {b['fer']:.3e} ({b['fe']})" for b in summary["highest_order_curve"]),
          f"Missing grid points: {missing or 'none'}.",
          "", "OSD-4 at 4.0 dB is held (est. > 200 core-h); OSD-5 is not affordable (see sweeps/isit_osd256_array.sbatch).",
          "Caution: OSD-3 is far worse than OSD-4 on this code (and worse than the beam at >= 2.5 dB: beam B256 / OSD-3",
          "column), so a curve that switches from OSD-4 to OSD-3 at high SNR is not a 'near-ML' reference; prefer plotting",
          "OSD-4 only where it exists. Neither order is ML-certain here (ML-LB column)."]
    (OUT / "README.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
