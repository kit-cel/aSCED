# pylint: disable=invalid-name
"""Runs ONE row of sweeps/beamscan_manifest.csv (sweeps/generate_beamscan_manifest.py): beam-width /
first-prune-width scan of the beam-search decoder on the 5G aSCED-48 code (H, H_ext) and on CCSDS(128,64) /
CCSDS(256,128) (lib feature/beam-split-rules @5bfd6e1, see its BEAM_OPTIONS.md).

pcm H | H_ext  -> exactly sweeps/beamrules_task_runner.py (install() + noir_task_runner.run() + split_stats()):
                  same decoder config, same code construction, same result.json layout.
pcm CCSDS128 | CCSDS256 -> the plain CCSDS PCM of sweeps/ccsds_ec_task_runner.load_code (Codes/CCSDS/
                  CCSDS_ldpc_n128_k64.alist.txt | 256_128.txt), random codewords via G_Encoder_config, no
                  puncturing, Simulation_Env(k, n, "all"), vn_type all 0 -- as ccsds_ec_task_runner.py does.
                  Decoder = noir_task_runner.make_config (MSA 0.75, flooding, max_iterations 1000, iters_per_round 5,
                  warm start, target_converged 1, clamp_llr 30, oracle_trace on), which is attribute-for-attribute
                  ccsds_ec_task_runner.make_config's "beam" architecture (cn_update msa) plus the manifest's
                  beam_width / prune_timing / score_policy, then beamrules_task_runner's split_policy /
                  beam_initial_iters / first_prune_width (mask must be "all").
result.json: as beamrules (beam_options, split_counts_by_vn_type, oracle_all_splits_by_vn_type, forbidden_splits).

  .venv-bsr/bin/python sweeps/beamscan_task_runner.py --manifest sweeps/beamscan_manifest.csv \\
      --row 1 --results-subdir beam_scan --target-errors 300 --max-transmissions 10000000000
Needs .venv-bsr (lib feature/beam-split-rules @5bfd6e1); NOT `uv run`.
"""
import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beamrules_task_runner as br  # noqa: E402
import noir_task_runner as base  # noqa: E402  (chdir's to the repo root)
import ccsds_ec_task_runner as cc  # noqa: E402

ccl = base.ccl
CCSDS = {"CCSDS128": "128_64", "CCSDS256": "256_128"}


def is_ccsds(row):
    return base.cell(row, "pcm") in CCSDS


def build_ccsds(pcm):
    H, G, k, n = cc.load_code(CCSDS[pcm])
    return dict(pcm=pcm, H=H, G=G, k=k, n=n, vn_type=np.zeros(n, dtype=np.int64), name=cc.CODES[CCSDS[pcm]][1])


def ccsds_options(row, code):
    """beamrules_task_runner.beam_options without the 5G masks (CCSDS: mask must be 'all')."""
    mask = base.cell(row, "mask") or "all"
    if mask != "all":
        raise ValueError(f"CCSDS rows support mask 'all' only, got {mask!r}")
    return br.beam_options(dict(row, mask="all"), dict(code, pcm="H"))  # "H" only selects the mask table


def row_config(row):
    """(code, cfg, meta, allowed) exactly as the run builds them (for in-process smoke / equivalence)."""
    if not is_ccsds(row):
        return br.row_config(row)
    code = build_ccsds(base.cell(row, "pcm"))
    attrs, meta, allowed = ccsds_options(row, code)
    prune_timing, score_policy = base.row_policies(row)
    architecture, ec = base.row_architecture(row)
    if architecture != "beam":
        raise ValueError("CCSDS rows: architecture must be beam")
    make_config = getattr(base.make_config, "_beamrules_orig", base.make_config)  # unpatched (see br.install)
    cfg = make_config(code["H"], base.row_beam_width(row), code["vn_type"], prune_timing, score_policy,
                      architecture, ec)
    for attr, val in attrs.items():
        setattr(cfg, attr, val)
    return code, cfg, meta, allowed


