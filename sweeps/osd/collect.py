"""Collect RESULTS/osd4_5g/snr*/result.json into RESULTS/osd4_5g/README.md (table + comparison).

  .venv-tce/bin/python sweeps/osd/collect.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "RESULTS" / "osd4_5g"
ASCED48 = {1.0: 0.3571, 1.5: 0.18488, 2.0: 0.068849, 2.5: 0.019854, 3.0: 3.6197e-3, 3.5: 4.9105e-4,
           4.0: 4.4329e-5, 4.5: 2.9659e-6}
BEAM_BEST = {3.0: 6.16e-4, 3.5: 9.17e-5, 4.0: 1.06e-5, 4.5: 1.36e-6}  # H bw64 early stop
LIT_OSD4 = {1.0: 1.120e-01, 1.5: 3.609e-02, 2.0: 9.891e-03, 2.5: 1.623e-03, 3.0: 2.514e-04}


def fmt(x):
    return "-" if x is None else f"{x:.3e}"


def main():
    rows = []
    for f in sorted(RES.glob("snr*/result.json"), key=lambda p: float(p.parent.name[3:])):
        r = json.loads(f.read_text())
        rows.append(r)
    lines = [
        "# OSD-4 near-ML reference, 5G NR BG2 Zc=11 (aSCED-48 code)",
        "",
        "Code: `build_ir_vn_code(num_ad_blocks=2, block_offset=0)['H']` (88x154, full rank), VNs 0..21 punctured,",
        "k=66, n_tx=132, R=1/2. Generator of the transmitted code = null space of H restricted to columns 22..153",
        "(rank 66). BPSK (0->+1) over AWGN, all-zero codeword, sigma = sqrt(1/(2 R Eb/N0)) with R = 66/132",
        "(= channel_code_lib2 Simulation_Env `Eb/N0` convention after `puncturing()`, r = k/n_transmitted).",
        "Decoder: exact OSD order 4 (all <=4-bit test patterns on the MRB, min correlation discrepancy),",
        "with exact pruning (see sweeps/osd/osd.cpp). `ml_lower_bound`: frame errors whose OSD output has a",
        "smaller discrepancy than the transmitted codeword -> the ML decoder errs too, so ML FER >= this.",
        "Code: sweeps/osd/ (osd.cpp, export_code.py, validate_5g.py, osd4_array.sbatch, collect.py).",
        "Validation log: validation/validation.log.",
        "",
        "| Eb/N0 | frames | OSD-4 FE | OSD-4 FER | ML-LB FE | ML-LB FER | non-ML FE | lit. OSD-4 | aSCED-48 | beam best | core-h | complete |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        s = r["snr"]
        ch = r["wall_seconds"] * r["threads"] / 3600
        lines.append(f"| {s:.1f} | {r['trials']} | {r['errors']} | {fmt(r['fer'])} | {r['ml_lower_bound_errors']} | "
                     f"{fmt(r['ml_lower_bound_fer'])} | {r['non_ml_errors']} | {fmt(LIT_OSD4.get(s))} | "
                     f"{fmt(ASCED48.get(s))} | {fmt(BEAM_BEST.get(s))} | {ch:.2f} | {r['complete']} |")
    lines += ["", "lit. OSD-4: curve already in sweeps/fig3_literature_data.tex (\\cite{stuttgart_ldpc_aed}, 1.0-3.0 dB,",
              "no FE counts given). beam best = H bw64 early stop."]
    (RES / "README.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
