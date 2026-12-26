"""Layout E: refrigerated 20 ft container, extended PF400 on a 2.0 m rail, ten machines.
Checks overlaps, reach with PyLabRobot's own arm outlines, and a full path to every station. mm and degrees.
x along the room (door at the right), y from front wall to back wall, z up. Run: python layout_e.py"""
import json, math, os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
g = json.load(open(os.path.join(HERE, "..", "pf400", "run", "geom.json")))
L, W, H, DUCT = 5451, 2290, 2264, 150              # inside of the container: maker's page; duct zone: ours
L1, L2, TCP = 302, 289, 162                        # extended arm, v23 gripper
X0, TRAVEL, YR = 150, 2000, 1100                   # rail: left end, travel, centre line
S0 = X0 + 201 + 101                                # rail end -> carriage centre 201.5, shoulder ~101 in front of it
MARG, OUT = 10, 220                                # least air; straight way in and out
GRIP = 20                                          # grip line above the plate seat
def b(id, x, y, z, w, d, h, kind="solid"): return dict(id=id, x=x, y=y, z=z, w=w, d=d, h=h, kind=kind)
def bay(id, x, w, d, y0, shelves, h=2050, p=45):
    o = [b(f"{id}_post{i}", px, py, 0, p, p, h) for i, (px, py) in enumerate(((x, y0), (x+w-p, y0), (x, y0+d-p), (x+w-p, y0+d-p)))]
    return o + [b(f"{id}_shelf{z}", x+p, y0, z-40, w-2*p, d, 40) for z in shelves]
def st(p, seat, long, dirs, skip=()): return dict(p=p, z=seat+GRIP, long=long, dirs=dirs, skip=tuple(skip))
F, K, R, LFT, E = (0, -1), (0, 1), (1, 0), (-1, 0), (1, 0)
def build():
    B, T = [], {}
    # front wall, left to right
    B += bay("rackA", 150, 800, 700, 0, (600, 900, 1500))
    B += [b("cytation5", 440, 152, 900, 416, 514, 445)]
    T["Cytation 5"] = st((648, 733), 1016, "y", (F,), ["cytation5"])
    T["rescue place, front"] = st((600, 600), 600, "x", (F,), ["rackA_shelf600"])
    B += [b("waste_bin", 450, 450, 0, 300, 240, 300)]
    T["waste bin"] = st((600, 570), 330, "x", (F,), ["waste_bin"])
    B += bay("rackB", 1000, 600, 650, 0, (1000, 1500))
    B += [b("microspin_frame", 1075, 150, 360, 450, 450, 40), b("microspin", 1097, 194, 400, 406, 406, 381)]
    T["MicroSpin"] = st((1300, 505), 645, "x", (F,), ["microspin"])
    B += [b("intellixcap", 1172, 80, 1000, 256, 464, 340), b("intellixcap_tray", 1230, 544, 1012, 140, 121, 15)]
    T["IntelliXcap 96"] = st((1300, 613), 1031.5, "x", (F,), ["intellixcap", "intellixcap_tray"])
    for name, z in (("Cytomat cold, below", 50), ("Cytomat warm, above", 1000)):
        i = name.split()[1].strip(",")
        B += [b(f"cytomat_{i}", 1700, 60, z, 572, 511, 905), b(f"cytomat_{i}_station", 1700, 571, z+100, 572, 176, 250, "zone")]
        T[name] = st((1700+319, 676), z+214, "y", (F,), [f"cytomat_{i}"])
    B += [b("cytomat_skid", 1700, 60, 0, 572, 511, 50), b("cytomat_shelf", 1700, 60, 960, 572, 511, 40)]
    B += [b(f"cyto_post{i}", x, y, 0, 45, 45, 1000) for i, (x, y) in enumerate(((1650, 60), (2277, 60), (1650, 526), (2277, 526)))]
    B += [b("freezer_base", 2400, 30, 0, 485, 541, 400), b("freezer", 2400, 30, 400, 485, 440, 823)]
    T["Freezer STX44-DF"] = st((2642, 571), 1000, "y", (F,), ["freezer"])
    # back wall, left to right
    B += [b("power_cabinet", 0, 1890, 0, 400, 400, 2000)]
    B += [b("starlet_table", 750, 1459, 783, 1124, 831, 40), b("starlet", 750, 1459, 823, 1124, 781, 903), b("starlet_nest", 589, 1615, 1048, 128, 86, 40)]
    T["STARlet nest"] = st((653, 1658), 1088, "x", (K,), ["starlet_nest"])
    B += [b("chiller", 850, 1800, 0, 200, 430, 581)]
    B += [b("sealer_stand", 2800, 1483, 0, 230, 507, 270), b("sealer", 2800, 1483, 270, 230, 507, 276), b("sealer_tray", 2840, 1318, 330, 150, 165, 20)]
    T["Sealer a4S"] = st((2915, 1393), 350, "y", (K, R, LFT), ["sealer", "sealer_tray"])
    B += bay("rackC", 1900, 600, 400, 1480, (400, 700, 1000, 1500))
    for z, what, h in ((400, "empty tubes", 49), (700, "tips", 60), (1000, "plates", 45)):      # three spots side by side on each shelf
        for side, x in (("left", 2030), ("middle", 2200), ("right", 2370)):
            B += [b(f"{what}_{side}", x-64, 1517, z, 128, 86, h)]
            T[f"{what}, {side}"] = st((x, 1560), z, "x", (K,), [f"rackC_shelf{z}", f"{what}_{side}"])
    # end of the rail
    B += [b("benchcel_table", 3060, 998, 660, 864, 203, 40), b("benchcel", 3060, 998, 700, 864, 203, 1260), b("benchcel_nest", 2856, 1036, 860, 128, 128, 40)]
    T["BenchCel nest"] = st((2920, 1100), 900, "x", (E, F, K), ["benchcel_nest"])
    T["BenchCel nest, turned plate"] = st((2920, 1100), 900, "y", (E,), ["benchcel_nest"])
    B += [b("turning_nest", 2840, 732, 360, 150, 150, 40), b("turning_post", 2890, 782, 0, 50, 50, 360)]
    T["turning place"] = st((2915, 807), 400, "x", (F, E), ["turning_nest", "turning_post"])
    B += [b("rail", X0, YR-103, 0, TRAVEL+381, 206, 105), b("arm_lane", X0+84, YR-117, 0, TRAVEL+234, 234, 1565, "zone")]
    return B, T
