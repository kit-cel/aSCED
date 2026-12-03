# pylint: disable=invalid-name
"""TODO 3 (reliability metric) offline diagnostics for the best EC config
H_ec_R8_sg_gi8_normonly_a0.5_extr_maxunsat (sweeps/ecsplit_manifest.csv rows 7-9).
Lib: channel-code-lib2 feature/reliability-diag (= beam-tc-earlystop @2d1379e + extra
decimation-dump fields + initial-BP min|LLR|), venv .venv-rel. NOT `uv run`.

  equiv     decode the same frames, write per-frame outputs (bit-identity check across libs / dump on/off)
  collectA  Check A: oracle decimation event dump on the consistent leaf (all unclamped VNs per step)
            with the new features (sign flips / min |L| over the last 10 its, unsat checks, c2v margins)
  collectB  Check B: EC initial stage only (32-it NMSA 0.75 flooding on plain H; explore never, R0, no retries)
            per converged frame: iterations, D, D_norm, min|L_total| (all / tx), correct?; full records + LLRs
            for wrong-converged frames, histograms + a capped tail of LLRs for correct frames
  replayB   decode stored Check-B frames with the best EC forced to explore after a converged initial BP
"""
import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "sweeps"))
os.chdir(REPO_ROOT)

import channel_code_lib2 as ccl  # noqa: E402
import ecsplit_task_runner as ES  # noqa: E402

OUT = REPO_ROOT / "RESULTS" / "reliability_diag"
MANIFEST = REPO_ROOT / "sweeps" / "ecsplit_manifest.csv"
TAG = "H_ec_R8_sg_gi8_normonly_a0.5_extr_maxunsat"
NEAR_ZERO = 1e-10
K_INFO, N_TX = 66, 132
BASE_FIELDS = ("frame", "vn", "vn_type", "degree", "stage", "step", "chosen", "allowed", "truth", "hard",
               "first_wrong_step", "pick_rank", "step_size", "num_unclamped", "l_ch", "ext", "score")
NEW_FIELDS = ("hist_len", "flips_w", "flips_5", "unsat", "c2v_against", "min_abs_w", "min_c2v_abs",
              "min_c2v_signed")
D_EDGES = np.r_[np.arange(0, 60, 0.05), np.inf]           # D / L_c bins
M_EDGES = np.r_[np.arange(0, 40, 0.05), np.inf]           # min |L_total| / L_c bins


def row_for(snr):
    with open(MANIFEST) as f:
        rows = [r for r in csv.DictReader(f) if r["tag"] == TAG and float(r["snr"]) == float(snr)]
    assert len(rows) == 1
    return rows[0]


def best_config(snr, **override):
    code, cfg, meta = ES.row_config(row_for(snr))
    for k, v in override.items():
        setattr(cfg, k, v)
    return code, cfg


def channel_frames(code, snr, num, rng):
    n = code["n"]
    G = np.asarray(code["base"]["G"], dtype=np.int64)[:, :n]
    cw = ((rng.integers(0, 2, (num, G.shape[0])) @ G) % 2).astype(np.uint8)
    sigma = np.sqrt(1.0 / (2.0 * (K_INFO / N_TX) * 10 ** (snr / 10)))
    L_c = 2.0 / sigma ** 2
    llr = ((1.0 - 2.0 * cw) + sigma * rng.standard_normal(cw.shape)) * L_c
    p = np.asarray(code["puncturing"])
    llr[:, p] = np.where(rng.integers(0, 2, (num, len(p))) == 1, -NEAR_ZERO, NEAR_ZERO)
    return cw, llr, L_c


def threads(a):
    return a.num_threads or int(os.environ.get("SLURM_CPUS_PER_TASK", 16))


