# CCSDS (128,64)
from lib import *
T={}
def sh(pat,key=None):
    out={}
    for d_ in sorted(set(re.search(r"/snr([\d.]+)/",f)[1] for f in g(pat))):
        ds=[J(f) for f in g(pat.replace("snr*","snr"+d_))]
        if key: ds2=[d["totals"][key] for d in ds]
        else: ds2=ds
        fe=sum(d["fe"] for d in ds2); fr=sum(d["frames"] for d in ds2); e=sum(d["effort"] for d in ds2); sc=sum(d.get("scored",0) or 0 for d in ds2)
        out[float(d_)]=dict(fe=fe,fr=fr,fer=fe/fr,eff=e/fr,inc=(e+sc)/fr)
    return out
T["ec"]=sh("isit_ec128/raw/main/snr*/shard*.json","ec")
d=J(g("isit_ec128/raw/main/snr3/shard0.json")[0]); print("keys main totals",list(d["totals"]), "fields",list(d["totals"]["ec"])); print({k:(v if not isinstance(v,(dict,list)) else type(v).__name__) for k,v in d.items()})
for k in d["totals"]:
    if k!="ec": T[k]=sh("isit_ec128/raw/main/snr*/shard*.json",k)
T["bsd2048"]=sh("isit_ec128_bigB/raw/b2048/snr*/shard*.json","bsd2048")
d=J(g("isit_ec128_bigB/raw/b2048/snr3/shard0.json")[0]); print("bigB totals",list(d["totals"]))
T["xfer256"]=sh("isit_transfer/curves/raw/CCSDS_128_64/snr*/B256_a2_s0.75_b5_T155__shard*.json")
T["ret256"]=sh("isit_transfer/curves/raw/CCSDS_128_64/snr*/B256_a1_s0.675_b5_T130__shard*.json")
bc={}
for f in g("budget_cap/*_CCSDS128_T155_bw64_fpw128_B0_esD5K5_S1_snr*/result.json")+g("isit_extension/raw/*_CCSDS128_A_S1_*/result.json")+g("isit_revision/ccsds/beam/*/result.json"):
    d=J(f); bc[d["snr"]]=dict(fe=d["errors"],fr=d["trials"],fer=d["errors"]/d["trials"],eff=d["average_beam_search_effort"],oc=d["oracle"].get("outcome_counts"),src=f.split("RESULTS/")[1][:60])
T["plot256"]=bc
import csv
rows=list(csv.DictReader(l for l in open(R+"../docs/isit/ec128/ccsds128_references.csv") if not l.startswith("#")))
print("ref csv",rows[:3],len(rows))
for k,c in T.items():
    print("##",k)
    for s in sorted(c): v=c[s]; print("  ",s,v["fe"],v["fr"],f"{v['fer']:.3e}",round(v.get("eff",0),2),round(v.get("inc",0),2),v.get("oc") or "",v.get("src",""))
import pickle; pickle.dump(T,open("cc.pkl","wb"))
names=list(T)
for t in(1e-2,1e-3,1e-4):
    print("req @",t,{k:(round(req(c,t)[0],4) if req(c,t)[0] else None) for k,c in T.items()})
