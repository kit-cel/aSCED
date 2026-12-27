from lib import *
import pickle
from scipy.interpolate import PchipInterpolator,CubicSpline
from scipy.optimize import brentq
C=cached(); T=pickle.load(open("cc.pkl","rb"))
def rq(c,t,I):
    xs=np.array(sorted(c)); f=I(xs,np.log([c[x]["fer"] for x in xs])); x0,(a,b)=req(c,t); return brentq(lambda x:f(x)-math.log(t),a,b)
g8=gated(["isit_revision/gasced8/asced48_fp/snr*.json"])
for n,c in (("a48",C["a48"]),("a48 g8",g8),("ye",C["ye"]),("osd",C["osd"]),("a384",C["a384"])):
    for t in(1e-3,1e-4,1e-5): print(n,t,"linear",round(req(c,t)[0]-req(C["B256"],t)[0],3),"pchip",round(rq(c,t,PchipInterpolator)-rq(C["B256"],t,PchipInterpolator),3),"cubic",round(rq(c,t,CubicSpline)-rq(C["B256"],t,CubicSpline),3))
for n in("ec","bsd2048","bsd256rt"):
    for t in (1e-3,1e-4): print("ccsds",n,t,round(req(T[n],t)[0]-req(T["bsd256"],t)[0],3),"cubic",round(rq(T[n],t,CubicSpline)-rq(T["bsd256"],t,CubicSpline),3))
e=req(T["ec"],1e-3)[0];b=req(T["bsd2048"],1e-3)[0]; print("equal FER 1e-3: EC effort",interp(T["ec"],e,"eff"),"BSD2048",interp(T["bsd2048"],b,"eff"),"ratio",interp(T["ec"],e,"eff")/interp(T["bsd2048"],b,"eff"),"BSD256",interp(T["bsd256"],req(T["bsd256"],1e-3)[0],"eff"))
# headline effort ratio with g8, bootstrap; dense BSD runs
bd={s:beam_shards(f"isit_review1/eqfer/beam/raw/snr{s:g}/B256__shard*.json") for s in(2.73,2.78,2.83)}
rng=np.random.default_rng(3);o=[];gp=[]
def fitx(F,N,xs,e):
    p=np.polyfit(xs,np.log(F/N),1,w=np.sqrt(F)); x=(math.log(1e-3)-p[1])/p[0]; return x,math.exp(np.polyval(np.polyfit(xs,e,1),x))
xs=np.array(sorted(bd));F=np.array([bd[x]["fe"] for x in xs]);N=np.array([bd[x]["fr"] for x in xs]);ee=np.log([bd[x]["inc"] for x in xs])
for _ in range(3000):
    x,eb=fitx(rng.poisson(F),N,xs,ee); c={s:dict(fer=max(rng.poisson(v["fe"]),1)/v["fr"],inc=v["inc"]) for s,v in g8.items()}; y=req(c,1e-3)[0]; o.append(eb/interp(c,y,"inc")); gp.append(y-x)
x,eb=fitx(F,N,xs,ee); y=req(g8,1e-3)[0]; print("8-it gate: BSD",x,eb,"aSCED-48",y,interp(g8,y,"inc"),"gap",y-x,np.percentile(gp,[2.5,97.5]),"effort ratio BSD/aSCED",eb/interp(g8,y,"inc"),np.percentile(o,[2.5,97.5]))
print("worst case at 3.0/3.5 bracket: aSCED g8 effort is between",g8[3.5]["inc"],"and",g8[3.0]["inc"],"-> BSD/aSCED at least",eb/g8[3.0]["inc"])
for s in g8: print(s,"FER ratio aSCED48 g5/BSD",round(C["a48"][s]["fer"]/C["B256"][s]["fer"],2),"g8",round(g8[s]["fer"]/C["B256"][s]["fer"],2))
