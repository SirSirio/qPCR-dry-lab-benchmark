import numpy as np, strip as S
from strip import *
def comp(R,H,left,right):
    cost=np.maximum(np.maximum(R["hi"],R["arm_hi"][...,None]),-np.minimum(R["lo"],R["arm_lo"][...,None])); f=(cost<=H)&R["ok"]
    s=np.zeros_like(f); s[...,int(np.argmin(abs(R["yaw"]-left)))]=True; return flood(f,s)
def insert(R,C,H,d,side,yawdeg,L1=302,L2=289,grip="landscape"):
    """straight push to wall `side` (+1/-1). Returns list of x (along rail, relative to shoulder) that work."""
    TCP,half,off,ax=R["TCP"],R["half"],R["off"],R["ax"]; good=[]
    iy=int(np.argmin(abs(R["yaw"]-yawdeg)))
    p0=side*(H-(TCP+half)); p1=side*(H+d-TCP)       # wrist position across the strip (room frame)
    path=np.linspace(p0,p1,max(3,int(abs(p1-p0)/8)+1))-off
    for a in np.arange(-150,590,10):
        for br in (1,-1):
            ok=True; first=None
            for q in path:
                wx,wy=(a,q) if ax==1 else (q,a)
                r=np.hypot(wx,wy); c=(r*r-L1*L1-L2*L2)/(2*L1*L2)
                if abs(c)>1: ok=False;break
                j3=br*np.arccos(c); j2=np.arctan2(wy,wx)-np.arctan2(L2*np.sin(j3),L1+L2*np.cos(j3))
                j2=(np.degrees(j2)+180)%360-180; j3d=np.degrees(j3)%360
                if abs(j2)>93 or not 12<=j3d<=348: ok=False;break
                k=(int(round((j2+93)/(R["j2"][1]-R["j2"][0]))),int(round((j3d-12)/(R["j3"][1]-R["j3"][0]))))
                k=(min(k[0],len(R["j2"])-1),min(k[1],len(R["j3"])-1))
                if not R["ok"][k+(iy,)] or R["arm_hi"][k]>H+3 or R["arm_lo"][k]<-H-3: ok=False;break
                back=(R["lo"] if side>0 else R["hi"])[k+(iy,)]
                if side*back< -H-3: ok=False;break
                if first is None: first=k
            if ok and C[first+(iy,)]: good.append((int(a),"right" if br>0 else "left"))
    return good
if __name__=="__main__":
    for grip in ("landscape","portrait"):
        for mount,ax,off,l,r in (("90deg (X along rail)","y",0.0,90,270),("default (Y along rail)","x",100.5,0,180)):
            R=reachset(302,289,162,grip,across=ax,off=off); t=turn(R,l,r)
            print(f"\n{grip}, {mount}: turn strip {None if t is None else round(2*t[0])}")
            for W in (260,280,300,350,430,600,800,1000,1130):
                H=W/2; C=comp(R,H,l,r); out=[]
                for d in (0,80,115,200,300):
                    A=insert(R,C,H,d,1,l,grip=grip); B=insert(R,C,H,d,-1,r,grip=grip)
                    both=sorted({a for a,_ in A}&{b for b,_ in B})
                    out.append(f"d{d}: +{len(A)}/-{len(B)}"+(f" x{both[0]}..{both[-1]}" if both else " x none"))
                print(f" W={W:5d} turn={bool(C[...,int(np.argmin(abs(R['yaw']-r)))].any())} | "+" | ".join(out))
