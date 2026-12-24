"""Experiment 1, step 1 (session 36): calibrate the dashcam from the footage itself. Run from the repository root:
  python3 experiments/scripts-potholepaper26-ground_calibration.py motion SHARD/N MAX_SECONDS   (resumable)
  python3 experiments/scripts-potholepaper26-ground_calibration.py turns  SHARD/N MAX_SECONDS   (resumable)
  python3 experiments/scripts-potholepaper26-ground_calibration.py fit
The original clips are only read. Every sample lies OUTSIDE the eight annotated stretches (10 s margin).
Flat-road model, pixels at 2560 x 1440: a road point in image row v is Z = K / (v - v0) metres ahead of the camera,
where v0 is the horizon row and K = focal length x camera height, and X = Z (u - u0) / f metres to the right.
  motion  road texture is tracked over 6 frames on steady stretches at 25 km/h or more; the point from which the
          motion spreads gives (u0, v0), and the overlay speed gives K.
  turns   where the drive is straight before and after a bend, the sideways shift of the view near the horizon,
          summed over the bend, divided by the change of bearing between overlay positions, gives f.
"""
import csv, glob, json, math, os, sys, time
import cv2, numpy as np
D='datasets/evalset/g2/db-potholepaper26-evalset-g2-'
V=os.environ.get('VLOGS', os.path.expanduser('~/mnt/vlogs'))
R='experiments/results/calib-potholepaper26-'
cv2.setNumThreads(1)
def load():
    st=list(csv.DictReader(open(D+'stretches.csv'))); by={}
    for r in csv.DictReader(open(D+'gps_survey.csv')):
        by.setdefault((r['trip'],r['file']),[]).append((float(r['t_s']),float(r['lat'] or 'nan'),float(r['lon'] or 'nan'),float(r['speed'] or 'nan')))
    for v in by.values(): v.sort()
    return st,by
def outside(st,f,a,b,m=10):
    return all(s['file']!=f or b<float(s['t_start'])-m or a>float(s['t_end'])+m for s in st)
def path(t,f): return glob.glob(f'{V}/{t}/**/{f}',recursive=True)[0]
def bearing(a,b):
    p1,p2=math.radians(a[1]),math.radians(b[1]); dl=math.radians(b[2]-a[2])
    return math.degrees(math.atan2(math.sin(dl)*math.cos(p2),math.cos(p1)*math.sin(p2)-math.sin(p1)*math.cos(p2)*math.cos(dl)))
def dist(a,b): return 111195*math.hypot(b[1]-a[1],(b[2]-a[2])*math.cos(math.radians(a[1])))
wrap=lambda x:(x+180)%360-180
def run(kind,jobs,fn,shard,maxs):
    k,n=map(int,shard.split('/')); out=f'{R}{kind}-{k}.jsonl'; t0=time.time()
    done={(r['file'],r['t']) for r in map(json.loads,open(out))} if os.path.exists(out) else set()
    todo=[j for j in jobs[k::n] if (j[1],j[2]) not in done]
    with open(out,'a') as f:
        for i,j in enumerate(todo):
            if time.time()-t0>maxs: print(kind,k,'left',len(todo)-i); return
            f.write(json.dumps(dict(trip=j[0],file=j[1],t=j[2],**fn(*j)))+'\n'); f.flush()
    print(kind,k,'complete',len(jobs[k::n]))
def track(a,b,p):
    kw=dict(winSize=(21,21),maxLevel=4)
    q,s,_=cv2.calcOpticalFlowPyrLK(a,b,p,None,**kw); r,s2,_=cv2.calcOpticalFlowPyrLK(b,a,q,None,**kw)
    return q,(s.ravel()==1)&(s2.ravel()==1)&(np.linalg.norm((r-p)[:,0],axis=1)<1)
def motion(trip,file,t,v):
    cap=cv2.VideoCapture(path(trip,file)); fps=cap.get(5); cap.set(0,t*1000); fr=[]
    for _ in range(7):
        ok,im=cap.read()
        if ok: fr.append(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY))
    if len(fr)<7: return dict(ok=False)
    m=np.zeros_like(fr[0]); m[620:1150]=255
    p=cv2.goodFeaturesToTrack(fr[0],2500,.003,7,mask=m)
    if p is None: return dict(ok=False)
    q=p; g=np.ones(len(p),bool)
    for a,b in zip(fr,fr[1:]): q,s=track(a,b,q); g&=s
    P,E=p[g,0].astype(float),q[g,0].astype(float); d=E-P; k=np.linalg.norm(d,axis=1)>4; P,E,d=P[k],E[k],d[k]
    if len(P)<80: return dict(ok=False)
    n=np.stack([-d[:,1],d[:,0]],1)/np.linalg.norm(d,axis=1)[:,None]; c=(n*P).sum(1); f=np.array([1250.,690.])
    for _ in range(40):
        L=np.maximum(np.linalg.norm(P-f,axis=1),40); r=np.abs(n@f-c)/L
        w=1/L/(1+(r/(1.5*max(np.median(r)*1.48,.01)))**2); f=np.linalg.lstsq(n*w[:,None],c*w,rcond=None)[0]
    L=np.maximum(np.linalg.norm(P-f,axis=1),40); inl=np.abs(n@f-c)/L<.06
    s=inl&(P[:,1]>760)&(E[:,1]>P[:,1]+2)&(np.abs(P[:,0]-f[0])<1.6*(P[:,1]-f[1]))
    return dict(ok=True,v=v,dt=6/fps,foe=f.round(1).tolist(),inl=float(inl.mean()),n=len(P),
                rows=np.stack([P[s,1],E[s,1]],1).round(1).tolist())
