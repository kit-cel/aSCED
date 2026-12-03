# pylint: disable=invalid-name
"""Writes sweeps/beamrules_manifest.csv: 22 beam-search split-rule configs x SNR {3.0, 3.5, 4.0, 4.5} = 88 rows,
run by sweeps/beamrules_task_runner.py (lib feature/beam-split-rules @5bfd6e1, .venv-bsr).

Every row: architecture beam, beam_width 16, split_top_k 1, otherwise the noir beam_bw16 decoder config.
  pruning  std = split_time + channel_llr;   acu = after_chunk + unsat_checks
  mask     all = no split_allowed; normal (H) = vt == 0; noState (H_ext) = vt != 1;
           irFirst (H_ext) = split_allowed vt != 1 + split_priority (IR 0, normal 1)
  main grid (16): {std, acu} x {min_abs_llr, max_unsat} x {all, normal|noState} x {H, H_ext}
  H_ext (2): acu + irFirst + beam_initial_iters 20, split_policy min_abs_llr / max_unsat
  both PCMs (4): acu + min_abs_llr + all + {beam_initial_iters 20 | first_prune_width 64}
"""
import csv
from pathlib import Path

SNRS = ("3.0", "3.5", "4.0", "4.5")
PRUNING = {"std": ("split_time", "channel_llr"), "acu": ("after_chunk", "unsat_checks")}
POLICY = {"minllr": "min_abs_llr", "maxunsat": "max_unsat"}
COLUMNS = ("tag", "pcm", "architecture", "beam_width", "prune_timing", "score_policy", "split_top_k",
           "split_policy", "mask", "beam_initial_iters", "first_prune_width", "snr")


def configs():
    out = []
    for pcm, short, masks in (("H", "H", ("all", "normal")), ("H_ext", "Hext", ("all", "noState"))):
        for pr in PRUNING:
            for pol in POLICY:
                for mask in masks:
                    out.append((pcm, short, pr, pol, mask, 0, 0, ""))
        if pcm == "H_ext":
            for pol in POLICY:
                out.append((pcm, short, "acu", pol, "irFirst", 20, 0, "_init20"))
        out.append((pcm, short, "acu", "minllr", "all", 20, 0, "_init20"))
        out.append((pcm, short, "acu", "minllr", "all", 0, 64, "_fpw64"))
    return out


def main():
    rows = []
    for pcm, short, pr, pol, mask, init, fpw, suffix in configs():
        pt, sp = PRUNING[pr]
        tag = f"{short}_bw16_{pr}_{pol}_{mask}{suffix}"
        for snr in SNRS:
            rows.append(dict(tag=tag, pcm=pcm, architecture="beam", beam_width=16, prune_timing=pt, score_policy=sp,
                             split_top_k=1, split_policy=POLICY[pol], mask=mask, beam_initial_iters=init,
                             first_prune_width=fpw, snr=snr))
    assert len(rows) == 88 and len({(r["tag"], r["snr"]) for r in rows}) == 88
    path = Path(__file__).resolve().parent / "beamrules_manifest.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows -> {path}")


if __name__ == "__main__":
    main()
