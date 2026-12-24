"""Experiment 1, step 2 (session 36): position each pothole from its box and merge again. From the repository root:
  python3 experiments/scripts-potholepaper26-ground_position.py ocr SHARD/N MAX_SECONDS   (resumable)
  python3 experiments/scripts-potholepaper26-ground_position.py score
Protocol, fixed before any version was scored (December 23, 2026):
  Versions: A vehicle position (published rule); B vehicle position, and two boxes from one keyframe are never merged;
            C box position; D box position with the same-keyframe rule.
  Published baseline: version A at 15 m with positions interpolated from the 10 s overlay survey (scripts g2_association).
  Vehicle track for A to D: overlay position of every keyframe (1 s apart), readings more than 60 m from the 10 s
            survey track dropped, then a linear fit over 5 s, which also gives the heading. C and D add Z ahead and X to
            the right from the calibration (ground_calibration.py): Z = K / (v - v0) from the bottom centre of the box.
  Merging:  as in the application: most confident first (oracle: box height), joined to the nearest kept pothole within r.
  Radius:   chosen for each stretch on the OTHER stretches with potholes, by the pooled B-cubed F1 of the grouping of
            boxes into potholes, with annotated boxes as detections; also reported at 15 m.
  Measures: B-cubed precision, recall and F1 over boxes (count errors can cancel out; grouping errors cannot), U, M, D, W.
"""
import csv, importlib.util, json, math, os, sys, time
from collections import defaultdict
import numpy as np
sp=importlib.util.spec_from_file_location('g2','experiments/scripts-potholepaper26-g2_association.py'); g2=importlib.util.module_from_spec(sp); sp.loader.exec_module(g2)
OCR='experiments/results/g2-potholepaper26-keyframe_overlay-%s.jsonl'
RAD=(0.5,1,1.5,2,2.5,3,4,5,6,8,10,12,15,20,25)
SID=['g2s01','g2s02','g2s03','g2s04','g2s05','g2s07','g2s08']; POT=['g2s01','g2s04','g2s05','g2s07','g2s08']
def ocr(shard,maxs):
    import cv2; sys.path.insert(0,'code/pothole_detector/backend/services'); import gps_parser as gp
    k,n=map(int,shard.split('/')); out=OCR%k; done={json.loads(l)['id'] for l in open(out)} if os.path.exists(out) else set()
    J=[(s,p) for s in SID for p in sorted(os.listdir(f'{g2.FR}/{s}')) if p.endswith('.jpg')][k::n]; t0=time.time(); left=0
    with open(out,'a') as f:
        for s,p in J:
            i=f'{s}-{p[:-4]}'
            if i in done: continue
            if time.time()-t0>maxs: left+=1; continue
            r,_=gp.read_overlay(cv2.imread(f'{g2.FR}/{s}/{p}')); f.write(json.dumps(dict(id=i,**({} if r is None else {a:b for a,b in r.dict().items() if a in('latitude','longitude','lat','lon','speed_kmh')})))+'\n'); f.flush()
    print(k,'left',left)
def track(s,n):
    base=g2.positions(s,n); la0,lo0=base[1]; kx=111195*math.cos(math.radians(la0)); ky=111195
    b=np.array([[(base[k][1]-lo0)*kx,(base[k][0]-la0)*ky] for k in range(1,n+1)]); o=np.full((n,2),np.nan)
    for sh in(0,1):
        for r in map(json.loads,open(OCR%sh)):
            if r['id'][:5]==s['stretch_id'] and r.get('latitude') and int(r['id'][-4:])<=n: o[int(r['id'][-4:])-1]=((r['longitude']-lo0)*kx,(r['latitude']-la0)*ky)
    bad=~(np.linalg.norm(o-b,axis=1)<60); o[bad]=np.nan; P=np.zeros((n,2)); H=np.zeros((n,2)); last=None
    for i in range(n):
        j=np.arange(max(0,i-2),min(n,i+3)); j=j[~np.isnan(o[j,0])]
        if len(j)>=2:
            c=np.polyfit(j-i,o[j],1); P[i]=c[1]; v=c[0]
        else: P[i]=b[i]; v=b[min(i+1,n-1)]-b[max(i-1,0)]
        nv=np.linalg.norm(v)
        if nv>.7: last=v/nv
        H[i]=last if last is not None else np.nan
    for i in range(n-1,-1,-1):
        if np.isnan(H[i,0]): H[i]=H[i+1]
    return b,P,H,int(bad.sum())
def place(P,H,box,cal):
    z=cal['K']/max(box[3]-cal['v0'],cal['K']/30); x=z*((box[0]+box[2])/2-cal['u0'])/cal['f']; h=H
    return P+z*h+x*np.array([h[1],-h[0]])
def merge(ds,r,same):
    kept=[]
    for d in sorted(ds,key=lambda d:-d['c']):
        c=[(np.linalg.norm(m['p']-d['p']),i) for i,m in enumerate(kept) if not(same and d['k'] in m['ks'])]
        c=[x for x in c if x[0]<r]
        if c: m=kept[min(c)[1]]; m['labels'].append(d['l']); m['ks'].add(d['k'])
        else: kept.append(dict(p=d['p'],labels=[d['l']],ks={d['k']}))
    return kept
