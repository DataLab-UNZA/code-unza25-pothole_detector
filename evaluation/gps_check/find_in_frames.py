"""Search the original frames of the markers on the map for number plates and faces (same detectors as blur_plates.py, on
overlapping parts of the frame as well as the whole). Resumes; writes frames.jsonl. Private: frames are not blurred yet."""
import sys,os,json,time,cv2,numpy as np; sys.path.insert(0,'.')
from labels import R; B=os.path.abspath(R+'/../..'); sys.path.insert(0,B)
import blur_plates as bp; from services.surveys import hidden_rules; from pathlib import Path; from concurrent.futures import ProcessPoolExecutor
S=None
def init():
    global S; import onnxruntime as ort; o=ort.SessionOptions(); o.intra_op_num_threads=1; cv2.setNumThreads(1)
    S=(ort.InferenceSession(bp.model(bp.PLATE),o,providers=['CPUExecutionProvider']),cv2.FaceDetectorYN.create(bp.model(bp.FACE),'',(320,320),0.4))
def one(a):
    key,p=a; im=cv2.imread(p); 
    if im is None: return key,None
    im=bp.without_drawing(im); r=[]
    for x,y,w,h in ((0,0,960,540),(0,130,400,300),(280,130,400,300),(560,130,400,300)):   # the road scene, not the sky
        t=im[y:y+h,x:x+w]
        for k,f in (('plate',bp.find_plates(S[0],t)),('face',bp.find_faces(S[1],t))): r+=[[k,round(s,2),*[round(v+o,1) for v,o in zip(b,(x,y,x,y))]] for b,s in f if s>=(.15 if k=='plate' else .4)]
    return key,r
if __name__=='__main__':
    os.makedirs(bp.MODELS,exist_ok=True); bp.model(bp.PLATE); bp.model(bp.FACE); T0=time.time(); done=set()
    if os.path.exists('frames.jsonl'): done={json.loads(l)[0] for l in open('frames.jsonl')}
    A=[]
    for J in sorted(os.listdir(R)):
        if J=='chipata-20260616' or not os.path.isfile(f'{R}/{J}/detections.geojson'): continue
        D=[f['properties'] for f in json.load(open(f'{R}/{J}/detections.geojson'))['features']]; h=hidden_rules(D)
        A+=sorted({(J+'/'+d['frame_image_path'],f"{R}/{J}/{d['frame_image_path']}") for d in D if d['id'] not in h})
    todo=[a for a in A if a[0] not in done]; n=0
    with ProcessPoolExecutor(max(2,(os.cpu_count() or 4)//2),initializer=init) as ex, open('frames.jsonl','a') as f:
        for i in range(0,len(todo),40):
            if i%400==0: print(len(done)+n,'of',len(A),flush=True)
            if len(sys.argv)>1 and time.time()-T0>float(sys.argv[1]): break
            for k,r in ex.map(one,todo[i:i+40]): f.write(json.dumps([k,r])+'\n'); n+=1
            f.flush()
    print('frames',len(A),'done',len(done)+n,'this time',n,round(time.time()-T0),'s',flush=True)
    if len(done)+n>=len(A): print('FINISHED')
