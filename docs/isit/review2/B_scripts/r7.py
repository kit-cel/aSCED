# BP error prob given convergence, 4 dB; detected errors; undetected share
from lib import *
for f in g("bp_detected/5g_bg2_z11*.json")+g("bp_detected/ccsds_128*.json")+g("isit_baselines/bp155/ccsds_128*.json")+g("isit_revision/ccsds/nmsa155/*.json")+g("isit_baselines/bp155/5g*.json"):
    d=J(f)
    print(f.split("RESULTS/")[1],{k:(c.get("frames",d.get("frames")),"fe",c["fe"],"det",c["detected"],"und",c["undetected"],"und/conv",f"{c['undetected']/(c.get('frames',d['frames'])-c['detected']):.2e}") for k,c in d["caps"].items()})
for p in ("isit_revision/gasced5/asced48_fp","isit_revision/gasced5/asced384_fp","isit_revision/gasced5/asced384_fp_pilot","isit_review1/eqfer/asced48"):
    for f in g(p+"/*.json"):
        d=J(f); print(p,d["snr_db"],"conv",d["bp_conv"],"wrong",d["bp_conv_wrong"])
for s in (3,3.5,4,4.5):
    w=n=0
    seen=[J(f) for f in g(f"isit_revision/beam/raw/snr{s:g}/B256__shard*.json")]
    print("beam root wrong",s,sum(d["wrong_root"] for d in seen),"of converged",sum(d["frames"]-d["split"] for d in seen))
p=J(R+"isit_revision/root5/pooled.json"); print("root5 pooled",json.dumps(p,default=str)[:1500])
