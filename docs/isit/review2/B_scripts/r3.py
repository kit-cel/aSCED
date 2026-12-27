from lib import *
C=cached()
for s,v in C["B256"].items(): print(s,{k:v[k] for k in("fe","inc","split","p99","p999","max","pk99","p99E") if k in v}, v.get("inc_npz"))
# crossing BSD-256 / aSCED-384
f=lambda x:math.log(interp(C["a384"],x,"fer")/interp(C["B256"],x,"fer"))
lo,hi=3.5,4.0
for _ in range(50):
    m=(lo+hi)/2; lo,hi=(m,hi) if f(m)>0 else (lo,m)
print("crossing at",lo,"FER",interp(C["B256"],lo,"fer"))
for n,t in [("a48",1e-3),("a48",1e-4),("a48",1e-5),("ye",1e-3),("ye",1e-4),("ye",1e-5),("osd",1e-3),("osd",1e-4),("osd",1e-5),("a384",1e-3),("a384",1e-4),("a384",1e-5)]:
    x,_=req(C["B256"],t);y,_=req(C[n],t);print(n,t,round(y-x,4),boot(C["B256"],C[n],t).round(3), "eff BSD",round(interp(C["B256"],x,"inc"),1),"other",round(interp(C[n],y,"inc"),1) if n!="osd" else "")
z=lambda a,b:(a["fer"]-b["fer"])/math.hypot(a["fer"]/a["fe"]**.5,b["fer"]/b["fe"]**.5)
for s in (3.0,3.5,4.0,4.5): print("z a384 vs B256",s,z(C["a384"][s],C["B256"][s]),"B64/B256",C["B64"][s]["fer"]/C["B256"][s]["fer"])
