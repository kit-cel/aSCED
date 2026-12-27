# BP error probability given convergence at 4 dB, all independent sources; Fig 1a curves
from lib import *
from scipy.stats import chi2
def ci(k): return (chi2.ppf(.025,2*k)/2 if k else 0, chi2.ppf(.975,2*k+2)/2)
src={5:[],32:[],1000:[],155:[]}
d=[J(f) for f in g("isit_revision/beam/raw/snr4/B256__shard*.json")]; src[5].append(("beam B256",sum(x["wrong_root"] for x in d),sum(x["frames"]-x["split"] for x in d)))
for p in("gasced5/asced48_fp","gasced5/asced384_fp","gasced5/asced384_fp_pilot"):
    for f in g(f"isit_revision/{p}/snr4.0*.json"): d=J(f); src[5].append((p,d["bp_conv_wrong"],d["bp_conv"]))
for f in g("isit_revision/root5/*seed*.json")[:1]: print("root5 available only at 5 dB:",J(f)["snr"])
for f in g("bp_detected/5g_bg2_z11_snr4.00.json")+g("isit_baselines/bp155/5g_bg2_z11_snr4.00.json"):
    d=J(f)
    for k,c in d["caps"].items(): fr=c.get("frames",d["frames"]); src[int(k)].append((f.split("RESULTS/")[1],c["undetected"],fr-c["detected"]))
for p in("asced48_fp","asced48_mpg16_tc6"):
    for f in g(f"isit_baselines/gasced/{p}/snr4.0.json"): d=J(f); src[32].append((p,d["bp_conv_wrong"],d["frames"]-d["bp_not_converged"]))
for f in g("isit_baselines/gasced384/asced384_fp/snr4.0.json"): d=J(f); src[32].append(("a384",d["bp_conv_wrong"],d["frames"]-d["bp_not_converged"]))
for k,l in src.items():
    n=sum(x[1] for x in l); N=sum(x[2] for x in l); a,b=ci(n); print(k,l,"pooled",n,N,f"{n/N:.2e} CI [{a/N:.1e},{b/N:.1e}]")
def pt(pat):
    f=g(pat); assert len(f)==1,(pat,f); d=J(f[0]+"/result.json"); return (d["errors"],d["trials"],d["errors"]/d["trials"],d.get("max_iterations"),d.get("seed"),d["latency_dist"]["max"] if "latency_dist" in d else None,d["average_beam_search_effort"])
F={"wt":{2*w:pt(f"beam_fpw/*_H_bw64_acu_maxunsat_fpw{w}_esD5K5_snr3") for w in(64,128,256,512,1024)},"SYe":{2*w:pt(f"prune_qbeam/*_H_bw64_fpw{w}_esD5K5_QB_snr3") for w in(64,128,1024)},"S2_128":{128:pt("prune_scores/*_H_bw64_fpw64_esD5K5_S1_snr3"),256:pt("prune_scores/*_H_bw64_fpw128_esD5K5_S1_snr3")},"genie":{128:pt("prune_scores/*_H_bw64_fpw64_esD5K5_GA_snr3")}}
for k,v in F.items():
    for b,x in v.items(): print(k,b,"FE %d/%d FER %.3e T %s seed %s latmax %s eff %.1f"%x)
C=cached(); b32=beam_shards("isit_revision/beam/raw/snr3/B32__shard*.json"); print("S2 B32",b32["fe"],b32["fer"],"B64",C["B64"][3.0]["fer"],"B256",C["B256"][3.0]["fer"])
