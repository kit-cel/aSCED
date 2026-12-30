"""Which candidate lists entered the alpha fit (prunescore_analyze.py --pooled, clogit_2 full-data fit)?
= every VALID group (>= 1 consistent candidate, oracle codeword not yet found) of every dump, all stages with
n_cand > min_cand = 16 (unpruned dumps: every stage up to and incl. the first prune at fpw 1024;
all-stages dump: every stage of a real bw64 fpw64 run up to its first prune + every later prune)."""
import json, zipfile, sys
import numpy as np
R = '/home/pj9034/aSCED/.claude/worktrees/beam_search/RESULTS/prune_scores'
def load_cols(path, want):
    zf = zipfile.ZipFile(path); meta = json.loads(str(np.load(path)['meta'])); cols = meta['columns']; idx = [cols.index(c) for c in want]
    with zf.open('rows.npy') as f:
        ver = np.lib.format.read_magic(f)
        shape, fo, dt = (np.lib.format.read_array_header_1_0(f) if ver == (1, 0) else np.lib.format.read_array_header_2_0(f))
        nr, nc = shape; out = np.empty((nr, len(idx)), np.float32); r = 0
        while r < nr:
            k = min(1_000_000, nr - r); out[r:r + k] = np.frombuffer(f.read(k * nc * dt.itemsize), dtype=dt).reshape(k, nc)[:, idx]; r += k
    return {c: out[:, i] for i, c in enumerate(want)}, meta
res = {}
for nm in ('dump_fpw1024_snr3', 'dump_fpw1024_snr3.5', 'dump_fpw1024_snr4', 'dump_bw64_fpw64_all_snr3'):
    A, meta = load_cols(f'{R}/{nm}.npz', ['gframe', 'stage', 'n_cand', 'consistent', 'oracle_found', 'prunes', 'first_prune'])
    key = A['gframe'].astype(np.int64) * 4096 + A['stage'].astype(np.int64)
    brk = np.flatnonzero(np.diff(key) != 0) + 1; start = np.concatenate([[0], brk])
    size = np.diff(np.concatenate([start, [len(key)]]))
    ncons = np.add.reduceat((A['consistent'] > .5).astype(np.int64), start)
    valid = (ncons >= 1) & ~(A['oracle_found'][start] > .5)
    pr = A['prunes'][start] > .5; fp = A['first_prune'][start] > .5
    n = size[valid]
    bins = [17, 33, 65, 129, 257, 513, 1025, 2049, 4097]
    h = np.histogram(n, bins=bins)[0]
    res[nm] = dict(snr=meta['snr'], frames=meta['frames'], fpw=meta['fpw'], all_stages=meta['all_stages'],
                   row_score_policy=meta['row'].get('score_policy'), valid_lists=int(valid.sum()), valid_rows=int(n.sum()),
                   valid_frames=int(len(np.unique(A['gframe'][start][valid]))),
                   lists_by_size={f'{bins[i]}-{bins[i+1]-1}': int(h[i]) for i in range(len(h))},
                   valid_prune_stages=int((valid & pr).sum()), valid_first_prunes=int((valid & fp).sum()),
                   valid_nonprune_stages=int((valid & ~pr).sum()))
    print(nm, res[nm], flush=True)
tot = sum(r['valid_lists'] for r in res.values())
print('total valid lists in the alpha fit:', tot)
json.dump(res, open('/home/pj9034/isit_review2/prank/calib_lists.json', 'w'), indent=1)
