"""positions-20261231.csv (every marker whose position changes, and how each position was found) and the check page."""
import sys,pickle,csv,base64,collections,cv2; sys.path.insert(0,'.')
from labels import R; import json,os,numpy as np
R2,_=pickle.load(open('final2.pkl','rb')); app=os.path.join(R,'../../'); sys.path.insert(0,os.path.abspath(app)); no=set(open('no_text.txt').read().split())
from services.admin_areas import lookup
from services.surveys import hidden_rules
det={J:[f['properties'] for f in json.load(open(f'{R}/{J}/detections.geojson'))['features']] for J in sorted({r[0] for r in R2})}
hid=set(); [hid.update(hidden_rules(d)) for d in det.values()]
D=lambda a,b: float(np.hypot((a[0]-b[0])*110700,(a[1]-b[1])*111320*np.cos(np.radians(a[0]))))
rows=[]; c=collections.Counter(); P={}
for J,i,_,how,ola,olo,la,lo,d in R2:
    src='estimated' if how!='read' else 'read'; was=next; P[i]=(la,lo)
    a,b=lookup(ola,olo),lookup(la,lo); ch=[k for k in ('province','district','constituency','ward') if a[k]!=b[k]] if d>=.3 else []
    if d>=.3 or src=='estimated':
        rows.append(dict(id=i,trip=J,old_latitude=ola,old_longitude=olo,latitude=round(la,6),longitude=round(lo,6),moved_m=round(d,1),position=src,gps_text='no' if i in no else 'yes',shown='no' if i in hid else 'yes',old_ward=f"{a['ward']}, {a['district']}",ward=f"{b['ward']}, {b['district']}",area_changes=' '.join(ch)))
    if d>=.3: c['moved']+=1; c['moved shown']+=i not in hid; c['ward']+='ward' in ch; c['district']+='district' in ch; c['district shown']+='district' in ch and i not in hid
    if d>30: c['>30']+=1; c['>30 shown']+=i not in hid
    if d>1000: c['>1km']+=1; c['>1km shown']+=i not in hid
est0=sum(bool(p.get('gps_interpolated')) for d in det.values() for p in d); print(c,'estimated before',est0,'after',sum(r['position']=='estimated' for r in rows))
rows.sort(key=lambda r:-r['moved_m']); w=csv.DictWriter(open('positions-20261231.csv','w',newline=''),rows[0].keys()); w.writeheader(); w.writerows(rows); print(len(rows))
# markers of one trip that are now within 15 m of a more certain one
def near(ds,pos):
    n=0; xy=np.array([pos(d) for d in ds]); o=np.argsort([-d['confidence'] for d in ds]); kept=[]; 
    for i in o:
        if kept:
            k=xy[kept]; dd=np.hypot((k[:,0]-xy[i,0])*110700,(k[:,1]-xy[i,1])*111320*np.cos(np.radians(xy[i,0])))
            if dd.min()<14.9: n+=1; continue
        kept.append(i)
    return n
print('within 15 m of a surer marker: before',sum(near(d,lambda p:(p['latitude'],p['longitude'])) for d in det.values()),'after',sum(near(d,lambda p:P.get(p['id'],(p['latitude'],p['longitude']))) for d in det.values()))
big=[r for r in rows if r['moved_m']>30]; H=[]
for n,r in enumerate(big):
    f=f"{R}/{r['trip']}/gps/{r['id']}.jpg"; im=base64.b64encode(open(f,'rb').read()).decode() if os.path.exists(f) else ''
    km=f"{r['moved_m']/1000:.1f} km" if r['moved_m']>=1000 else f"{r['moved_m']:.0f} m"
    H.append(f"<label class=c data-id={r['id']}><input type=checkbox><b>{n+1}. moves {km}</b>{'<img src=data:image/jpeg;base64,'+im+'>' if im else '<p class=n>No GPS text in this image: estimated</p>'}<table><tr><td>New<td class=g>S{-r['latitude']:.6f} E{r['longitude']:.6f}<td>{r['ward']}<tr><td>Now on map<td>S{-r['old_latitude']:.6f} E{r['old_longitude']:.6f}<td>{r['old_ward']}</table></label>")
page='''<!doctype html><meta charset=utf-8><title>Position check, December 31, 2026</title><style>body{font:14px system-ui;margin:0 auto;max-width:1500px;padding:16px;color:#1a1d2e}main{display:grid;grid-template-columns:repeat(auto-fill,minmax(430px,1fr));gap:10px}.c{border:1px solid #cbd5e1;border-radius:6px;padding:8px;display:block;cursor:pointer}.c:has(:checked){border:3px solid #c0262d;background:#fdecec}img{width:100%;margin:6px 0;display:block}td{padding:1px 8px 1px 0;font-size:13px}.g{font-weight:700}.n{background:#eee;padding:12px}header{position:sticky;top:0;background:#fff;padding:8px 0;border-bottom:1px solid #cbd5e1}button{font:inherit;padding:8px 14px}</style><header><b>Corrected positions: COUNT markers that move more than 30 m, largest first.</b><br>Compare the GPS text in each picture with the line <b>New</b>. Click a card only if New is wrong. 8 and 0 look alike in these small pictures.<br><button onclick=save()>Finished: save my answers</button> <span id=s></span></header><main>'''.replace('COUNT',str(len(big)))+''.join(H)+'''</main><script>function save(){let r=[...document.querySelectorAll('.c')].map(c=>c.dataset.id+','+(c.querySelector('input').checked?'wrong':'ok'));let a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['id,answer\\n'+r.join('\\n')]));a.download='results-potholeapp26-position_check.csv';a.click();document.getElementById('s').textContent='Saved to Downloads. '+r.filter(x=>x.endsWith('wrong')).length+' marked wrong.'}</script>'''
open('tool-potholeapp26-position_check.html','w').write(page); print(len(big),len(page)/1e6,'MB')