# ------------------------------------------------------------------------------------------------
def cmd_equiv(a):
    over = {}
    if a.dump:
        over["ec_decim_dump_max_records"] = 10 ** 8
    code, cfg = best_config(3.5, **over)  # config identical at every SNR; frames at a.snr
    rng = np.random.default_rng([a.seed, int(a.snr * 1000)])
    cw, llr, L_c = channel_frames(code, a.snr, a.frames, rng)
    dec, conv, oc, info = ccl.decode_batch(cfg, llr, num_threads=threads(a), L_c=L_c, oracle_codewords=cw,
                                           return_info=True)
    np.savez_compressed(a.out, dec=dec, conv=conv, oc=oc, effort=info["effort"], latency=info["latency"],
                        stage=info["ec_resolved_stage"], gs=info["ec_gate_stats"], ncand=info["ec_num_candidates"],
                        fe=(dec != cw).any(1))
    print(a.out, "FE", int((dec != cw).any(1).sum()), "outcomes", np.bincount(oc[oc >= 0], minlength=10).tolist(),
          "dump records", info.get("decim_events", {}).get("num_records"))


# ------------------------------------------------------------------------------------------------
def cmd_collect_a(a):
    code, cfg = best_config(a.snr, ec_decim_dump_max_records=10 ** 8)
    out = Path(a.out or OUT / f"eventsA_snr{a.snr:g}_s{a.seed}.npz")
    ev = {f: [] for f in BASE_FIELDS + NEW_FIELDS}
    meta = {k: [] for k in ("gframe", "frame_error", "oracle_outcome")}
    tally = dict(frames=0, frame_errors=0, event_frames=0, outcome_counts=[0] * 10)
    t0, b = time.time(), 0
    while True:
        rng = np.random.default_rng([a.seed, int(a.snr * 1000), b])
        cw, llr, L_c = channel_frames(code, a.snr, a.batch, rng)
        dec, _, oc, info = ccl.decode_batch(cfg, llr, num_threads=threads(a), L_c=L_c, oracle_codewords=cw,
                                            return_info=True)
        fe = (dec != cw).any(1)
        tally["frames"] += a.batch
        tally["frame_errors"] += int(fe.sum())
        for o, c in enumerate(np.bincount(oc[oc >= 0], minlength=10)):
            tally["outcome_counts"][o] += int(c)
        de = info.get("decim_events")
        if de is not None and de["num_records"] > 0:
            for f in ev:
                v = np.asarray(de[f])
                ev[f].append(v.astype(np.int64) + b * a.batch if f == "frame" else v)
            fr = np.unique(de["frame"])
            meta["gframe"].append(fr.astype(np.int64) + b * a.batch)
            meta["frame_error"].append(fe[fr])
            meta["oracle_outcome"].append(oc[fr])
            tally["event_frames"] += len(fr)
        b += 1
        el = time.time() - t0
        print(f"[A {a.snr:g} dB] batch {b}: frames={tally['frames']} FE={tally['frame_errors']} "
              f"event-frames={tally['event_frames']} wall={el:.0f}s", flush=True)
        if tally["event_frames"] >= a.target_event_frames or el >= a.max_wall:
            break
    arrays = {f: np.concatenate(v) for f, v in ev.items()}
    arrays.update({f"meta_{k}": np.concatenate(v) for k, v in meta.items()})
    info = dict(snr=a.snr, seed=a.seed, batch=a.batch, tag=TAG, wall=time.time() - t0, L_c=L_c, **tally)
    np.savez_compressed(out, info=json.dumps(info), **arrays)
    print(json.dumps(info))


# ------------------------------------------------------------------------------------------------
def b_config(snr):
    # EC initial stage only: identical initial BP (32 it, NMSA 0.75 flooding, plain H); unconverged frames get one
    # cheap single-leaf completion (R0, no retries) that we ignore.
    return best_config(snr, ec_explore_after_initial="never", ec_explore_rounds=0, ec_max_retries=0,
                       oracle_trace=False)


