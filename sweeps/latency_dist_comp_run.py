# pylint: disable=invalid-name
"""ISIT T6 comparator latency distributions (NOT RUN; needs the user's sbatch approval) -> RESULTS/latency_dist/comp/.

One (decoder, Eb/N0) point per call (manifest sweeps/latency_dist_comp_manifest.csv, sbatch
sweeps/latency_dist_comp_array.sbatch). Per-frame exact histograms of latency and effort (BP iterations), fresh
frames, fixed frame count (a distribution run, not a FER run; FE are counted as a by-product only).

Decoders
  asced48_5g        5G BG2 Zc 11 (88 x 154): the paper's aSCED-48 FER reference (fixed_sequential, mpg 16, tc 6;
                    sweeps/bacross_common.asced_config) behind a plain-BP gate (NMSA 0.75 flooding, 32 it.,
                    sweeps/bpdet_run.make_cfg). Both gates from one run: g8 = ensemble iff BP not converged or > 8 it.
                    (EC's gate, [GATED] gated_cost), gbp = ensemble iff BP not converged.
  asced31_ccsds128  constructed aSCED-31 (sweeps/ccsds128_asced31.path_configs: SPA 32, full_parallel, no stopping)
                    behind an SPA-32 BP gate on plain H (as [GATED] did for (256,128)).
  asced31_ccsds256  TCOM aSCED-31 (Codes/TCOM_aSCED/CCSDS_affine_ensemble, same construction as
                    hungry-benz soft_asced_ccsds.path_configs("asced31")) behind an SPA-32 BP gate on plain H.
  ec_5g             best EC (ec_split 0007-0009 config = ecsplit_manifest row 7), latency from the lib (EC already
                    reports per-frame actual-iteration latency in decode_batch info["latency"]; no patch needed).
Latency of a gated ensemble frame = BP-gate iterations + ensemble latency (sequential); ensemble latency = lib
Ensemble_Decoder: sum over executed groups of the longest member (last group clipped at the m-converged threshold).
**Per-frame ensemble latency needs sweeps/latency_dist_ensemble_latency.patch** applied to channel-code-lib2
feature/beam-cap @2961076 (Ensemble_Decoder::last_trial_latency -> decode_batch info["latency"]); without it the lib
returns 0 and this runner aborts (unless --allow-no-latency, smoke tests only).
BP iteration counts: libs without fix/bp-iteration-count-off-by-one-v2 report cap + 1 for a non-converged BP decode;
the gate iterations are corrected to min(it, cap) (asserted: only non-converged frames exceed cap); a frame whose
channel hard decision is already a codeword makes BP decode() return early with STALE iteration_count/bp_converged
from the previous frame: such gate frames are set to 0 iterations, converged ("hd_valid"). Ensemble member
efforts/latencies are taken as the lib reports them (non-converged members count 33): stated in the output.
  .venv-lat/bin/python sweeps/latency_dist_comp_run.py --decoder asced48_5g --snr 3.0 --frames 1000000
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent
GATE_IT = 8
CAP = 32


def addhist(h, x):
    b = np.bincount(np.asarray(x, np.int64), minlength=1)
    if len(b) > len(h):
        h = np.concatenate([h, np.zeros(len(b) - len(h), np.int64)])
    h[:len(b)] += b
    return h


def setup(decoder, snr):
    """-> ccl, gate_cfg (or None), main_cfg, gen(num, rng) -> (cw, llr, L_c)"""
    if decoder == "ec_5g":  # before any beam import: bacross_common / prunescore_* patch the beam make_config
        import csv
        import prunescore_common as pc
        import ecsplit_task_runner as ES
        with open(ROOT / "sweeps" / "ecsplit_manifest.csv") as f:
            row = list(csv.DictReader(f))[6]
        assert row["tag"] == "H_ec_R8_sg_gi8_normonly_a0.5_extr_maxunsat", row
        code_e, cfg, _ = ES.row_config(dict(row, snr=str(snr)))

        def gen_ec(num, rng):
            return pc.dc.channel_frames(code_e, snr, num, rng)
        return pc.ccl, None, cfg, gen_ec
    if decoder == "asced48_5g":
        import bacross_common as bc
        import bpdet_run as bd
        code, _, _ = bc.beam_config(snr)
        Gf = bc.generator(code)
        punct = np.asarray(code["puncturing"])

        def gen(num, rng):
            return bc.channel_frames(Gf, punct, snr, num, rng)
        acfg, _ = bc.asced_config(code)
        gen.H = code["H"]
        return bc.ccl, bd.make_cfg(code["H"], CAP), acfg, gen
    import ccsds128_asced31 as c128
    ccl = c128.ccl
    if decoder == "asced31_ccsds128":
        H, G, path_cfgs = c128.H, c128.G, c128.path_configs()
    else:
        from Codes.read_AList import read_AList
        _, _, H = read_AList(str(ROOT / "Codes/CCSDS/256_128.txt"))
        H = np.asarray(H, dtype=int) % 2
        G = np.asarray(c128.gf2(H).null_space()).astype(int)
        path_cfgs = []
        for i in range(16):
            Hp = np.load(ROOT / f"Codes/TCOM_aSCED/CCSDS_affine_ensemble/CCSDS_path_{i}.npy").astype(int) % 2
            path_cfgs.append(c128._bp(ccl.BP_config(Hp)))
            if i > 0:
                cfg = c128._bp(ccl.BP_config(Hp))
                off = np.zeros(Hp.shape[0], dtype=int)
                off[-1] = 1
                cfg.affine_offset = off
                path_cfgs.append(cfg)
        assert len(path_cfgs) == 31
    k, n = G.shape
    gate = c128._bp(ccl.BP_config(H))

    def gen_c(num, rng):
        cw = (rng.integers(0, 2, (num, k)) @ G) % 2
        r = k / n
        snr_lin = 10 ** (snr / 10.0)
        L_c = 4.0 * r * snr_lin
        sigma = 1.0 / np.sqrt(2.0 * r * snr_lin)
        llr = ((1.0 - 2.0 * cw) + rng.normal(0.0, sigma, size=cw.shape)) * L_c
        return cw.astype(np.uint8), llr, L_c
    gen_c.H = H
    return ccl, gate, ccl.Ensemble_config(H, path_cfgs), gen_c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decoder", required=True, choices=["asced48_5g", "asced31_ccsds128", "asced31_ccsds256", "ec_5g"])
    ap.add_argument("--snr", type=float, required=True)
    ap.add_argument("--frames", type=int, required=True)
    ap.add_argument("--batch", type=int, default=100_000)
    ap.add_argument("--seed", type=int, default=20261212)
    ap.add_argument("--threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 8)))
    ap.add_argument("--allow-no-latency", action="store_true", help="smoke test with an unpatched lib")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    ccl, gate, cfg, gen = setup(a.decoder, a.snr)
    H = {k: np.zeros(1, np.int64) for k in ("lat_g8", "lat_gbp", "eff_g8", "eff_gbp", "gate_it", "ens_lat", "ens_eff",
                                             "lat", "eff")}
    Hs = None if gate is None else __import__("scipy.sparse").sparse.csr_matrix(np.asarray(gen.H, np.int32))
    t = dict(hd_valid=0, frames=0, gated_g8=0, gated_gbp=0, fe_g8=0, fe_gbp=0, fe_bp=0, fe=0, gate_corrected=0)
    t0 = time.time()
    b = 0
    while t["frames"] < a.frames:
        nb = min(a.batch, a.frames - t["frames"])
        rng = np.random.default_rng([a.seed, int(round(a.snr * 1000)), b])
        cw, llr, L_c = gen(nb, rng)
        if gate is None:  # EC: one decoder, lib latency
            dec, conv, _, info = ccl.decode_batch(cfg, llr, num_threads=a.threads, L_c=L_c, return_info=True)
            lat = np.asarray(info["latency"], np.int64)
            H["lat"] = addhist(H["lat"], lat); H["eff"] = addhist(H["eff"], info["effort"])
            t["fe"] += int((dec != cw).any(axis=1).sum())
        else:
            dbp, cbp, _, ibp = ccl.decode_batch(gate, llr, num_threads=a.threads, L_c=L_c, return_info=True)
            it = np.asarray(ibp["effort"], np.int64)
            hdv = ~((Hs @ (llr < 0).astype(np.int32).T) % 2).any(axis=0)
            it[hdv] = 0
            cbp = cbp | hdv
            t["hd_valid"] += int(hdv.sum())
            over = it > CAP
            assert not (over & cbp).any()
            t["gate_corrected"] += int(over.sum())
            it = np.minimum(it, CAP)
            g8 = ~cbp | (it > GATE_IT)
            gbp = ~cbp
            idx = np.nonzero(g8)[0]
            el = np.zeros(nb, np.int64); ee = np.zeros(nb, np.int64)
            dout8 = dbp.copy(); doutb = dbp.copy()
            if len(idx):
                de, _, _, ie = ccl.decode_batch(cfg, llr[idx], num_threads=a.threads, L_c=L_c, return_info=True)
                el[idx] = np.asarray(ie["latency"], np.int64); ee[idx] = np.asarray(ie["effort"], np.int64)
                if not a.allow_no_latency:
                    assert (el[idx] > 0).all(), "ensemble latency 0: apply sweeps/latency_dist_ensemble_latency.patch"
                dout8[idx] = de
                bsel = gbp[idx]
                doutb[idx[bsel]] = de[bsel]
                H["ens_lat"] = addhist(H["ens_lat"], el[idx]); H["ens_eff"] = addhist(H["ens_eff"], ee[idx])
            H["gate_it"] = addhist(H["gate_it"], it)
            H["lat_g8"] = addhist(H["lat_g8"], it + np.where(g8, el, 0))
            H["eff_g8"] = addhist(H["eff_g8"], it + np.where(g8, ee, 0))
            H["lat_gbp"] = addhist(H["lat_gbp"], it + np.where(gbp, el, 0))
            H["eff_gbp"] = addhist(H["eff_gbp"], it + np.where(gbp, ee, 0))
            t["gated_g8"] += int(g8.sum()); t["gated_gbp"] += int(gbp.sum())
            t["fe_bp"] += int((dbp != cw).any(axis=1).sum())
            t["fe_g8"] += int((dout8 != cw).any(axis=1).sum()); t["fe_gbp"] += int((doutb != cw).any(axis=1).sum())
        t["frames"] += nb
        b += 1
        print(f"[{time.time() - t0:.0f}s] {a.decoder} {a.snr} dB {t}", flush=True)
    t["wall_seconds"] = time.time() - t0
    out = Path(a.out or ROOT / "RESULTS" / "latency_dist" / "comp" / f"{a.decoder}_snr{a.snr}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(dict(decoder=a.decoder, snr=a.snr, seed=a.seed, threads=a.threads, gate_it=GATE_IT,
                                   cap=CAP, allow_no_latency=a.allow_no_latency, host=os.uname().nodename,
                                   slurm_job=os.environ.get("SLURM_JOB_ID"), tally=t,
                                   hist={k: v.tolist() for k, v in H.items() if v.sum()})))


if __name__ == "__main__":
    main()
