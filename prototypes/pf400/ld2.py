"""Both arm lengths in layout D, with PyLabRobot outlines (gripper, link 2), real heights per part. Shoulder rides on y=1045."""
import sys,math,numpy as np
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "container-room"))
import layoutd as LD
from strip import g,ccw,flood
room,_,B,T,G=LD.build("D"); YR=G["yr"]; MARG=10; T["cytomat"]["long"]="x"; T={"cytomat":T["cytomat"],"microspin":T["microspin"]}
SOL=[q for q in B if q["kind"]=="solid" and q["id"]!="rail"]
def dens(P,n=5):
    P=np.array(P,float); Q=np.roll(P,-1,0); return np.concatenate([P+(Q-P)*k/n for k in range(n)])
def parts(L1,L2,TCP,grip):
    w,half=(127.76,42.74) if grip=="landscape" else (85.48,63.88); G_=g["grip"]["127.8" if grip=="landscape" else "85.5"]
    k=list(G_); body=np.concatenate([dens(G_[i]) for i in k if "finger" not in i]); fin=np.concatenate([dens(G_[i]) for i in k if "finger" in i]+[dens([(TCP-half,-w/2),(TCP+half,-w/2),(TCP+half,w/2),(TCP-half,w/2)])])
    l2=np.array(g["link2"],float); l2[:,0]=np.where(l2[:,0]>150,l2[:,0]-289+L2,l2[:,0]); th=np.linspace(0,2*np.pi,24,endpoint=False)
    l1=np.concatenate([[(57*np.cos(t)+(L1 if np.cos(t)>0 else 0),57*np.sin(t)) for t in th],[(x,s*57) for x in np.linspace(0,L1,8) for s in(1,-1)]])
    return l1,dens(l2,2),body,fin      # z above grip: link1 77..151, link2 46..85, body -11..46, plate -20..27
Z=((77,214),(46,85),(-11,51),(-20,27))
col=np.array([(-192,-91),(-192,91),(-67,91),(-67,-91)],float)
def gap(px,py,z0,z1,skip=()):
    m=np.full(px.shape[:-1],1e9)
    for q in SOL:
        if q["id"] in skip or q["z"]>=z1 or q["z"]+q["h"]<=z0: continue
        dx=np.maximum(np.maximum(q["x"]-px,0),px-q["x"]-q["w"]); dy=np.maximum(np.maximum(q["y"]-py,0),py-q["y"]-q["d"]); m=np.minimum(m,np.hypot(dx,dy).min(-1))
    return m
def incol(px,py): return ((px>-197)&(px<-62)&(py>-96)&(py<96)).any(-1)
def pose(P,s,L1,L2,j2,j3,yaw,z,skips=((),(),(),())):
    """arrays of angles in rad -> min gap, column ok"""
    ex,ey=L1*np.cos(j2),L1*np.sin(j2); wx,wy=ex+L2*np.cos(j2+j3),ey+L2*np.sin(j2+j3); m=np.full(np.shape(j2),1e9); ok=np.ones(np.shape(j2),bool)
    for (Q,ox,oy,th,(a,b),sk,c) in zip(P,(0*ex,ex,wx,wx),(0*ey,ey,wy,wy),(j2,j2+j3,yaw,yaw),Z,skips,(0,1,1,1)):
        C,S=np.cos(th)[...,None],np.sin(th)[...,None]; x=ox[...,None]+Q[:,0]*C-Q[:,1]*S; y=oy[...,None]+Q[:,0]*S+Q[:,1]*C
        if c: ok&=~incol(x,y)
        m=np.minimum(m,gap(x+s,y+YR,z+a,z+b,sk))
    return m,ok
def ik(wx,wy,L1,L2):
    r=math.hypot(wx,wy); c=(r*r-L1*L1-L2*L2)/(2*L1*L2)
    if abs(c)>1: return
    for b in(1,-1):
        j3=b*math.acos(c); j2=math.atan2(wy,wx)-math.atan2(L2*math.sin(j3),L1+L2*math.cos(j3)); j2=(j2+math.pi)%(2*math.pi)-math.pi
        if abs(math.degrees(j2))<=93 and 12<=math.degrees(j3)%360<=348: yield j2,j3
def spans(v,st):
    o=[]
    for x in v:
        if o and x-o[-1][1]<=st: o[-1][1]=x
        else: o.append([x,x])
    return [tuple(i) for i in o] or "NONE"
