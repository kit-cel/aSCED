"""Top-W survival of the consistent path at the first prune of BSD-256 (W0 = 128 -> first stage with > 128
candidates, keep W = 64), offline from the existing unpruned 3.0 dB dumps (no simulation).
Scores as in Table I. Tie handling: (i) P_rank convention (ties 1/2), (ii) random tie-break expectation (as
prunescore_analyze.p_lost), (iii) bounds (all ties lose / all ties win), (iv) emulation of the decoder's
std::nth_element(idx 0..n-1, score[a] < score[b]) in dump row order (= paths order at prune_stage())."""
import json, subprocess, sys, time, zipfile
import numpy as np
R = '/home/pj9034/aSCED/.claude/worktrees/beam_search/RESULTS'
HERE = sys.argv[1]
SNRTAG = sys.argv[2] if len(sys.argv) > 2 else 'snr3'
W, F = 64, 128

def load_cols(path, want):
    zf = zipfile.ZipFile(path)
    meta = json.loads(str(np.load(path)['meta']))
    cols = meta['columns']; idx = [cols.index(c) for c in want]
    with zf.open('rows.npy') as f:
        ver = np.lib.format.read_magic(f)
        shape, fo, dt = (np.lib.format.read_array_header_1_0(f) if ver == (1, 0) else np.lib.format.read_array_header_2_0(f))
        nr, nc = shape; out = np.empty((nr, len(idx)), np.float32); r = 0
        while r < nr:
            k = min(1_000_000, nr - r)
            out[r:r + k] = np.frombuffer(f.read(k * nc * dt.itemsize), dtype=dt).reshape(k, nc)[:, idx]; r += k
    return {c: out[:, i] for i, c in enumerate(want)}, meta

t0 = time.time()
A, ma = load_cols(f'{R}/prune_scores/dump_fpw1024_{SNRTAG}.npz',
                  ['gframe', 'stage', 'n_cand', 'consistent', 'oracle_found', 'unsat', 'disc', 'pm_tot', 'pm_ch', 'bethe_msg'])
B, mb = load_cols(f'{R}/prune_qbeam/dump_fpw1024_{SNRTAG}.npz', ['gframe', 'stage', 'consistent', 'pm_ch', 'bethe_msg', 'qbeam'])
if mb['frames'] > ma['frames']:  # 4.0 dB qbeam dump was extended 6M -> 12M frames: same first 6M frames
    pre = B['gframe'] < ma['frames']; B = {k: v[pre] for k, v in B.items()}
    print('qbeam dump truncated to the first', ma['frames'], 'frames', flush=True)
for c in ('gframe', 'stage', 'consistent', 'pm_ch', 'bethe_msg'):
    assert np.array_equal(A[c], B[c]), c
print('loaded + aligned (qbeam dump row-identical on gframe/stage/consistent/pm_ch/bethe_msg)', time.time() - t0, flush=True)

fr = A['gframe'].astype(np.int64); st = A['stage'].astype(np.int64)
key = fr * 4096 + st
assert (np.diff(key) >= 0).all()
brk = np.flatnonzero(np.diff(key) != 0) + 1
start = np.concatenate([[0], brk]); end = np.concatenate([brk, [len(key)]]); size = end - start
gfr = fr[start]; ncand = A['n_cand'][start].astype(np.int64)
assert np.array_equal(ncand, size)
cons = A['consistent'] > 0.5
ncons = np.add.reduceat(cons.astype(np.int64), start)
ofound = A['oracle_found'][start] > 0.5
# first group per frame with n_cand > F
m = np.flatnonzero(ncand > F); f_ = gfr[m]
first = m[np.concatenate([[True], f_[1:] != f_[:-1]])]
faced = first[ncons[first] >= 1]
ev = faced[~ofound[faced]]
print(f'frames {ma["frames"]}, first-prune (n>{F}) frames {len(first)}, faced (cons present) {len(faced)}, '
      f'events (cons present, oracle not found) {len(ev)}, max n_cons {ncons[first].max()}', flush=True)
n_ev = size[ev]
listsize = dict(min=int(n_ev.min()), median=float(np.median(n_ev)), mean=float(n_ev.mean()), max=int(n_ev.max()),
                frac_256=float((n_ev == 256).mean()), hist={int(k): int(v) for k, v in zip(*np.unique(n_ev, return_counts=True))})
print('list sizes', {k: v for k, v in listsize.items() if k != 'hist'}, flush=True)

d = lambda c: A[c].astype(np.float64)
assert d('disc').max() < 1e6
SC = {'S2 (alpha 2, proposed)': d('bethe_msg') + 2 * d('pm_ch'), 'S1 (alpha 1)': d('bethe_msg') + d('pm_ch'),
      'S0 (Bethe only)': d('bethe_msg'), 'wt(s) [#unsat, tie D]': d('unsat') * 1e6 + d('disc'),
      'S_Ye (qbeam)': B['qbeam'].astype(np.float64), 'D(x) [channel LLR]': d('disc'), 'PM_post [SCL PM]': d('pm_tot')}

rows_ev = np.concatenate([np.arange(start[g], end[g]) for g in ev])
gid_ev = np.repeat(np.arange(len(ev)), size[ev])
st_ev = np.concatenate([[0], np.cumsum(size[ev])[:-1]])
cons_ev = cons[rows_ev]
cpos = np.array([np.flatnonzero(cons[start[g]:end[g]])[0] for g in ev])  # one consistent path per list (asserted below)
assert (ncons[ev] == 1).all()

def wilson(k, n, z=1.96):
    p = k / n; den = 1 + z * z / n; c = (p + z * z / (2 * n)) / den; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [float(c - h), float(c + h)]

