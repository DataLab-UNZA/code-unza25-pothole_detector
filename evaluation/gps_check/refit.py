"""Second round: train only on frames where the OCR and the first reader agree, or the first reader sees another digit clearly (then its reading is used)."""
import pickle,sys; sys.path.insert(0,'.')
from labels import *; from net import *
X,_=load(); M,s,g,w,sp,n,pd,la,lo=pickle.load(open('read.pkl','rb')); F=np.array([fold(m[1]) for m in M])
A=np.array([[m[3]['latitude'],m[3]['longitude']] for m in M]); est=np.array([bool(m[3].get('gps_interpolated')) for m in M])
same=(np.hypot((la-A[:,0])*111200,(lo-A[:,1])*108000)<.2)&~est; use=same|((w>.85)&(s>-.3)); print('used',use.sum(),'of',len(use))
for k in range(3):
    xs,ys=[],[]
    for q in (1,2,3):
        I=np.where(use&(n==q)&(F!=k))[0]; xs.append(patches(X[I],left(q)).reshape(-1,W*H)); ys.append(np.array([[C.index(c) for c in text(la[i],lo[i])] for i in I]).ravel())
    x=np.concatenate(xs); y=np.concatenate(ys); np.savez(f'net{k}.npz',*train(x,y,epochs=10,seed=k+int(sys.argv[1])))