def cmd_collect_b(a):
    code, cfg = b_config(a.snr)
    out = Path(a.out or OUT / f"checkB_snr{a.snr:g}_s{a.seed}.npz")
    hist_d = np.zeros((2, 33, len(D_EDGES) - 1), np.int64)      # [wrong, iters, D/L_c bin]
    hist_m = np.zeros((2, 33, len(M_EDGES) - 1), np.int64)      # [wrong, iters, min|L_tx|/L_c bin]
    hist_n = np.zeros((2, 33, len(D_EDGES) - 1), np.int64)      # [wrong, iters, D_norm bin]
    wrong = {k: [] for k in ("gframe", "iters", "D", "Dn", "min_all", "min_tx", "llr", "cw", "dec")}
    tail = {k: [] for k in ("gframe", "iters", "D", "Dn", "min_tx", "llr", "cw")}
    samp = {k: [] for k in ("gframe", "iters", "D", "Dn", "min_tx")}
    tally = dict(frames=0, converged=0, wrong_converged=0, not_converged=0, tail_stored=0)
    t0, b = time.time(), a.batch_start
    rs = np.random.default_rng([a.seed, 99])
    while True:
        rng = np.random.default_rng([a.seed, int(a.snr * 1000), b])
        cw, llr, L_c = channel_frames(code, a.snr, a.batch, rng)
        dec, _, _, info = ccl.decode_batch(cfg, llr, num_threads=threads(a), L_c=L_c, return_info=True)
        conv = info["ec_initial_converged"] == 1
        gs, mal = info["ec_gate_stats"], info["ec_initial_min_abs_llr"]
        it = gs[:, 2].astype(int)
        D, Dn = gs[:, 0] / L_c, gs[:, 1]
        mtx = mal[:, 1] / L_c
        wr = conv & (dec != cw).any(1)
        tally["frames"] += a.batch
        tally["converged"] += int(conv.sum())
        tally["not_converged"] += int((~conv).sum())
        tally["wrong_converged"] += int(wr.sum())
        for lab, msk in ((0, conv & ~wr), (1, wr)):
            np.add.at(hist_d[lab], (it[msk], np.digitize(D[msk], D_EDGES) - 1), 1)
            np.add.at(hist_n[lab], (it[msk], np.digitize(Dn[msk], D_EDGES) - 1), 1)
            np.add.at(hist_m[lab], (it[msk], np.digitize(mtx[msk], M_EDGES) - 1), 1)
        gidx = np.arange(a.batch, dtype=np.int64) + b * a.batch
        w = np.flatnonzero(wr)
        for k, v in (("gframe", gidx[w]), ("iters", it[w]), ("D", D[w]), ("Dn", Dn[w]), ("min_all", mal[w, 0] / L_c),
                     ("min_tx", mtx[w]), ("llr", llr[w].astype(np.float32)), ("cw", cw[w]), ("dec", dec[w])):
            wrong[k].append(v)
        # tail of correct frames that a D gate on top of iters<=8 would add: iters<=8, D/L_c >= tail_d
        if tally["tail_stored"] < a.tail_max:
            tl = np.flatnonzero(conv & ~wr & (it <= 8) & (D >= a.tail_d))[: a.tail_max - tally["tail_stored"]]
            for k, v in (("gframe", gidx[tl]), ("iters", it[tl]), ("D", D[tl]), ("Dn", Dn[tl]), ("min_tx", mtx[tl]),
                         ("llr", llr[tl].astype(np.float32)), ("cw", cw[tl])):
                tail[k].append(v)
            tally["tail_stored"] += len(tl)
        s = np.flatnonzero(conv & ~wr & (rs.random(a.batch) < a.sample_rate))
        for k, v in (("gframe", gidx[s]), ("iters", it[s]), ("D", D[s]), ("Dn", Dn[s]), ("min_tx", mtx[s])):
            samp[k].append(v)
        b += 1
        el = time.time() - t0
        print(f"[B {a.snr:g} dB] batch {b}: frames={tally['frames']} conv={tally['converged']} "
              f"wrong_conv={tally['wrong_converged']} quick_wrong={sum(int((x <= 8).sum()) for x in wrong['iters'])} "
              f"tail={tally['tail_stored']} wall={el:.0f}s", flush=True)
        done = tally["frames"] >= a.max_frames or el >= a.max_wall
        if done or b % 20 == 0:
            cat = lambda d: {k: (np.concatenate(v) if v else np.zeros(0)) for k, v in d.items()}  # noqa: E731
            arrays = {f"wrong_{k}": v for k, v in cat(wrong).items()}
            arrays.update({f"tail_{k}": v for k, v in cat(tail).items()})
            arrays.update({f"samp_{k}": v for k, v in cat(samp).items()})
            info_j = dict(snr=a.snr, seed=a.seed, batch=a.batch, batch_start=a.batch_start, L_c=L_c,
                          wall=el, tail_d=a.tail_d, sample_rate=a.sample_rate, final=done, **tally)
            tmp = out.with_suffix(".tmp.npz")
            np.savez_compressed(tmp, info=json.dumps(info_j), hist_d=hist_d, hist_n=hist_n, hist_m=hist_m,
                                D_EDGES=D_EDGES, M_EDGES=M_EDGES, **arrays)
            os.replace(tmp, out)
        if done:
            print(json.dumps(info_j))
            return


