"""Positions settled on January 1, 2027 from the full-size strips, by eye, after the project lead's check."""
import pickle,sys,collections,numpy as np
V={'8345d8c844ad':(-13.697294,32.619332),'a8985edaca31':(-15.859005,28.470431),'26eeb987dce4':(-15.377374,28.316463),'67b0b2a9432c':(-15.404152,28.312646),'f349195a4bb5':(-15.442773,28.247343),'c597a6b41ec4':(-15.438208,28.306075),'34b49fa3346c':(-15.438104,28.305876),'64f8251eb9d9':(-15.407326,28.329480),'7568597603b3':(-15.407314,28.329411),'cb34c02e2382':(-15.361251,28.342220),'750f60f3d50b':(-15.843217,28.411092),'aea813547d63':(-15.069377,29.756942),'603f25bcd7c1':(-15.069417,29.758801),'c34daed0a020':(-15.072162,29.765365),'fb652472c474':(-15.075859,29.799748),'269d3975d34f':(-15.075863,29.800208),'0035aeaf609e':(-14.964972,30.037142),'632ea4dd5a1a':(-14.965658,30.044808),'2978a7eab45f':(-14.964785,30.051994),'c791619aea46':(-14.965753,30.057751),'6b110eb9def9':(-14.965617,30.064766),'01ac9dd4cd94':(-13.509355,28.160343),'cf0f8bef659b':(-13.659312,32.651428),'338ba7679281':(-13.659768,32.651644),'03756efd0d44':(-15.389012,28.329309),'7c9c4fbd878a':(-15.438208,28.306075)}
D=lambda a,b: float(np.hypot((a[0]-b[0])*110700,(a[1]-b[1])*111320*np.cos(np.radians(a[0]))))
R2,x=pickle.load(open('final2-before_sharp.pkl','rb')); out=[]; ch=[]; look={o[1] for o,_ in pickle.load(open('look2.pkl','rb'))}
for r in R2:
    J,i,k,how,a,b,c,d,m=r
    if i in V:
        v=V[i]; z=D((c,d),v)
        if z>.05 or how!='read': ch.append((i,J,how,round(z,1),i in look))
        out.append((J,i,k,'read',a,b,*v,round(D((a,b),v),1)))
    else: out.append(r)
pickle.dump((out,x),open('final2.pkl','wb')); print('changed after the sharp strips',len(ch),'of these faint',sum(c[4] for c in ch)); [print('  ',*c) for c in ch]
