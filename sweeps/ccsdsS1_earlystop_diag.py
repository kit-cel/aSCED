# pylint: disable=invalid-name
"""How often does the esD5K5 early stop end a CCSDS frame early? Paired replay on identical frames:
decode_batch with the manifest row's config (esD5K5) and with the same config at tc1 (target_converged 1,
stop_extra_rounds 0, accept off; everything else incl. prune score identical). Since the stop rules never change
the trajectory before they fire, per frame:
  latency_es == latency_tc1  -> esD5K5 stopped at the first freeze round r1 (accept D <= 5 L_c fired at r1), i.e.
                                 it behaved exactly like tc1 (no extra cost)
  latency_es == latency_tc1 + 25 -> ran the full K = 5 extra rounds (no accept; capped by K)
  in between                 -> accepted a later codeword (D <= 5 L_c) after 1..4 extra rounds
Frames: random codewords, BPSK/AWGN exactly as Simulation_Env (Eb/N0, R = k/n). "tree frame" = root not converged
in the first 5-iteration chunk (latency_tc1 > 5). Also: D/L_c of the tc1 output, FE of both, rescued / lost frames.

  .venv-psc/bin/python sweeps/ccsdsS1_earlystop_diag.py --row 1 [--min-tree 20000 --max-frames 4000000]
(row = sweeps/ccsdsS1_manifest.csv data row). Output RESULTS/ccsds_S1/earlystop/<row>_<tag>_snr<snr>.json
"""
import argparse
import csv
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ccsdsS1_task_runner as r  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--row", type=int, required=True)
    ap.add_argument("--min-tree", type=int, default=20000)
    ap.add_argument("--max-frames", type=int, default=4_000_000)
    ap.add_argument("--batch", type=int, default=100_000)
    ap.add_argument("--seed", type=int, default=777)
    a = ap.parse_args()
    row = list(csv.DictReader(open(ROOT / "sweeps/ccsdsS1_manifest.csv")))[a.row - 1]
    snr = float(row["snr"])
    code, cfg_es, _, _ = r.row_config(row)
    _, cfg_tc, _, _ = r.row_config(dict(row, target_converged="1", target_converged_distinct="0",
                                        stop_extra_rounds="0", accept_max_discrepancy="-1"))
    k, n, G = code["k"], code["n"], code["G"]
    sigma = np.sqrt(1 / (2 * (k / n) * 10 ** (snr / 10)))
    Lc = 2 / sigma ** 2
    tau = float(row["accept_max_discrepancy"]) / Lc
    thr = int(os.environ.get("SLURM_CPUS_PER_TASK", 8))
    K5 = 5 * cfg_es.iters_per_round
    st = dict(frames=0, tree=0, tree_found_tc1=0, stop_at_r1=0, later_accept=0, k_cap=0, other=0,
              tc1_D_le_tau=0, fe_tc1=0, fe_es=0, rescued=0, lost=0, effort_tc1=0.0, effort_es=0.0,
              effort_tree_tc1=0.0, effort_tree_es=0.0, extra_rounds_hist=[0] * 6)
    b = 0
    while st["tree"] < a.min_tree and st["frames"] < a.max_frames:
        rng = np.random.default_rng([a.seed, a.row, b])
        b += 1
        cw = ((rng.integers(0, 2, (a.batch, k)) @ G) % 2).astype(np.uint8)
        llr = ((1.0 - 2.0 * cw) + sigma * rng.standard_normal(cw.shape)) * Lc
        dt, ct, _, it = r.base.ccl.decode_batch(cfg_tc, llr, num_threads=thr, L_c=Lc, oracle_codewords=cw,
                                                return_info=True)
        de, ce, _, ie = r.base.ccl.decode_batch(cfg_es, llr, num_threads=thr, L_c=Lc, oracle_codewords=cw,
                                                return_info=True)
        et, ee = (dt != cw).any(1), (de != cw).any(1)
        lt, le = it["latency"].astype(np.int64), ie["latency"].astype(np.int64)
        tree = lt > cfg_es.iters_per_round
        found = tree & ct
        D = (np.abs(llr) * (dt != (llr < 0))).sum(1) / Lc
        dl = le - lt
        st["frames"] += a.batch
        st["tree"] += int(tree.sum())
        st["tree_found_tc1"] += int(found.sum())
        st["stop_at_r1"] += int((found & (dl == 0)).sum())
        st["later_accept"] += int((found & (dl > 0) & (dl < K5)).sum())
        st["k_cap"] += int((found & (dl == K5)).sum())
        st["other"] += int((found & ((dl < 0) | (dl > K5))).sum())
        st["tc1_D_le_tau"] += int((found & (D <= tau + 1e-9)).sum())
        for j in range(6):
            st["extra_rounds_hist"][j] += int((found & (dl == j * cfg_es.iters_per_round)).sum())
        st["fe_tc1"] += int(et.sum())
        st["fe_es"] += int(ee.sum())
        st["rescued"] += int((et & ~ee).sum())
        st["lost"] += int((~et & ee).sum())
        st["effort_tc1"] += float(it["effort"].sum())
        st["effort_es"] += float(ie["effort"].sum())
        st["effort_tree_tc1"] += float(it["effort"][tree].sum())
        st["effort_tree_es"] += float(ie["effort"][tree].sum())
        print(f"batch {b}: frames {st['frames']} tree {st['tree']} fe tc1/es {st['fe_tc1']}/{st['fe_es']}",
              flush=True)
    f = st["tree_found_tc1"] or 1
    st.update(row=a.row, tag=row["tag"], snr=snr, tau_over_Lc=tau, L_c=Lc,
              frac_tree=st["tree"] / st["frames"], frac_stop_at_r1=st["stop_at_r1"] / f,
              frac_later_accept=st["later_accept"] / f, frac_k_cap=st["k_cap"] / f,
              frac_tc1_D_le_tau=st["tc1_D_le_tau"] / f,
              effort_ratio_es_over_tc1=st["effort_es"] / st["effort_tc1"],
              effort_ratio_tree=st["effort_tree_es"] / max(st["effort_tree_tc1"], 1.0))
    out = ROOT / "RESULTS/ccsds_S1/earlystop" / f"{a.row:04d}_{row['tag']}_snr{snr:g}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(st, indent=1))
    print(json.dumps(st))


if __name__ == "__main__":
    main()
