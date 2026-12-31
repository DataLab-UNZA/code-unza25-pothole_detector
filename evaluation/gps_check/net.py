"""Reader for the dashcam's GPS text: one small network that names the character in each cell of the fixed grid."""
import numpy as np, zlib
C='0123456789SE. KM/H'; P=6.75; X0=10.3; W,H=11,16
def patches(X,centres,y0=6):
    """X (n,24,360) -> (n,cells,H*W), linear interpolation in x, each patch standardised."""
    xs=np.asarray(centres)[:,None]+np.arange(W)-(W-1)/2; f=np.floor(xs).astype(int); a=(xs-f).astype(np.float32)
    f0=np.clip(f,0,359); f1=np.clip(f+1,0,359); S=X[:,y0:y0+H].astype(np.float32)
    V=S[:,:,f0]*(1-a)+S[:,:,f1]*a; V=V.transpose(0,2,1,3).reshape(len(X),len(xs),-1)
    V-=V.mean(2,keepdims=True); V/=V.std(2,keepdims=True)+4; return V
def left(n): return [X0+P*(n+j) for j in range(27)]            # the 27 cells after an n-digit speed
RIGHT=[216+12.8+6.77*k for k in range(19)]
def text(lat,lon): return ' KM/H S%09.6f E%09.6f'%(abs(lat),lon)
def init(r): return [r.normal(0,(2/(W*H))**.5,(W*H,192)).astype(np.float32),np.zeros(192,np.float32),r.normal(0,.05,(192,len(C))).astype(np.float32),np.zeros(len(C),np.float32)]
def fwd(p,x):
    h=np.maximum(x@p[0]+p[1],0); z=h@p[2]+p[3]; z-=z.max(-1,keepdims=True); e=np.exp(z); return h,e/e.sum(-1,keepdims=True)
def train(x,y,epochs=6,seed=0,bs=512,lr=2e-3):
    r=np.random.default_rng(seed); p=init(r); m=[0*q for q in p]; v=[0*q for q in p]; t=0; T=epochs*(len(x)//bs)
    for e in range(epochs):
        o=r.permutation(len(x))
        for b in range(len(x)//bs):
            i=o[b*bs:(b+1)*bs]; xb=x[i]; h,q=fwd(p,xb); q[np.arange(bs),y[i]]-=1; q/=bs
            gh=(q@p[2].T)*(h>0); g=[xb.T@gh,gh.sum(0),h.T@q,q.sum(0)]; t+=1; l=lr*(1-t/T)+1e-5
            for k in range(4):
                m[k]=.9*m[k]+.1*g[k]; v[k]=.999*v[k]+.001*g[k]**2; p[k]-=l*(m[k]/(1-.9**t))/(np.sqrt(v[k]/(1-.999**t))+1e-8)
    return p
def fold(clip,k=3): return zlib.crc32(clip.encode())%k