def run_ccsds(row, out_dir, target_errors, max_transmissions, num_threads=None):
    out_dir = Path(out_dir)
    snr = float(row["snr"])
    code, cfg, meta, allowed = row_config(row)
    H, G, k, n = code["H"], code["G"], code["k"], code["n"]
    sim = ccl.Simulation_Env(k, n, "all")
    sim.target_errors = target_errors
    sim.max_transmissions = max_transmissions
    if num_threads is None:
        slurm_cpus = os.environ.get("SLURM_CPUS_PER_TASK")
        num_threads = int(slurm_cpus) if slurm_cpus else 8
    sim.num_threads = num_threads
    sim.auto_save = True
    sim.save_dir = str(out_dir)
    sim.init(ccl.G_Encoder_config(G, k, n), cfg, False)
    t0 = time.time()
    sim.get_error_rates([snr])
    wall = time.time() - t0
    stats = base.read_json(out_dir / "stats.json")
    key = base.key_for(stats["trials"], snr)
    prune_timing, score_policy = base.row_policies(row)
    out = dict(row)
    out.update(snr=snr, pcm=code["pcm"], code=code["name"], m=int(H.shape[0]), n=int(n), k=int(k),
               beam_width=base.row_beam_width(row), prune_timing=prune_timing, score_policy=score_policy,
               architecture=cfg.architecture, cn_update="msa", norm_factor=0.75,
               fer=sim.error_rates["FER-SNR"][snr], errors=stats["frame_errors"][key], trials=stats["trials"][key],
               wall_seconds=wall, target_errors=target_errors, max_transmissions=max_transmissions,
               num_threads=num_threads)
    dstats = base.read_json(out_dir / "decoder_stats.json")
    for field in base.DSTATS_FIELDS:
        if field in dstats:
            out[field] = dstats[field][base.key_for(dstats[field], snr)]
    if "oracle_trace" in dstats:
        out["oracle"] = dstats["oracle_trace"][base.key_for(dstats["oracle_trace"], snr)]
    return out, meta, allowed, code


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--row", type=int, required=True, help="1-indexed data row")
    ap.add_argument("--results-subdir", default="beam_scan")
    ap.add_argument("--results-root", default=str(base.RESULTS_ROOT))
    ap.add_argument("--target-errors", type=int, default=base.TARGET_ERRORS)
    ap.add_argument("--max-transmissions", type=int, default=base.MAX_TRANSMISSIONS)
    ap.add_argument("--num-threads", type=int, default=None)
    a = ap.parse_args()
    with open(a.manifest) as f:
        row = list(csv.DictReader(f))[a.row - 1]
    snr = float(row["snr"])
    task_dir = Path(a.results_root) / a.results_subdir / f"{a.row:04d}_{row['tag']}_snr{snr:g}"
    task_dir.mkdir(parents=True, exist_ok=True)
    print(f"Row {a.row}: {row}", flush=True)
    if is_ccsds(row):
        out, meta, allowed, code = run_ccsds(row, task_dir, a.target_errors, a.max_transmissions, a.num_threads)
    else:
        meta, allowed, code = br.install(row)
        print(f"  beam options: {json.dumps(meta)}", flush=True)
        out = base.run(row, task_dir, target_errors=a.target_errors, max_transmissions=a.max_transmissions,
                       num_threads=a.num_threads)
    out["beam_options"] = dict(meta, prune_timing=out["prune_timing"], score_policy=out["score_policy"],
                               beam_width=out["beam_width"], split_top_k=int(base.cell(row, "split_top_k") or 1))
    out.update(br.split_stats(task_dir, snr, code, allowed))
    with open(task_dir / "result.json", "w") as f:
        json.dump(out, f, indent=2)
    flag = "" if out["errors"] >= a.target_errors else f"  WARNING: <{a.target_errors} frame errors"
    print(f"  -> [{out['pcm']} {out['m']}x{out['n']} k={out['k']}] {row['tag']} FER={out['fer']:.4g} "
          f"({out['errors']}/{out['trials']}), wall={out['wall_seconds']:.1f}s "
          f"effort={out.get('average_beam_search_effort', float('nan')):.2f} "
          f"latency={out.get('average_beam_search_latency', float('nan')):.2f}{flag}")
    print(f"  splits by vn_type {out.get('split_counts_by_vn_type')} forbidden={out.get('forbidden_splits')} "
          f"oracle={out.get('oracle_all_splits_by_vn_type')} recorded={out.get('oracle_recorded_options')}")
    if out.get("forbidden_splits"):
        raise SystemExit(f"FORBIDDEN SPLITS: {out['forbidden_splits']}")


if __name__ == "__main__":
    main()
