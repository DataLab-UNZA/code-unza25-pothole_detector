"""Figures for the paper on the position check. Uses final2.pkl, look.pkl and look2.pkl of the check, and the job folders.
Give the answers of the project lead as an argument to leave out the corrections that he marked wrong."""
import sys,pickle,csv,json,os,collections; sys.path.insert(0,'.')
from labels import R; import numpy as np
sys.path.insert(0,os.path.abspath(R+'/../..'))
from services.admin_areas import lookup; from services.surveys import hidden_rules
R2,_=pickle.load(open('final2.pkl','rb')); no=set(open('no_text.txt').read().split())
wrong={r['id'] for r in csv.DictReader(open(sys.argv[1])) if r['answer']=='wrong'} if len(sys.argv)>1 else set()
looked={o[1] for o,_ in pickle.load(open('look2.pkl','rb'))}
det={J:{f['properties']['id']:f['properties'] for f in json.load(open(f'{R}/{J}/detections.geojson'))['features']} for J in sorted({r[0] for r in R2})}
tot=sum(map(len,det.values())); seen={r[1] for r in R2}
read=[r for r in R2 if r[3]=='read']; est=[r for r in R2 if r[3]!='read']
print('markers',tot,'| frame not kept',tot-len(R2),'| no GPS text',len(no),'| text there but not legible, still estimated',sum(r[1] not in no for r in est),'| compared with their text',len(read))
print('settled by software',sum(r[1] not in looked for r in R2),'| strips looked at by eye',len(looked),'| marked wrong by the project lead',len(wrong))
T=(30,100,1000); was=lambda r:'estimated' if det[r[0]][r[1]].get('gps_interpolated') else 'read'
C=collections.defaultdict(lambda:[0]*4)
for r in read:
    if r[1] in wrong: continue
    for k in (('all',was(r)),(r[0],was(r))):
        C[k][0]+=1
        for i,t in enumerate(T): C[k][i+1]+=r[8]>t
print('by how the position was made: markers compared, over 30 m, 100 m, 1 km'); [print('  ',k[1],C[k]) for k in (('all','read'),('all','estimated'))]
print('blank or illegible frames whose estimate moved over 30 m, 100 m, 1 km',[sum(r[8]>t for r in est) for t in T])
print('run | read: n,30,100,1000 | estimated: n,30,100,1000')
for J in det: print('  ',J,C[(J,'read')],C[(J,'estimated')])
hid=set(); [hid.update(hidden_rules(list(d.values()))) for d in det.values()]
A=collections.Counter(); B=collections.Counter(); D=[]
for r in R2:
    if r[8]<.3 or r[1] in wrong: continue
    a,b=lookup(r[4],r[5]),lookup(r[6],r[7])
    for k in ('province','district','constituency','ward'):
        if a[k]!=b[k]: A[k]+=1; B[k]+=r[1] not in hid
    if a['district']!=b['district']: D.append((r[0],r[1],a['district'],b['district'],round(r[8]),'shown' if r[1] not in hid else 'hidden'))
print('area changes, all',dict(A),'shown',dict(B)); print('district changes'); [print('  ',*d) for d in sorted(D)]
