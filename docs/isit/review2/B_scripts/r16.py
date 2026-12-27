# independent P_rank at the first prune of BSD-256 (first round with > 128 candidates), 3 dB, and alpha fit
import numpy as np,json,sys
from scipy.optimize import minimize
def load(src,snr):
    a=np.load(f"d_{src}_{snr}.npy"); c={n:i for i,n in enumerate(json.load(open(f"d_{src}_{snr}.json"))["cols"])}; return a,c
def events(a,c,F):
    """list of (start,end) row groups = first round of each frame with n_cand > F, containing exactly one consistent path"""
    fr=a[:,c["gframe"]].astype(np.int64); st=a[:,c["stage"]].astype(int); key=fr*64+st
    b=np.flatnonzero(np.r_[True,key[1:]!=key[:-1]]); e=np.r_[b[1:],len(key)]
    n=e-b; f=fr[b]; ok=n>F; fi=np.r_[True,f[1:]!=f[:-1]]
    # first ok group per frame
    seen={}; out=[]
    for i in np.flatnonzero(ok):
        if f[i] not in seen: seen[f[i]]=i; out.append(i)
    con=a[:,c["consistent"]]; ev=[(b[i],e[i]) for i in out if con[b[i]:e[i]].sum()==1]
    return ev,len(out)
def prank(a,c,ev,s):
    con=a[:,c["consistent"]]>0; ev_auc=[];w=t=0
    for x,y in ev:
        v=s[x:y]; k=v[con[x:y]][0]; o=v[~con[x:y]]; g=(o>k).sum()+.5*(o==k).sum(); ev_auc.append(g/len(o)); w+=g;t+=len(o)
    return np.mean(ev_auc),w/t,np.std(ev_auc)/len(ev_auc)**.5
if __name__=="__main__":
    src,snr=sys.argv[1],sys.argv[2]
    a,c=load(src,snr)
    ev,nf=events(a,c,128); print(src,snr,"rows",len(a),"first-prune lists",nf,"with consistent path",len(ev), "list size",np.mean([y-x for x,y in ev]))
    col=lambda k:a[:,c[k]].astype(np.float64)
    if src=="prune_scores":
        S={"wt(s) (ties by D)":col("unsat")+1e-6*col("disc"),"wt(s) ties 1/2":col("unsat"),"D":col("disc"),"PMpost":col("pm_tot"),"S0":-col("bethe_msg"),"S1":-col("bethe_msg")+col("pm_ch"),"S1.9":-col("bethe_msg")+1.9*col("pm_ch"),"S2":-col("bethe_msg")+2*col("pm_ch")}
        S["S0 (+)"]=col("bethe_msg"); S["S2 (+)"]=col("bethe_msg")+2*col("pm_ch"); S["S1 (+)"]=col("bethe_msg")+col("pm_ch")
    else: S={"SYe (+)":col("qbeam"),"SYe (-)":-col("qbeam"),"S2(+)":col("bethe_msg")+2*col("pm_ch")}
    for k,s in S.items(): r=prank(a,c,ev,s); print(f"   {k:20s} P_rank event-avg {r[0]:.4f} +- {r[2]:.4f} pair-weighted {r[1]:.4f}")
    if src=="prune_scores":
        out={}
        for F in (32,64,128,256,512):
            e,_=events(a,c,F); out[F]=[(np.c_[col("pm_ch")[x:y],col("bethe_msg")[x:y]],int(np.flatnonzero(a[x:y,c["consistent"]]>0)[0])) for x,y in e]
        import pickle; pickle.dump(out,open(f"ev_{snr}.pkl","wb"))
