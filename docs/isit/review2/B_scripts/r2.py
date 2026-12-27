# abstract claim: dedicated dense runs around FER 1e-3
from lib import *
b={s:beam_shards(f"isit_review1/eqfer/beam/raw/snr{s:g}/B256__shard*.json") for s in (2.73,2.78,2.83)}
a=gated(["isit_review1/eqfer/asced48/snr*.json"])
for s,v in b.items(): print("B256",s,v["fe"],v["fr"],f"{v['fer']:.4e}",v["eff"],v["inc"],"sd",v["sd"],"se",v["sd"]/v["fr"]**.5)
for s,v in a.items(): print("a48",s,v["fe"],v["fr"],f"{v['fer']:.4e}",v["inc"],v["pg"],v["stop"])
def fit(c,t,key,rng=None,n=1):
    xs=np.array(sorted(c)); F=np.array([c[x]["fe"] for x in xs]); N=np.array([c[x]["fr"] for x in xs]); e=np.log([c[x][key] for x in xs])
    out=[]
    for _ in range(n):
        f=F if rng is None else rng.poisson(F)
        p=np.polyfit(xs,np.log(f/N),1,w=np.sqrt(F)); x0=(math.log(t)-p[1])/p[0]; q=np.polyfit(xs,e,1); out.append((x0,math.exp(np.polyval(q,x0))))
    return np.array(out)
B=fit(b,1e-3,"inc")[0];A=fit(a,1e-3,"inc")[0];BE=fit(b,1e-3,"eff")[0]
print("LS fit: B256 req",B,"a48 req",A,"gap",A[0]-B[0],"effort red incl",1-B[1]/A[1],"BP only",1-BE[1]/A[1])
r=np.random.default_rng(2);bb=fit(b,1e-3,"inc",r,4000);aa=fit(a,1e-3,"inc",r,4000)
print("CI gap",np.percentile(aa[:,0]-bb[:,0],[2.5,97.5]),"CI red",np.percentile(1-bb[:,1]/aa[:,1],[2.5,97.5]))
x,i=req(b,1e-3);y,j=req(a,1e-3);print("local interp",x,i,y,j,y-x,"red",1-interp(b,x,"inc")/interp(a,y,"inc"))
