# Zc6 (180,60) and (78,60)
from lib import *
P={}
for f in g("isit_zc6/raw/*/result.json"):
    d=J(f); m=re.search(r"ZC6_n(\d+)_B(\d+)_bw(\d+)_fpw(\d+)",f); n,B=int(m[1]),int(m[2]); ps=d["oracle"].get("outcome_counts")
    P.setdefault((n,B),{})[d["snr"]]=dict(fe=d["errors"],fr=d["trials"],fer=d["errors"]/d["trials"],ml=(ps or {}).get("ML_ERROR"),oc=ps,W=(int(m[3]),int(m[4])),eff=d["average_beam_search_effort"],peak=d["oracle"].get("prune_stats",{}).get("peak_active_paths_max"),lc=d["oracle"].get("loss_cause_counts",{}).get("error"))
for k in sorted(P):
    if k[0]==276: continue
    x,i=req(P[k],1e-3); print(k,"req@1e-3",x,i,{s:(v["fe"],f"{v['fer']:.2e}",v["ml"],v["W"],v["peak"]) for s,v in sorted(P[k].items())})
c=P[(180,1024)]; ml={s:dict(fe=v["ml"],fr=v["fr"],fer=v["ml"]/v["fr"]) for s,v in c.items() if v["ml"]}
print("ML LB n180",{s:(v["fe"],f"{v['fer']:.2e}") for s,v in sorted(ml.items())},req(ml,1e-3)); print("oc",{s:v["oc"] for s,v in c.items()})
for k in ((78,256),(78,1024)): print(k,{s:(v["oc"],v["lc"]) for s,v in P[k].items()})
