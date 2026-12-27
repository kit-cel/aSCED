from lib import *
C=cached()
# upper bound on what a longer root could save BSD-256 at ~1e-3: total extra effort of all frames ending within 1 / 2 split rounds
for s in(2.78,2.83):
    p=beam_shards(f"isit_review1/eqfer/beam/raw/snr{s}/B256__shard*.json"); h=p["hI"]; k=np.arange(len(h)); n=p["n"]
    print(s,"mean",p["inc"],"frames 6..15",h[6:16].sum()/n,"their extra effort/frame",((k-5)*h)[6:16].sum()/n,"6..35",((k-5)*h)[6:36].sum()/n,"share of effort in top 5% frames",None)
    c=np.cumsum(h[::-1])/n; e=np.cumsum((k*h)[::-1])/n/p["inc"]; i=np.searchsorted(c,.05); print("   top 5% frames carry",round(e[i],3),"of effort")
# scoring-cost sensitivity at equal FER (dense runs)
bp,sc=189.4,9.5
for c in(1,2,5,10,17): print("score cost x",c,"reduction",round(1-(bp+sc*c)/352.2,3))
# Fig 1a T-budget: max round reached in reused runs
for q in("beam_fpw/*_H_bw64_acu_maxunsat_fpw*_esD5K5_snr3","prune_qbeam/*_H_bw64_fpw*_QB_snr3","prune_scores/*_H_bw64_fpw64_esD5K5_S1_snr3","prune_scores/*_H_bw64_fpw64_esD5K5_GA_snr3"):
    for f in g(q+"/result.json"):
        r=J(f)["oracle"]["round_reached"]; print(f.split("RESULTS/")[1].split("/")[1],"max split rounds",max(len(x) for x in r.values()),"(limit 30)")
x=C["B256"][3.0];a=dict(fe=420,fer=4.998e-4);print("Fig1a vs Fig1b S2 z",(a["fer"]-x["fer"])/math.hypot(a["fer"]/420**.5,x["fer"]/444**.5),"pooled",(420+444+432)/(840386+1e6+972274))
print("Table I exact",{k:round(v,4) for k,v in dict(M1_3=(17.26+.207)/(115.5+5.05)).items()})
