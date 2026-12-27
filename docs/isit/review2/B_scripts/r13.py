# literature gaps (128,64)
from lib import *
import pickle,csv
T=pickle.load(open("cc.pkl","rb")); rows=list(csv.DictReader(open(R+"../docs/isit/ec128/ccsds128_references.csv")))
for k in("nbp_d_10_4_4","bp_mbs","nn_mbs"): T[k]={float(r["ebn0_db"]):dict(fer=float(r[k])) for r in rows if r[k]}
from fractions import Fraction
for k in("nbp_d_10_4_4","bp_mbs","nn_mbs"): print(k,{s:(v["fer"],str(Fraction(v["fer"]).limit_denominator(10**7))) for s,v in T[k].items()})
sys.path.insert(0,R+"../docs/isit/figures"); import make_isit_figure_data as m
ml=m.ext_curve("ccsds_results.tikz",r"\$N=128\$, ML"); T["ml"]={x:dict(fer=y) for x,y in ml}; print("ML",ml)
for a in("plot256","bsd256"):
    for t in(1e-2,1e-3,1e-4):
        x=req(T[a],t)[0]; print(a,t,round(x,4),{k:(round(req(T[k],t)[0]-x,3) if req(T[k],t)[0] else None) for k in("nbp_d_10_4_4","bp_mbs","nn_mbs","ml","ec","bsd2048","bsd256rt","ret256")})
for s in sorted(T["ec"]): print(s,"EC/BSD2048 effort BP",round(T["ec"][s]["eff"]/T["bsd2048"][s]["eff"],2),"incl",round(T["ec"][s]["inc"]/T["bsd2048"][s]["inc"],2),"EC/BSD256",round(T["ec"][s]["eff"]/T["bsd256"][s]["eff"],2),"FER 2048/ec",round(T["bsd2048"][s]["fer"]/T["ec"][s]["fer"],2))
osd=J(R+"ccsds_S1/summary.json")["osd"]; print({k:(v["fe"],v["fer"]) for k,v in osd.items() if "CCSDS128|OSD-4" in k})
aed=m.ext_curve("5G_LDPC_132_66.tex",r"^AED-\$11\$"); print("AED-11",aed)
print([ (l,p[:3],len(p)) for l,p in m.parse_tikz(m.EXT/"5G_LDPC_132_66.tex")])
