"""Experiment 2 (session 36): leave out detections that cannot be potholes, then score again. From the repository root:
  python3 experiments/scripts-potholepaper26-filter_detections.py
Rules, set from the pictures and from the application, without looking at any score:
  bonnet  the centre of the box lies below the row where the vehicle's bonnet or dashboard starts; the row was read
          from the median picture of each trip (share of the frame height, table BONNET); no bonnet is visible in the
          August 2026 Lusaka and Chilanga frames, so nothing is masked there;
  large   the box covers more than a tenth of the frame (the application's rule in Compare periods).
Output: experiments/results/filter-potholepaper26-detections.csv; the published result files are not changed."""
import csv, glob, importlib.util, json, contextlib, io
from collections import defaultdict
def mod(n,p):
    s=importlib.util.spec_from_file_location(n,p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
ev=mod('ev','experiments/scripts-potholepaper26-evaluate_detectors.py'); gp=mod('gp','experiments/scripts-potholepaper26-ground_position.py')
BONNET={'lusaka_driving:lusaka':.856,'chilanga_undp_unipod_workshop':1.0}; DEFAULT=.833
row=lambda unit:next((v for k,v in BONNET.items() if k in unit),DEFAULT)
def ok(b,w,h,line,rule):   # b = x, y, w, h
    return not(('bonnet' in rule and b[1]+b[3]/2>line*h) or ('large' in rule and b[2]*b[3]>.1*w*h))
RULES={'none':(),'bonnet':('bonnet',),'large':('large',),'both':('bonnet','large')}
if __name__=='__main__':
    G='experiments/results/gt-potholepaper26-test-final.json'; g=json.load(open(G))
    with contextlib.redirect_stdout(io.StringIO()): cg=ev.COCO(G)
    unit={r['frame_id']:r['unit'] for r in csv.DictReader(open('datasets/evalset/db-potholepaper26-evalset-split.csv'))}
    im={i['frame_id']:i for i in g['images']}; ids=[i['id'] for i in g['images']]; byi=defaultdict(list); back={i['id']:i for i in g['images']}
    lost=0
    for a in g['annotations']:
        byi[a['image_id']].append(a); i=back[a['image_id']]
        if not a['iscrowd'] and not ok(a['bbox'],i['width'],i['height'],row(unit[i['frame_id']]),RULES['both']): lost+=1
    print('annotated potholes the rules would hide:',lost); out=[]
    for p in sorted(glob.glob('experiments/results/dets-potholepaper26-*.json')):
        m=p.split('dets-potholepaper26-')[1][:-5].replace('potholepaper26-',''); d=[x for x in json.load(open(p))['detections'] if x['frame_id'] in im]
        for rn,r in RULES.items():
            k=[dict(x,image_id=im[x['frame_id']]['id']) for x in d if ok(x['bbox'],im[x['frame_id']]['width'],im[x['frame_id']]['height'],row(unit[x['frame_id']]),r)]
            by=defaultdict(list)
            for x in k: by[x['image_id']].append(x)
            s,n=ev.match(byi,by,ids); P,R,_=ev.pr_at(s,n,.4); bp,br,bf,t=ev.best_f1(s,n); m50,m95=ev.coco_map(cg,k,ids)
            out.append(dict(model=m,rule=rn,dets_040=sum(x['score']>=.4 for x in k),tp_040=sum(t for c,t in s if c>=.4),P=round(P,4),R=round(R,4),thr=t,bestP=round(bp,4),bestR=round(br,4),bestF1=round(bf,4),mAP50=round(m50,4),mAP50_95=round(m95,4)))
            if rn in('none','both'): print(out[-1])
    with open('experiments/results/filter-potholepaper26-detections.csv','w',newline='') as f: w=csv.DictWriter(f,fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
    cal=json.load(open('experiments/results/calib-potholepaper26-fit.json')); D=gp.data(cal); dd={r['item_id']:r['boxes'] for r in map(json.loads,open(gp.g2.DETS))}
    print('G2 default detections at 0.4:',{rn:sum(ok((b[0],b[1],b[2]-b[0],b[3]-b[1]),2560,1440,DEFAULT,r) for i,v in dd.items() if i[:5] in gp.SID for b in v) for rn,r in RULES.items()})
