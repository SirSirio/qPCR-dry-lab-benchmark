"""LVL SAFE CAP and IntelliXcap 96 in layout D. Reuses prototypes/container-room/layoutd.py (read only)."""
import sys; sys.dont_write_bytecode=True
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "container-room"))
import layoutd as LD
from layout import b,hit
ARMS={"standard":(225,210,162),"extended":(302,289,162)}
M={"LVL":dict(w=387,d=236,h=416,seat=149.2,cx=216,out=138,cy=69,long="y"),"IXC96":dict(w=256,d=464,h=340,seat=31.5,cx=128,out=121,cy=69,long="x")}
GRIP=20
def scene(bay,shelf,mach,rear,depth2=400,move3=None,microtop=None):
    room,_,B,T,G=LD.build("D")
    B=[p for p in B if p["id"]!="manual_bench"]
    if depth2!=400:
        for p in B:
            if p["id"].startswith("rack2_shelf"): p["d"]=depth2
            if p["id"].startswith("rack2_post") and p["y"]>0: p["y"]=depth2-45
    m=M[mach]; x0,wi={"rack2":(1095,610),"rack3":(1795,510)}[bay]
    for p in B:
        for sid,z in (move3 or {}).items():
            if p["id"]==sid: p["z"]=z-40
    x=x0+(wi-m["w"])//2; B.append(b("capper","solid",x,rear,shelf,m["w"],m["d"],m["h"]))
    f=rear+m["d"]; B.append(b("capper_tray","solid",x+m["cx"]-70,f,shelf+m["seat"]-13,140,m["out"],20))
    p=(x+m["cx"],f+m["cy"]); t=dict(p=p,z=shelf+m["seat"]+GRIP,long=m["long"],dirs=[(0,-1)],own=["capper_tray"],near=["capper"])
    if "sealer" in sys.argv: B+=[b("sealer_frame","solid",2425,1385,0,230,507,270),b("sealer","solid",2425,1385,270,230,507,276),b("sealer_tray","solid",2475,1220,330,130,165,27)]
    return room,B,T,G,t,(x,rear,shelf)
def overl(B):
    r=[]
    for i,p in enumerate(B):
        for q in B[i+1:]:
            if p["kind"]==q["kind"]=="zone" or {p["id"],q["id"]}=={"rail","arm_path"}: continue
            if hit(p,q): r.append(p["id"]+"/"+q["id"])
    return r
CASES=[("rack2",700,"IXC96",80,600,{"rack2_shelf3":1200}),("rack3",1000,"IXC96",80,400,{"rack3_shelf1":1000}),("rack3",1100,"IXC96",80,400,{}),
 ("rack2",700,"LVL",164,400,{"rack2_shelf3":1200}),("rack2",700,"LVL",300,600,{"rack2_shelf3":1200}),("rack3",1000,"LVL",250,400,{"rack3_shelf1":1000}),("rack3",1100,"LVL",250,400,{})]
for bay,sh,mach,rear,d2,mv in CASES:
    room,B,T,G,t,o=scene(bay,sh,mach,rear,d2,mv); yr=G["yr"]; xs=range(546,2547,10)
    print(f"\n{bay} shelf {sh} {mach} corner {o} rack2 depth {d2} moves {mv}: overlaps {overl(B) or 'none'}")
    print("  rack centre",t["p"],"seat",round(sh+M[mach]["seat"],1),"grip",round(t["z"],1),"grip+lift10",round(t["z"]+10,1),"<=1303",t["z"]+10<=1303)
    for a,l in ARMS.items():
        r=LD.reach(B,t,yr,xs,l); print("  ",a,"shoulder x",LD.spans(r) or "NONE","best gap",round(max([v[0] for v in r.values()] or [0])),"turn",LD.spans(LD.turn_places(B,yr,xs,l)))
    front=max(q["y"]+q["d"] for q in B if q["kind"]=="solid" and q["id"].startswith(("capper","rack2" if bay=="rack2" else "rack3")))
    print("   strip to STARlet table (y 1361):",1361-front)
    others={k:LD.spans(LD.reach(B,v,yr,xs)) for k,v in T.items()}; print("   other stations, standard arm:",others)
for bay,sh,mach,rear,d2,mv in []: pass
import math
print("\nmanual bench: nearest corner (4300,1592); last shoulder x 2546, y 1045 -> distance",round(math.hypot(4300-2546,1592-1045)),"mm; reach 579 / 734")
