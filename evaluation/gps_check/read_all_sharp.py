"""Read the sharp strip of EVERY marker and compare it with the position it will have (list, else the position on the map)."""
import csv,os,json,pickle,time,cv2,numpy as np,collections,sys; sys.path.insert(0,'.')
from labels import R; from read import read
z=np.load('overlay_reader.npz'); N=[z[k].astype(np.float32) for k in ('w1','b1','w2','b2')]; rows={r['id']:r for r in csv.DictReader(open('positions-20261231.csv'))}
cor={l.split(',')[0]:l.strip().split(',')[2] for l in open('sharp.csv')}; I=[];P=[];X=[];JJ=[]
for J in sorted(os.listdir(R)):
    if J=='chipata-20260616' or not os.path.isfile(f'{R}/{J}/detections.geojson'): continue
    for f in json.load(open(f'{R}/{J}/detections.geojson'))['features']:
        q=f['properties']; i=q['id']; im=cv2.imread(f'sharp/{i}.jpg',0)
        if im is None: print('no strip',J,i); continue
        s=cv2.resize(im[:im.shape[0]//2],(218,25),interpolation=cv2.INTER_LINEAR); x=np.zeros((24,360),np.uint8); x[:,:216]=s[:24,:216]; X.append(x); I.append(i); JJ.append(J); r=rows.get(i); P.append((float(r['latitude']),float(r['longitude'])) if r else (q['latitude'],q['longitude']))
X=np.stack(X); res=[read(N,X[a:a+2000]) for a in range(0,len(X),2000)]; s,g,w=(np.concatenate([r[k] for r in res]) for k in range(3))
la=-np.array([int(''.join(map(str,d[:8]))) for d in g])/1e6; lo=np.array([int(''.join(map(str,d[8:]))) for d in g])/1e6; P=np.array(P)
d=np.hypot((la-P[:,0])*110700,(lo-P[:,1])*111320*np.cos(np.radians(la))); same=(np.abs(la-P[:,0])<2e-6)&(np.abs(lo-P[:,1])<2e-6); inl=np.array([i in rows for i in I]); text=s>-1.5
c=collections.Counter((('in list' if a else 'not in list'),'no text' if not t else 'same' if b else 'different') for a,t,b in zip(inl,text,same)); print(c)
D=[k for k in range(len(I)) if text[k] and not same[k]]; print('different, not in list',sum(not inl[k] for k in D))
for k in D:
    if not inl[k]: print(JJ[k],I[k],P[k],'sharp',la[k],lo[k],round(float(d[k])),'weakest',round(float(w[k]),2),'same frame',cor.get(I[k]))
pickle.dump([(I[k],JJ[k],tuple(P[k]),(la[k],lo[k]),float(w[k]),bool(inl[k])) for k in D],open('differ.pkl','wb')); NT=[I[k] for k in range(len(I)) if not text[k]]; json.dump(NT,open('no_text_sharp.json','w'))
S=[]
for n,k in enumerate(sorted(D,key=lambda k:not inl[k])[:48]):
    im=cv2.imread(f'sharp/{I[k]}.jpg'); im=im[:im.shape[0]//2]; im=cv2.resize(im,(640,74),interpolation=3); cv2.putText(im,str(n),(2,12),0,.45,(0,255,255),1); S.append(im); print(n,I[k],'list' if inl[k] else 'map',tuple(P[k]))
if len(S)%2: S.append(np.zeros_like(S[0]))
cv2.imwrite('m_differ.png',np.vstack([np.hstack(S[a:a+2]) for a in range(0,len(S),2)]))
