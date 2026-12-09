import json,glob,sys
def est(f,cap=30):
    r=json.load(open(f)); o=r['oracle']; T=o['trials']
    rr=o['round_reached']; s=rr['success']; e=rr['error']
    n=max(len(s),len(e)); tot=[(s[i] if i<len(s) else 0)+(e[i] if i<len(e) else 0) for i in range(n)]
    nvn=r.get('n') or 0
    # rounds index i => round i+1; per-round cost 640 while splits possible, 320 once all n VNs clamped (depth >= n)
    saved=sum(tot[i]*(320 if (i+1)>nvn else 640) for i in range(cap,n))/T
    return r, r['average_beam_search_effort'], r['average_beam_search_effort']-saved
G=lambda p: glob.glob(p+'*/result.json')[0]
print('validation: beam_cap T1000 -> predicted T155 vs measured budget_cap T155')
for a,b in zip(['0031','0032','0033','0034','0035','0036','0037','0038','0039'],['0014','0015','0016','0017','0018','0023','0024','0025','0026']):
    r,e1,e2=est(G(f'RESULTS/beam_cap/{a}_')); m=json.load(open(G(f'RESULTS/budget_cap/{b}_')))['average_beam_search_effort']
    print(f"  {r['pcm'] if 'pcm' in r else a} {r['snr']}: T1000 {e1:.1f} pred {e2:.1f} meas {m:.1f} ({e2/m-1:+.1%})")
print('estimates at T155:')
for d in ['RESULTS/ccsds_S1/00[0-3]*','RESULTS/ccsds_S1/004*','RESULTS/ccsds_S1_followup/000*']:
    for f in sorted(glob.glob(d+'/result.json')):
        tag=f.split('/')[-2]
        if not any(x in tag for x in ['_A_','_C_','_G_']): continue
        r,e1,e2=est(f); print(f"  {tag[:42]:42s} {r['snr']} FE {r['errors']} T1000 {e1:.1f} -> T155 {e2:.1f} ({e2/e1-1:+.0%})")
