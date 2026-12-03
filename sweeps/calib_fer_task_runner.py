# pylint: disable=invalid-name
"""Runs ONE row of sweeps/calib_fer_manifest.csv: FER validation of calibrated decimation-ranking
weights for the explore-then-complete (EC) decoder (RESULTS/decim_calibration/README.md).

The decimation score becomes |a_v L_ch + b_v E| (E = LLR_total - L_ch) with per-VN arrays
Beam_Search_config.ec_decim_ch_weight (a_v) / ec_decim_ext_weight (b_v), ec_decim_degree_alpha = 0,
decimation_policy = max_abs_llr and ec_decim_allowed = (vn_type == 0) (only normal VNs clamped; this
generalises normal_only). Manifest column `variant`:
  const0.2  a_v = 1, b_v = 0.2 for every VN (weights_file must be blank)
  calib     a_v, b_v = the per-class fits in `weights_file` (RESULTS/decim_calibration/weights_{H,H_ext}.npz)
  invdeg<alpha>  a_v = 1, b_v = d_v^-alpha (== normal_only extrinsic alpha; used only by --verify)
All other columns and the decoder config are those of sweeps/noir_task_runner.py (reused, not copied:
run() is called with this module's make_config hook). result.json additionally records variant,
weights_file, its sha256 and the distinct (vn_type, degree, a_v, b_v) classes actually applied.

  .venv-cal/bin/python sweeps/calib_fer_task_runner.py --manifest sweeps/calib_fer_manifest.csv \\
      --row 1 --results-subdir calib_fer --target-errors 300 --max-transmissions 10000000000
Needs .venv-cal (lib feature/decim-calibration @67ae334); NOT `uv run`.
"""
import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import noir_task_runner as base  # noqa: E402  (chdir's to the repo root)

CONST_B = 0.2


def variant_weights(variant, weights_file, code):
    """(a, b, allowed, meta) for the code dict of base.build_code()."""
    n = code["n"]
    vt = np.asarray(code["vn_type"], dtype=np.int64)
    deg = np.asarray(code["H"]).sum(0).astype(int)
    allowed = (vt == 0).astype(np.uint8)
    meta = dict(variant=variant, weights_file=weights_file or "")
    if variant == "const0.2":
        if weights_file:
            raise ValueError("variant const0.2 takes no weights_file")
        a, b = np.ones(n), np.full(n, CONST_B)
    elif variant == "calib":
        p = Path(weights_file)
        z = np.load(p)
        a, b = np.asarray(z["ec_decim_ch_weight"], float), np.asarray(z["ec_decim_ext_weight"], float)
        if a.shape != (n,) or b.shape != (n,) or not np.array_equal(np.asarray(z["vn_type"]), vt):
            raise ValueError(f"{p}: weights do not match the {code['pcm']} code (n={n}, vn_type)")
        meta["weights_sha256"] = hashlib.sha256(p.read_bytes()).hexdigest()
    elif variant.startswith("invdeg"):
        al = float(variant[len("invdeg"):])
        a, b = np.ones(n), 1.0 / np.maximum(deg, 1).astype(float) ** al
    else:
        raise ValueError(f"unknown variant {variant!r}")
    if not (np.isfinite(a).all() and np.isfinite(b).all()):
        raise ValueError("non-finite weights")
    cls = sorted({(int(t), int(d), round(float(x), 6), round(float(y), 6), int(m))
                  for t, d, x, y, m in zip(vt, deg, a, b, allowed)})
    meta["weight_classes"] = [dict(vn_type=t, degree=d, a=x, b=y, allowed=m) for t, d, x, y, m in cls]
    meta["num_allowed"] = int(allowed.sum())
    return a, b, allowed, meta


def install(row):
    """Patch base.make_config so run() builds the weighted, masked decoder; returns the metadata."""
    code = base.build_code(base.cell(row, "pcm") or base.DEFAULT_PCM)
    a, b, allowed, meta = variant_weights(base.cell(row, "variant"), base.cell(row, "weights_file"), code)
    orig = base.make_config

    def make_config(*args, **kw):
        cfg = orig(*args, **kw)
        assert base.cell(row, "decimation_policy") == "max_abs_llr" and float(row["ec_decim_degree_alpha"]) == 0.0
        cfg.ec_decim_ch_weight = a
        cfg.ec_decim_ext_weight = b
        cfg.ec_decim_allowed = allowed
        return cfg

    base.make_config = make_config
    return meta, orig


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--row", type=int, required=True, help="1-indexed data row")
    ap.add_argument("--results-subdir", default="calib_fer")
    ap.add_argument("--results-root", default=str(base.RESULTS_ROOT))
    ap.add_argument("--target-errors", type=int, default=base.TARGET_ERRORS)
    ap.add_argument("--max-transmissions", type=int, default=base.MAX_TRANSMISSIONS)
    ap.add_argument("--num-threads", type=int, default=None)
    a = ap.parse_args()
    with open(a.manifest) as f:
        row = list(csv.DictReader(f))[a.row - 1]
    meta, _ = install(row)
    snr = float(row["snr"])
    task_dir = Path(a.results_root) / a.results_subdir / f"{a.row:04d}_{row['tag']}_snr{snr:g}"
    task_dir.mkdir(parents=True, exist_ok=True)
    print(f"Row {a.row}: {row}", flush=True)
    print(f"  weights: {json.dumps(meta)}", flush=True)
    out = base.run(row, task_dir, target_errors=a.target_errors, max_transmissions=a.max_transmissions,
                   num_threads=a.num_threads)
    out.update(meta)
    with open(task_dir / "result.json", "w") as f:
        json.dump(out, f, indent=2)
    flag = "" if out["errors"] >= a.target_errors else f"  WARNING: <{a.target_errors} frame errors"
    print(f"  -> [{out['pcm']} {out['m']}x{out['n']} k={out['k']}] {meta['variant']} FER={out['fer']:.4g} "
          f"({out['errors']}/{out['trials']}), wall={out['wall_seconds']:.1f}s "
          f"effort={out.get('average_beam_search_effort', float('nan')):.2f}{flag}")
    e = out.get("explore_complete", {})
    if e:
        print("  resolved: " + ", ".join(f"{n}={f:.4g}" for n, f in zip(e["stage_names"], e["frac_trials_resolved"])))


if __name__ == "__main__":
    main()