def b3(kept):
    n=defaultdict(int)
    for m in kept:
        for l in m['labels']: n[l]+=1
    p=r=N=0
    for m in kept:
        c=defaultdict(int)
        for l in m['labels']: c[l]+=1
        for l,v in c.items(): p+=v*v/len(m['labels']); r+=v*v/n[l]; N+=v
    return p,r,N
def f1(ts):
    p,r,n=(sum(t[i] for t in ts) for i in range(3)); p/=n; r/=n; return p,r,2*p*r/(p+r)
def data(cal):
    by=g2.gt(); dd={r['item_id']:r['boxes'] for r in map(json.loads,open(g2.DETS))}; out={}
    for s in g2.stretches():
        sid=s['stretch_id']
        if sid not in SID: continue
        it=sorted(by[sid],key=lambda r:r['item_id']); inst,n,_=g2.instances(it); b,P,H,bad=track(s,len(it)); O=[];E=[]
        for r in it:
            k=int(r['item_id'][-4:]); sx=2560/r['width']; gb=[]
            for i,q in enumerate(r['boxes']):
                if q['cls']!='pothole': continue
                x=[v*sx for v in q['xyxy']]; gb.append((x,inst[(k,i)]))
                O.append(dict(k=k,c=x[3]-x[1],l=inst[(k,i)],pub=b[k-1],veh=P[k-1],box=place(P[k-1],H[k-1],x,cal),z=cal['K']/max(x[3]-cal['v0'],1)))
            ig=[[v*sx for v in q['xyxy']] for q in r['boxes'] if q['cls']=='ignore']
            for x1,y1,x2,y2,c in dd.get(r['item_id'],[]):
                x=[x1,y1,x2,y2]
                if any(g2.inside(x,g)>=.5 for g in ig): continue
                m=max(gb,key=lambda g:g2.iou(x,g[0]),default=None); l=m[1] if m and g2.iou(x,m[0])>=.5 else None
                E.append(dict(k=k,c=c,l=l,pub=b[k-1],veh=P[k-1],box=place(P[k-1],H[k-1],x,cal)))
        out[sid]=dict(n=n,O=O,E=E,bad=bad,frames=len(it),group=s['group'])
    return out
VER={'published':('pub',False),'A vehicle':('veh',False),'B vehicle+keyframe':('veh',True),'C box':('box',False),'D box+keyframe':('box',True)}
def run(D,v,rad,key):
    pos,same=VER[v]; return {s:merge([dict(d,p=d[pos]) for d in D[s][key]],rad[s] if isinstance(rad,dict) else rad,same) for s in SID}
def summary(D,K):
    t=defaultdict(int)
    for s in SID:
        for a,b in g2.measures(K[s],D[s]['n']).items(): t[a]+=b
    return t
def score():
    cal=json.load(open('experiments/results/calib-potholepaper26-fit.json')); D=data(cal); rows=[]
    print('overlay readings dropped or missing',{s:(D[s]['bad'],D[s]['frames']) for s in SID})
    def loso(D,v):
        T={r:{s:b3(run(D,v,r,'O')[s]) for s in POT} for r in RAD}
        return {s:max(RAD,key=lambda r:(f1([T[r][o] for o in POT if o!=s])[2],-r)) for s in SID}
    for v in VER:
        for tag,rad in (('15 m',15.),)+((('chosen',loso(D,v)),) if v!='published' else ()):
            K=run(D,v,rad,'O'); p,r,f=f1([b3(K[s]) for s in POT]); t=summary(D,K); e=summary(D,run(D,v,rad,'E'))
            rows.append(dict(version=v,radius=tag,radii=json.dumps({s:rad[s] for s in POT}) if isinstance(rad,dict) else '',U=t['U'],M=t['M'],D=t['D'],W=t['W'],b3P=round(p,3),b3R=round(r,3),b3F1=round(f,3),
              sum_abs_err=sum(abs(len(K[s])-D[s]['n']) for s in SID),per=json.dumps({s:[D[s]['n'],len(K[s]),round(f1([b3(K[s])])[2],3)] for s in POT}),det_found=e['found'],det_M=e['M'],det_false=e['false_only']))
    with open('experiments/results/g2-potholepaper26-ground_position.csv','w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    for r in rows: print({k:v for k,v in r.items()})
    print('sensitivity of D (chosen radius):')
    for nm,ch in dict(base={},K_lo=dict(K=cal['K_ci95'][0]),K_hi=dict(K=cal['K_ci95'][1]),v0_lo=dict(v0=cal['v0_iqr'][0]),v0_hi=dict(v0=cal['v0_iqr'][2]),f_lo=dict(f=cal['f_iqr'][0]),f_hi=dict(f=cal['f_iqr'][2])).items():
        E=data(dict(cal,**ch)); K=run(E,'D box+keyframe',loso(E,'D box+keyframe'),'O'); t=summary(E,K); print(nm,t['M'],t['D'],t['W'],round(f1([b3(K[s]) for s in POT])[2],3))
if __name__=='__main__': ocr(sys.argv[2],float(sys.argv[3])) if sys.argv[1]=='ocr' else score()
