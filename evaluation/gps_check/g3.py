import sys,csv,glob,cv2,numpy as np,collections; sys.path.insert(0,'.')
from read import read,NUM; 
B=sys.argv[1]; cap={r['crop_id']:r for r in csv.DictReader(open(B+'/datasets/evalset/kaggle/upload-v1/db-datalab26-zambia_dashcam_potholes-g3_crops.csv'))}
gt=list(csv.DictReader(open(B+'/experiments/results/g3-potholepaper26-groundtruth.csv')))
P=[[np.load(f'net{k}.npz')[a] for a in ('arr_0','arr_1','arr_2','arr_3')] for k in range(3)]
sh=collections.Counter(); X=[];G=[]
for r in gt:
    im=cv2.imread(f"{B}/datasets/evalset/g3/crops/{r['crop_id']}.jpg",0)
    if im is None or not r['lat'].startswith('S'): continue
    sh[im.shape]+=1; h=round(im.shape[0]*960/im.shape[1]); s=cv2.resize(im,(960,h),interpolation=cv2.INTER_LINEAR if len(sys.argv)<3 else cv2.INTER_AREA)
    s=cv2.imdecode(cv2.imencode('.jpg',s,[1,82])[1],0)
    if h<26: s=np.vstack([np.repeat(s[:1],26-h,0),s])
    s=s[-26:-2]; X.append(np.hstack([s[:,:216],s[:,816:]])); G.append(r)
print(sh,len(X)); X=np.stack(X); R=[read(p,X) for p in P]
T=collections.defaultdict(lambda:[0,0,0,0])
for i,r in enumerate(G):
    ds=sum(q[5][i] for q in R); v=[''.join(map(str,q[1][i])) for q in R]; v=collections.Counter(v).most_common(1)[0][0]
    la,lo=r['lat'][1:].replace('.',''),r['lon'][1:].replace('.',''); t=T[r['stratum']]; t[0]+=1; t[1]+=v[:8]==la; t[2]+=v[8:]==lo; t[3]+=v==la+lo
    if v!=la+lo and i%1==0: print(r['crop_id'],r['stratum'],la+lo,v,[round(float(q[2][i]),2) for q in R])
print(dict(T))
