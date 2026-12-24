"""Experiment 4: Grounding DINO and RF-DETR on the test frames. Re-scores the detection files made on Kaggle, checks them against
the Kaggle summaries, breaks the scores down, and gives paired bootstrap intervals (2,000 resamples of whole frames).
Run from the paper repository root. Output: experiments/results/eval-potholepaper26-new_detectors.json"""
import importlib.util, json
from collections import defaultdict
import numpy as np
R='experiments/results/'
sp=importlib.util.spec_from_file_location('ev','experiments/scripts-potholepaper26-evaluate_detectors.py'); ev=importlib.util.module_from_spec(sp); sp.loader.exec_module(ev)
G=json.load(open(R+'gt-potholepaper26-test-final.json')); I={i['id']:i for i in G['images']}; F={i['frame_id']:i['id'] for i in G['images']}; gt=defaultdict(list)
for a in G['annotations']: gt[a['image_id']].append(a)
ids=list(I); npos=np.array([sum(not a['iscrowd'] for a in gt[i]) for i in ids]); K={i:k for k,i in enumerate(ids)}
KEYS={'default':'samdutse','default tiles':'samdutse-tiles3x1','yolo11n local':'potholepaper26-yolo11n-public_tune','yolo11n local tiles':'potholepaper26-yolo11n-public_tune-tiles3x1',
 'yolo11s local':'potholepaper26-yolo11s-public_tune','yolo11s local tiles':'potholepaper26-yolo11s-public_tune-tiles3x1','gdino':'groundingdino-base','gdino tiles':'groundingdino-base-tiles3x1','rfdetr':'rfdetr_small-public_tune','rfdetr tiles':'rfdetr_small-public_tune-tiles3x1'}
S={}
for n,k in KEYS.items():
    by=defaultdict(list)
    for d in json.load(open(R+f'dets-potholepaper26-{k}.json'))['detections']:
        if d['frame_id'] in F: by[F[d['frame_id']]].append(d)
    rows=[(s,t,K[i]) for i in ids for s,t in ev.match(gt,by,[i])[0]]; rows.sort(key=lambda r:-r[0]); S[n]=np.array(rows)
def ap(n,w=None):
    a=S[n]; c=np.ones(len(ids)) if w is None else w; m=c[a[:,2].astype(int)]; tp=np.cumsum(m*a[:,1]); N=np.cumsum(m); P=(c*npos).sum()
    rec=tp/P; pr=np.maximum.accumulate((tp/np.maximum(N,1e-9))[::-1])[::-1]; j=np.searchsorted(rec,np.linspace(0,1,101)); return float(np.where(j<len(pr),pr[np.minimum(j,len(pr)-1)],0).mean())
def at(n,thr=.4,mask=None):
    a=S[n]; a=a[a[:,0]>=thr]; mask=np.ones(len(ids),bool) if mask is None else mask; a=a[mask[a[:,2].astype(int)]]; return dict(tp=int(a[:,1].sum()),dets=len(a),potholes=int(npos[mask].sum()))
O={}
for n in S:
    p,r,f,t=ev.best_f1([(s,k) for s,k,_ in S[n]],int(npos.sum())); O[n]=dict(mAP50=ap(n),at04=at(n),best=dict(P=p,R=r,F1=f,thr=t),attainable=float(S[n][:,1].sum()/npos.sum()))
    for f in ('region','light','road_class'):
        vals=sorted({str(I[i].get(f)) for i in ids}); O[n][f]={v:dict(at(n,mask=np.array([str(I[i].get(f))==v for i in ids])),mAP50=round(ap(n,np.array([float(str(I[i].get(f))==v) for i in ids])),4)) for v in vals}
g=np.random.default_rng(20261224); W=g.multinomial(len(ids),np.ones(len(ids))/len(ids),size=2000).astype(float); B={n:np.array([ap(n,w) for w in W]) for n in S}
q=lambda x:[round(float(v),4) for v in np.percentile(x,[2.5,97.5])]
for n in S: O[n]['ci']=q(B[n])
O['differences']={f'{a} - {b}':dict(diff=round(ap(a)-ap(b),4),ci=q(B[a]-B[b])) for a,b in (('rfdetr','default'),('rfdetr','yolo11n local'),('rfdetr','yolo11s local'),('rfdetr','gdino'),('gdino','default'),('gdino','yolo11n local'),('rfdetr tiles','default'),('rfdetr tiles','yolo11n local tiles'),('yolo11n local','default'))}
json.dump(O,open(R+'eval-potholepaper26-new_detectors.json','w'),indent=1)
for n in S: print(n,round(O[n]['mAP50'],4),O[n]['ci'],O[n]['at04'],{k:round(v,3) for k,v in O[n]['best'].items()},round(O[n]['attainable'],3))
for a,b in O['differences'].items(): print(a,b)
for n in ('default','gdino','gdino tiles','rfdetr','rfdetr tiles'): print(n,{f:{k:(v['tp'],v['dets'],v['potholes'],v['mAP50']) for k,v in O[n][f].items()} for f in ('region','light','road_class')})
