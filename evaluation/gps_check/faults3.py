src=open('faults2.py').read().split("print('speed field'")[0]; exec(src)
seen=0
for (J,c),L in cl.items():
    L.sort()
    for a,b in zip(L,L[1:]):
        dt_=b[0]-a[0]; v=max(sp[a[4]],sp[b[4]])/3.6; d=D(a,b)
        if d>1.6*max(v,3)*dt_+80 and dt_<30 or (d>34*dt_+300): print(J,c,M[a[4]][2],M[b[4]][2],a[3],b[3],'dt',round(dt_,1),'d',round(d),'kmh',sp[a[4]],sp[b[4]])
for c in ('20230725',):
    for (J,k),L in sorted(cl.items()):
        if k.startswith(c): print(k,len(L),L[0][1:4],L[-1][1:4])
for (J,k),L in sorted(cl.items()):
    if k.startswith('20260703'): print(k,len(L),L[0][1:4],L[-1][1:4])
ix={m[:3]:i for i,m in enumerate(M)}
import cv2,os
ids=['26f03a5ce90a','f6840b5e1792','d39c4379f12b','d91b47aed854','37f9c199259c','0878e61a0eb3']
for i in ids:
    for k,v in fx.items():
        if v[3]==i: print(i,M[k][:3],M[k][3]['latitude'],M[k][3]['longitude'],M[k][3]['timestamp'])
