import pickle,sys,itertools,collections; sys.path.insert(0,'.')
from labels import *; from net import *; from settle import M,s,g,w,la,lo,sure,D,fr,FPS,by,out,miss,n,ix
X,_=load(); T=pickle.load(open('look2.pkl','rb')); P=[[np.load(f'net{k}.npz')[a] for a in ('arr_0','arr_1','arr_2','arr_3')] for k in range(3)]
from read import NUM
kind={o[1]:a for a,(o,x) in enumerate(T)}; pos={}; rep={}
def near(J,c,t): 
    return sorted((abs(t-a),a,i) for a,i in by[(J,c)] if sure[i] and abs(t-a)>0)
def solve(J,c,t,i,old,est):
    N=[x for x in near(J,c,t) if x[0]<=300][:8]
    text_ok=s[i]>-1.5
    if text_ok:
        best=None
        for nd in (1,2,3):
            q=np.mean([fwd(p,patches(X[i:i+1],left(nd)))[1][0][NUM][:,:10] for p in P],0); top=[[(q[j,d],d) for d in np.argsort(-q[j])[:3] if q[j,d]>.004] for j in range(16)]
            B=[(0.,'')]
            for j in range(16): B=sorted(((a+np.log(v),b+str(d)) for a,b in B for v,d in top[j]),reverse=True)[:6000]
            for a,b in B:
                p=(-int(b[:8])/1e6,int(b[8:])/1e6); a+=6*s[i]*(nd!=n[i])
                if nd!=n[i]: continue
                bad=sum(D(p,(la[k],lo[k]))>42*dt+12 for dt,_,k in N)
                v=a-8*bad/max(1,len(N))*len(N)**.5
                if not (-18.6<p[0]<-8 and 21.8<p[1]<33.9): v-=40
                if best is None or v>best[0]: best=(v,p,bad,a)
        if best and best[2]==0 and best[3]>-9 and N: return 'read',best[1]
    a=[x for x in N if x[1]<t][:1]; b=[x for x in N if x[1]>t][:1]
    if a and b:
        f=(t-a[0][1])/(b[0][1]-a[0][1]); i0,i1=a[0][2],b[0][2]; gap=b[0][1]-a[0][1]
        e=(la[i0]+f*(la[i1]-la[i0]),lo[i0]+f*(lo[i1]-lo[i0])); okold=all(D(old,(la[k],lo[k]))<=42*dt+12 for dt,_,k in N)
        if est and okold: return 'est-kept',old          # estimated from every keyframe, closer in time than the saved frames
        return ('est-new' if gap<=60 else 'est-far'),e
    okold=all(D(old,(la[k],lo[k]))<=42*dt+12 for dt,_,k in N); return ('est-kept' if okold and N else 'est-unchecked'),old
F=[]
for J,id_,i,est,old,new,d,c in out:
    m=M[i]; t=fr(m[2])/FPS[J]
    if d<.3: F.append((J,id_,i,'read',old,old,c)); continue
    if c=='sure': F.append((J,id_,i,'read',old,new,c)); continue
    how,p=solve(J,m[1],t,i,old,est); F.append((J,id_,i,how,old,p,c))
    a=kind.get(id_); print(a,how,'%.6f %.6f'%p,'old %.0fm'%D(p,old)) if a is not None and (a<91 or how!='read') else None
pickle.dump(F,open('final.pkl','wb')); print(collections.Counter(f[3] for f in F)); d=np.array([D(f[4],f[5]) for f in F]); print([(t,int((d>t).sum())) for t in (.3,5,15,30,100,1000,10000)])
