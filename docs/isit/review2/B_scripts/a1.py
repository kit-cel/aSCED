import pickle,numpy as np
from scipy.optimize import minimize
ev={s:pickle.load(open(f"ev_{s}.pkl","rb")) for s in("3","3.5","4")}
def fit(L,l2=1e-3):
    n=max(len(x) for x,_ in L); G=len(L); X=np.zeros((G,n,2)); M=np.zeros((G,n),bool); c=np.array([k for _,k in L])
    for i,(x,_) in enumerate(L): X[i,:len(x)]=x; M[i,:len(x)]=True
    mu=X[M].mean(0); sd=X[M].std(0); X=np.where(M[...,None],(X-mu)/sd,0)
    def f(w):
        u=-(X@w); u[~M]=-1e30; m=u.max(1,keepdims=True); p=np.exp(u-m); Z=p.sum(1,keepdims=True); p/=Z
        i=np.arange(G); return -(u[i,c]-m[:,0]-np.log(Z[:,0])).mean()+l2*w@w, (X[i,c]-(p[...,None]*X).sum(1)).mean(0)+2*l2*w
    w=minimize(f,[1,1],jac=True,method="L-BFGS-B").x/sd; return w[0]/w[1]
rng=np.random.default_rng(0)
for F in (32,64,128,256,512):
    L=[e for s in ev for e in ev[s][F]]; r=fit(L)
    b=[fit([L[i] for i in rng.integers(0,len(L),len(L))]) for _ in range(12)] if F==128 else []
    print("F",F,"events",len(L),"alpha ratio pm_ch/(-logZ)",round(r,3),"boot sd",round(np.std(b),2) if b else "", {s:round(fit(ev[s][F]),2) for s in ev} if F==128 else "")
