# state-VN-only frame errors, BP undetected rates, OSD
from lib import *
for s in(3,3.5,4,4.5):
    for v in("B256","B64"):
        t=a=c=0
        for f in g(f"isit_revision/beam/raw/snr{s:g}/{v}__shard*.npz"):
            z=np.load(f);d=z["e_cw"]!=z["e_dec"];a+=len(d);t+=int(d[:,22:].any(1).sum())
        print(v,s,"FE all-positions",a,"FE transmitted only",t)
for f in g("bp_detected/5g_bg2_z11*.json")+g("bp_detected/ccsds_128*.json")+g("isit_baselines/bp155/ccsds_128*.json")+g("isit_baselines/bp155/5g*.json"):
    d=J(f); print(f.split("RESULTS/")[1],"frames",d["frames"],{k:dict(fr=c["frames"],fe=c["fe"],und=c["undetected"],p_given_conv=c["undetected"]/(c["frames"]-c["not_converged"]) if "not_converged" in c else None) for k,c in d["caps"].items()})
