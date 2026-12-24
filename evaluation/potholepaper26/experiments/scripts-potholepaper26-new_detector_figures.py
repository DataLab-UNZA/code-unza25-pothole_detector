"""Journal version: precision-recall curves with the two newer detectors, and the learning curve over the local frames.
Run from the paper repository root. Output: figures/journal/fig-potholepaper26-{pr_curves,learning_curve}.pdf"""
import importlib.util, json, sys
from collections import defaultdict
import numpy as np
def load(n):
    s=importlib.util.spec_from_file_location(n.replace('-','_'),f'experiments/{n}.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
sys.path.insert(0,'experiments'); st=load('scripts-potholepaper26-fig_style'); pr=load('scripts-potholepaper26-fig_pr_curves'); ev=pr.ev
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
st.setup(); R='experiments/results/'
C={k:(l,c,m) for k,l,c,m in st.DETECTORS}
D=[(k,)+C[k] for k in ('samdutse','potholepaper26-yolo11n-public_tune','potholepaper26-yolo11s-public_tune')]+[('groundingdino-base','Grounding DINO (zero-shot)','#00a07a','^'),('rfdetr_small-public_tune','RF-DETR (public + local)','#c0392b','s')]
G=json.load(open(R+'gt-potholepaper26-test-final.json')); F={i['frame_id']:i['id'] for i in G['images']}; gt=defaultdict(list)
for a in G['annotations']: gt[a['image_id']].append(a)
fig,ax=plt.subplots(figsize=(st.TEXT_WIDTH_IN*.78,3.4))
for k,l,c,m in D:
    for suf,ls in (('','-'),('-tiles3x1','--')):
        by=defaultdict(list)
        for d in json.load(open(R+f'dets-potholepaper26-{k}{suf}.json'))['detections']:
            if d['frame_id'] in F: by[F[d['frame_id']]].append(d)
        sc,n=ev.match(gt,by,list(F.values())); _,rec,prec,env=pr.curve(sc,n); ax.plot(rec,env,ls=ls,color=c,lw=1.2 if ls=='-' else 1.,drawstyle='steps-post')
        p,r,_=ev.pr_at(sc,n,.4); ax.plot([r],[p],marker=m,ms=5,mfc=c if ls=='-' else 'white',mec=c,mew=1.1,ls='none',zorder=5)
        print(k+suf,'P,R at 0.4',round(p,3),round(r,3),'max precision at recall>=0.1:',round(float(env[np.searchsorted(rec,.1)]),3),' >=0.2:',round(float(env[np.searchsorted(rec,.2)]),3),'P at last recall',round(float(prec[-1]),4),round(float(rec[-1]),3))
H=[Line2D([],[],color=c,marker=m,ms=4.5,lw=1.1,label=l) for _,l,c,m in D]+[Line2D([],[],color=st.TEXT,lw=1.1,label='Full frame (filled marker at 0.4)'),Line2D([],[],color=st.TEXT,lw=1.,ls='--',label='Three tiles (open marker at 0.4)')]
ax.legend(handles=H,loc='upper right',handlelength=2.4); ax.set_xlabel('Recall'); ax.set_ylabel('Precision (interpolated, log scale)'); ax.set_xlim(0,.8); ax.set_yscale('log'); ax.set_ylim(1e-3,1.05); ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v,_:f'{v:g}'))
fig.savefig('figures/journal/fig-potholepaper26-pr_curves.pdf'); plt.close(fig)
L=json.load(open(R+'summary-potholepaper26-learning_curve.json')); fig,axs=plt.subplots(1,2,figsize=(st.TEXT_WIDTH_IN*.9,2.6),sharey=True)
for ax,m,t,c in zip(axs,('yolo11n','yolo11s'),('YOLO11n','YOLO11s'),('#7b4fb8','#8a5a2b')):
    for inp,ls,mk in (('tilesonly','-','o'),('tiles3x1','--','^')):
        X=(0,25,50,75,100); V=[[r['mAP50'] for r in L if r['model']==m and r['share']==x and r['input']==inp] for x in X]; fr=[0,119,238,358,477]
        for x,v in zip(fr,V): ax.plot([x]*len(v),v,mk,ms=3.5,mfc='white',mec=c,mew=.8,ls='none',alpha=.9)
        ax.plot(fr,[np.mean(v) for v in V],ls=ls,color=c,lw=1.3); print(m,inp,[(round(float(np.mean(v)),4),round(min(v),4),round(max(v),4)) for v in V])
    ax.set_title(t,fontsize=9); ax.set_xlabel('Local training frames'); ax.set_xticks(fr); ax.set_ylim(0,.042)
axs[0].set_ylabel('mAP50 on the test frames')
axs[0].legend(handles=[Line2D([],[],color=st.TEXT,marker='o',mfc='white',ms=3.5,lw=1.2,label='Tiles only'),Line2D([],[],color=st.TEXT,marker='^',mfc='white',ms=3.5,lw=1.2,ls='--',label='Full frame plus tiles')],loc='upper left')
fig.tight_layout(); fig.savefig('figures/journal/fig-potholepaper26-learning_curve.pdf')
