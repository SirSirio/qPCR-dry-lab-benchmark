"""Folding paths of the arm for the lab view: from the folded pose to 220 mm in front of every place, with the collision
check of the layout (prototypes/container-room). Reads layout_X.json and extras_X.json (parts that only the drawing adds), writes
paths_X.json. X is the version of the room, f or g. Takes a minute or two. Run: python plan.py g"""
import sys, json, math, os, heapq, time
sys.dont_write_bytecode=True
H=os.path.dirname(os.path.abspath(__file__)); C0=os.path.join(H,"..","..","..","..","..","prototypes","container-room"); sys.path.insert(0,C0)
import numpy as np, layout_e as E, layout_f, layout_g
from concurrent.futures import ProcessPoolExecutor
V=sys.argv[1]; D=json.load(open(os.path.join(C0,f"layout_{V}.json"))); X=json.load(open(os.path.join(H,f"extras_{V}.json")))
E.BAND=E.BAND[:3]+((-20,40),)                       # the carried thing may be 60 mm high (a tip box), not only 47 mm
B,T=layout_g.build() if V=="g" else layout_g.build_f()
SOL=[q for q in B if q["kind"]=="solid" and q["id"]!="rail"]+X
SK={"STARlet nest":["starlet_bracket"],"pipetting robot, spot A":["spot_a_bracket"],"pipetting robot, spot B":["spot_b_bracket"],"BenchCel nest":["benchcel_bracket"],"Freezer STX44-DF":["freezer_tray"],"Cytomat cold, below":["cold_tray"],"Cytomat warm, above":["warm_tray"]}
G=E.GRID; SH=G[0].shape
def clear(P,s,j,z,skip=(),ztop=None):
    j=np.atleast_2d(j); return E.pose(SOL,P,s,j[:,0],j[:,1],j[:,2],z,skip,ztop)
def travel(short):
    P=E.parts(short,2); m=np.full(SH,1e9); lo=min(t["z"] for t in T.values()); hi=max(t["z"] for t in T.values())+10
    for s in range(E.S0,E.S0+E.TRAVEL+1,100): m=np.minimum(m,E.pose(SOL,P,s,*G,lo,(),hi))
    return m
def dens(a,b,step=1.5):
    n=max(2,int(math.ceil(np.max(np.abs(np.degrees(b-a)))/step))+1); return a+(b-a)*np.linspace(0,1,n)[:,None]
