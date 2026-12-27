# paired comparisons (raw npz, common frames) + aSCED/BSD tails at equal FER 1e-3
from lib import *
def errs(s,v):
    o=set()
    for f in g(f"isit_revision/beam/raw/snr{s:g}/{v}__shard*.npz"): o|=set(np.load(f)["e_gid"].tolist())
    fr=sum(J(f)["frames"] for f in g(f"isit_revision/beam/raw/snr{s:g}/{v}__shard*.json")); return o,fr
for s,v in((4,"v02_nostate"),(3,"B64"),(3,"v10_tc8")):
    a,fa=errs(s,v);b,fb=errs(s,"B256"); d=J(g(f"isit_revision/beam/raw/snr{s:g}/{v}__shard0.json")[0]); h=J(g(f"isit_revision/beam/raw/snr{s:g}/B256__shard0.json")[0])
    print(s,v,"batches",d["batches"],h["batches"],"same llr hash",d["llr_sha1_of_batch_sha1s"]==h["llr_sha1_of_batch_sha1s"],"frames",fa,fb,"FE",len(a),len(b),"only A",len(a-b),"only B256",len(b-a))
import pickle
for s in(2.78,2.83):
    p=beam_shards(f"isit_review1/eqfer/beam/raw/snr{s}/B256__shard*.json"); print("BSD-256",s,{k:p[k] for k in("fer","inc","p99","p999","max","pk99")}, "median",int(np.searchsorted(np.cumsum(p["hI"]),p["n"]/2)), "share of frames above 1541 (aSCED-48 bound)",p["hI"][1542:].sum()/p["n"])
for f in g("isit_review1/eqfer/asced48/*.json"): d=J(f); print("aSCED-48 g5",d["snr_db"],d["fer"],d["mean_effort"],d["total_effort_pct"])
for f in g("isit_revision/gasced8/asced48_fp/snr3.[05]*.json"): d=J(f); print("aSCED-48 g8",d["snr_db"],d["fer"],d["mean_effort"],d["total_effort_pct"])
