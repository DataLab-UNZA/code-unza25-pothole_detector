"""Figures for the anonymised journal version (session 36); the originals in figures/ are not changed. From the repository root:
  python3 experiments/scripts-potholepaper26-journal_figures.py
1. Copies of three screenshots with personal and group names covered (double anonymous review).
2. Ground positioning: (a) the calibrated distances drawn on a keyframe; (b) grouping quality against the merge radius."""
import sys, json, cv2, numpy as np
sys.path.insert(0,'experiments')
import importlib.util
sp=importlib.util.spec_from_file_location('st','experiments/scripts-potholepaper26-fig_style.py'); st=importlib.util.module_from_spec(sp); sp.loader.exec_module(st)
P='figures/fig-potholepaper26-'; J='figures/journal/fig-potholepaper26-'
def cover(name,boxes):
    im=cv2.imread(P+name+'.jpg')
    for x0,y0,x1,y1 in boxes: im[y0:y1,x0:x1]=np.median(im[y0:y1,max(x0-14,0):max(x0-2,1)].reshape(-1,3),0) if x0>16 else np.median(im[y0-6:y0,x0:x1].reshape(-1,3),0)
    cv2.imwrite(J+name+'-anon.jpg',im,[1,92])
cover('road_condition_monitor_desktop',[(28,744,330,792)])
cover('road_condition_monitor_popup_phone',[(735,834,1440,874),(2304,46,2560,78)])
cover('labelling_tool',[(304,30,640,70)])
import matplotlib.pyplot as plt
st.setup(); cal=json.load(open('experiments/results/calib-potholepaper26-fit.json')); C=json.load(open('experiments/results/g2-potholepaper26-ground_position_checks.json'))
fig,(a,b)=plt.subplots(1,2,figsize=(st.TEXT_WIDTH_IN,2.35),gridspec_kw=dict(width_ratios=[1.42,1],wspace=.22))
im=cv2.imread('datasets/evalset/blurred/g2/frames/g2s08/k0020.jpg')[:,:,::-1]; a.imshow(cv2.resize(im,(1280,720),interpolation=cv2.INTER_AREA),extent=(0,2560,1440,0)); a.set_axis_off()
u0,v0,K,f=cal['u0'],cal['v0'],cal['K'],cal['f']; a.plot([0,2560],[v0,v0],color='white',lw=.9,ls=(0,(4,3)))
a.text(30,v0-18,'horizon',color='white',fontsize=7)
for z in (5,10,20,30):
    v=v0+K/z
    if v>1195: continue
    h=f*4/z; x0,x1=max(u0-h,0),min(u0+h,2560); a.plot([x0,x1],[v,v],color='#ffd400',lw=1); a.text(*((x0-18,v+10) if z in (10,30) else (min(x1+18,2330),v-14 if z==5 else v+26)),f'{z} m',color='#ffd400',fontsize=7,ha='right' if z in (10,30) else 'left')
a.set_xlim(0,2560); a.set_ylim(1440,0); a.set_title('(a)',fontsize=9,loc='left')
for k,l,c,m,ls in (('A','Vehicle position','#257de0','o','-'),('B','Vehicle position, same-keyframe rule','#f47230','s','-'),('C','Box position','#00b894','^','--'),('D','Box position, same-keyframe rule','#7b4fb8','D','--')):
    x=[float(r) for r in C['curve'][k]]; b.plot(x,list(C['curve'][k].values()),color=c,marker=m,ms=3,ls=ls,label=l)
b.axhline(C['schemes']['none']['F1'],color=st.MUTED,lw=1,ls=':',label='No merging'); b.set_xscale('log'); b.set_xticks([.5,1,2,5,10,25]); b.set_xticklabels(['0.5','1','2','5','10','25']); b.minorticks_off()
b.set_xlabel('Merge radius (m)'); b.set_ylabel(r'B-cubed $F_1$'); b.set_ylim(.35,.95); b.set_title('(b)',fontsize=9,loc='left'); fig.legend(*b.get_legend_handles_labels(),loc='upper center',bbox_to_anchor=(.5,-.06),ncol=3,fontsize=7,handlelength=2.4)
fig.savefig(J+'ground_position.pdf',dpi=220); fig.savefig('tmp-session36/gp.png',dpi=170)
