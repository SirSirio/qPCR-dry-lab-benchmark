"""Throwaway mock: python mock_cytation.py PORT [fault]"""
import socket, sys, re
port=int(sys.argv[1]); fault=sys.argv[2] if len(sys.argv)>2 else ""
fw=sys.argv[3] if len(sys.argv)>3 else "2.07"
S=dict(tray="in",plate=True,geom=None,geom_h=None,assay=None,led=0,temp=236)
OK=b"0000\x03"
def st(c): return c.encode()+b"\x03"
CAP={2000:"1",2056:"1",2064:"1",2138:"1",2108:"12",2126:"1",2088:"1402",2098:"111,00.094\x00",2102:"16"}
def body():
    a=S["assay"]
    # assay layout: 4 length digits, then record; bounds located by regex below
    m=re.match(r"\d{4}01(\d\d)(\d\d)(\d\d)(\d\d)",a); r0,c0,r1,c1=map(int,m.groups())
    out="01,1,\r000:00:00.0,237"; rows=[]
    for i,r in enumerate(range(r0,r1+1)):
        cols=list(range(c0,c1+1)); cols=cols if i%2==0 else cols[::-1]
        rows.append("".join(f",{r:02},{c:02},"+("*******" if fault=="sat" and (r,c)==(1,1) else f"+{0.1+r/100+c/1000:.4f}") for c in cols))
    if fault in("half_status","half_noerr"): rows=rows[:3]
    b=(out+"\r\n".join(rows)+"\r\n237\x1a").encode()
    ck=sum(b[6:])&255
    status={"half_status":b"4E01","full_status":b"4E01"}.get(fault,b"0000")
    return b+b"%03d\x1a"%ck+status+b"\x03"
class Drop(Exception): pass
def serve(c):
    buf=b""
    def need(n):
        nonlocal buf
        while len(buf)<n:
            d=c.recv(4096)
            if not d: raise Drop
            buf+=d
        r,buf2=buf[:n],buf[n:]; buf=buf2; return r
    def etx():
        r=b""
        while not r.endswith(b"\x03"): r+=need(1)
        return r
    def log(*a): print(*a,flush=True)
    while True:
        l=need(1)
        if fault=="silent": log("<-",l,"(no answer)"); continue
        if fault=="baud": c.sendall(b"\xf8"); log("<-",l,"-> F8"); continue
        if fault=="nak": c.sendall(b"\x15"); continue
        if l==b"x": c.sendall(b"\x10"+OK); log("<- x"); continue
        c.sendall(b"\x06"); p=b""
        if l==b"e": r=f"1320200  Version {fw}   ".encode()+OK
        elif l==b"C": r=b"98765432        "+OK
        elif l==b"h":
            if fault=="htimeout": continue
            r=(b"999" if fault=="h999" else b"%03d"%S["temp"])+OK
        elif l==b"z": p=etx(); q=int(p[:4]); r=CAP.get(q,"0").encode().ljust(17,b"0")+OK
        elif l==b"&": p=need(2); r=b"00"+OK
        elif l==b"J": S["tray"]="out"; r=OK
        elif l==b"A":
            r=st("5A00") if fault=="obstructed" else OK
            if r==OK: S["tray"]="in"
        elif l==b"y":
            p=etx(); h=p[-5:-1]
            r=st("5B00") if S["tray"]=="in" and S["geom_h"] not in(None,h) or fault=="5b00" else OK
            if r==OK: S["geom_h"]=h
        elif l==b"t": p=etx(); r=OK
        elif l==b"g": p=need(5); r=OK
        elif l==b"D":
            p=need(4); 
            if p==b"0033": p+=etx(); r=OK
            else:
                n=int(p); p+=need(n); S["assay"]=p.decode();                 d=b"000000000000001000000000049"
                r=b"035"+d; r+=b"%03d"%(sum(d)%256)+OK
        elif l==b"O":
            c.sendall(OK)
            if fault=="drop": b=body(); c.sendall(b[:200]); log("DROP"); raise Drop
            if S["assay"]: c.sendall(body())
            log("<- O"); continue
        elif l==b"i":
            k=need(1); p=k+need({b"q":1,b"o":1,b"h":1,b"L":4,b"l":1,b"F":7,b"x":0}[k]); r=OK
            if k==b"q": r={b"q1":b"   1225010   1225010",b"q2":b"   1225100   1225007",b"q3":b"   1225101   1225007",b"q4":b""}[p]+OK
            if k==b"h": r={b"h2":b"   1320520   0000",b"h3":b"   1320521   0000",b"h4":b"   1322026   0000"}.get(p,b"*******")+OK
            if k==b"o": r=b"040000013047445745485351                  5348443844460020564840          2"+OK if p==b"o1" else b"0000 0000 "+OK
            if k==b"F" and fault=="focus": r=st("570F")
            if k==b"L": S["led"]=0 if p==b"L0001" else int(p[-2:])
        elif l==b"Y":
            k=need(1); p=k+need({b"P":4,b"W":5,b"Z":19,b"O":8}[k]); r=OK
        else: log("?",l); r=st("FFFF")
        log("<-",(l+p).decode("latin").replace("\x03","<ETX>"),"->",r[:60]); c.sendall(r)
s=socket.create_server(("127.0.0.1",port)); print("listening",flush=True)
while True:
    c,_=s.accept()
    try: serve(c)
    except (Drop,OSError): pass
    finally: c.close()
