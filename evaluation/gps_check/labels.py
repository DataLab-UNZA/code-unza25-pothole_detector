import json,os,glob,re,numpy as np
W=os.path.dirname(os.path.abspath(__file__)); R=os.path.join(W,'../../work/2026/code-unza25-pothole_detector/backend/data/jobs')
def load():
    X,M=[],[]
    for f in sorted(glob.glob(W+'/s-*.npz')):
        J=os.path.basename(f)[2:-4]; z=np.load(f); lab={}
        for q in glob.glob(f'{R}/{J}/clips/*/detections.geojson'):
            c=q.split('/')[-2]
            for g in json.load(open(q))['features']:
                v=g['properties']; lab[(c,os.path.basename(v['frame_image_path']))]=v
        for i,p in enumerate(z['p']):
            c,_,n=p.split('/')[-3:]; M.append((J,c,n,lab.get((c,n))))
        X.append(z['x'])
    return np.concatenate(X),M
