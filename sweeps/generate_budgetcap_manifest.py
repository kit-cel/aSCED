# pylint: disable=invalid-name
"""Manifests for two ISIT checks of the headline S1 beam (lib channel-code-lib2 feature/beam-cap @2961076, .venv-cap),
built by copying rows of sweeps/beamcap_manifest.csv verbatim and changing only the named fields:
  sweeps/peak64_manifest.csv     (Task A, -> RESULTS/peak64): 5G plain H 3.0..4.5 dB, beam_width W 32 and
                                 first_prune_width W0 32 (= beamcap rows 9-12 otherwise), max_iterations 1000
                                 -> 2*32 = 64 children every round, fixed peak 64.
  sweeps/budgetcap_manifest.csv  (Task B, -> RESULTS/budget_cap): the headline rows beamcap 9-12 (5G), 31-35
                                 (CCSDS(128,64)), 36-39 (CCSDS(256,128)) with max_iterations T changed:
                                 5G T in {55, 105}; CCSDS T in {105, 155} (reference T = 1000).
Column max_iterations is read by sweeps/budgetcap_task_runner.py.   python3 sweeps/generate_budgetcap_manifest.py
"""
import csv
from pathlib import Path

SW = Path(__file__).resolve().parent
src = list(csv.DictReader(open(SW / "beamcap_manifest.csv")))
fields = list(src[0].keys()) + ["max_iterations"]


def write(name, rows):
    with open(SW / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"{name}: {len(rows)} rows")


peak = []
for i in range(9, 13):
    r = dict(src[i - 1])
    assert r["pcm"] == "H" and r["config"] == "c" and r["first_prune_width"] == "128"
    r.update(beam_width="32", first_prune_width="32", config="p64", tag="H_p64_bw32_fpw32_B0_esD5K5_S1",
             max_iterations="1000")
    peak.append(r)
write("peak64_manifest.csv", peak)

budget = []
for rows, Ts in ((range(9, 13), (55, 105)), (range(31, 36), (105, 155)), (range(36, 40), (105, 155))):
    for T in Ts:
        for i in rows:
            r = dict(src[i - 1])
            assert r["config"] == "c" and r["max_concurrent_decoders"] == "0"
            r.update(config=f"T{T}", tag=r["tag"].replace("_c_", f"_T{T}_"), max_iterations=str(T))
            budget.append(r)
write("budgetcap_manifest.csv", budget)