def hit(p, q): return all(p[a] < q[a]+q[s] and q[a] < p[a]+p[s] for a, s in (("x", "w"), ("y", "d"), ("z", "h")))
def static(B):
    bad = [f"outside or in ducts: {p['id']}" for p in B if min(p["x"], p["y"]) < 0 or p["x"]+p["w"] > L or p["y"]+p["d"] > W or p["z"]+p["h"] > H-DUCT]
    for i, p in enumerate(B):
        for q in B[i+1:]:
            if p["kind"] == q["kind"] == "zone" or {p["id"], q["id"]} == {"rail", "arm_lane"}: continue
            if hit(p, q): bad.append(f"overlap: {p['id']} / {q['id']}")
    return bad
# --- the arm: outlines from PyLabRobot, height bands relative to the grip line
def dens(P, n=4):
    P = np.array(P, float); Q = np.roll(P, -1, 0); return np.concatenate([P+(Q-P)*k/n for k in range(n)])
def parts(short, n=5):
    w, half = (127.76, 42.74) if short else (85.48, 63.88); G = g["grip"]["127.8" if short else "85.5"]
    body = np.concatenate([dens(v, n) for k, v in G.items() if "finger" not in k])
    fin = np.concatenate([dens(v, n) for k, v in G.items() if "finger" in k]+[dens([(TCP-half, -w/2), (TCP+half, -w/2), (TCP+half, w/2), (TCP-half, w/2)], n)])
    th = np.linspace(0, 2*np.pi, 4*n, endpoint=False)
    l1 = np.concatenate([[(57*np.cos(t)+(L1 if np.cos(t) > 0 else 0), 57*np.sin(t)) for t in th], [(x, s*57) for x in np.linspace(0, L1, n+3) for s in (1, -1)]])
    return l1, dens(g["link2"], 2), body, fin
BAND = ((77, 214), (46, 85), (-11, 51), (-20, 40))   # last: a plate or tip box up to 60 mm above the seat
CELL = 5                                            # mm; the look-up map rounds distances by up to 4 mm
_maps = {}
def dmap(SOL, a, c, skip):
    """map of the room seen from above: distance to the nearest wall or solid between heights a and c"""
    key = (a, c, skip)
    if key not in _maps:
        x, y = np.arange(0, L+CELL, CELL, dtype=np.float32), np.arange(0, W+CELL, CELL, dtype=np.float32)
        m = np.minimum(np.minimum(x, L-x)[:, None], np.minimum(y, W-y)[None, :]); m = np.maximum(m, 0)**2      # squared distances
        for q in SOL:
            if q["z"] >= c or q["z"]+q["h"] <= a or q["id"] in skip: continue
            dx, dy = np.maximum(np.maximum(q["x"]-x, 0), x-q["x"]-q["w"])**2, np.maximum(np.maximum(q["y"]-y, 0), y-q["y"]-q["d"])**2
            np.minimum(m, (dx[:, None]+dy[None, :]).astype(np.float32), out=m)
        _maps[key] = np.sqrt(m)
    return _maps[key]
