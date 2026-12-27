# literature gap uncertainty: BSD-256 FE known; external FE per point from exact fractions / database note (50)
from lib import *
import pickle
T=pickle.load(open("cc.pkl","rb")); x=T["plot256"]
bp={2.5:(50,5017),3.0:(100,54195),3.5:(100,425313)}; nn={2.5:(97,12512),3.0:(125,100704),3.5:(125,930208)}
ml={2.0:.008773,2.5:.001168,3.0:.0001321}
mk=lambda d:{s:dict(fe=a,fr=b,fer=a/b) for s,(a,b) in d.items()}
c={"bp_mbs":mk(bp),"nn_mbs":mk(nn),"ml":{s:dict(fe=50,fr=50/f,fer=f) for s,f in ml.items()}}
for k,v in c.items(): print(k,"gap",round(req(v,1e-3)[0]-req(x,1e-3)[0],3),"CI",boot(x,v,1e-3).round(3))
for k in("ec","bsd2048","bsd256rt"): print(k,"unpaired CI vs bsd256",round(req(T[k],1e-3)[0]-req(T["bsd256"],1e-3)[0],3),boot(T["bsd256"],T[k],1e-3).round(3))
Z={}
for n,B in((180,32),(180,1024),(78,32),(78,256),(78,1024)):
    Z[(n,B)]={J(f)["snr"]:dict(fe=J(f)["errors"],fr=J(f)["trials"],fer=J(f)["errors"]/J(f)["trials"],ml=J(f)["oracle"]["outcome_counts"]["ML_ERROR"]) for f in g(f"isit_zc6/raw/*ZC6_n{n}_B{B}_*/result.json")}
def rs(c,k="fe",t=1e-3,n=3000):
    rng=np.random.default_rng(5); return np.percentile([z for z in (req({s:dict(fer=max(1,rng.poisson(v[k]))/v["fr"]) for s,v in c.items()},t)[0] for _ in range(n)) if z],[2.5,97.5]).round(3)
print("n180 B32",rs(Z[(180,32)]),"B1024",rs(Z[(180,1024)]),"MLLB",rs(Z[(180,1024)],"ml"),"n78 B32",rs(Z[(78,32)]),"B1024",rs(Z[(78,1024)]))
