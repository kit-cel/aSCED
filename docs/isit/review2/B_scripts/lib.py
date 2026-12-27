import json,glob,math,re,sys
import numpy as np
R="/home/pj9034/aSCED/.claude/worktrees/beam_search/RESULTS/"
J=lambda p:json.load(open(p))
def g(p): return sorted(glob.glob(R+p))
def beam_shards(pat):
    """pool raw npz+json; recompute effort histograms from per-frame npz"""
    fe=fr=0; E=[];EI=[];PK=[];w=[]; ns=np.zeros(6,np.int64); js=dict(fe=0,eff=0,sc=0,split=0)
    for f in g(pat):
        d=J(f); z=np.load(f.replace(".json",".npz"))
        fr+=d["frames"]; js["fe"]+=d["fe"]; js["eff"]+=d["effort_sum"]; js["sc"]+=d["scored_sum"]; js["split"]+=d["split"]
        # frame errors counted from decisions themselves
        fe+=int((z["e_cw"]!=z["e_dec"]).any(axis=1).sum())
        E.append(z["r_effort"].astype(np.int64)); EI.append(z["r_effort"].astype(np.int64)+z["r_scored"]); PK.append(z["r_peak"].astype(int))
        ns+=z["ns_hist"].sum(0)
    if fr==0: return None
    E=np.concatenate(E);EI=np.concatenate(EI);PK=np.concatenate(PK)
    def H(rec,nsh):
        h=np.bincount(rec); k=max(len(h),len(nsh)); o=np.zeros(k,np.int64); o[:len(h)]+=h; o[:len(nsh)]+=nsh; return o
    hI,hE,hP=H(EI,ns),H(E,ns),H(PK,np.array([0,int(ns.sum())]))
    n=int(hI.sum())
    def q(h,p): return int(np.searchsorted(np.cumsum(h),math.ceil(p*n-1e-9)))
    m=lambda h:float((np.arange(len(h))*h).sum()/n)
    m2=lambda h:float((np.arange(len(h),dtype=float)**2*h).sum()/n)
    return dict(fe=fe,fr=fr,fer=fe/fr,n=n,eff=js["eff"]/fr,inc=(js["eff"]+js["sc"])/fr,inc_npz=m(hI),sd=math.sqrt(m2(hI)-m(hI)**2),split=js["split"]/fr,p99=q(hI,.99),p999=q(hI,.999),max=len(hI)-1,pk99=q(hP,.99),pkmax=len(hP)-1,js=js,p99E=q(hE,.99),hI=hI)
def ext(pat):
    out={}
    for f in g(pat):
        d=J(f); ps=d["oracle"].get("prune_stats",{})
        t=lambda x:x["error"]+x["success"]
        sc=(t(ps["scored_candidates_post_sum"])+t(ps.get("scored_candidates_pre_sum",{"error":0,"success":0})))/d["trials"] if "scored_candidates_post_sum" in ps else float('nan')
        out[float(d["snr"])]=dict(fe=d["errors"],fr=d["trials"],fer=d["errors"]/d["trials"],eff=d["average_beam_search_effort"],inc=d["average_beam_search_effort"]+sc,raw=d,file=f)
    return out
def gated(pats):
    P={}
    for pat in pats:
        for f in g(pat):
            d=J(f); s=d["snr_db"]; q=P.setdefault(s,dict(fe=0,fr=0,bp=0,en=0,gate=0,stop=[],nf=0))
            q["fe"]+=d["frame_errors"];q["fr"]+=d["frames"];q["bp"]+=d["bp_effort"];q["en"]+=d["ens_effort"];q["gate"]+=d["gated"];q["stop"].append(d["stop"]);q["nf"]+=1
    for s,q in P.items(): q.update(fer=q["fe"]/q["fr"],inc=(q["bp"]+q["en"])/q["fr"],pg=q["gate"]/q["fr"])
    return dict(sorted(P.items()))
def req(c,t):
    """(ebn0, bracketed, interval) log-linear interpolation"""
    xs=sorted(c); 
    for a,b in zip(xs,xs[1:]):
        fa,fb=c[a]["fer"],c[b]["fer"]
        if fa>=t>=fb:
            u=(math.log(fa)-math.log(t))/(math.log(fa)-math.log(fb)); return a+u*(b-a),(a,b)
    return None,None
def interp(c,x,k):
    xs=sorted(c)
    for a,b in zip(xs,xs[1:]):
        if a<=x<=b: return math.exp(math.log(c[a][k])+(x-a)/(b-a)*(math.log(c[b][k])-math.log(c[a][k])))
def boot(c1,c2,t,n=4000,rng=None):
    """vectorised parametric (Poisson FE) bootstrap of the gap req(c2)-req(c1)"""
    rng=rng or np.random.default_rng(1)
    def rq(c):
        xs=sorted(c); L=np.log(np.stack([np.maximum(rng.poisson(c[s]["fe"],n),1)/c[s]["fr"] for s in xs])); T=math.log(t); r=np.full(n,np.nan)
        for i in range(len(xs)-1):
            m=np.isnan(r)&(L[i]>=T)&(L[i+1]<=T); u=(L[i]-T)/(L[i]-L[i+1]); r[m]=(xs[i]+u*(xs[i+1]-xs[i]))[m]
        return r
    d=rq(c2)-rq(c1); return np.nanpercentile(d,[2.5,97.5])
def curves():
    C={}
    B256={s:beam_shards(f"isit_revision/beam/raw/snr{s:g}/B256__shard*.json") for s in(3.0,3.5,4.0,4.5)}
    B256.update(ext("isit_extension/raw/*_H_headline_*/result.json"))
    B64={s:beam_shards(f"isit_revision/beam/raw/snr{s:g}/B64__shard*.json") for s in(3.0,3.5,4.0,4.5)}
    B64.update(ext("isit_extension/raw/*_H_peak64_*/result.json"))
    C["B256"]=B256;C["B64"]=B64
    C["ye"]=ext("isit_extension/raw/*_H_ye_asis_*/result.json")
    C["a48"]=gated(["isit_revision/gasced5/asced48_fp/snr*.json"])
    a=gated(["isit_revision/gasced5/asced384_fp_pilot/snr2.0.json","isit_revision/gasced5/asced384_fp_pilot/snr2.5.json","isit_revision/gasced5/asced384_fp/snr*.json"])
    C["a384"]=a
    C["osd"]={}
    for f in g("osd4_5g/snr*/result.json"):
        d=J(f); C["osd"][d["snr"]]=dict(fe=d["errors"],fr=d["trials"],fer=d["errors"]/d["trials"])
    C["bp"]={}
    for f in g("isit_baselines/bp155/5g_bg2_z11_snr*.json"):
        d=J(f);c=d["caps"]["155"]; C["bp"][d["snr"]]=dict(fe=c["fe"],fr=c["frames"],fer=c["fe"]/c["frames"],inc=c["iters_sum"]/c["frames"])
    return C

def cached():
    import os,pickle
    p=os.path.join(os.path.dirname(os.path.abspath(__file__)),"curves.pkl")
    if not os.path.exists(p):
        C=curves()
        for c in C.values():
            for v in c.values(): v.pop("raw",None)
        pickle.dump(C,open(p,"wb"))
    return pickle.load(open(p,"rb"))
