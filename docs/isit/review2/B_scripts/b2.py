from lib import *
for s in(3,4):
    r={}
    for a in("a1.9","a2"):
        z=np.load(R+f"isit_transfer/alpha_check/raw/snr{s}/{a}.npz"); d=J(R+f"isit_transfer/alpha_check/raw/snr{s}/{a}.json"); 
        r[a]=(d,z)
    print(s,{a:{k:d[k] for k in("frames","fe","effort_sum","scored_sum","effort","scored") if k in d} for a,(d,z) in r.items()}, r["a2"][1].files[:14])
from collections import Counter
# undetected share of BP-155 errors on 5G
for f in g("isit_baselines/bp155/5g*.json"): c=J(f)["caps"]["155"]; print(J(f)["snr"],"detected share",round(c["detected"]/c["fe"],3))
# Peak parallel latency, BSD-256 vs aSCED-48 bound
for s in(3.0,): d=J(g("isit_revision/beam/raw/snr3/B256__shard0.json")[0]); print("latency pct",d["percentiles"]["latency"],"aSCED-48 bound",5+32)
# extra rows in the aSCED-48 matrices: edges
