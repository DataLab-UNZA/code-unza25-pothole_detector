import sys,pickle; sys.path.insert(0,'.')
from labels import *; from net import *
TPL=' KM/H S##.###### E##.######'; NUM=[j for j,c in enumerate(TPL) if c=='#']; FIX=[j for j in range(27) if j not in NUM]
def read(p,X):
    """best speed length; digits; probability of the weakest digit; mean log-probability of the fixed characters"""
    best=None
    for n in (1,2,3):
        q=fwd(p,patches(X,left(n)))[1]; s=np.log(q[:,FIX,[C.index(TPL[j]) for j in FIX]]+1e-9).mean(1)
        d=q[:,NUM,:10]; w=d.max(2).min(1); g=d.argmax(2); u=fwd(p,patches(X,[X0+P*j for j in range(n)]))[1][:,:,:10]; sp=[int(''.join(map(str,r))) for r in u.argmax(2)]
        r=(s,g,w,np.array(sp),np.full(len(X),n),d.max(2))
        if best is None: best=[a.copy() for a in r]; best[5]=r[5].copy()
        else:
            m=s>best[0]
            for a,b in zip(best,r): a[m]=b[m]
    return best
if __name__=='__main__':
    X,M=load(); F=np.array([fold(m[1]) for m in M]); O=[None]*6
    for k in range(3):
        z=np.load(f'net{k}.npz'); p=[z[a] for a in z.files]; I=np.where(F==k)[0]
        for a in range(0,len(I),2000):
            j=I[a:a+2000]; r=read(p,X[j])
            for t,v in enumerate(r):
                if O[t] is None: O[t]=np.zeros((len(X),)+v.shape[1:],v.dtype)
                O[t][j]=v
    s,g,w,sp,n,pd=O; la=-np.array([int(''.join(map(str,r[:8]))) for r in g])/1e6; lo=np.array([int(''.join(map(str,r[8:]))) for r in g])/1e6
    pickle.dump((M,s,g,w,sp,n,pd,la,lo),open('read.pkl','wb'))
    lab=np.array([bool(m[3]) and not m[3].get('gps_interpolated') for m in M]); A=np.array([[m[3]['latitude'],m[3]['longitude']] for m in M])
    d=np.hypot((la-A[:,0])*111200,(lo-A[:,1])*108000); e=d<.2
    print('not estimated',lab.sum(),'same',(e&lab).sum(),(e&lab).sum()/lab.sum()); print('estimated',(~lab).sum(),'within 30 m',((d<30)&~lab).sum())
    for t in (.5,.9,.99,.999): 
        c=(w>t)&(s>-.5); print(t,'confident',c.sum(),'labelled agree',(e&lab&c).sum()/(lab&c).sum(),'estimated & confident',(c&~lab).sum())
    D=lab&~e&(w>.9); print('confident disagreements',D.sum(),'over 30 m',(D&(d>30)).sum(),'over 1 km',(D&(d>1000)).sum())
