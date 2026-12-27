# gate-length sensitivity of the headline effort claim (fixed counter, job 617765 raw files)
from lib import *
C=cached(); X=C["B256"]
for sch in ("asced48_fp","asced384_fp"):
    c=gated([f"isit_revision/gasced8/{sch}/snr*.json"]); d5=C["a48"] if "48" in sch else C["a384"]
    f=g(f"isit_revision/gasced8/{sch}/snr*.json")[0]; d=J(f); print(sch,"gate",d["gate_it"],d["decoder"],"| lib",d["lib_commit"][:7],"seeds",sorted({J(q)["seed"] for q in g(f"isit_revision/gasced8/{sch}/snr*.json")}))
    for s in c:
        v,w=c[s],d5[s]; z=(v["fer"]-w["fer"])/math.hypot(v["fer"]/v["fe"]**.5,w["fer"]/w["fe"]**.5)
        print("  ",s,"FE",v["fe"],f"FER g8 {v['fer']:.3e} g5 {w['fer']:.3e} z {z:+.2f}  effort g8 {v['inc']:.1f} g5 {w['inc']:.1f} | BSD-256 {X[s]['inc']:.1f}  aSCED(g8)/BSD {v['inc']/X[s]['inc']:.2f}  invoked {v['pg']:.4f} wrong-gate? ")
    for t in (1e-3,1e-4,1e-5):
        y,_=req(c,t);x,_=req(X,t); y5,_=req(d5,t)
        print("   @%g: gap g8 %.3f (g5 %.3f) CI %s; effort aSCED g8 %.1f, g5 %.1f, BSD %.1f -> BSD/aSCED(g8) %.2f, BSD/aSCED(g5) %.2f"%(t,y-x,y5-x,boot(X,c,t).round(3),interp(c,y,"inc"),interp(d5,y5,"inc"),interp(X,x,"inc"),interp(X,x,"inc")/interp(c,y,"inc"),interp(X,x,"inc")/interp(d5,y5,"inc")))
# what fraction of BP frames converges at it 6-8 -> why the 5-it gate is expensive
for f in g("isit_revision/gasced8/asced48_fp/snr3.5*.json")[:1]:
    d=J(f);h=d["hist"]["bp_iters"];print("BP iter hist g8 3.5 dB",h,"frames",d["frames"],"effort given gate",d["mean_ens_effort_given_gate"])
# beam with 5-it root: effort share of frames solved in rounds 1 (converge soon after)
