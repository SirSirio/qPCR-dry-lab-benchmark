"""Narrowest strip in which a PF400 on a rail can turn a held plate from one wall to the other.
Frame: shoulder axis = origin, seen from above. cost = largest sideways distance from the rail line."""
import json,sys,numpy as np
g=json.load(open("run/geom.json")); D=np.radians
def ccw(p): 
    p=np.array(p,float); a=np.sum(p[:,0]*np.roll(p[:,1],-1)-np.roll(p[:,0],-1)*p[:,1]); return p if a>0 else p[::-1]
col=ccw(g["col"]); link2=ccw(g["link2"])
def reachset(L1,L2,TCP,grip,step=3,clear=5.0,across="y",off=0.0,h=127.76,hold=True):
    if grip=="landscape": w,half=127.76,42.74
    else: w,half=85.48,63.88
    key="127.8" if grip=="landscape" else "85.5"
    parts=[ccw(v) for v in g["grip"][key].values()]
    if hold: parts.append(ccw([(TCP-half,-w/2),(TCP+half,-w/2),(TCP+half,w/2),(TCP-half,w/2)]))
    l2=link2.copy(); l2[:,0]=np.where(l2[:,0]>150,l2[:,0]-289+L2,l2[:,0])
    j2=np.arange(-93,93.1,step); j3=np.arange(12,348.1,step); yaw=np.arange(0,360,step*2)
    J2,J3=np.meshgrid(D(j2),D(j3),indexing="ij")
    ex,ey=L1*np.cos(J2),L1*np.sin(J2); wx,wy=ex+L2*np.cos(J2+J3),ey+L2*np.sin(J2+J3)
    ax=1 if across=="y" else 0
    def sat(px,py):   # px: (...,n) part points; clearance to column
        n=px.shape[-1]; best=np.full(px.shape[:-1],-1e9)
        c=col; e=np.roll(c,-1,0)-c; L=np.hypot(*e.T)
        for k in range(len(c)):
            if L[k]<1e-9: continue
            nx,ny=e[k,1]/L[k],-e[k,0]/L[k]
            best=np.maximum(best,((px-c[k,0])*nx+(py-c[k,1])*ny).min(-1))
        for k in range(n):
            dx=px[...,(k+1)%n]-px[...,k]; dy=py[...,(k+1)%n]-py[...,k]; l=np.hypot(dx,dy)+1e-12
            m=np.full(best.shape,1e9)
            for q in c: m=np.minimum(m,((q[0]-px[...,k])*dy-(q[1]-py[...,k])*dx)/l)
            best=np.maximum(best,m)
        return best
    def place(P,ox,oy,th): 
        c,s=np.cos(th)[...,None],np.sin(th)[...,None]
        return ox[...,None]+P[:,0]*c-P[:,1]*s, oy[...,None]+P[:,0]*s+P[:,1]*c
    X,Y=place(l2,ex,ey,J2+J3)
    S=X if ax==0 else Y
    E=ex if ax==0 else ey
    arm_hi=np.maximum(S.max(-1),np.maximum(E+57,57))+off; arm_lo=np.minimum(S.min(-1),np.minimum(E-57,-57))+off
    ok2=sat(X,Y)>=clear
    n=len(yaw); hi=np.empty(J2.shape+(n,)); lo=hi.copy(); ok=np.empty(hi.shape,bool)
    for i,y in enumerate(yaw):
        th=np.full(J2.shape,D(y)); H=np.full(J2.shape,-1e9); Lw=np.full(J2.shape,1e9); o=ok2.copy()
        for P in parts:
            px,py=place(P,wx,wy,th); q=px if ax==0 else py
            H=np.maximum(H,q.max(-1)); Lw=np.minimum(Lw,q.min(-1)); o&=sat(px,py)>=clear
        hi[...,i]=H+off; lo[...,i]=Lw+off; ok[...,i]=o
    return dict(j2=j2,j3=j3,yaw=yaw,wx=wx,wy=wy,ex=ex,ey=ey,arm_hi=arm_hi,arm_lo=arm_lo,hi=hi,lo=lo,ok=ok,TCP=TCP,half=half,off=off,ax=ax)
def flood(free,seed):
    cur=seed&free
    while True:
        n=cur.copy()
        n[1:]|=cur[:-1]; n[:-1]|=cur[1:]; n[:,1:]|=cur[:,:-1]; n[:,:-1]|=cur[:,1:]
        n|=np.roll(cur,1,2)|np.roll(cur,-1,2); n&=free
        if (n==cur).all(): return cur
        cur=n
def turn(R,left=90,right=270):
    cost=np.maximum(np.maximum(R["hi"],R["arm_hi"][...,None]),-np.minimum(R["lo"],R["arm_lo"][...,None])); cost=np.where(R["ok"],cost,1e9)
    il=int(np.argmin(abs(R["yaw"]-left))); ir=int(np.argmin(abs(R["yaw"]-right)))
    a,b=100.0,1200.0
    def can(H):
        f=cost<=H; s=np.zeros_like(f); s[...,il]=True; r=flood(f,s); return r[...,ir].any(),r
    if not can(b)[0]: return None
    while b-a>2:
        m=(a+b)/2
        if can(m)[0]: b=m
        else: a=m
    return b,cost
if __name__=="__main__":
    for name,L1,L2 in (("extended",302,289),("standard",225,210)):
        for grip in ("landscape","portrait"):
            R=reachset(L1,L2,162,grip); t=turn(R)
            c=t[1]; carry=c.min(); i=np.unravel_index(c.argmin(),c.shape)
            print(f"{name:9s}{grip:10s} carry-only strip {2*carry:6.0f} at J2={R['j2'][i[0]]:.0f} J3={R['j3'][i[1]]:.0f} yaw={R['yaw'][i[2]]:.0f} | turn wall-to-wall strip {2*t[0]:6.0f}")
