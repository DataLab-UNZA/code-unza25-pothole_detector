"""People in the original frames (YOLO11n, COCO): the top of each person box is blurred too. Resumes."""
from choose import *; import sys,time,onnxruntime as ort
from concurrent.futures import ThreadPoolExecutor
S_=ort.InferenceSession(os.path.expanduser('~/mnt/Projects/work/2026/code-vlogs26-dashcam_vlog_pipeline/work/models/yolo11n-coco.onnx'),providers=['CPUExecutionProvider']); N=S_.get_inputs()[0]
sys.path.insert(0,os.path.expanduser('~/mnt/Projects/work/2026/code-unza25-pothole_detector/backend')); import blur_plates as bp
PL=ort.InferenceSession(bp.model(bp.PLATE),providers=['CPUExecutionProvider'])
def one(p):
    im=cv2.imread(R+p); q=np.full((640,640,3),114,np.uint8); out=[]
    for x0 in (0,320):                       # two halves at full size
        t=im[:,x0:x0+640]; q[:540]=t; x=q[:,:,::-1].transpose(2,0,1)[None].astype(np.float32)/255
        o=S_.run(None,{N.name:x})[0][0]; o=o.T if o.shape[0]<o.shape[1] else o
        o=np.concatenate([np.c_[o[:,:5],np.zeros(len(o))][o[:,4]>.15],np.c_[o[:,:4],o[:,7],np.ones(len(o))][o[:,7]>.2]])
        b=[[r[0]-r[2]/2,r[1]-r[3]/2,r[2],r[3]] for r in o[:,:4].tolist()]
        k=cv2.dnn.NMSBoxes(b,o[:,4].tolist(),.15,.7) if b else []
        out+=[[int(o[i,5]),round(float(o[i,4]),2),*[round(v,1) for v in (b[i][0]+x0,b[i][1],b[i][0]+b[i][2]+x0,b[i][1]+b[i][3])]] for i in np.array(k).flatten()]
    for m in [z for z in out if z[0]==1]:            # number plates of motorcycles: look again at three times the size
        x0,y0,x1,y1=[int(v) for v in (max(0,m[2]-8),max(0,m[3]-8),m[4]+8,m[5]+8)]; t=im[y0:y1,x0:x1]
        for b,s in bp.find_plates(PL,bp.without_drawing(cv2.resize(t,None,fx=3,fy=3,interpolation=cv2.INTER_CUBIC))): out.append([2,round(s,2),*[round(v/3+o,1) for v,o in zip(b,(x0,y0,x0,y0))]])
    return p,out
done={json.loads(l)[0] for l in open('persons2.jsonl')} if os.path.exists('persons2.jsonl') else set()
todo=[p for p in merged() if p not in done]; T=time.time(); lim=float(sys.argv[1]); n=0
with open('persons2.jsonl','a') as f:
    for p in todo:
        if time.time()-T>lim: break
        f.write(json.dumps(one(p))+'\n'); n+=1
print(len(done)+n,'of',len(done)+len(todo),round(n/(time.time()-T),1),'/s')
