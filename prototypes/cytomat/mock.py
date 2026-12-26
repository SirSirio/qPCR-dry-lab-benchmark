"""Small stand-in for a Cytomat 2 C450-LiN PSS port. TCP. Throwaway test code. argv: port scale fault"""
import socket, sys, time
PORT, SCALE, FAULT = int(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
T = {"in": 20, "mvts": 12, "mvst": 12, "vi": 8, "va": 5, "vd": 5, "gp": 2, "sp": 2}
S = dict(slots={i: None for i in range(1, 15)}, station="P1", shovel=None, gate=False, door=False,
         err=0, warn=0, ready=False, busy_until=0.0, after=None, vi=False, shake=0, rpm=[300, 300],
         t=[37.0, 37.0], c=[8.0, 8.0], h=[80.0, 78.0])
S["slots"][3] = "P3"
if FAULT == "empty_slot": S["slots"][3] = None          # someone took the plate by hand
if FAULT == "door_open": S["door"] = True
def start(sec, after): S.update(busy_until=time.time() + sec * SCALE, after=after, ready=False)
def tick():
    if S["after"] and time.time() >= S["busy_until"]:
        f, S["after"] = S["after"], None; f(); S["ready"] = True
def bs():
    v = (1 if S["after"] else 0) | (2 if S["ready"] else 0) | (4 if S["warn"] else 0) | (8 if S["err"] else 0) \
        | (16 if S["shovel"] else 0) | (32 if S["gate"] else 0) | (64 if S["door"] else 0) | (128 if S["station"] else 0)
    return v
def cks(s):
    x = 0xFF
    for ch in s: x ^= ord(ch)
    return x
def handle(line):
    tick()
    if line.startswith("?:2000"):
        body = "!:2000:21:00000000;0000;0000;0000;0000;0000:"; body = body.replace(":21:", f":{len(body.split(':')[3]):02x}:")
        return body + f"{cks(body):02x}"
    fam, _, rest = line.partition(":"); w = rest.split(); cmd, p = w[0], w[1:]
    if fam == "ch":
        if cmd == "bs":
            v = bs()
            if not S["after"]: S["ready"] = False         # ready is withdrawn after one query (manual 50069763 p. 24)
            return f"bs {v:02x}"
        if cmd == "be": return f"be {S['err']:02x}"
        if cmd == "bw": return f"bw {S['warn']:02x}"
        if cmd == "pb": return {"01": "pb 0002", "30": "pb 0001", "31": "pb 0001", "20": f"pb {S['rpm'][0]:04}", "21": f"pb {S['rpm'][1]:04}"}[p[0]]
        if cmd == "as": return f"as {S['shake']}"
        if cmd == "it": return ("tb" if FAULT == "tb_key" else "it") + f" {S['t'][0]:+05.1f} {S['t'][1]:+05.1f}"
        if cmd == "ic": return f"ic {S['c'][0]:+05.1f} {S['c'][1]:+05.1f}"
        if cmd == "ih": return f"ih {S['h'][0]:+05.1f} {S['h'][1]:+05.1f}"
        return "er 02"
    if fam == "rs" and cmd == "be": S["err"] = 0; return f"ok {bs():02x}"
    if S["after"]: return "er 01"
    if S["door"] and fam == "mv": return "er 40"
    if fam == "ll" and cmd in ("it", "ic", "ih"): S[cmd[1]][0] = float(p[0]); return f"ok {bs():02x}"
    if fam == "se" and cmd == "pb": S["rpm"][int(p[0]) - 20] = int(p[1]); return f"ok {bs():02x}"
    if (fam, cmd) == ("ll", "in"): start(T["in"], lambda: S.update(vi=False)); return "ok 01"
    if (fam, cmd) == ("ll", "vi"):
        if FAULT != "vi_noop": start(T["vi"], lambda: S.update(vi=True))
        else: start(T["vi"], lambda: None)
        return "ok 01"
    if (fam, cmd) == ("ll", "va"):
        if not S["vi"]: return "er 64"
        start(T["va"], lambda: S.update(shake=3)); return "ok 01"
    if (fam, cmd) == ("ll", "vd"): start(T["vd"], lambda: S.update(shake=0)); return "ok 01"
    if fam == "mv" and cmd in ("ts", "st"):
        n = int(p[0])
        if n not in S["slots"]: return "er 05"
        if cmd == "ts":
            if not S["station"]: return "er 31"
            def done():
                if FAULT == "shovel_stuck": S.update(err=0x08, gate=True, shovel=S["station"], station=None); return
                if FAULT == "gate": S.update(err=0x07, gate=True, shovel=S["station"], station=None); return
                if S["slots"][n]: S.update(err=0x03, shovel=S["station"], station=None); return
                S["slots"][n], S["station"] = S["station"], None
            start(T["mvts"], done)
        else:
            if S["station"]: return "er 32"
            def done():
                if not S["slots"][n]: S["err"] = 0x13 if FAULT == "empty_slot" else 0x02; return
                S["station"], S["slots"][n] = S["slots"][n], None
            start(T["mvst"], done)
        return "ok 01"
    return "er 02"
srv = socket.socket(); srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); srv.bind(("127.0.0.1", PORT)); srv.listen(1)
print("listening", flush=True)
n_mv = 0
while True:
    c, _ = srv.accept(); buf = b""
    try:
        while True:
            d = c.recv(256)
            if not d: break
            buf += d
            while b"\r" in buf:
                line, buf = buf.split(b"\r", 1); line = line.decode().strip("\n")
                if line.startswith("mv:") : n_mv += 1
                if FAULT == "lost" and n_mv: r = None
                else: r = handle(line)
                print(f"{line!r} -> {r!r}", flush=True)
                if r is not None: c.sendall(r.encode() + b"\r")
    except OSError: pass
