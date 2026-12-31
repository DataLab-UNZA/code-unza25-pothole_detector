"""One network on all clean labels (the three-fold ones were only for the test), stored small for the app."""
import pickle,sys; sys.path.insert(0,'.')
from labels import *; from net import *
X,_=load(); M,s,g,w,sp,n,pd,la,lo=pickle.load(open('read.pkl','rb')); A=np.array([[m[3]['latitude'],m[3]['longitude']] for m in M]); est=np.array([bool(m[3].get('gps_interpolated')) for m in M])
use=(s>-.1)&(w>.97); xs,ys=[],[]
for q in (1,2,3):
    I=np.where(use&(n==q))[0]; xs.append(patches(X[I],left(q)).reshape(-1,W*H)); ys.append(np.array([[C.index(c) for c in text(la[i],lo[i])] for i in I]).ravel())
p=train(np.concatenate(xs),np.concatenate(ys),epochs=10,seed=3); np.savez_compressed('overlay_reader.npz',**{k:v.astype(np.float16) for k,v in zip(('w1','b1','w2','b2'),p)}); print(use.sum(),os.path.getsize('overlay_reader.npz'))
