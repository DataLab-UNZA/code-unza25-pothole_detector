import pickle,sys,collections,csv; sys.path.insert(0,'.')
from labels import *
M,s,g,w,sp,n,pd,la,lo=pickle.load(open('read.pkl','rb'))
def D(a,b): return float(np.hypot((a[0]-b[0])*110700,(a[1]-b[1])*111320*np.cos(np.radians(a[0]))))
fr=lambda f:int(f[6:12]); FPS={J:json.load(open(f'{R}/{J}/stats.json'))['fps'] for J in {m[0] for m in M}}
by=collections.defaultdict(list)
for i,m in enumerate(M): by[(m[0],m[1])].append((fr(m[2])/FPS[m[0]],i))
sure=(w>.99)&(s>-.1); odd=np.zeros(len(M),int); has=np.zeros(len(M),bool)
def far(t,p,L,k):   # number of near-in-time confident neighbours that p cannot be reached from, and how many there were
    c=[(abs(t-L[j][0]),L[j][1]) for j in range(max(0,k-4),min(len(L),k+5)) if j!=k and sure[L[j][1]] and abs(t-L[j][0])<=60]
    return sum(D(p,(la[i],lo[i]))>50*dt+15 for dt,i in c),len(c)
for L in by.values():
    L.sort()
    for k,(t,i) in enumerate(L):
        a,b=far(t,(la[i],lo[i]),L,k); has[i]=b>0; odd[i]=a*2>b
print('frames',len(M),'sure',sure.sum(),'sure but odd against neighbours',(sure&(odd>0)).sum(),'unsure',(~sure).sum())
ix={(m[0],m[1],m[2]):i for i,m in enumerate(M)}; out=[]; cl=collections.Counter(); E=[]; miss=[]
for J in sorted(FPS):
    for f in json.load(open(f'{R}/{J}/detections.geojson'))['features']:
        q=f['properties']; pr=q['frame_image_path'].split('/'); i=ix.get((J,pr[1],pr[-1])) if pr[0]=='clips' else None
        if i is None: miss.append((J,q['id'],q['frame_image_path'])); continue
        old=(q['latitude'],q['longitude']); new=(la[i],lo[i]); d=D(old,new); est=bool(q.get('gps_interpolated'))
        kind='same' if d<.3 else 'moved'; c=('sure' if sure[i] else 'unsure')+(' odd' if odd[i] else '')
        cl[(kind,'est' if est else 'ocr',c)]+=1; out.append((J,q['id'],i,est,old,new,d,c))
print('published',len(out)+len(miss),'no frame',miss); 
for k,v in sorted(cl.items()): print(k,v)
mv=[o for o in out if o[6]>=.3 and o[7]=='sure']; dd=np.array([o[6] for o in mv]); print('moved sure',len(dd),[(t,int((dd>t).sum())) for t in (5,15,30,100,1000,10000)],dd.max())
pickle.dump((out,miss),open('settled.pkl','wb'))
import cv2; X,_=load(); T=[o for o in out if o[7]!='sure']; print('to look at',len(T)); rows=[]
for a,o in enumerate(T[:200]):
    i=o[2]; print(a,o[0],o[1],o[3],'old',o[4],'new',o[5],round(o[6]),o[7],round(float(w[i]),2),round(float(s[i]),2)) if a<0 else None
pickle.dump([(o,X[o[2]]) for o in T],open('look.pkl','wb'))
