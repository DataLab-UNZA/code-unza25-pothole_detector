import re
src=open('faults.py').read().split("by=collections")[0]
exec(src)
def D(a,b): return float(np.hypot((a[1]-b[1])*110700,(a[2]-b[2])*111320*np.cos(np.radians(a[1]))))
by=collections.defaultdict(list); cl=collections.defaultdict(list)
for i,m in enumerate(M):
    p=fx.get(i); t=(T(m[1]) or 0)+int(m[2][6:12])/FPS[m[0]]
    if p and p[2]=='read': r=(t,p[0],p[1],p[3],i)
    elif not p and w[i]>.99 and s[i]>-.1: r=(t,la[i],lo[i],None,i)
    else: continue
    by[m[0]].append(r); cl[m[0],m[1]].append(r)
print('speed field',sp[:5],'units like kmh')
for J,L in by.items():
    L.sort()
    for a,b in zip(L,L[1:]):
        if M[a[4]][1]!=M[b[4]][1]:
            d=D(a,b); 
            if d>45*max(b[0]-a[0],0)+700 and b[0]-a[0]<900: print('between clips',J,M[a[4]][1],M[b[4]][1],'dt',round(b[0]-a[0]),'d',round(d))
# frozen text: identical position for >=3 s while the displayed speed is >=20 km/h
fz=collections.Counter(); tot=collections.Counter(); ms=0;wmax=[]
for (J,c),L in cl.items():
    L.sort(); q=0
    while q<len(L):
        e=q
        while e+1<len(L) and L[e+1][1:3]==L[q][1:3]: e+=1
        du=L[e][0]-L[q][0]; sv=np.median([sp[x[4]] for x in L[q:e+1]])
        for x in L[q:e+1]:
            if x[3]:
                tot[J]+=1
                lag=(x[0]-L[q][0])*sv/3.6
                if sv>=20 and lag>30: fz[J]+=1; wmax.append((round(lag),x[3],J))
        q=e+1
print('markers whose text had stood still while the car had gone >30 m',dict(fz),sum(fz.values()),'over 100',sum(a[0]>100 for a in wmax),sorted(wmax)[-5:])
for c,J in (('20230725181231_000201','lusaka-20230716'),('20260703013150_000028','lusaka-20260628')):
    for x in cl[J,c]: print(c,M[x[4]][2],x[3],round(float(x[1]),6),round(float(x[2]),6),'kmh',sp[x[4]])
for J in by:
  for i,m in enumerate(M):
    if fx.get(i) and m[0]==J and fx[i][3] in('0878e61a0eb3',): 
        print(m[:3],fx[i],[ (M[x[4]][2],x[1],x[2]) for x in cl[m[0],m[1]]][:12])
