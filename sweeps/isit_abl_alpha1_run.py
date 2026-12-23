# pylint: disable=invalid-name
"""Table I alpha = 1 row (ISIT review 1, task 3): the headline BSD-256 with the pruning score
S_1 = bethe_msg + 1 pm_ch instead of S_2 = bethe_msg + 2 pm_ch (repo name "S1"), everything else unchanged
(W 64, W0 128, T 155, I 5, beta 5, K 5, tc64 distinct, NMSA 0.75, clamp 30, split max_unsat incl. state VNs,
prune after the chunk, implemented Bethe VN prior L^BP_j + lambda_j at assigned VNs = lib feature 10 `bethe_msg`).

Thin wrapper around sweeps/isit_rev_beam_run.py (UNCHANGED, imported): same decode_batch path, same lib build
(channel-code-lib2 isit-ablation @06e3651, noms-cp313 overlay, so md5 26032045...; checked by its check_lib), same
frame stream (isit_transfer_common role "revision" = ROLE_ID 5, MASTER_SEED 20261215, batch b at (code, snr) =
default_rng([20261215, 1, round(1000 snr), 5, b])), same per-frame records. The manifest rows use the batch size and
batch range of the revision B256 rows (3.0 dB: 50 x 20000, 4.0 dB: 200 x 200000), so the alpha = 1 run decodes
exactly the frames of RESULTS/isit_revision/beam/raw/snr{3,4}/B256__shard0 (jobs 617202/617203) -> paired
comparison (sweeps/isit_abl_alpha1_collect.py asserts the LLR sha1 chains of the two runs are equal).

The only change w.r.t. the B256 variant: v00 prune_weights "bethe_msg:1;pm_ch:2" -> "bethe_msg:1;pm_ch:1".
build_config() below = isit_rev_beam_run.build_config with the readback assertion alpha == the variant's alpha
(instead of the hard-coded 2.0). Variant "B256" through this wrapper (alpha 2) reproduces the revision B256
records bit-identically (local smoke, see docs/isit/review1/TASK3_alpha1_ablation.md).

  PYTHONPATH=<isit-ablation>/build/noms-cp313/pkg .venv-isit/bin/python sweeps/isit_abl_alpha1_run.py \\
      --manifest sweeps/isit_abl_alpha1_manifest.csv --row N --out RESULTS/isit_abl_alpha1
NOT `uv run`.
"""
import hashlib
import sys
from pathlib import Path

import numpy as np

BEAM_SWEEPS = Path("/home/pj9034/aSCED/.claude/worktrees/beam_search/sweeps")
sys.path.insert(0, str(BEAM_SWEEPS))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import isit_rev_beam_run as rbr  # noqa: E402
import isit_transfer_common as itc  # noqa: E402

ALPHA_HEADLINE = 2.0
rbr.VARIANTS["B256_a1"] = dict(abl="v00_headline", alpha=1.0)
_variant_row_rev = rbr.variant_row
_check_lib_rev = rbr.check_lib


def alpha_of(variant):
    return float(rbr.VARIANTS[variant].get("alpha", ALPHA_HEADLINE))


def variant_row(variant, snr):
    row = _variant_row_rev(variant, snr)
    assert row["prune_weights"] == "bethe_msg:1;pm_ch:2", row["prune_weights"]  # the v00 row
    a = alpha_of(variant)
    if a != ALPHA_HEADLINE:
        row["prune_weights"] = f"bethe_msg:1;pm_ch:{a:g}"
    return row


def build_config(variant, snr):
    """= isit_rev_beam_run.build_config, alpha asserted against the variant's alpha."""
    row = variant_row(variant, snr)
    code, cfg = itc.config_from_row(row)
    cfg.freeze_dump_max_records = rbr.FREEZE_DUMP_CAP  # diagnostics only: round events -> per-step counts
    rb = itc.readback(cfg)
    W, W0 = int(row["beam_width"]), int(row["first_prune_width"])
    acc = float(row["accept_max_discrepancy"])
    sa = np.asarray(getattr(cfg, "split_allowed", []))
    assert (rb["beam_width"] == W and rb["first_prune_width"] == W0 and rb["T"] == int(row["max_iterations"])
            and rb["alpha"] == alpha_of(variant) and rb["bethe_msg_weight"] == 1.0
            and set(rb["nonzero_weights"]) == {"bethe_msg", "pm_ch"} and rb["ms_scale"] == 0.75
            and not rb.get("ms_offset") and rb["target_converged"] == int(row["target_converged"])
            and rb["target_converged_distinct"] == bool(int(row["target_converged_distinct"]))
            and rb["stop_extra_rounds"] == int(row["stop_extra_rounds"])
            and abs(rb["accept_max_discrepancy"] - acc) < 1e-12 and rb["split_policy"] == "max_unsat"
            and rb["prune_timing"] == "after_chunk" and rb["prune_score_stages"] == "all" and not rb["prune_genie"]
            and rb["clamp_llr"] == 30.0 and rb["iters_per_round"] == 5 and rb["beam_initial_iters"] == 0
            and rb["max_concurrent_decoders"] == 0 and not rb["keep_alive_after_convergence"]
            and rb["prune_score"] == "linear"), rb
    assert row["mask"] == "all" and (sa.size == 0 or sa.all()), sa  # state VNs eligible (headline)
    assert code["k"] == 66 and abs(acc - 5 * 2.0 * 10 ** (snr / 10)) < 1e-5, acc  # 5 L_c, L_c = 4 R Eb/N0
    rb["split_allowed_count"] = int(sa.sum()) if sa.size else None
    return row, code, cfg, rb, (W, W0)


def check_lib(lib):
    pv = _check_lib_rev(lib)
    me = Path(__file__).resolve()
    pv["script_md5"][me.name] = hashlib.md5(me.read_bytes()).hexdigest()
    return pv


rbr.variant_row = variant_row
rbr.build_config = build_config  # run_variant() looks the global up at call time
rbr.check_lib = check_lib

if __name__ == "__main__":
    if "--manifest" not in sys.argv:
        sys.argv += ["--manifest", "sweeps/isit_abl_alpha1_manifest.csv"]
    if "--out" not in sys.argv:
        sys.argv += ["--out", "RESULTS/isit_abl_alpha1"]
    rbr.main()
