"""First-prune top-64 survival of the consistent path from the Table I runs' own oracle counters (actual decoder,
same noise as the FER cells), and the Fig. 1(b) first-prune bar decomposition first = 1e4 * p_reach * (1 - S64) * q.
Run from the beam_search worktree root: python3 <this file> <out.json>"""
import glob, json, math, re, sys
def wilson(k, n, z=1.96):
    p = k / n; den = 1 + z * z / n; c = (p + z * z / (2 * n)) / den; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return c - h, c + h
fig = {}
for line in open('docs/isit/figures/data/fig1b_decomp.dat'):
    if line.startswith('#') or line.startswith('idx'):
        continue
    m = re.match(r'(\d+) \{(.*?)\} (.*)', line.strip()); f = m.group(3).split()
    fig[m.group(2)] = dict(fer=float(f[0]), first=float(f[2]), n_first=float(f[6]))
lab2fig = {'S2': 'S1', 'S0': 'Bethe', 'wt(s)': '\\#unsat', 'S_Ye': 'qbeam', 'D': 'LLR', 'PM_post': 'SCL PM', 'genie': 'genie'}
rows = [('v00_headline', 'S2'), ('v13_alpha1', 'S1'), ('v08_score_bethe_msg', 'S0'), ('v04_score_unsat', 'wt(s)'),
        ('v05_score_qbeam', 'S_Ye'), ('v06_score_channel_llr', 'D'), ('v07_score_pm_tot', 'PM_post'), ('v11_genie', 'genie')]
out = {}
for snr in ('3', '4'):
    for v, lab in rows:
        g = glob.glob(f'RESULTS/isit_ablation/raw/*_{v}_*_snr{snr}/result.json') + glob.glob(f'RESULTS/isit_abl_alpha1_tableI/raw/*_{v}_*_snr{snr}/result.json')
        o = json.load(open(g[0]))['oracle']; ps = o['prune_stats']
        faced = sum(ps['first_prune_cons_faced'].values()); lost = sum(ps['prune_loss_first_stage'].values())
        T = o['trials']; s = 1 - lost / faced; lo, hi = wilson(faced - lost, faced)
        r = dict(src=g[0], trials=T, faced=faced, lost_first=lost, lost_first_err=ps['prune_loss_first_stage']['error'],
                 surv64=s, ci=[lo, hi], faced_per_frame=faced / T)
        if snr == '3' and lab in lab2fig:
            fb = fig[lab2fig[lab]]
            r.update(fig1b_first_x1e4=fb['first'], fig1b_n_first=fb['n_first'])
            if lost:
                q = fb['n_first'] / lost; r['q'] = q; r['product_x1e4'] = 1e4 * (faced / T) * (lost / faced) * q
        out[f'{lab}@{snr}'] = r
        print(snr, lab, faced, lost, round(s, 4), [round(lo, 3), round(hi, 3)], r.get('product_x1e4'), r.get('fig1b_first_x1e4'))
json.dump(out, open(sys.argv[1], 'w'), indent=1)