def job(a):
    e,home=a; name=e["station"]; t=T[name]; d=e["gripper_points"]; short=e["grip"]=="short sides"; yaw=math.atan2(d[1],d[0]); skip=tuple(t["skip"])+tuple(SK.get(name,()))
    P=E.parts(short); C=E.parts(short,3); out=[]
    for s in e["full_path_at_shoulder_x"]:
        free=E.pose(SOL,C,s,*G,t["z"]); F=free>=E.MARG
        # dijkstra from home over the grid, prefer air
        ih=home; dist=np.full(SH,1e18); prev={}; dist[ih]=0; q=[(0,ih)]
        while q:
            c,u=heapq.heappop(q)
            if c>dist[u]: continue
            for ax in range(3):
                for st in (1,-1):
                    v=list(u); v[ax]+=st
                    if ax==2: v[2]%=SH[2]
                    elif not 0<=v[ax]<SH[ax]: continue
                    v=tuple(v)
                    if not F[v]: continue
                    w=(1 if ax<2 else 1.5)*(1+ (60/max(free[v],10)))
                    if c+w<dist[v]: dist[v]=c+w; prev[v]=u; heapq.heappush(q,(c+w,v))
        for sg in (1,-1):
            way=[]
            for k in range(45):
                o=E.OUT*k/44; sol=[v for v in E.ik(t["p"][0]-(E.TCP+o)*d[0]-s,t["p"][1]-(E.TCP+o)*d[1]-E.YR) if v[0]==sg]
                if not sol: break
                way.append((sol[0][1],sol[0][2]%(2*math.pi),yaw))
            if len(way)<45: continue
            mi=float(clear(P,s,np.array(way),t["z"],skip).min())
            if mi<E.MARG-1: continue
            f=way[-1]; i=round((math.degrees(f[0])+90)/6); j=round((math.degrees(f[1])-12)/6); k=round(math.degrees(yaw)%360/15)%24
            c=[(dist[a,b,k],(a,b,k)) for a in range(max(0,i-1),min(SH[0],i+2)) for b in range(max(0,j-1),min(SH[1],j+2)) if dist[a,b,k]<1e17]
            if not c: continue
            for dd,u in sorted(c):
                path=[u]
                while path[-1] in prev and path[-1]!=ih: path.append(prev[path[-1]])
                path=path[::-1]; Q=[]; y=None
                for p in path:
                    yy=math.radians(E.YAW[p[2]]); 
                    if y is not None: yy=y+((yy-y+math.pi)%(2*math.pi)-math.pi)
                    y=yy; Q.append(np.array([math.radians(E.J2[p[0]]),math.radians(E.J3[p[1]]),y]))
                Q.append(np.array([f[0],f[1],y+((yaw-y+math.pi)%(2*math.pi)-math.pi)]))
                if clear(P,s,dens(Q[-2],Q[-1]),t["z"]).min()<E.MARG-2: continue
                # shortcut, keep the air
                R=[Q[0]]; i0=0
                while i0<len(Q)-1:
                    for i1 in range(len(Q)-1,i0,-1):
                        lim=min(25,min(float(clear(P,s,Q[i0:i1+1],t["z"]).min()),25))-3
                        if i1==i0+1 or clear(P,s,dens(Q[i0],Q[i1],2),t["z"]).min()>=max(lim,E.MARG): break
                    R.append(Q[i1]); i0=i1
                ma=min(float(clear(P,s,dens(R[n],R[n+1],1),t["z"]).min()) for n in range(len(R)-1))
                turn=sum(float(np.abs(R[n+1]-R[n]).max()) for n in range(len(R)-1))
                out.append(dict(s=s,sg=sg,air_in=mi,air_fold=ma,turn=round(math.degrees(turn)),way=[[round(math.degrees(v),3) for v in r] for r in R]))
    out.sort(key=lambda o:-(min(o["air_in"],o["air_fold"],120)-o["turn"]/6))
    best={}                                              # one path for each rail position; drop the ones with much less air than the best
    for o in out: best.setdefault(o["s"],o)
    air=lambda o:min(o["air_in"],o["air_fold"]); top=max((min(air(o),60) for o in best.values()),default=0)
    return name,d,e["grip"],[o for k,o in sorted(best.items()) if air(o)>=top/2]
if __name__=="__main__":
    t0=time.time()
    with ProcessPoolExecutor(8) as ex:
        A,Bm=ex.map(travel,(True,False)); m=np.minimum(A,Bm)
        print("travel best air",m.max(),flush=True)
        # largest free component for each grip
        def comp(f):
            left=f.copy(); b=None
            while left.any():
                sd=np.zeros_like(left); sd[tuple(np.argwhere(left)[0])]=True; r=E.flood(f,sd); left&=~r
                if b is None or r.sum()>b.sum(): b=r
            return b
        ok=comp(A>=15)&comp(Bm>=15); mm=np.where(ok,m,-1)
        cand=np.argwhere(mm>=mm.max()-4); print("max",mm.max(),len(cand),[(int(E.J2[a]),int(E.J3[b]),int(E.YAW[c]),round(float(mm[a,b,c]))) for a,b,c in cand][:20])
        c0=[c for c in cand if E.YAW[c[2]]==0]; home=tuple(int(v) for v in max(c0,key=lambda c:E.J3[c[1]] if E.J3[c[1]]<=170 else -1)); 
        hj=[int(E.J2[home[0]]),int(E.J3[home[1]]),int(E.YAW[home[2]])]; print("home",hj,time.time()-t0,flush=True)
        J=[(e,home) for e in D["stations"] if e["full_path_at_shoulder_x"]]
        res=[]
        for n,d,g,o in ex.map(job,J):
            print(n,d,g,[(v["s"],v["sg"],round(v["air_in"]),round(v["air_fold"]),v["turn"],len(v["way"])) for v in o],round(time.time()-t0),flush=True)
            res.append(dict(station=n,dir=d,grip=g,ways=o))
    json.dump(dict(home=hj,home_air=float(mm.max()),paths=res),open(os.path.join(H,f"paths_{V}.json"),"w"),indent=1)
