import sys,time; sys.path.insert(0,'.')
from labels import *; from net import *
t0=time.time(); X,M=load(); F=np.array([fold(m[1]) for m in M])
ok=np.array([bool(m[3] and not m[3].get('gps_interpolated') and m[3].get('speed_kmh') is not None and m[3]['speed_kmh']<200) for m in M])
nd=np.array([len(str(m[3]['speed_kmh'])) if o else 0 for m,o in zip(M,ok)])
for k in map(int,sys.argv[1:]):
    xs,ys=[],[]
    for n in (1,2,3):
        I=np.where(ok&(nd==n)&(F!=k))[0]; T=[text(M[i][3]['latitude'],M[i][3]['longitude']) for i in I]; g=[a for a,b in enumerate(T) if len(b)==27]
        L=np.array([[C.index(c) for c in T[a]] for a in g]); xs.append(patches(X[I[g]],left(n)).reshape(-1,W*H)); ys.append(L.ravel())
    x=np.concatenate(xs); y=np.concatenate(ys); print(k,x.shape,round(time.time()-t0),flush=True)
    p=train(x,y,epochs=10); np.savez(f'net{k}.npz',*p); print('fit',round(time.time()-t0),flush=True)
