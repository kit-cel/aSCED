# pylint: disable=invalid-name
"""beta / T replay for the transfer study (PHASE0_INSPECTION.md §4.3).

The esD5K5 stop rule and the budget T only decide WHEN the beam stops; every decision before the stop round is
independent of beta and T. One decode with the latest-stopping rule (beta = 0, i.e. accept only D = 0, the largest
T of interest) and the freeze / round dump (Beam_Search_config.freeze_dump_max_records > 0, decode_batch
return_info) therefore determines, per frame, the output and BP effort for EVERY beta >= 0 and every T' <= T:
  stop round S = min(first round with a freeze of D <= beta L_c, first-freeze round + K, first round with
                     >= tc distinct frozen words, T' / I, last round of the dump run);
  output = min-D frozen word among freezes in rounds <= S (ties: first frozen, as the lib) -> error iff it is not
           the transmitted word; no freeze by S -> no codeword (an error: the fallback output is a non-codeword);
  BP effort = cumulative effort at round S.
Frames without dump records stopped in round 1 (root BP converged): identical for every beta / T >= 5.
Scored candidates per round are NOT in the dump (Round_Event has no cumulative scored count) -> 'effort incl.
scoring' needs either direct runs or a 1-line lib addition (cum_scored in Round_Event); see PHASE0 §5.

  .venv-isit/bin/python sweeps/isit_transfer_replay.py --code CCSDS_128_64 --snr 3.0 --frames 1000
(validation: replayed vs direct decodes on identical frames). NOT `uv run`.
"""
import argparse
import json
import time

import numpy as np

import isit_transfer_common as itc

K_EXTRA, TC_DISTINCT, ITERS = 5, 64, 5


def dump_run(code, snr, p, cw, llr, L_c, num_threads=1):
    _, cfg = itc.config_from_row(itc.make_row(code, snr, dict(p, beta=0.0), seed=1))
    cfg.freeze_dump_max_records = 1 << 40
    dec, conv, outcome, info = itc.ccl.decode_batch(cfg, llr, num_threads=num_threads, L_c=L_c, oracle_codewords=cw,
                                                    return_info=True)
    assert info["freeze_events"]["dropped_frames"] == 0
    return dict(ok=np.all(dec == cw, axis=1), effort=np.asarray(info["effort"]),
                fe={k: np.asarray(v) for k, v in info["freeze_events"].items() if k not in ("frames", "dropped_frames")},
                re={k: np.asarray(v) for k, v in info["round_events"].items()})


def replay(run, n_frames, beta_lc, T):
    fe, re = run["fe"], run["re"]
    ok = run["ok"].copy()
    eff = run["effort"].astype(np.int64).copy()
    rT = T // ITERS
    fe_by = np.split(np.arange(len(fe["frame"])), np.flatnonzero(np.diff(fe["frame"])) + 1) if len(fe["frame"]) else []
    re_by = np.split(np.arange(len(re["frame"])), np.flatnonzero(np.diff(re["frame"])) + 1) if len(re["frame"]) else []
    fe_map = {int(fe["frame"][ix[0]]): ix for ix in fe_by}
    for ix in re_by:
        f = int(re["frame"][ix[0]])
        rounds, cum = re["round"][ix], re["cum_effort"][ix]
        S = int(rounds.max())
        fx = fe_map.get(f, np.zeros(0, dtype=int))
        fr, fd = fe["round"][fx], fe["disc"][fx]
        if len(fx):
            S = min(S, int(fr.min()) + K_EXTRA)
            acc = fr[fd <= beta_lc]
            if len(acc):
                S = min(S, int(acc.min()))
        nd = re["num_distinct"][ix]
        hit = rounds[nd >= TC_DISTINCT]
        if len(hit):
            S = min(S, int(hit.min()))
        S = min(S, rT)
        eff[f] = int(cum[rounds == S][0])
        sel = fr <= S
        if sel.any():
            j = np.flatnonzero(sel)[np.argmin(fd[sel])]  # first minimum in freeze order
            ok[f] = bool(fe["to_oracle"][fx][j])
        else:
            ok[f] = False
    return ok, eff


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", default="CCSDS_128_64")
    ap.add_argument("--snr", type=float, default=3.0)
    ap.add_argument("--frames", type=int, default=1000)
    ap.add_argument("--betas", default="0,1,2,3,5,8")
    ap.add_argument("--Ts", default="155,105,55")
    a = ap.parse_args()
    code = itc.build_code(a.code)
    G = itc.generator(code)
    cw, llr, L_c = itc.frames(code, G, a.snr, "repro", 1, a.frames)
    t0 = time.time()
    run = dump_run(code, a.snr, itc.TRANSFER, cw, llr, L_c)
    t_dump = time.time() - t0
    res = []
    for T in map(int, a.Ts.split(",")):
        for beta in map(float, a.betas.split(",")):
            ok_r, eff_r = replay(run, a.frames, beta * L_c, T)
            _, cfg = itc.config_from_row(itc.make_row(code, a.snr, dict(itc.TRANSFER, beta=beta, T=T), seed=1))
            t1 = time.time()
            d = itc.decode(cfg, cw, llr, L_c)
            res.append(dict(T=T, beta=beta, fe_direct=int((~d["ok"]).sum()), fe_replay=int((~ok_r).sum()),
                            ok_equal=bool(np.array_equal(ok_r, d["ok"])),
                            effort_equal=bool(np.array_equal(eff_r, d["effort"])),
                            effort_direct=float(d["effort"].mean()), sec_direct=time.time() - t1))
            print(json.dumps(res[-1]), flush=True)
    print(json.dumps(dict(code=a.code, snr=a.snr, frames=a.frames, dump_seconds=t_dump,
                          all_equal=all(r["ok_equal"] and r["effort_equal"] for r in res))))


if __name__ == "__main__":
    main()
