import sys,types,json,re,math,collections,csv
from datetime import datetime as D
for m in ['cv2','pytesseract']: sys.modules[m]=types.ModuleType(m)
sys.path.insert(0,'.'); import gps_parser as g
rows=[json.loads(l) for l in open(sys.argv[1])]
raw=re.compile(r'(\d{14})_(\d{6})\.MP4$',re.I)
def hv(a,b):
    R=6371.0;la1,lo1,la2,lo2=map(math.radians,(a[0],a[1],b[0],b[1]))
    h=math.sin((la2-la1)/2)**2+math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return 2*R*math.asin(math.sqrt(h))
out=[];trips=collections.defaultdict(list)
for r in rows:
    f=r['file']; trip=f.split('/')[1]; m=raw.search(f)
    fmt=r['meta'].get('format',{}); vs=[s for s in r['meta'].get('streams',[]) if s['codec_type']=='video']
    p=g.parse_overlay_text(r['ocr'])
    rec=dict(trip=trip,file=f.split('/')[-1],path=f,locked='/RO/' in f,raw=bool(m),start=m.group(1) if m else '',
      duration_s=round(float(fmt.get('duration') or 0),1),width=vs[0]['width'] if vs else '',height=vs[0]['height'] if vs else '',
      fps=vs[0]['r_frame_rate'] if vs else '',size_gb=round(int(fmt.get('size',0))/1e9,3),
      lat=p.latitude if p else '',lon=p.longitude if p else '',speed_kmh=p.speed_kmh if p else '',
      viofo_text=bool(re.search(r'VIOFO|A119',r['ocr'],re.I)),ocr=re.sub(r'\s+',' ',r['ocr'])[:160].strip())
    out.append(rec); trips[trip].append(rec)
out.sort(key=lambda x:(x['trip'][-8:],x['trip'],x['start'],x['file']))
seen=set()
for x in out:
    k=(x['file'],x['size_gb']); x['duplicate_copy']=k in seen; seen.add(k)
trips=collections.defaultdict(list)
for x in out: trips[x['trip']].append(x)
with open('db-potholepaper26-footage_manifest-files.csv','w',newline='') as fh:
    wr=csv.DictWriter(fh,fieldnames=list(out[0].keys())); wr.writeheader(); wr.writerows(out)
summ=[]
for t,v in sorted(trips.items()):
    R=sorted([x for x in v if x['raw'] and not x['duplicate_copy']],key=lambda x:x['start']); E=[x for x in v if not x['raw']]
    pts=[(x['start'],x['lat'],x['lon']) for x in R if x['lat']!='']
    km=0;prev=None
    for s,la,lo in pts:
        if prev:
            d=hv(prev[1:],(la,lo)); dt=(D.strptime(s,'%Y%m%d%H%M%S')-D.strptime(prev[0],'%Y%m%d%H%M%S')).total_seconds()/3600
            if not(dt>0 and d/dt<130): continue
            km+=d
        prev=(s,la,lo)
    days=sorted({x['start'][:8] for x in R})
    summ.append(dict(trip=t,duplicate_copies_excluded=sum(x['duplicate_copy'] for x in v),raw_files=len(R),locked_RO=sum(x['locked'] for x in R),raw_hours=round(sum(x['duration_s'] for x in R)/3600,2),
      raw_GB=round(sum(x['size_gb'] for x in R),1),recording_days=';'.join(days),
      video=','.join(sorted({f"{x['width']}x{x['height']}@{x['fps']}" for x in R})),
      start_frame_gps_parsed=f"{len(pts)}/{len(R)}",km_lower_bound=round(km,1),viofo_text_files=sum(x['viofo_text'] for x in R),
      edited_files=len(E),edited_hours=round(sum(x['duration_s'] for x in E)/3600,2)))
with open('db-potholepaper26-footage_manifest-trips.csv','w',newline='') as fh:
    wr=csv.DictWriter(fh,fieldnames=list(summ[0].keys())); wr.writeheader(); wr.writerows(summ)
for s in summ: print(s)
T=lambda k:round(sum(s[k] for s in summ),2)
print('TOTAL raw files',T('raw_files'),'locked',T('locked_RO'),'hours',T('raw_hours'),'GB',T('raw_GB'),'km_lb',T('km_lower_bound'),'edited',T('edited_files'),T('edited_hours'))