def turns(trip,file,t,t1,dpsi):
    cap=cv2.VideoCapture(path(trip,file)); cap.set(0,t*1000); fps=cap.get(5); prev=None; tot=0.; bad=n=0
    for _ in range(int((t1-t)*fps)):
        ok,im=cap.read()
        if not ok: break
        g=cv2.cvtColor(cv2.resize(im[280:720,640:1920],None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
        if prev is not None:
            n+=1; p=cv2.goodFeaturesToTrack(prev,200,.01,8); du=None
            if p is not None:
                q,s=track(prev,g,p)
                if s.sum()>=10: du=2*float(np.median((q-p)[s,0,0]))
            if du is None: bad+=1
            else: tot+=du
        prev=g
    return dict(t1=t1,dpsi=dpsi,shift=round(tot,1),bad=bad,frames=n)
if __name__=='__main__':
    st,by=load(); mode=sys.argv[1]
    if mode=='motion':
        J=[]
        for (tr,f),v in by.items():
            for i,(t,_,_,s) in enumerate(v):
                nb=[x[3] for x in v[max(i-1,0):i+2]]
                if s>=25 and max(nb)-min(nb)<=8 and not any(map(math.isnan,nb)) and outside(st,f,t,t): J.append((tr,f,t,s))
        run(mode,J,motion,sys.argv[2],float(sys.argv[3]))
    elif mode=='turns':
        J=[]
        for (tr,f),v in by.items():
            for i in range(2,len(v)-3):
                w=v[i-2:i+4]
                if any(math.isnan(x[1]) for x in w) or not outside(st,f,w[0][0],w[-1][0],0): continue
                if min(dist(w[0],w[1]),dist(w[1],w[2]),dist(w[3],w[4]),dist(w[4],w[5]))<15: continue
                b=[bearing(w[0],w[1]),bearing(w[1],w[2]),bearing(w[3],w[4]),bearing(w[4],w[5])]
                if abs(wrap(b[1]-b[0]))<6 and abs(wrap(b[3]-b[2]))<6:
                    x=wrap((b[2]+b[3])/2-(b[0]+b[1])/2) if max(abs(z) for z in b)<170 else wrap(b[2]-b[1])
                    if 30<abs(x)<120: J.append((tr,f,w[1][0]+3,w[4][0]-3,round(x,2)))
        print('turns found',len(J)); run(mode,J,turns,sys.argv[2],float(sys.argv[3]))
    else:
        M=[r for f in glob.glob(R+'motion-?.jsonl') for r in map(json.loads,open(f)) if r['ok'] and r['inl']>=.6]
        u0,v0=(float(np.median([r['foe'][i] for r in M])) for i in (0,1))
        def K(ms,h,lo=70,hi=400):
            o=[]
            for r in ms:
                a=np.array(r['rows']).reshape(-1,2)-h; a=a[(a[:,0]>lo)&(a[:,0]<hi)]
                if len(a)>=5: o.append(float(np.median(r['v']/3.6*r['dt']/(1/a[:,0]-1/a[:,1]))))
            return o
        q=lambda x:[round(float(z)) for z in np.percentile(x,[25,50,75])]
        ks=K(M,v0); rng=np.random.default_rng(36); bs=[np.median(rng.choice(ks,len(ks))) for _ in range(2000)]
        T=[r for f in glob.glob(R+'turns-?.jsonl') for r in map(json.loads,open(f)) if r['bad']<.1*r['frames']]
        fs=[-r['shift']/math.radians(r['dpsi']) for r in T]
        res=dict(samples=len(M),u0=u0,v0=v0,v0_iqr=q([r['foe'][1] for r in M]),K=float(np.median(ks)),K_iqr=q(ks),K_samples=len(ks),
          K_ci95=[round(float(x)) for x in np.percentile(bs,[2.5,97.5])],
          K_by_band={f'{a}-{b}':(q(K(M,v0,a,b)),len(K(M,v0,a,b))) for a,b in((50,100),(100,200),(200,400)) if len(K(M,v0,a,b))>2},
          by_trip={t[-22:]:dict(n=len(m),v0=float(np.median([r['foe'][1] for r in m])),K=q(K(m,v0))) for t in {r['trip'] for r in M} for m in [[r for r in M if r['trip']==t]] if len(K(m,v0))>2},
          turns=len(fs),f=float(np.median(fs)) if fs else None,f_iqr=q(fs) if fs else None,f_all=[round(x) for x in sorted(fs)])
        json.dump(res,open(R+'fit.json','w'),indent=1); print(json.dumps(res,indent=1))