out = dict(config=dict(dump='RESULTS/prune_scores/dump_fpw1024_snr3.npz (+ RESULTS/prune_qbeam/dump_fpw1024_snr3.npz for qbeam)',
                       snr=ma['snr'], frames=ma['frames'], F=F, W=W, events=int(len(ev)), faced=int(len(faced))), list_sizes=listsize, scores={})
rng = np.random.default_rng(7)
keep = {}
for name, s_all in SC.items():
    s = s_all[rows_ev]
    b = np.where(cons_ev, s, np.inf); best = np.minimum.reduceat(b, st_ev)[gid_ev]
    lower = np.add.reduceat((s < best).astype(np.int64), st_ev)
    ties = np.add.reduceat((s == best).astype(np.int64), st_ev) - 1
    n = size[ev]
    prank_ev = 1 - (lower + 0.5 * ties) / (n - 1)
    surv_rand = np.clip((W - lower) / (ties + 1.0), 0, 1)
    lo = (lower + ties + 1 <= W); hi = (lower < W)
    # nth_element emulation
    with open(f'{HERE}/in_'+SNRTAG+'.bin', 'wb') as fh:
        np.array([len(ev)], np.int64).tofile(fh)
        for i, g in enumerate(ev):
            np.array([size[g], cpos[i]], np.int64).tofile(fh); s_all[start[g]:end[g]].astype(np.float64).tofile(fh)
    subprocess.run([f'{HERE}/nth', f'{HERE}/in_'+SNRTAG+'.bin', f'{HERE}/out_'+SNRTAG+'.bin', str(W)], check=True)
    nth = np.fromfile(f'{HERE}/out_'+SNRTAG+'.bin', np.uint8).astype(bool)
    assert (nth >= lo).all() and (nth <= hi).all()
    curve = {w: float(np.clip((w - lower) / (ties + 1.0), 0, 1).mean()) for w in (8, 16, 32, 64, 128)}
    bs = np.array([prank_ev[rng.integers(0, len(ev), len(ev))].mean() for _ in range(2000)])
    k = int(nth.sum())
    out['scores'][name] = dict(
        P_rank=float(prank_ev.mean()), P_rank_pair_weighted=float(((n - 1) * prank_ev).sum() / (n - 1).sum()), P_rank_ci95=[float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
        surv64_nth=k / len(ev), surv64_nth_wilson95=wilson(k, len(ev)), lost64_nth=int(len(ev) - k),
        surv64_random_tie=float(surv_rand.mean()), surv64_ties_lose=float(lo.mean()), surv64_ties_win=float(hi.mean()),
        surv64_faced_nth=1 - (len(ev) - k) / len(faced),
        events_with_ties=int((ties > 0).sum()), events_tie_straddles_cut=int(((lower < W) & (lower + ties + 1 > W)).sum()),
        mean_tie_size=float(ties[ties > 0].mean()) if (ties > 0).any() else 0.0,
        median_rank=float(np.median(lower + 0.5 * ties)), survival_curve_random_tie=curve)
    keep[name] = nth
    if name.startswith('wt('):  # lexicographic: near-tie = same #unsat and |D - D_cons| small
        u = A['unsat'][rows_ev].astype(np.float64); dd = A['disc'][rows_ev].astype(np.float64)
        ub = np.minimum.reduceat(np.where(cons_ev, u * 1e6 + dd, np.inf), st_ev)[gid_ev]
        ucons = np.floor(ub / 1e6); dcons = ub - ucons * 1e6
        nearm = (u == ucons) & (np.abs(dd - dcons) <= 1e-4 * np.maximum(1.0, np.abs(dcons)))
    else:
        tol = 1e-4 * np.maximum(1.0, np.abs(best)); nearm = np.abs(s - best) <= tol
    near = np.add.reduceat((nearm & ~cons_ev).astype(np.int64), st_ev)
    out['scores'][name]['events_near_tie_1e-4'] = int((near > 0).sum())
    out['scores'][name]['events_near_tie_straddle'] = int(((near > 0) & (lower <= W) & (lower + near >= W)).sum())
    r = out['scores'][name]
    print(f"{name:26s} P_rank {r['P_rank']:.4f}  S64 nth {r['surv64_nth']:.4f} [{r['surv64_nth_wilson95'][0]:.3f},{r['surv64_nth_wilson95'][1]:.3f}]"
          f" rand {r['surv64_random_tie']:.4f} bounds [{r['surv64_ties_lose']:.4f},{r['surv64_ties_win']:.4f}] lost {r['lost64_nth']}"
          f" tie-events {r['events_with_ties']} straddle {r['events_tie_straddles_cut']} curve {curve}", flush=True)
# paired survival comparisons (exact McNemar on discordant events)
from math import comb
def mcnemar(b, c):
    nn = b + c; k = min(b, c)
    return float(min(1.0, 2 * sum(comb(nn, i) for i in range(k + 1)) / 2 ** nn)) if nn else 1.0
names = list(SC)
out['paired_survival'] = {}
for a_, b_ in [(names[0], names[1]), (names[0], names[2]), (names[1], names[2]), (names[3], names[4]), (names[2], names[3]), (names[4], names[5]), (names[5], names[6])]:
    x, y = keep[a_], keep[b_]
    bb, cc = int((x & ~y).sum()), int((~x & y).sum())
    out['paired_survival'][f'{a_} vs {b_}'] = dict(only_first_survives=bb, only_second_survives=cc, p_exact=mcnemar(bb, cc))
    print(f'paired {a_} vs {b_}: only first survives {bb}, only second {cc}, McNemar p {mcnemar(bb, cc):.3g}')
json.dump(out, open(f'{HERE}/surv_offline_{SNRTAG}.json', 'w'), indent=1)
print('done', time.time() - t0)
