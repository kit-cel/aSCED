from lib import *
for q in("isit_extension/raw/0007*","isit_extension/raw/0010*"):
    d=J(g(q+"/result.json")[0]); h=d["latency_dist"]["hist"]; print(q[-5:],"split fraction (latency > 5)",1-h["5"]/d["trials"],"T",d["max_iterations"])
from collections import Counter
for f in g("isit_zc6/raw/*ZC6_n78_B256*/result.json")+g("isit_zc6/raw/*ZC6_n78_B32*/result.json"):
    d=J(f); rr=d["oracle"].get("round_reached",{}).get("error"); n=d["errors"]
    print("n78 B",f.split("_B")[1][:4],d["snr"],"FE",n,"round_reached(error)",rr[:4] if rr else None,"FE with no split round (root miscorrections)",n-(rr[0] if rr else 0),round(1-(rr[0] if rr else n)/n,3),"root-conv rate",round(d["latency_dist"]["hist"].get("5",0)/d["trials"],4),"ML-type",d["oracle"]["outcome_counts"]["ML_ERROR"])
for s in("2","2.5","3","3.5","4"):
    for grp,k in(("isit_ec128/raw/main","bsd256"),("isit_ec128/raw/main","bsd256rt"),("isit_ec128/raw/main","ec"),("isit_ec128_bigB/raw/b2048","bsd2048")):
        ds=[J(f)["totals"][k] for f in g(f"{grp}/snr{s}/shard*.json")]; print(s,k,"no-codeword share",round(sum(d["no_cw"] for d in ds)/sum(d["fe"] for d in ds),3),"peak",max(d["peak_max"] for d in ds),"latency",max(d["latency_max"] for d in ds))
print("nmsa_sanity",json.dumps(J(R+"isit_zc6/nmsa_sanity.json"),default=str)[:1500])
