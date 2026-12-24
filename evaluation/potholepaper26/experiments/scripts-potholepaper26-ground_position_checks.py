"""Experiment 1, step 3 (session 36): checks added AFTER the first scoring, and labelled so in the paper.
  1. A no-merging baseline (every box is its own pothole), which the protocol had left out.
  2. B-cubed F1 at every radius for versions A to D (descriptive; radii were chosen by leave-one-stretch-out).
  3. The published numbers with the published script's own merge (first kept pothole within 15 m, not the nearest).
  4. Paired block bootstrap (blocks of 10 keyframes within a stretch, groupings held fixed) for differences in F1.
Run: python3 experiments/scripts-potholepaper26-ground_position_checks.py"""
import csv, importlib.util, json, numpy as np
from collections import Counter, defaultdict
sp=importlib.util.spec_from_file_location('gp','experiments/scripts-potholepaper26-ground_position.py'); gp=importlib.util.module_from_spec(sp); sp.loader.exec_module(gp)
cal=json.load(open('experiments/results/calib-potholepaper26-fit.json')); D=gp.data(cal); POT=gp.POT
rows=[]
for r in csv.DictReader(open('experiments/results/g2-potholepaper26-ground_position.csv')): rows.append(r)
def perbox(kept_by):
    o={}
    for s,K in kept_by.items():
        n=Counter(l for m in K for l in m['labels'])
        for m in K:
            c=Counter(m['labels'])
            for l,k in m['lk']: o.setdefault((s,(k-1)//10),[]).append((c[l]/len(m['labels']),c[l]/n[l]))
    return o
def merge(ds,r,same):
    kept=[]
    for d in sorted(ds,key=lambda d:-d['c']):
        c=[(np.linalg.norm(m['p']-d['p']),i) for i,m in enumerate(kept) if not(same and d['k'] in m['ks'])]; c=[x for x in c if x[0]<r]
        if c: m=kept[min(c)[1]]; m['labels'].append(d['l']); m['ks'].add(d['k']); m['lk'].append((d['l'],d['k']))
        else: kept.append(dict(p=d['p'],labels=[d['l']],ks={d['k']},lk=[(d['l'],d['k'])]))
    return kept
def go(v,rad): pos,same=gp.VER[v]; return {s:merge([dict(d,p=d[pos]) for d in D[s]['O']],rad[s] if isinstance(rad,dict) else rad,same) for s in POT}
def F(o,keys=None):
    a=np.array([x for k in (keys or o) for x in o[k]]); p,r=a.mean(0); return p,r,2*p*r/(p+r)
S={'none':go('A vehicle',0)}
for r in rows:
    if r['version']!='published': S[r['version'][0]+(' 15' if r['radius']=='15 m' else ' chosen')]=go(r['version'],json.loads(r['radii']) if r['radii'] else 15.)
pub={s:[] for s in POT}
for s in POT:
    kept=[]
    for d in sorted(D[s]['O'],key=lambda d:-d['c']):
        t=next((m for m in kept if np.linalg.norm(m['p']-d['pub'])<15),None)
        if t: t['labels'].append(d['l']); t['lk'].append((d['l'],d['k']))
        else: kept.append(dict(p=d['pub'],labels=[d['l']],lk=[(d['l'],d['k'])]))
    pub[s]=kept
S['published']=pub; O={k:perbox(v) for k,v in S.items()}; res={}
for k,v in S.items():
    m=defaultdict(int)
    for s in POT:
        for a,b in gp.g2.measures(v[s],D[s]['n']).items(): m[a]+=b
    p,r,f=F(O[k]); res[k]=dict(M=m['M'],D=m['D'],W=m['W'],P=round(p,3),R=round(r,3),F1=round(f,3),abs_err=sum(abs(len(v[s])-D[s]['n']) for s in POT),per={s:[len(v[s]),round(F(perbox({s:v[s]}))[2],3)] for s in POT}); print(k,res[k])
keys=sorted(O['none']); rng=np.random.default_rng(36); idx=[[keys[i] for i in rng.integers(0,len(keys),len(keys))] for _ in range(4000)]
bs={k:np.array([F(o,i)[2] for i in idx]) for k,o in O.items()}; cmp={}
for a,b in (('D chosen','none'),('B chosen','none'),('D chosen','B chosen'),('D chosen','published'),('B 15','published'),('D chosen','C chosen')):
    q=np.percentile(bs[a]-bs[b],[2.5,97.5]); cmp[f'{a} - {b}']=[round(res[a]['F1']-res[b]['F1'],3)]+[round(float(x),3) for x in q]; print(a,'-',b,cmp[f'{a} - {b}'])
curve={v[0]:{r:round(F(perbox(go(v,float(r))))[2],3) for r in gp.RAD} for v in list(gp.VER)[1:]}
for k,v in curve.items(): print(k,v)
n=Counter(); 
for s in POT: n.update(Counter(d['l'] if 0 else (s,d['l']) for d in D[s]['O']))
print('keyframes per pothole',Counter(n.values()), 'boxes',sum(n.values()))
json.dump(dict(schemes=res,differences=cmp,curve=curve,sightings={str(k):v for k,v in Counter(n.values()).items()}),open('experiments/results/g2-potholepaper26-ground_position_checks.json','w'),indent=1)
