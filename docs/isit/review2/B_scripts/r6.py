# batched aSCED-48 reference (mpg16, tc6) vs BSD-256
from lib import *
C=cached()
for lab,pat in (("mpg16_tc6","isit_baselines/gasced/asced48_mpg16_tc6/snr*.json"),("fp","isit_baselines/gasced/asced48_fp/snr*.json"),("it155_mpg16_tc6","isit_baselines/gasced_it155/asced48_mpg16_tc6/*.json"),("it155_fp","isit_baselines/gasced_it155/asced48_fp/*.json")):
    for gate in ("gate8","bpfail"):
        c={}
        for f in g(pat):
            d=J(f)
            if gate not in d: continue
            G=d[gate]; c[d["snr_db"]]=dict(fe=G["frame_errors"],fr=d["frames"],fer=G["frame_errors"]/d["frames"],inc=G["effort"],incc=G.get("effort_bp_corrected"),bp=d.get("bp"))
        if not c: continue
        print("##",lab,gate,list(c.values())[0]["bp"])
        for s,v in sorted(c.items()): print("  ",s,v["fe"],v["fr"],f"{v['fer']:.3e}",round(v["inc"],2),"| BSD-256",f"{C['B256'][s]['fer']:.3e}" if s in C["B256"] else "",round(C["B256"][s]["inc"],2) if s in C["B256"] else "")
        for t in(1e-3,1e-4,1e-5):
            y,_=req(c,t);x,_=req(C["B256"],t)
            if y: print("   @",t,"req",round(y,3),"gap",round(y-x,3),"effort",round(interp(c,y,"inc"),1),"BSD",round(interp(C["B256"],x,"inc"),1),"reduction",round(1-interp(C["B256"],x,"inc")/interp(c,y,"inc"),3))
for gt in (8,):
  for sch in("asced48_fp","asced384_fp"):
    c=gated([f"isit_revision/gasced{gt}/{sch}/snr*.json"]); print("gasced8 fixed",sch,{s:(v["fe"],f"{v['fer']:.3e}",round(v["inc"],1)) for s,v in c.items()})