def pose(SOL, P, s, j2, j3, yaw, z, skip=(), ztop=None):
    """arrays of joint angles (rad) -> least gap to walls and solids; -1 where the arm meets its own column"""
    ex, ey = L1*np.cos(j2), L1*np.sin(j2); wx, wy = ex+L2*np.cos(j2+j3), ey+L2*np.sin(j2+j3); m = np.full(np.shape(j2), 1e9)
    for n, (Q, ox, oy, th) in enumerate(zip(P, (0*ex, ex, wx, wx), (0*ey, ey, wy, wy), (j2, j2+j3, yaw, yaw))):
        D = dmap(SOL, z+BAND[n][0], (ztop or z)+BAND[n][1], skip if n >= 2 else ()); C, S = np.cos(th), np.sin(th)
        for qx, qy in Q:
            x, y = ox+qx*C-qy*S, oy+qx*S+qy*C
            if n: m = np.where((x > -197) & (x < -62) & (y > -96) & (y < 96), -1, m)
            i, j = np.rint((x+s)/CELL).astype(int), np.rint((y+YR)/CELL).astype(int); inside = (i >= 0) & (j >= 0) & (i < D.shape[0]) & (j < D.shape[1])
            m = np.minimum(m, np.where(inside, D[np.clip(i, 0, D.shape[0]-1), np.clip(j, 0, D.shape[1]-1)], -1))
    return m
def ik(wx, wy):
    r = math.hypot(wx, wy); c = (r*r-L1*L1-L2*L2)/(2*L1*L2)
    if abs(c) > 1: return
    for sg in (1, -1):
        j3 = sg*math.acos(c); j2 = math.atan2(wy, wx)-math.atan2(L2*math.sin(j3), L1+L2*math.cos(j3)); j2 = (j2+math.pi) % (2*math.pi)-math.pi
        if abs(math.degrees(j2)) <= 93 and 12 <= math.degrees(j3) % 360 <= 348: yield sg, j2, j3
J2, J3, YAW = np.arange(-90, 91, 6), np.arange(12, 349, 6), np.arange(0, 360, 15)
GRID = np.meshgrid(np.radians(J2), np.radians(J3), np.radians(YAW), indexing="ij")
def flood(free, cur):
    cur = cur & free
    while True:
        n = cur.copy(); n[1:] |= cur[:-1]; n[:-1] |= cur[1:]; n[:, 1:] |= cur[:, :-1]; n[:, :-1] |= cur[:, 1:]; n |= np.roll(cur, 1, 2) | np.roll(cur, -1, 2); n &= free
        if (n == cur).all(): return cur
        cur = n
def travel(a):
    """poses free at EVERY height between lo and hi and at every rail position (plate held on its short or long sides)"""
    short, lo, hi = a; SOL = [q for q in build()[0] if q["kind"] == "solid" and q["id"] != "rail"]; f = np.ones(GRID[0].shape, bool); P = parts(short, 2)
    for s in range(S0, S0+TRAVEL+1, 100): f &= pose(SOL, P, s, *GRID, lo, (), hi) >= MARG+5
    return short, f
