import sys,re,pickle,collections,datetime as dt; sys.path.insert(0,'.')
from labels import *; from net import *
X,M=load(); F=np.array([fold(m[1]) for m in M]); G=[216+12.3+6.75*k for k in range(19)]; pat=re.compile(r'(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)$')
lab=[pat.match(str(m[3].get('timestamp'))) for m in M]; tx=['%s/%s/%s %s:%s:%s'%(a[3],a[2],a[1],a[4],a[5],a[6]) if a else None for a in lab]
ok=np.array([t is not None and not m[3].get('gps_interpolated') for t,m in zip(tx,M)]); dg=[0,1,3,4,6,7,8,9,11,12,14,15,17,18]
Y=np.array([[int(t[j]) for j in dg] if t else [0]*14 for t in tx]); g=np.zeros((len(X),14),int); w=np.zeros(len(X)); use=ok.copy()
for rnd in (0,1):
    for k in range(3):
        I=np.where(use&(F!=k))[0]; p=train(patches(X[I],[G[j] for j in dg]).reshape(-1,W*H),Y[I].ravel(),epochs=5 if rnd else 3,seed=k)
        J=np.where(F==k)[0]
        for a in range(0,len(J),3000): q=fwd(p,patches(X[J[a:a+3000]],[G[j] for j in dg]))[1]; g[J[a:a+3000]]=q.argmax(2); w[J[a:a+3000]]=q.max(2).min(1)
    use=ok&(g==Y).all(1); print('agree',use.sum(),'of',ok.sum(),flush=True)
pickle.dump((g,w),open('dates.pkl','wb'))
