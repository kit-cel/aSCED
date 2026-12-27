# Table I, Fig 1(a),(b)
from lib import *
rows=ext  # noqa
A={}
for f in g("isit_ablation/raw/*/result.json")+g("isit_abl_alpha1_tableI/raw/*/result.json"):
    d=J(f); ps=d["oracle"]["prune_stats"]; t=lambda x:x["error"]+x["success"]
    sc=(t(ps["scored_candidates_post_sum"])+t(ps.get("scored_candidates_pre_sum",{"error":0,"success":0})))/d["trials"] if "scored_candidates_post_sum" in ps else 0
    A[(d["variant"],d["snr"])]=dict(fe=d["errors"],fr=d["trials"],fer=d["errors"]/d["trials"],eff=d["average_beam_search_effort"],sc=sc,seed=d["seed"],T=d["max_iterations"],oc=d["oracle"].get("outcome_counts"),lc=d["oracle"]["loss_cause_counts"]["error"],f1=ps.get("prune_loss_first_stage"),score=d["prune_score"],sp=d["split_policy"],mask=d["mask"],vn=d.get("split_counts_by_vn_type"),tgt=d["target_errors"],maxtx=d["max_transmissions"],file=f)
for (v,s),r in sorted(A.items()):
    h=A[("v00_headline",s)]
    rt=r["fer"]/h["fer"]; ci=rt*math.exp(1.96*math.sqrt(1/r["fe"]+1/h["fe"])),rt*math.exp(-1.96*math.sqrt(1/r["fe"]+1/h["fe"]))
    usc=r["score"] in("linear","bethe_msg") 
    e=r["eff"]+(r["sc"] if usc else 0); eh=h["eff"]+h["sc"]
    vn=r["vn"]; 
    print(f"{v:26s} {s} FE {r['fe']}/{r['fr']} seed {r['seed']} FER {r['fer']:.3e} ratio {rt:.3f} [{ci[1]:.2f},{ci[0]:.2f}] effBP {r['eff']:.4g} sc {r['sc']:.3g} effratio(incl if Bethe) {e/eh:.3f} BPonly {r['eff']/h['eff']:.3f} allscored {(r['eff']+r['sc'])/eh:.3f} {r['score']} stateshare {vn[1]/sum(vn) if vn else None}")
print()
for (v,s),r in sorted(A.items()):
    if s==3.0 and any(k in v for k in("v00","v04","v05","v06","v07","v08","v11","v13")):
        o=r["oc"]; print(v,r["fe"],o,"lossprune",r["lc"],"first",r["f1"], {k:round(x/r["fe"]*r["fer"]*1e4,2) for k,x in o.items()})
