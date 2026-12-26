"""Stand-in for the a4S sealer. Own process, one TCP port instead of the serial cable.
usage: a4s_mock.py [--port N] [--speed N] [--fault NAME] [--manual-format]"""
import argparse, json, random, select, socket, sys, time
def crc(body, new=False):            # body: '*' and everything before the CRC. new: the recorded frames leave '*' and '!' out of the sum
    s = (0x100 - sum(body.encode()) + (0x2A if new else -0x21)) & 0xFF
    return "ABCDEFGHIJKLMNOP"[s >> 4] + "ABCDEFGHIJKLMNOP"[s & 15]
NEW = True
def frame(body): return (body + crc(body, NEW) + "!\r").encode()
class A4S:
    HEAT, MOVE, PRESS = 3.0, 2.0, 1.5     # degC/s, s, s: estimates, no published value
    def __init__(s, fault, speed, manual):
        s.fault, s.speed, s.manual = fault, speed, manual
        s.t = 0.0; s.temp = 25.0; s.set = 100; s.time = 30; s.heat = False
        s.pos = 1.0; s.goal = 1.0; s.sys = 0; s.err = 0; s.warn = 0; s.steps = []; s.cycles = 1119; s.sec = 6397834
        s.last = 0.0; s.film = fault != "film_out"; s.sealed = False; s.mute = False; s.block = "up"
    def cmd(s, c):
        if not c.startswith("*") or len(c) < 5: return "*N"
        name, par = c[3:5], c[5:].lstrip("=").rstrip("!")[:-2]
        if s.fault == "busy": return "*X"
        if name == "SR": s.err, s.warn, s.sys, s.steps = (s.err if s.fault == "hard_error" else 0), 0, 0, []
        elif name == "DH":
            if not 50 <= int(par) <= 200: return "*N"
            s.set, s.heat = int(par), True
        elif name == "DT":
            if not 1 <= int(par) <= 100: return "*N"
            s.time = int(par)
        elif name in ("H1", "H0"): s.heat = name == "H1"
        elif name == "MO": s.goal = 1.0
        elif name == "MC": s.goal = 0.0
        elif name == "GS": s.start()
        elif name != "GF": return "*N"
        return "*Y"
    def start(s):
        s.sys = 1; s.steps = [("in", 0), ("down", s.PRESS), ("press", s.time/10), ("up", s.PRESS), ("out", 0)]
    def fail(s, code): s.err, s.sys, s.steps = code, 3, []
    def tick(s, dt):
        goal = s.set if s.heat else 25
        if s.fault == "power_saving" and s.sec > 6397834+35: goal = 40; s.HEAT = 3.0   # standby, shortened from 1 h to 35 s
        if s.fault == "heater_weak": goal = min(goal, 120)
        step = s.HEAT*dt; s.temp += max(-step, min(step, goal-s.temp))
        if s.pos != s.goal:
            if s.fault == "tray_jam" and s.goal == 0 and s.pos < .6: return s.fail(3)
            m = dt/s.MOVE; s.pos += max(-m, min(m, s.goal-s.pos))
        if s.steps:
            n, left = s.steps[0]
            if n == "in": s.goal = 0.0
            if n == "out": s.goal = 1.0
            if n in ("in", "out"): done = s.pos == s.goal
            else:
                s.block = "down" if n == "press" else "moving"; left -= dt; s.steps[0] = (n, left); done = left <= 0
                if n == "up" and s.fault == "block_stuck": s.block = "down"; return s.fail(2)
                if n == "down" and s.fault in ("no_plate", "film_out"): s.warn = 1; s.sys, s.steps = 1, []; return   # waits for a person (code 1 is a placeholder)
                if n == "press" and s.fault == "link_lost": s.mute = True
            if done:
                s.steps.pop(0)
                if n == "up": s.block = "up"; s.cycles += 1; s.sealed = s.fault != "partial_seal"
                if not s.steps: s.sys = 0
    def group(s):
        s.sec += 1; bits = (s.pos == 1)*2 + (s.pos == 0)*4 + (0 < s.pos < 1)*1 + 8 + (s.block == "up")*32 + (s.block == "down")*64 + 1024
        hb = 0 if not s.heat else 1 if abs(s.temp-s.set) < .5 else 2 if s.temp < s.set else 3
        left = next((int(l*10) for n, l in s.steps if n == "press"), 0)
        clock = time.strftime("%H:%M:%S", time.gmtime(s.sec)); t = f"*T{clock}={round(s.temp*10)},{s.sys},{hb},{s.err:02d},{s.warn:02d},"
        if s.manual: return frame(f"*D511A={s.sec:010d},{s.cycles:010d}") + frame(t + f"{bits & 1023:03d},{left:03d}")
        g = frame(f"*D031={s.sec:010d},{s.cycles:010d},{s.set*10:04d},{s.time:03d},005") + frame("*C=1005") + frame(t + f"{bits:05d},{left:03d},0,0")
        return g.replace(b",0", b",\xff", 1) if s.fault == "garbled" and random.random() < .5 else g
def main():
    global NEW
    a = argparse.ArgumentParser(); a.add_argument("--port", type=int, default=0); a.add_argument("--speed", type=float, default=1)
    a.add_argument("--fault", default=""); a.add_argument("--manual-format", action="store_true"); a.add_argument("--log", default=""); o = a.parse_args()
    L = socket.create_server(("127.0.0.1", o.port)); print(json.dumps({"ready": "a4s", "port": L.getsockname()[1]}), flush=True)
    NEW = not o.manual_format; m = A4S(o.fault, o.speed, o.manual_format); log = open(o.log, "w") if o.log else None
    if o.fault == "hard_error": m.err, m.sys = 9, 3
    while True:
        c, _ = L.accept(); buf = b""; prev = nextg = time.time()
        def send(x):
            if m.mute: return
            c.sendall(x)
            if log: log.write(x.decode("latin-1").replace("\r", "<CR>\n")); log.flush()
        try:
            while True:
                r, _, _ = select.select([c], [], [], .01); now = time.time(); dt = (now-prev)*o.speed; prev = now
                while dt > 0: d = min(dt, .05); m.tick(d); dt -= d
                if now >= nextg: nextg += 1/o.speed; send(m.group())
                if r:
                    x = c.recv(256)
                    if not x: break
                    buf += x
                    while True:
                        ends = [i for i in (buf.find(b"!")+1, (buf.find(b"ZZ")+2) if b"ZZ" in buf else 0) if i > 0]
                        if not ends: break
                        k = min(ends); one, buf = buf[:k], buf[k:]
                        if log: log.write(f"   >> {one.decode('latin-1')}\n")
                        ans = m.cmd(one.decode("latin-1")); send(frame(ans + one.decode("latin-1")[1:3]))
        except OSError: pass
        c.close()
if __name__ == "__main__": main()