# ------------------------------------------------------------------------------------------------
def cmd_replay_b(a):
    """Decode stored frames (wrong_* or tail_*) with best EC, ec_explore_after_initial=always."""
    z = np.load(a.inp)
    snr = json.loads(str(z["info"]))["snr"]
    llr = z[f"{a.which}_llr"].astype(np.float64)[: a.max_frames]
    cw = z[f"{a.which}_cw"][: a.max_frames]
    code, cfg = best_config(snr, ec_explore_after_initial=a.mode)
    L_c = json.loads(str(z["info"]))["L_c"]
    dec, conv, oc, info = ccl.decode_batch(cfg, llr, num_threads=threads(a), L_c=L_c, oracle_codewords=cw,
                                           return_info=True)
    ok = ~(dec != cw).any(1)
    res = dict(inp=str(a.inp), which=a.which, mode=a.mode, frames=len(llr), correct=int(ok.sum()),
               explored=int((info["ec_explored_after_initial"] == 1).sum()),
               outcomes={n: int(c) for n, c in zip(("SUCCESS", "ML_ERROR", "FOUND_NOT_SELECTED", "PRUNED", "SNF",
                                                    "CONS_DECIM_WRONG", "CONS_CONV_WRONG", "CONS_NOT_CONV",
                                                    "INITIAL_BP_WRONG", "EC_OTHER"),
                                                   np.bincount(oc[oc >= 0], minlength=10))},
               avg_effort=float(np.mean(info["effort"])))
    print(json.dumps(res))
    if a.out:
        np.savez_compressed(a.out, ok=ok, oc=oc, effort=info["effort"], info=json.dumps(res))


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    for name in ("equiv", "collectA", "collectB", "replayB"):
        p = sp.add_parser(name)
        p.add_argument("--snr", type=float, default=4.0)
        p.add_argument("--seed", type=int, default=1)
        p.add_argument("--num-threads", type=int, default=None)
        p.add_argument("--out", default=None)
        p.add_argument("--batch", type=int, default=50000)
        p.add_argument("--max-wall", type=float, default=3600)
        p.add_argument("--max-frames", type=int, default=10 ** 12)
    sp.choices["equiv"].add_argument("--frames", type=int, default=20000)
    sp.choices["equiv"].add_argument("--dump", type=int, default=0)
    sp.choices["collectA"].add_argument("--target-event-frames", type=int, default=3000)
    sp.choices["collectB"].add_argument("--tail-d", type=float, default=1e9)
    sp.choices["collectB"].add_argument("--tail-max", type=int, default=20000)
    sp.choices["collectB"].add_argument("--sample-rate", type=float, default=1e-3)
    sp.choices["collectB"].add_argument("--batch-start", type=int, default=0)
    sp.choices["replayB"].add_argument("--inp", required=True)
    sp.choices["replayB"].add_argument("--which", default="wrong")
    sp.choices["replayB"].add_argument("--mode", default="always")
    a = ap.parse_args()
    dict(equiv=cmd_equiv, collectA=cmd_collect_a, collectB=cmd_collect_b, replayB=cmd_replay_b)[a.cmd](a)


if __name__ == "__main__":
    main()
