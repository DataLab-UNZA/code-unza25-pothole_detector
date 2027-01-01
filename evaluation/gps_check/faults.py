import pickle,sys,csv,json,datetime as dt,collections,numpy as np; sys.path.insert(0,'.')
from labels import R
M,s,g,w,sp,n,pd,la,lo=pickle.load(open('read.pkl','rb'))
R2,_=pickle.load(open('final2.pkl','rb'))
0 and print(M[0],type(sp),sp[:3],pd[:2] if hasattr(pd,'__getitem__') else '',R2[0])
fx={r[2]:(r[6],r[7],r[3],r[1]) for r in R2 if r[2] is not None}
FPS={J:json.load(open(f'{R}/{J}/stats.json'))['fps'] for J in {m[0] for m in M}}
def T(c):
    try:return dt.datetime.strptime(c[:14],'%Y%m%d%H%M%S').timestamp()
    except: return None
by=collections.defaultdict(list); bad=0
for i,m in enumerate(M):
    t=T(m[1])
    key=(m[0],m[1]); t=int(m[2][6:12])/FPS[m[0]]
    p=fx.get(i)
    if p and p[2]=='read': by[key].append((t,p[0],p[1],p[3],i))
    elif not p and w[i]>.99 and s[i]>-.1: by[key].append((t,la[i],lo[i],None,i))
def D(a,b): return float(np.hypot((a[1]-b[1])*110700,(a[2]-b[2])*111320*np.cos(np.radians(a[1]))))
out=[]
for k,L in by.items():
    L.sort(); seg=[[L[0]]]
    for a,b in zip(L,L[1:]):
        if D(a,b)>55*(b[0]-a[0])+100: seg.append([])
        seg[-1].append(b)
    if len(seg)>1:
        print(k[0],k[1],[(len(x),sum(1 for y in x if y[3])) for x in seg][:60])
        for q,x in enumerate(seg):
            if len(x)<40:
                pv=seg[q-1][-1] if q else None; nx=seg[q+1][0] if q+1<len(seg) else None
                print('   ',M[x[0][4]][2],'n',len(x),'markers',[y[3] for y in x if y[3]],[round(v,6) for v in x[0][1:3]],'prev',pv and (round(x[0][0]-pv[0]),round(D(pv,x[0]))),'next',nx and (round(nx[0]-x[-1][0]),round(D(x[-1],nx))))
