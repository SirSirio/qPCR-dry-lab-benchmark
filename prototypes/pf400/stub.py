"""Minimal stand-in for the PF400 controller (TCS text protocol). Own program: python stub.py PORT [rail]"""
import asyncio,ast,re,sys,time,math
PORT=int(sys.argv[1]); RAIL="rail" in sys.argv
src=open(sys.argv[2],encoding="utf-8").read()          # tests/wire_tests.py: read only for the recorded replies
def table(name):
    for n in ast.parse(src).body:
        if isinstance(n,ast.AnnAssign) and n.target.id==name:
            return {k.value:v.value for k,v in zip(n.value.keys,n.value.values) if k is not None}
REC={**table("_PF400_REPLIES"),**table("_REPLIES")}
REC["version"]=REC["version"].replace(", IntelliGuide 1.0 05-22-2024","")
def rail(k,v): REC[k]=REC[k]+f", {v}"
if RAIL:
    for k,v in (("pd 16078",-500),("pd 16077",500),("pd 16076",-502),("pd 16075",502),("pd 2700",750),("pd 2702",1000),("pd 2701",500),("pd 2703",1000)): rail(k,v)
    REC["pd 2003"]="0 111"                              # axis mask bit for axis 6: inferred
S=dict(j=[301.11,0.018,179.925,-180.644,70.685,0.0],t0=0,t1=0,homed=False,power=False,att=False,plate=None,held=False,err=None,rail={},loc=None,cfg=1,grasp=(105,50,10),drop=False,obstacle=None)
VMAX=[500,360,720,720,400,750]
def now(): 
    f=1 if S["t1"]<=S["t0"] else min(1,(time.time()-S["t0"])/(S["t1"]-S["t0"]))
    if "a" not in S or f>=1: return list(S["j"])
    return [a+(b-a)*f for a,b in zip(S["a"],S["j"])]
def go(t):
    a=now(); S["a"]=a; S["j"]=t; S["t0"]=time.time(); S["t1"]=S["t0"]+max(abs(x-y)/v for x,y,v in zip(a,t,VMAX))*2+.05
    if S["obstacle"] is not None and RAIL and (a[5]-S["obstacle"])*(t[5]-S["obstacle"])<0:
        S["j"]=[*t[:5],S["obstacle"]]; S["err"]=(-3100,"Hard envelope error. Robot 1: 6"); S["power"]=False
def reply(c):
    if S["err"] and not c.startswith(("sysState","hp","state","wherej","mode","attach","!")):
        e=S["err"]; S["err"]=None; return f"{e[0]} *{e[1]}*"
    w=c.split()
    if c.startswith("!"):                               # control words for the test only
        k,_,v=c[1:].partition("="); S[k]=eval(v); return "0"
    if c=="state": return "0 3" if time.time()<S["t1"] else "0 1"
    if c=="wherej": return "0 "+" ".join(f"{x:.3f}" for x in now()[:6 if RAIL else 5])
    if w[0]=="hp" and len(w)>1: S["power"]=w[1]=="1"; return "0"
    if w[0]=="attach" and len(w)>1: S["att"]=w[1]=="1"; return "0"
    if c=="sysState": return "0 21" if S["power"] and S["att"] else "0 20" if S["power"] else "0 7"
    if c=="home":
        if not S["power"]: return "-1046 *Power not enabled*"
        S["homed"]=True; S["j"][4]=133.0
        if S["held"]: S["held"]=False; print("STUB: homing opened the jaws, the plate FELL",flush=True)
        return "0"
    if c=="pd 2800": return "0 1" if S["homed"] else "0 0"
    if w[0] in("moveJ","MoveOneAxis","pickplate","placeplate","MoveRail","GraspPlate","ReleasePlate"):
        if not S["power"]: return "-1046 *Power not enabled*"
        if not S["homed"]: return "-1021 *Robot not homed*"
    if w[0]=="moveJ": t=[float(x) for x in w[2:]]; go((t+[now()[5]])[:6]); return "0"
    if w[0]=="Rail": S["rail"][w[1]]=float(w[2]); return "0"
    if w[0]=="MoveRail": go([*now()[:5],S["rail"][w[1]]]); return "0"
    if w[0]=="GraspData" and len(w)>1: S["grasp"]=tuple(map(float,w[1:])); return "0"
    if w[0]=="locXyz": S["loc"]=tuple(map(float,w[2:])); return "0"
    if w[0]=="locConfig": S["cfg"]=int(w[2]); return "0"
    if w[0]=="StationType": return "0"
    if w[0]=="GraspPlate":
        S["held"]=bool(S["plate"]); S["j"][4]=float(w[1])+(1.0 if S["held"] else 0); return "0 -1" if S["held"] else "0 0"
    if w[0]=="ReleasePlate": S["held"]=False; S["j"][4]=float(w[1]); return "0"
    if w[0]=="IsFullyClosed": return "0 -1" if now()[4]<71 else "0 0"
    if w[0]=="pickplate":
        time.sleep(.2); S["held"]=S["plate"] is not None and math.dist(S["loc"][:3],S["plate"])<3; return "0 -1" if S["held"] else "0 0"
    if w[0]=="placeplate": time.sleep(.2); S["plate"]=S["loc"][:3]; S["held"]=False; return "0"
    if c in REC: return REC[c]
    if w[0] in("Speed","mode","freemode","StationType","halt","nop"): return "0"
    return "-2805 *Unknown command*"
async def client(r,w):
    print("STUB: connected",flush=True)
    while (l:=await r.readline()):
        c=l.decode().strip()
        if not c: continue
        if c=="exit": break
        if S["drop"] and c.startswith("moveJ"): print("STUB <",c,"| cable pulled",flush=True); S["drop"]=False; w.transport.abort(); return
        a=reply(c)
        if c not in("state","wherej"): print(f"STUB < {c:44s} > {a[:70]}",flush=True)
        w.write((a+"\r\n").encode()); await w.drain()
    w.close()
async def main():
    s=await asyncio.start_server(client,"127.0.0.1",PORT); 
    async with s: await s.serve_forever()
asyncio.run(main())
