import pickle,json,os,numpy as np
J=os.path.expanduser('~/mnt/Projects/work/2026/code-unza25-pothole_detector/backend/data/jobs')
R=pickle.load(open('trk.pkl','rb'))
for job,c,cut in (('lusaka-20230716','20230718134455_000169',102),('lusaka-20230526','20230527084936_000657',283),('lusaka-20230716','20230725181231_000201',42),('lusaka-20260628','20260703013150_000028',None)):
    L=np.array([p[:2] for p in json.load(open(f'{J}/{job}/clips/{c}/track.geojson'))['features'][0]['geometry']['coordinates']])*[107300,110600]
    if cut is None: cut=int(np.argmax(np.hypot(*np.diff(L,axis=0).T)))+1
    P=np.concatenate([np.array([p[:2] for p in l]) for k,(O,M) in R.items() if k!=job for l in M])*[107300,110600]
    P=P[(np.abs(P-L.mean(0))<9000).all(1)]
    dist=np.array([np.hypot(*(P-q).T).min() for q in L])
    a=dist[:cut];b=dist[cut:cut+150]
    w=[(k,round(float(np.median(dist[k:k+20])))) for k in range(0,cut+60,20)]
    print(c,'cut',cut,'before: median',round(float(np.median(a))),'within 15 m',round(float((a<15).mean()),2),'after',round(float(np.median(b))),round(float((b<15).mean()),2),w)
