"""Throwaway proof: a STAR firmware mock in its own process. Standard library only; no PyLabRobot.
One command line in, one reply line out, CRLF-framed over TCP. First free port is printed."""
import re, socket, sys, threading, time, json
rec = json.load(open(sys.argv[1]))
fault = sys.argv[2] if len(sys.argv) > 2 else "none"
dev = rec["device"]; L = dev["left_arm"]; isw = rec["arms"]["left"]["iswap"]; pip = rec["arms"]["left"]["pipettes"]
AUTOLOAD = HEAD96 = False                 # left out of the proof to keep it small
S = dict(init=False, r0=False, tips=[0]*8, piston=[0]*8, x=1000, y=[4050-268*i for i in range(8)],
         z=[3340]*8, ry=13550, rz=26661, rw=29500, rt=-26577, rg=13100, held=0, cover=1)
if fault == "restart": S.update(init=True, r0=True, tips=[1,1]+[0]*6, piston=[5000,5000]+[0]*6, held=1, rg=[13100][0], cover=1)
if fault == "cover": S.update(cover=0)
def bits(names): return sum(1 << i for i, n in enumerate(names) if n)
slots = lambda k, n: list(isw[k].values())[:n]
def sig(v, w): return f"{v:+0{w+1}d}"
def ch(m): return "123456789ABCDEFG".index(m[1]) if m[0] == "P" else None
def lst(p, k): return [int(v) for v in p[k].rstrip("&").split()]
class Drop(Exception): pass
class Silent(Exception): pass
def answer(m, c, p, raw):
    ok = "er00/00" if m == "C0" else "er00"
    mc = m + c
    if m == "C0":
        if c == "RM": return "kb%02X" % bits([1, 1, 1, AUTOLOAD]) + "kp08"
        if c == "QM":
            ka = 1 | (HEAD96 << 1) | (1 << 16)
            return (f"ka{ka:06X}ke00000000xt{dev['instrument_size_slots']:02}xa{dev['autoload_size_slots']:02}"
                    f"xw{int(dev['tip_waste_x_position']*10):05}xl03xn00xr00xo00xm03500xx06000xu3540xv3700kc0kr0ys090kl360km360ym6065yu0060yx0060")
        if c == "RU": return "ru%05d %05d 00000 00000" % tuple(int(v*10) for v in L["x_range"])
        if c == "UA": return "ua%05d 00000 %s %s 00000 00000" % (int(L["wrap_size"]*10), sig(int(L["workspace_x_range"][0]*10), 5), sig(int(L["workspace_x_range"][1]*10), 5))
        if c == "RI": return "si0000snMOCK"
        if c == "RF": return "rf" + dev["firmware_version"]
        if c == "QW": return f"qw{int(S['init'])}"
        if c == "QC": return f"qc{S['cover']}"
        if c == "RA": return "kg%03d" % round(isw["elbow_x_offset"]*10)
        if c == "RT": return ok + "rt" + " ".join(map(str, S["tips"]))
        if c == "RY": return ok + "ry" + " ".join(sig(v, 4) for v in S["y"])
        if c == "RZ": return ok + "rz" + " ".join(sig(v, 4) for v in S["z"])
        if c == "RL": return ok + "lh" + " ".join("1900" for _ in range(8))
        if c == "QP": return f"ph{S['held']}"
        if c == "VI": S["init"] = True; return ok
        if c == "DI": S["tips"] = [0]*8; S["piston"] = [0]*8; return ok
        if c == "FI": S["r0"] = True; return ok
        if c == "KX": S["x"] = int(p["xs"]); return ok
        if c == "PG": S["held"] = 0; return ok
        if c in ("PP","PO","GC"):
            if fault == "no_plate": return "er99/00 R021/94"
            S["held"] = 1; return ok
        if c in ("PR","PI"):
            if not S["held"]: return "er99/00 R023/96"
            S["held"] = 0; return ok
        if not S["cover"] and c in ("TP","TR","AS","DS"): return "er99/00 P125/36 P225/36"
        if c in ("TP", "TR", "AS", "DS"):
            tm = (lst(p, "tm") + [0]*8)[:8]
            S["x"] = max(lst(p, "xp"))
            for i, y in enumerate(lst(p, "yp")[:8]):
                if tm[i]: S["y"][i] = y
            errs = []
            for i in range(8):
                if not tm[i]: continue
                if c == "TP":
                    if fault == "no_tip" and i == 1: errs.append(f"P{i+1}08/75"); continue
                    if S["tips"][i]: errs.append(f"P{i+1}07/76"); continue
                    S["tips"][i] = 1; S["piston"][i] = 0
                elif not S["tips"][i]: errs.append(f"P{i+1}08/75")
                elif c == "TR": S["tips"][i] = 0
                elif c == "AS":
                    v = lst(p, "av")[i]
                    if fault == "clot" and i == 0:
                        S["piston"][i] += v // 3; errs.append(f"P{i+1}20/82"); continue
                    S["piston"][i] += v
                elif c == "DS": S["piston"][i] -= min(S["piston"][i], lst(p, "dv")[i])
            if fault == "drop" and c == "AS": raise Drop
            if fault == "hang" and c == "AS": raise Silent
            return ("er99/00 " + " ".join(errs)) if errs else ok
        return ok
    if m == "X0":
        if c == "RF": return "rf" + L["firmware_version"]
        if c == "QW": return "qw1"
        if c == "RX": return f"rx{S['x']:+06d} {S['x']:+06d}"
        if c == "XP": S["x"] = int(p.get("xp", p.get("la", S["x"])))
        return ok
    if m == "R0":
        if c == "RF": return "rf" + isw["firmware_version"]
        if c == "QW": return f"qw{int(S['r0'])}"
        if c == "RA":
            t = p["ra"]
            v = {"pw": slots("elbow_drive_predefined_increments", 9) + [1378], "pt": slots("wrist_drive_predefined_increments", 9) + [1377],
                 "py": slots("elbow_predefined_y_positions_increments", 10), "pz": slots("elbow_predefined_z_positions_increments", 10),
                 "pg": slots("gripper_drive_predefined_increments", 10)}[t]
            return t + " ".join(sig(x, 5) for x in v)
        if c in ("RY", "RZ", "RG"): v = S[c.lower()]; return f"{c.lower()}{sig(v,5)} {sig(v,5)}"
        if c == "GB" and fault == "no_plate": return "er94"
        if c in ("RW", "RT"): v = S[c.lower()]; return f"{c.lower()}{sig(v,5)} {sig(v,5)}"
        return ok
    i = ch(m)
    if i is not None:
        if c == "RF": return "rf" + pip["channels"][i]["firmware_version"]
        if c == "VW": return "vw0 0 1 0"
        if c == "VY": return "yc194 194"
        if c == "RD": return "rd%05d" % round(S["piston"][i]/10/pip["dispensing_drive_uL_per_increment"])
        if c == "AA":
            for k, v in p.items():
                if k != "id": S.setdefault("aa", {})[(i, k)] = v.strip()
            return ok
        if c == "RA":
            k = p["ra"]; return k + S.get("aa", {}).get((i, k), {"yv": "05400", "yr": "4", "zv": "11652", "zr": "074"}[k])
        if c == "RP": return "rp+0004"
        if c == "RZ": return "rz+31200 +31200"
        return ok
    return "er30"                          # unknown module
def serve(conn):
    buf = b""
    while True:
        d = conn.recv(4096)
        if not d: return
        buf += d
        while b"\r\n" in buf:
            line, buf = buf.split(b"\r\n", 1); raw = line.decode()
            m, c, rest = raw[:2], raw[2:4], raw[4:]
            fields = dict(re.findall(r"([a-z][a-z])([^a-z]*)", rest)) if not (mm := re.search(r"ra([a-z]{2})", rest)) else {"ra": mm[1], **dict(re.findall(r"(id)(\d+)", rest))}
            idf = f"id{fields['id']}" if "id" in fields else ""
            try: body = answer(m, c, fields, raw)
            except Drop: conn.close(); return
            except Silent: print("SILENT", raw[:30], flush=True); continue
            time.sleep(0.002); conn.sendall(f"{m}{c}{idf}{body}\r\n".encode())
s = socket.create_server(("127.0.0.1", 0)); print(s.getsockname()[1], flush=True)
while True:
    c, _ = s.accept(); threading.Thread(target=serve, args=(c,), daemon=True).start()
