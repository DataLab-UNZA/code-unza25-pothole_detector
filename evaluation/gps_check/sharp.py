"""Cut the GPS text of the markers out of the ORIGINAL full-size videos (reads the videos only; never changes them).
  python sharp.py [--moved] [--seconds N] FOLDER [FOLDER ...]     folders that hold the dashcam videos
--moved: only markers whose position changes. Resumes: strips already made in sharp/ are left out."""
import sys,os,csv,json,time,argparse,subprocess,cv2,numpy as np; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from labels import R,W; from concurrent.futures import ProcessPoolExecutor
OUT=W+'/sharp'
def cut(a):
    i,v,t,small=a
    try: r=subprocess.run(['ffmpeg','-v','error','-ss',f'{max(0,t-.001):.3f}','-i',v,'-frames:v','1','-f','image2pipe','-c:v','bmp','-'],capture_output=True,timeout=90)
    except subprocess.TimeoutExpired: return i,'timeout',0
    im=cv2.imdecode(np.frombuffer(r.stdout,np.uint8),1) if r.stdout else None
    if im is None: return i,'unreadable',0
    k=im.shape[1]/960; h=im.shape[0]; y0,y1=round(h-26*k),round(h-1*k); l,q=im[y0:y1,:round(218*k)],im[y0:y1,round(816*k):]
    s=cv2.imread(small,0); c=0
    if s is not None:                       # is it the same frame as the saved small copy?
        g=cv2.cvtColor(cv2.resize(im,(960,540),interpolation=cv2.INTER_AREA),6); c=float(np.corrcoef(g[60:500:3,::3].ravel(),s[60:500:3,::3].ravel())[0,1])
    b=np.zeros_like(l); b[:,:q.shape[1]]=q[:,:l.shape[1]]; cv2.imwrite(f'{OUT}/{i}.jpg',np.vstack([l,b]),[1,88]); return i,im.shape[1],round(c,3)
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--moved',action='store_true'); p.add_argument('--seconds',type=float,default=1e9); p.add_argument('folders',nargs='+'); a=p.parse_args(); os.makedirs(OUT,exist_ok=True); T0=time.time()
    have={}
    for F in a.folders:
        if not os.path.isdir(os.path.expanduser(F)): sys.exit(f'Folder not found: {F}\nIs the external drive plugged in? Nothing was changed.')
        for d,_,fs in os.walk(os.path.expanduser(F)):
            for f in fs:
                if f.upper().endswith('.MP4') and not f.startswith('.'): have.setdefault(f[:-4],d+'/'+f)
    print(len(have),'videos found',flush=True); mv={r['id'] for r in csv.DictReader(open(W+'/positions-20261231.csv'))}; todo=[]; n=nov=0
    for J in sorted(os.listdir(R)):
        if J=='chipata-20260616' or not os.path.isfile(f'{R}/{J}/detections.geojson'): continue
        fps=json.load(open(f'{R}/{J}/stats.json'))['fps']
        for f in json.load(open(f'{R}/{J}/detections.geojson'))['features']:
            q=f['properties']; c,fr=q['frame_image_path'].split('/')[1],q['frame_image_path'][-10:-4]
            if a.moved and q['id'] not in mv: continue
            n+=1
            if os.path.exists(f"{OUT}/{q['id']}.jpg"): continue
            if c not in have: nov+=1; continue
            todo.append((q['id'],have[c],int(fr)/fps,f"{R}/{J}/{q['frame_image_path']}"))
    print('markers',n,'to cut',len(todo),'video not found',nov,flush=True)
    with ProcessPoolExecutor(max(2,(os.cpu_count() or 4)//2)) as ex, open(W+'/sharp.csv','a') as o:
        for i in range(0,len(todo),40):
            if time.time()-T0>a.seconds: print('stopped at',i); break
            for r in ex.map(cut,todo[i:i+40]): o.write(','.join(map(str,r))+'\n')
            o.flush(); print(min(i+40,len(todo)),'of',len(todo),round(time.time()-T0),'s',flush=True)
        else: print('FINISHED')
