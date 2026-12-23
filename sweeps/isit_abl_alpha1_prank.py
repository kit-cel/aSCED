# pylint: disable=invalid-name
"""Offline P_rank (= Table I "AUC" column) of S_alpha = bethe_msg + alpha pm_ch from the existing unpruned prune dump
(RESULTS/prune_scores/dump_fpw1024_snr3.npz, 600k frames, 3.0 dB; zero new simulation). Same definition as
sweeps/prunescore_analyze.py evaluate(): per event (first prune of a W0 = F decoder, consistent path present, oracle
codeword not yet found) 1 - (#candidates scored strictly lower than the best consistent one + 0.5 ties) / (n - 1),
averaged over events; + paired bootstrap (5000 resamples of events) of P_rank(alpha 2) - P_rank(alpha 1).
  .venv-isit/bin/python sweeps/isit_abl_alpha1_prank.py RESULTS/prune_scores/dump_fpw1024_snr3.npz <out.json>
(~5 min, 1 core). NOT `uv run`.
"""
import sys, json, time
import numpy as np
sys.path.insert(0, "/home/pj9034/aSCED/.claude/worktrees/beam_search/sweeps")
import prunescore_analyze as pa
t=time.time()
R, C, meta = pa.load(sys.argv[1])
print("rows", R.shape, time.time()-t, flush=True)
g = pa.Groups(R, C).compact()
print("groups", g.G, time.time()-t, flush=True)
out = {}
rng = np.random.default_rng(1)
alphas = [0, 0.5, 1, 1.5, 1.9, 2, 2.5, 3]
aucg = {}
for F in (64, 128):
    ev = np.flatnonzero(g.ev[F]); ev = ev[g.valid[ev]]
    for a in alphas:
        s = g.col("bethe_msg") + a * g.col("pm_ch")
        lower, ties = g.cons_rank(s)
        auc_g = 1.0 - (lower + 0.5 * ties) / np.maximum(g.size - 1, 1)
        aucg[(F, a)] = auc_g[ev]
        pl = pa.p_lost(lower[ev], ties[ev], 64)
        out[f"F{F}_a{a:g}"] = dict(events=int(len(ev)), auc=float(auc_g[ev].mean()), lost_bw64=float(pl.sum()))
    # paired bootstrap over events: auc(a=2) - auc(a=1)
    d = aucg[(F, 2)] - aucg[(F, 1)]
    bs = np.array([d[rng.integers(0, len(d), len(d))].mean() for _ in range(5000)])
    se1 = aucg[(F,1)].std(ddof=1)/np.sqrt(len(d)); se2 = aucg[(F,2)].std(ddof=1)/np.sqrt(len(d))
    out[f"F{F}_diff_a2_minus_a1"] = dict(mean=float(d.mean()), ci95=[float(np.percentile(bs,2.5)), float(np.percentile(bs,97.5))],
        se_a1=float(se1), se_a2=float(se2), frac_events_a2_better=float((d>0).mean()), frac_a1_better=float((d<0).mean()))
print(json.dumps(out, indent=1))
json.dump(out, open(sys.argv[2], "w"), indent=1)
