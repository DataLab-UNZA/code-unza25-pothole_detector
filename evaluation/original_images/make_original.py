"""Blurred copies of the original frames of all markers on the map: original/<trip>/original/<marker id>.webp. Resumes."""
from final_boxes import *; import sys,time; sys.path.insert(0,os.path.expanduser('~/mnt/Projects/work/2026/code-unza25-pothole_detector/backend')); import blur_plates as bp
from concurrent.futures import ThreadPoolExecutor
F=final(); T=time.time(); ids={}
for J in {p.split('/')[0] for p in F}:
    for f in json.load(open(R+J+'/detections.geojson'))['features']:
        q=J+'/'+f['properties']['frame_image_path']
        if q in F: ids[q]=f['properties']['id']
assert len(ids)==len(F)==9514
def go(p):
    o=f"original/{p.split('/')[0]}/original/{ids[p]}.webp"
    if os.path.exists(o) or time.time()-T>160: return
    im=cv2.imread(R+p); [bp.blur(im,b) for b in F[p]]
    os.makedirs(os.path.dirname(o),exist_ok=True); b=cv2.imencode('.webp',im,[cv2.IMWRITE_WEBP_QUALITY,55])[1].tobytes(); open(o+'.t','wb').write(b); os.replace(o+'.t',o)
with ThreadPoolExecutor(4) as e: list(e.map(go,sorted(F)))
n=sum(len([x for x in f if x.endswith('.webp')]) for _,_,f in os.walk('original')); print(n,'of',len(F))
if n==len(F):
    json.dump({ids[p]:[[round(float(v),1) for v in b] for b in F[p]] for p in F if F[p]},open('original_boxes-PRIVATE.json','w'))