def station(a):
    """for one station and one direction: rail positions with a full path travel pose -> in front -> straight in"""
    name, d, short, home = a; B, T = build(); t = T[name]; SOL = [q for q in B if q["kind"] == "solid" and q["id"] != "rail"]; P = parts(short); C = parts(short, 2); yaw = math.atan2(d[1], d[0]); ok = {}; raw = []
    for s in range(S0, S0+TRAVEL+1, 40):
        for sg in (1, -1):
            way = []
            for k in range(12):                                      # straight in, level, k=0 at the station
                o = OUT*k/11; sol = [v for v in ik(t["p"][0]-(TCP+o)*d[0]-s, t["p"][1]-(TCP+o)*d[1]-YR) if v[0] == sg]
                if not sol: break
                way.append(sol[0][1:])
            if not way: continue
            m = pose(SOL, P, s, np.array([w[0] for w in way]), np.array([w[1] for w in way]), np.full(len(way), yaw), t["z"], t["skip"])
            if m[0] >= MARG: raw.append(s)
            if len(way) == 12 and m.min() >= MARG: ok.setdefault(s, []).append((float(m.min()), way[-1]))
    good = {}
    pick = sorted(ok)[::max(1, len(ok)//4)]                          # the path search is slow: a few rail positions
    for s in pick:
        free = pose(SOL, C, s, *GRID, t["z"]) >= MARG; r = flood(free, home)
        for gp, (a2, a3) in ok[s]:
            i, j, k = round((math.degrees(a2)+90)/6), round((math.degrees(a3) % 360-12)/6), round(math.degrees(yaw) % 360/15) % 24
            if r[max(0, i-1):i+2, max(0, j-1):j+2, k].any(): good[s] = max(good.get(s, 0), gp)
    return name, d, short, sorted(set(raw)), sorted(ok), good
def spans(v, step=40):
    o = []
    for x in v:
        if o and x-o[-1][1] <= step: o[-1][1] = x
        else: o.append([x, x])
    return ", ".join(f"{p}-{q}" for p, q in o) or "none"
def picture(B, sx=100, sy=127.3):
    CH = dict(cytation5="Y", microspin="M", intellixcap="M", cytomat_warm="C", cytomat_cold="C", freezer="F", freezer_base="F", starlet="S", starlet_nest="n", sealer="H", sealer_tray="h", benchcel="B", benchcel_nest="n", turning_nest="o", rail="=", power_cabinet="U")
    nx, ny = math.ceil(L/sx), math.ceil(W/sy); v = [["."]*nx for _ in range(ny)]
    for p in sorted(B, key=lambda p: (p["z"]+p["h"], p["id"])):
        c = CH.get(p["id"]) or ("r" if p["id"].startswith("rack") else None)
        if c:
            for j in range(ny):
                for i in range(nx):
                    if p["x"]-20 <= (i+.5)*sx < p["x"]+p["w"]+20 and p["y"]-20 <= (j+.5)*sy < p["y"]+p["d"]+20: v[j][i] = c
    return "\n".join("#"+"".join(r)+"#" for r in reversed(v))
def main():
    B, T = build(); print("static:", static(B) or "no overlaps, all inside, ducts free"); print(picture(B))
    lo, hi = min(t["z"] for t in T.values()), max(t["z"] for t in T.values()); print("grip heights", lo, "-", hi, "(arm: 154-1314)", flush=True)
    with ProcessPoolExecutor(6) as ex:
        home = dict(ex.map(travel, [(True, lo, hi+10), (False, lo, hi+10)]))
        for sh in home:
            best = None                                              # keep only the largest connected group of travel poses
            left = home[sh].copy()
            while left.any():
                seed = np.zeros_like(left); seed[tuple(np.argwhere(left)[0])] = True; r = flood(home[sh], seed); left &= ~r
                if best is None or r.sum() > best.sum(): best = r
            print("travel poses, plate held on the", "short" if sh else "long", "sides:", 0 if best is None else int(best.sum())); home[sh] = best if best is not None else np.zeros(GRID[0].shape, bool)
        jobs = [(n, d, (d[1] != 0) == (t["long"] == "x"), home[(d[1] != 0) == (t["long"] == "x")]) for n, t in T.items() for d in t["dirs"]]
        res = []
        for n, d, sh, raw, ok, good in ex.map(station, jobs):
            res.append(dict(station=n, plate_centre=T[n]["p"], seat_height=T[n]["z"]-GRIP, gripper_points=d, grip="short sides" if sh else "long sides", full_path_at_shoulder_x=sorted(good), least_air_mm=round(max(good.values())) if good else None))
            print(f"{n:26s} dir {str(d):8s} {'short' if sh else 'long '} sides | reach {spans(raw):22s} | straight in {spans(ok):22s} | full path at {sorted(good) or 'NONE'} air {max(good.values()) if good else 0:.0f}", flush=True)
    json.dump(dict(note="Layout E, output of layout_e.py. mm. Positions are our proposal (estimate).", room=dict(L=L, W=W, H=H, duct_zone=DUCT), rail=dict(x0=X0, y=YR, travel=TRAVEL, shoulder_x=[S0, S0+TRAVEL]),
              arm=dict(L1=L1, L2=L2, tool=TCP), boxes=B, stations=res), open(os.path.join(HERE, "layout_e.json"), "w"), indent=1)
if __name__ == "__main__": main()
