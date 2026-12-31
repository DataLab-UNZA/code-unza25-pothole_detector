"""Read the sharp strips again and make the short check page: every correction that the sharp text does not confirm, every
marker that moves more than 1 km, and a random sample of the others that move more than 30 m."""
import sys,os,csv,cv2,random,base64,pickle,numpy as np; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); os.chdir(os.path.dirname(os.path.abspath(__file__)))
from labels import R; from read import read
z=np.load('overlay_reader.npz'); N=[z[k].astype(np.float32) for k in ('w1','b1','w2','b2')]
rows={r['id']:r for r in csv.DictReader(open('positions-20261231.csv'))}; same={l.split(',')[0]:float(l.split(',')[2]) for l in open('sharp.csv')}
def text(i):
    im=cv2.imread(f'sharp/{i}.jpg',0)
    if im is None: return None
    s=cv2.resize(im[:im.shape[0]//2],(218,25),interpolation=cv2.INTER_LINEAR); x=np.zeros((1,24,360),np.uint8); x[0,:,:216]=s[:24,:216]; r=read(N,x); d=''.join(map(str,r[1][0])); return (-int(d[:8])/1e6,int(d[8:])/1e6,float(r[2][0]),float(r[0][0]))
ok,other,none=[],[],[]
for i,r in rows.items():
    t=text(i) if same.get(i,0)>.9 else None
    if t is None: none.append(i); continue
    if t[3]<-1.5: ok.append(i) if r['gps_text']=='no' else other.append((i,t)); continue        # no text in the frame
    (ok.append(i) if max(abs(t[0]-float(r['latitude'])),abs(t[1]-float(r['longitude'])))<2e-6 else other.append((i,t)))
print(f'{len(rows)} corrections and estimates: {len(ok)} confirmed by the sharp text, {len(other)} different, {len(none)} without a sharp strip'); [print('  different:',i,rows[i]['position'],rows[i]['latitude'],rows[i]['longitude'],'| sharp text',t[:2]) for i,t in other]
pickle.dump((ok,other,none),open('page.pkl','wb')); random.seed(20261231); O={i for i,_ in other}; far=[i for i in ok if float(rows[i]['moved_m'])>1000]; mid=[i for i in ok if 30<float(rows[i]['moved_m'])<=1000]
show=[i for i,_ in other]+far+random.sample(mid,min(43,len(mid))); H=[]; sh=dict(other)
for n,i in enumerate(show):
    r=rows[i]; m=float(r['moved_m']); la,lo=(sh[i][0],sh[i][1]) if i in sh else (float(r['latitude']),float(r['longitude'])); im=base64.b64encode(open(f'sharp/{i}.jpg','rb').read()).decode()
    H.append(f"<label class=c data-id={i}><input type=checkbox> <b>{n+1}</b> moves {f'{m/1000:.1f} km' if m>=1000 else f'{m:.0f} m'} to {r['ward']}<img src=data:image/jpeg;base64,{im}><div class=g>S{-la:.6f} E{lo:.6f}</div></label>")
page='''<!doctype html><html lang=en><meta charset=utf-8><title>Position check with sharp text</title><style>body{font:15px system-ui;margin:0 auto;max-width:1500px;padding:16px;color:#1a1d2e}main{display:grid;grid-template-columns:repeat(auto-fill,minmax(600px,1fr));gap:14px}.c{border:1px solid #cbd5e1;border-radius:6px;padding:10px;display:block;cursor:pointer}.c:has(:checked){border:4px solid #c0262d;background:#fdecec}img{width:100%;margin:6px 0;display:block}.g{font:700 25px ui-monospace,monospace;padding-left:14%}header{position:sticky;top:0;background:#fff;padding:8px 0 12px;border-bottom:1px solid #cbd5e1;margin-bottom:12px}button{font:inherit;padding:8px 14px;margin-top:6px}</style><header><b>COUNT corrected positions, with the text from the original videos.</b><br>The two numbers after S and E in the picture must be the same as in the line below it. Click a card only if they differ.<br><button onclick=save()>Finished: save my answers</button> <span id=s></span></header><main>'''.replace('COUNT',str(len(show)))+''.join(H)+'''</main><script>function save(){let r=[...document.querySelectorAll('.c')].map(c=>c.dataset.id+','+(c.querySelector('input').checked?'wrong':'ok'));let a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['id,answer\\n'+r.join('\\n')]));a.download='results-potholeapp26-position_check_sharp.csv';a.click();document.getElementById('s').textContent='Saved to Downloads. '+r.filter(x=>x.endsWith('wrong')).length+' marked wrong.'}</script></html>'''
open('../tool-potholeapp26-32-position_check_sharp.html','w').write(page); print('PAGE READY:',len(show),'cards')
