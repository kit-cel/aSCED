# pylint: disable=invalid-name
"""Generate sweeps/isit_transfer_p1_manifest.csv (P1 = one-factor search on the SEARCH stream, beta x T by replay).

Author decisions 2026-12-15: ms_offset = 0 throughout P0/P1 (NOMS offset deferred to the journal extension);
sweep ms_scale with alpha, beta, T.  Lib channel-code-lib2 feature/isit-transfer-noms @06e3651 (overlay build).

Grid per code (every variant is ONE beta=0 / T=155 dump run -> full beta x T grid by exact replay):
  CCSDS (128,64), (256,128):  alpha in {0,1,1.5,2,2.5,3,4} at ms_scale 0.75  U  ms_scale in {0.6,0.7,0.8,0.9,1.0}
                              at alpha 2  (12 variants incl. transfer; alpha x scale interactions -> P2)
  ZC6 (78,60):                full alpha {0,1,1.5,2,2.5,3,4} x ms_scale {0.6,0.7,0.75,0.8,0.9,1.0} (42 variants;
                              negligible cost; checks whether any scale makes the beam prune so alpha matters)
  beta, T (replay):           any beta >= 0, any T in {5,...,155} (multiples of I = 5); TASK grids
                              beta {0,1,2,3,4,5,6,8} (+ 0.25 refinements) and T {25,55,85,105,130,155}
Frames: identical for all variants of a (code, snr): batches 0..n_batches-1 of the SEARCH stream
(isit_transfer_common.frames), batch size 20000; n_batches sized so the TRANSFER config expects >= 300 frame errors
(CCSDS) / >= 600 (ZC6, negligible cost), from the published transfer FER at that point.
CCSDS: one array task per (code, snr, variant); ZC6: one task per snr with all 42 variants.
"""
import csv
import math
import subprocess
from pathlib import Path

SW = Path(__file__).resolve().parent
BATCH = 20000
ALPHAS = (0.0, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0)
SCALES = (0.6, 0.7, 0.75, 0.8, 0.9, 1.0)
# transfer (alpha 2, beta 5, T 155, NMSA 0.75) reference FER and cluster core-s/frame at T = 155
REF = {  # (code, snr): (FER, core_s_per_frame, source)
    ("CCSDS_128_64", 3.0): (3.2321e-3, 0.0164, "RESULTS/budget_cap/0014"),
    ("CCSDS_128_64", 3.5): (3.9870e-4, 0.00358, "RESULTS/budget_cap/0015"),
    ("CCSDS_128_64", 4.0): (2.8969e-5, 0.000504, "RESULTS/budget_cap/0016"),
    ("CCSDS_256_128", 2.5): (1.5303e-2, 0.118, "RESULTS/budget_cap/0023"),
    ("CCSDS_256_128", 3.0): (1.2846e-3, 0.0145, "RESULTS/budget_cap/0024"),
    ("CCSDS_256_128", 3.5): (5.3184e-5, 0.00163, "RESULTS/budget_cap/0025"),
    ("ZC6_78_60", 4.875): (2.48e-3, 3.6e-5, "RESULTS/isit_zc6/raw/0016"),
    ("ZC6_78_60", 5.125): (1.43e-3, 3.0e-5, "RESULTS/isit_zc6/raw/0018"),
    ("ZC6_78_60", 5.375): (7.88e-4, 4.0e-5, "RESULTS/isit_zc6/raw/0020"),
}
# measured dump-run cost relative to the transfer config (login node, decode_batch, 2026-12-15); alpha ~ 1.0
SCALE_COST = {"CCSDS_128_64": {0.6: 1.0, 0.7: 0.9, 0.75: 1.0, 0.8: 1.2, 0.9: 1.8, 1.0: 3.5},
              "CCSDS_256_128": {0.6: 1.0, 0.7: 0.9, 0.75: 1.0, 0.8: 1.2, 0.9: 2.0, 1.0: 6.0},
              "ZC6_78_60": {s: 1.5 for s in SCALES}}
OVERHEAD = 1.1  # dump + decode_batch + frame generation vs the published Simulation_Env cost


def vtag(a, s):
    return f"a{a:g}_s{s:g}"


def main():
    lib_head = subprocess.run(["git", "-C", "/home/pj9034/channel-code-lib2/.claude/worktrees/isit-ablation",
                               "rev-parse", "--short=7", "HEAD"], capture_output=True, text=True).stdout.strip()
    head = subprocess.run(["git", "-C", str(SW.parent), "rev-parse", "--short=7", "HEAD"], capture_output=True,
                          text=True).stdout.strip()
    rows, task = [], 0
    for (code, snr), (fer, cspf, src) in REF.items():
        target = 600 if code == "ZC6_78_60" else 300
        nb = math.ceil(target / fer / BATCH)
        if code == "ZC6_78_60":
            groups = [[(a, s) for s in SCALES for a in ALPHAS]]
        else:
            groups = [[(a, 0.75)] for a in ALPHAS] + [[(2.0, s)] for s in SCALES if s != 0.75]
        for g in groups:
            task += 1
            mult = sum(SCALE_COST[code][s] for _, s in g)
            rows.append(dict(task=task, stage="P1", code=code, snr=snr, role="search", batch_size=BATCH,
                             n_batches=nb, frames=nb * BATCH, target_fe_transfer=target, fer_ref=fer,
                             fer_ref_source=src, expected_fe_transfer=round(nb * BATCH * fer, 1),
                             variants=";".join(vtag(a, s) for a, s in g), ms_offset=0.0, beta_dump=0.0, T_dump=155,
                             est_core_h=round(nb * BATCH * cspf * mult * OVERHEAD / 3600, 3),
                             lib_commit=lib_head, lib_so_md5="26032045a3a0721e2de570a79ba45a33",
                             asced_head=head + "+uncommitted sweeps/isit_transfer_*"))
    out = SW / "isit_transfer_p1_manifest.csv"
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    tot = sum(r["est_core_h"] for r in rows)
    by = {}
    for r in rows:
        by[r["code"]] = by.get(r["code"], 0) + r["est_core_h"]
    print(out, len(rows), "tasks; est core-h", round(tot, 1), {k: round(v, 1) for k, v in by.items()})


if __name__ == "__main__":
    main()
