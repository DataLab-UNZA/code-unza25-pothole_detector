"""Positions read by eye from the strips (session 31) and a check of the dates; writes positions.csv and times.csv."""
import pickle,sys,csv,collections,datetime as dt; sys.path.insert(0,'.')
from labels import *; from net import *
F=pickle.load(open('final.pkl','rb')); T=pickle.load(open('look2.pkl','rb')); M=pickle.load(open('read.pkl','rb'))[0]; X,_=load()
EYE={140:(-13.695270,32.652844),156:(-15.851945,28.464815),80:(-15.392297,28.326998),147:(-14.911540,28.077478),69:(-15.407314,28.329411),70:(-15.407326,28.329480),56:(-15.438104,28.305876),64:(-15.859005,28.470431),74:(-15.378687,28.338293),42:(-15.385063,28.338477),65:(-13.636656,32.657532)}
eye={T[a][0][1]:p for a,p in EYE.items()}; D=lambda a,b: float(np.hypot((a[0]-b[0])*110700,(a[1]-b[1])*111320*np.cos(np.radians(a[0])))); R2=[]
P=[[np.load(f'net{k}.npz')[a] for a in ('arr_0','arr_1','arr_2','arr_3')] for k in range(3)]; q=[]
for a in range(0,len(X),3000): q.append(np.mean([fwd(p,patches(X[a:a+3000],[RIGHT[j] for j in (0,1,3,4,6,7,8,9,11,12,14,15,17,18)]))[1][:,:,:10] for p in P],0))
q=np.concatenate(q); g=q.argmax(2); w=q.max(2).min(1); det={}
for J in {f[0] for f in F}:
    for f in json.load(open(f'{R}/{J}/detections.geojson'))['features']: det[f['properties']['id']]=f['properties']
c=collections.Counter(); far=[]
for J,i_,i,how,old,new,_ in F:
    if i_ in eye: how,new='read',eye[i_]
    s=''.join(map(str,g[i])); t=None
    try: t=dt.datetime(int(s[4:8]),int(s[2:4]),int(s[:2]),int(s[8:10]),int(s[10:12]),int(s[12:]))
    except ValueError: pass
    o=det[i_].get('timestamp'); 
    try: k=abs((t-dt.datetime.fromisoformat(o)).total_seconds()) if t and w[i]>.95 else None
    except Exception: k=-1
    c['unread' if k is None else 'old unparsable' if k==-1 else 'same' if k==0 else '<=10s' if k<=10 else '<=60s' if k<=60 else '<=1h' if k<=3600 else 'over 1 h']+=1
    if k is not None and (k==-1 or k>60): far.append((J,i_,o,str(t),k))
    R2.append((J,i_,i,how,*old,*new,round(D(old,new),1)))
print(c); print(far[:12],len(far)); print(collections.Counter(r[3] for r in R2)); d=np.array([r[8] for r in R2]); print({t:int((d>t).sum()) for t in (.3,5,15,30,100,1000,10000)},d.max())
pickle.dump((R2,far),open('final2.pkl','wb'))
