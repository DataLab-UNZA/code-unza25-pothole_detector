"""Close-up photos, made exactly as the app makes them, of (a) every hand-labelled pothole box and (b) every box of the app's
detector at 0.4 or more in the 1,124 published test frames of the Zambian Dashcam Pothole Evaluation Set. Reads the blurred
frames only. Run from the paper repository: python3 <this file> <output folder>"""
import cv2,json,csv,sys,os
O=sys.argv[1];P='datasets/evalset/'
def draw(im,b,s):
    x1,y1,x2,y2=[int(v) for v in b];cv2.rectangle(im,(x1,y1),(x2,y2),(0,0,255),3)
    cv2.putText(im,f"Pothole {s:.2f}",(x1,max(20,y1-8)),cv2.FONT_HERSHEY_SIMPLEX,.8,(0,0,255),2);return im
def crop(a,b,pad=.6,ms=220,ow=360):  # the same arithmetic as _crop in backend/services/video_processor.py
    h,w=a.shape[:2];x1,y1,x2,y2=[int(v) for v in b];px=max((x2-x1)*pad,(ms-(x2-x1))/2,0);py=max((y2-y1)*pad,(ms-(y2-y1))/2,0)
    c=a[max(0,int(y1-py)):min(h,int(y2+py)),max(0,int(x1-px)):min(w,int(x2+px))]
    return cv2.resize(c,(ow,int(c.shape[0]*ow/c.shape[1]))) if c.shape[1]>ow else c
def iou(a,b):
    i=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return i/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-i) if i else 0
xy=lambda b:[b[0],b[1],b[0]+b[2],b[1]+b[3]]
g=json.load(open(P+'kaggle/release-v1/test/annotations_coco.json'));I={i['id']:i for i in g['images']};F={i['frame_id']:i for i in g['images']}
sp={r['frame_id']:r for r in csv.DictReader(open(P+'db-potholepaper26-evalset-split.csv'))}
G={};J=[]
for a in g['annotations']:
    f=I[a['image_id']]['frame_id'];G.setdefault(f,[]).append(a)
    J.append(dict(kind='labelled',id=f"g{a['id']}",frame=f,box=xy(a['bbox']),score='',iou='',cluster=int(a.get('cluster',False)),crowd=a['iscrowd']))
D=json.load(open('experiments/results/dets-potholepaper26-samdutse.json'))['detections'];n=0
for d in D:
    f=d['frame_id']
    if d['score']<.4 or f not in F:continue
    n+=1;m=max(G.get(f,[]),key=lambda a:iou(xy(a['bbox']),xy(d['bbox'])),default=None)
    J.append(dict(kind='detected',id=f"d{n}",frame=f,box=xy(d['bbox']),score=d['score'],iou=round(iou(xy(m['bbox']),xy(d['bbox'])),3) if m else 0,cluster='',crowd=m['iscrowd'] if m else ''))
os.makedirs(O+'/crops',exist_ok=True);w=csv.writer(open(O+'/key.csv','w',newline=''))
w.writerow(['photo','kind','frame','width','height','light','road_class','unit','x1','y1','x2','y2','score','best_iou','cluster','iscrowd'])
for j in J:
    im=cv2.imread(P+'blurred/frames/'+j['frame']+'.jpg')
    if im is None:print('missing',j['frame']);continue
    b=j['box'];h,wd=im.shape[:2];cv2.imwrite(f"{O}/crops/{j['id']}.jpg",crop(draw(im,b,j['score'] or .5),b),[cv2.IMWRITE_JPEG_QUALITY,80]);f=F[j['frame']]
    w.writerow([j['id'],j['kind'],j['frame'],wd,h,f['light'],f['road_class'],sp[j['frame']]['unit'],*b,j['score'],j['iou'],j['cluster'],j['crowd']])
print(len(J))
