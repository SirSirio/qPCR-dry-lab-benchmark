"""Throwaway stand-in for a FluidX IntelliXcap 96. Speaks STX/ETX over TCP. python ixc_mock.py FAULT SPEED"""
import socket,sys,time,json
FAULT,SPEED=sys.argv[1],float(sys.argv[2])            # SPEED = lab seconds per real second
DUR=dict(h=42,i=45,b=45,f=5,g=5,Z=15,z=15,Q=42)       # h,i: LVL figures; others: estimate
class M:
    tray="in"; caps_on_head=0; caps_on_tubes=96; rack=True; detect=True; code=0; state="OK"; op=None; t1=0; done=None; estop=False; mute=False; caps_order="A1..H12"; rack_turned=False
m=M()
if FAULT=="no-rack": m.rack=False
if FAULT=="estop-at-connect": m.estop=True
if FAULT in("cap-left-silent",): m.detect=True
def fr(*p): return b"".join(b"\x02"+x.encode()+b"\x03" for x in p)
def word():
    if m.state=="MANUAL": return "StatusMANUAL"
    if m.state=="ERROR": return "StatusERROR"
    if m.state=="SLEEP": return "StatusSLEEP"
    if m.op or m.estop: return "StatusBUSY"
    return "StatusRECAP" if m.caps_on_head else "StatusOK"
def finish():
    if m.op and time.time()>=m.t1:
        c,m.op=m.op,None
        if c in"Zz": m.state,m.code="OK",0; m.done=c+"DONE"; return
        if c=="f": m.tray="out"
        if c=="g": m.tray="in"
        if c in"hQ":
            if not m.rack: m.state,m.code="ERROR",113; return
            if FAULT=="wrong-height": m.state,m.code="ERROR",114; return
            left=1 if (FAULT.startswith("cap-left") and c=="h") else 0
            m.caps_on_head+=m.caps_on_tubes-left; m.caps_on_tubes=left
            if left and m.detect: m.state,m.code="MANUAL",136
        if c=="i":
            if FAULT=="recap-jam": m.state,m.code="MANUAL",137; return
            if FAULT.startswith("recap-height"): m.state,m.code="ERROR",118; return
            m.caps_on_tubes+=m.caps_on_head; m.caps_on_head=0
        if c=="b": m.caps_on_head=0
def start(c): m.op,m.t1=c,time.time()+DUR[c]/SPEED
def answer(c):
    finish(); ok=["\x06",c+"OK"]
    if c=="a":
        x,m.done=m.done,None
        return fr(*ok,*([x] if x and FAULT.endswith("+z") else []),word())
    if c=="8": return fr(*ok,f"{m.code:03d}")
    if c=="e": return fr(*ok,"".join(str(int(x)) for x in(m.caps_on_head>0,0,not m.detect,0,1,1,1,m.state=="SLEEP",m.tray=="out",m.state=="MANUAL",m.estop,0)))
    if c=="V": return fr(*ok,"0050,0023,0020")
    if c=="N": return fr(*ok,"010,000123,00000000")
    if c=="E": return fr(*ok,"10221")
    if c in"lL": m.detect=c=="L"; return fr(*ok,"ErrorDetectON" if m.detect else "ErrorDetectOFF")
    if c in DUR:
        if m.estop or (m.op) or (m.state!="OK" and c not in"Zz"): return fr(*ok,"CommandIgnore")
        if (c=="f" and m.tray=="out") or(c=="g" and m.tray=="in"): return fr(*ok,"CommandIgnore")
        start(c); return fr("\x06",("h" if c=="Q" else c)+"OK")
    if c=="5" and m.state=="MANUAL": n=m.caps_on_head; m.caps_on_head=0; return fr(*ok,"EjectDONE")
    return fr(*ok,"CommandIgnore")
s=socket.create_server(("127.0.0.1",0)); print(json.dumps(dict(ready="intellixcap96",port=s.getsockname()[1])),flush=True)
LOG=open(f"mock_{FAULT}.log","w")
def print(*a,**k): LOG.write(" ".join(map(str,a))+"\n"); LOG.flush()
polls=0
while True:
    c,_=s.accept(); buf=b""
    while True:
        try: d=c.recv(64)
        except OSError: break
        if not d: break
        buf+=d
        while b"\x03" in buf:
            x,buf=buf.split(b"\x03",1); k=x.decode(); r=answer(k)
            if m.op=="h" and k=="a": polls+=1
            if FAULT=="silent-cable" and polls>=2: m.mute=True
            if FAULT=="link-cut" and polls==2: polls=99; print("mock> ",k,"-> connection closed, decap goes on",flush=True); c.close(); d=None; break
            print("mock> ",k,"->","(nothing)" if m.mute else r,"| head",m.caps_on_head,"tubes",m.caps_on_tubes,flush=True)
            if not m.mute: c.sendall(r)
        if d is None: break
