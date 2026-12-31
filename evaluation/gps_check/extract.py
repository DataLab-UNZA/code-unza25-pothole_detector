"""Cut the GPS text strips (left: speed and position; right: date and time) out of every saved frame. Reads the job folders only."""
import json,os,sys,time,glob,cv2,numpy as np
from concurrent.futures import ProcessPoolExecutor
W=os.path.dirname(os.path.abspath(__file__)); R=os.path.join(W,'../../work/2026/code-unza25-pothole_detector/backend/data/jobs')
def one(p):
    im=cv2.imread(p)
    if im is None or im.shape[:2]!=(540,960): return None
    g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY); return np.hstack([g[514:538,:216],g[514:538,816:]])
if __name__=='__main__':
    t0=time.time(); cv2.setNumThreads(1)
    for J in sorted(os.listdir(R)):
        out=f'{W}/s-{J}.npz'
        if J=='chipata-20260616' or not os.path.isfile(f'{R}/{J}/detections.geojson') or os.path.exists(out): continue
        if time.time()-t0>float(sys.argv[1]): print('stopped before',J); break
        P=sorted(glob.glob(f'{R}/{J}/clips/*/frames/*.jpg'))
        with ProcessPoolExecutor(2) as ex: X=list(ex.map(one,P,chunksize=32))
        k=[i for i,x in enumerate(X) if x is not None]
        np.savez_compressed(out,x=np.stack([X[i] for i in k]),p=np.array(['/'.join(P[i].split('/')[-4:]) for i in k]))
        print(J,len(P),len(k),round(time.time()-t0),flush=True)
