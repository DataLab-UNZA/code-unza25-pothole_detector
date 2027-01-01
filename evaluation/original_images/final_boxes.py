"""Everything that is blurred in the original frames: plates, faces, and the head of every person found."""
from choose import *
def final():
    C=chosen(); P=dict(map(json.loads,open(os.path.dirname(os.path.abspath(__file__))+'/persons2.jsonl')))
    for p,o in P.items():
        for c,s,x0,y0,x1,y1 in o:
            h,w=y1-y0,x1-x0
            if c==1:      # a motorcycle's plate is too small to find: blur the band where it hangs, unless the frame has it
                if 24<=h<=300 and not any(k[0]==2 and iou(k[2:],[x0,y0,x1,y1])>.5 for k in o): C[p].append([x0,y0+.3*h,x1,y0+.68*h])
                continue
            if c==2:
                if w<=40: C[p].append([x0,y0,x1,y1])
                continue
            if h<24 or h>520: continue
            r=min(.24*h,.9*w) if h>1.3*w else .35*h; m=(x0+x1)/2; u=min(w/2,max(.75*r,.3*w)); b=[m-u,y0-.02*h,m+u,y0+r]
            if not any(iou(b,q)>.85 and (q[2]-q[0])>=.7*(b[2]-b[0]) for q in C[p]): C[p].append(b)
    return C
