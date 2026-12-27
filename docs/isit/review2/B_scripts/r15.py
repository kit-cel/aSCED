from lib import *
d=J(g("isit_ablation/raw/0023*/result.json")[0]); o=d["oracle"]
def s(v): return v if not isinstance(v,(list,dict)) else (str(v)[:260])
for k,v in o.items():
    if k!="prune_stats": print(k,s(v))
print({k:s(v) for k,v in o["prune_stats"].items()})
