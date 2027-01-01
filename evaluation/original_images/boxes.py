import json,os,numpy as np,cv2,random,collections
S=os.path.dirname(os.path.abspath(__file__))+'/../potholeapp26-31-gps_check/'; R=os.path.expanduser('~/mnt/Projects/work/2026/code-unza25-pothole_detector/backend/data/jobs/')
def iou(a,b):
    w=min(a[2],b[2])-max(a[0],b[0]); h=min(a[3],b[3])-max(a[1],b[1])
    if w<=0 or h<=0: return 0
    i=w*h; return i/min((a[2]-a[0])*(a[3]-a[1]),(b[2]-b[0])*(b[3]-b[1]))
def merged():
    out={}
    for l in open(S+'frames.jsonl'):
        p,B=json.loads(l); k=[]
        for c,s,*b in sorted(B,key=lambda x:-x[1]):
            if b[3]>512 and (b[0]<225 or b[2]>810): continue        # the GPS text itself
            if any(iou(b,q[2])>.5 for q in k): continue
            k.append((c,s,b))
        out[p]=k
    return out
