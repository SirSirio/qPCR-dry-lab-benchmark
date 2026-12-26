"""Layout D: arm on a rail in the middle, machines on both long walls. Same frame and box format as layout.py."""
import math
import layout as LY
from layout import b, top, hit, ROOMS, SVC
L1, L2, TOOL = 225, 210, 140          # PF400 manual p.40: links 225 and 210; 575 - 435 = 140 wrist axis to plate centre
XR = (302, 289, 140)                  # extended arm: 731 - 591 = 140
HALF = 57                             # link end radius R57, same drawing
GRIPW = 50                            # half width of the gripper: estimate
RAIL_ADD, RAIL_W, CAR_W, RAIL_H = 379, 206, 234, 113
S0 = 296                              # rail end -> shoulder axis at the start of travel: 77.5 + 234/2 + 101.6
ZMIN = 30                             # lowest grip height above the arm base
COL = {400: 679, 750: 1029, 1160: 1439}
STACK = 215                           # height of links above the fingers: read off the drawing, estimate
MARG = 20                             # clearance asked between arm and solids: our choice
TURN = L1 + HALF
def bay(id, x, w, d, levels, note, H=2200):
    P = 45; o = [b(f"{id}_post{i+1}", "solid", px, py, 0, P, P, H, "45 mm profile (estimate)") for i, (px, py) in enumerate(((x, 0), (x+w-P, 0), (x, d-P), (x+w-P, d-P)))]
    return o + [b(f"{id}_shelf{i+1}", "solid", x+P, 0, z-40, w-2*P, d, 40, n) for i, (z, n) in enumerate(levels)]
def cell(sx=1000, starw=1124, starname="starlet", cyx=200, bx2=1050, w2=700, msx=1750, cmx=2950, cmy=1000, x0=250, travel=2000, yr=1045, zcyt=900, zms=400, d2=400, stand=600, tab=823):
    B = []; T = {}
    B += bay("rack1", cyx, 800, 700, ((400, "UPS, PC, network"), (zcyt, "Cytation shelf"), (1500, "light storage")), "")
    cx = cyx+192; B.append(b("cytation5", "solid", cx, 152, zcyt, 416, 514, 445, "front faces the arm; 152 mm behind"))
    T["cytation5"] = dict(p=(cx+208, 733), z=zcyt+116, long="y", dirs=[(0, -1), (1, 0), (-1, 0)], own=[], near=["cytation5"])
    B += bay("rack2", bx2, w2, d2, ((300, "bottles, spares"), (700, "plates, tips"), (1100, "plates, tips"), (1500, "light storage")), "")
    B += bay("rack3", msx, 600, 650, ((1100, "place for one more bench machine"), (1600, "light storage")), "")
    B += [top("microspin_frame", msx+75, 150, 450, 450, zms, "own heavy frame, touches no rack"), b("microspin", "solid", msx+97, 194, zms, 406, 406, 381, "front faces the arm")]
    T["microspin"] = dict(p=(msx+300, 505), z=zms+245, long="x", dirs=[(0, -1)], own=["microspin"])
    B += [b("utility_cabinet", "solid", 0, 1792, 0, 650, 400, 2000, "power board, controls"),
          b(starname+"_table", "solid", sx, 1361, tab-40, starw, 831, 40, "table top height from Hamilton's bench"),
          b(starname, "solid", sx, 1361, tab, starw, 781, 903, "no autoload; 50 mm to the wall behind"),
          b("nest", "solid", sx-97-64, 1517, tab+225, 128, 86, 40, "plate nest for the iSWAP, left side")]
    T["star"] = dict(p=(sx-97, 1560), z=tab+265, long="x", dirs=[(0, 1)], own=["nest"])
    B += [b("cytomat_stand", "solid", cmx+176, cmy, stand-40, 511, 572, 40, "stand height is an estimate"),
          b("cytomat", "solid", cmx+176, cmy, stand, 511, 572, 905, "turned: rear to the arm, door to the manual corner"),
          b("cytomat_transfer", "zone", cmx, cmy, stand+100, 176, 572, 300, "plate station"),
          b("cytomat_door", "zone", cmx+687, cmy, 0, 600, 572, 1505, "front door, loading by a person")]
    T["cytomat"] = dict(p=(cmx+71, cmy+252.5), z=stand+214, long="y", dirs=[(1, 0), (0, 1), (0, -1)], own=[])
    B += [b("rail", "solid", x0, yr-RAIL_W//2, 0, travel+RAIL_ADD, RAIL_W, 97, f"{travel} mm of travel"),
          b("arm_path", "zone", x0+77, yr-CAR_W//2, 0, travel+CAR_W, CAR_W, RAIL_H+COL[1160], "carriage and column, all positions")]
    return B, T, dict(x0=x0, travel=travel, yr=yr, star=starname)
def rect(c, d, l, w):   # corners of a rectangle centred at c, l along direction d
    n = (-d[1], d[0]); return [(c[0]+i*l/2*d[0]+j*w/2*n[0], c[1]+i*l/2*d[1]+j*w/2*n[1]) for i, j in ((1, 1), (1, -1), (-1, -1), (-1, 1))]
def pts(poly, n=8): return [(p[0]+(q[0]-p[0])*k/n, p[1]+(q[1]-p[1])*k/n) for p, q in zip(poly, poly[1:]+poly[:1]) for k in range(n)]
def dbox(p, q):         # distance point to box in plan
    dx = max(q["x"]-p[0], 0, p[0]-q["x"]-q["w"]); dy = max(q["y"]-p[1], 0, p[1]-q["y"]-q["d"]); return math.hypot(dx, dy)
def solids(B, z0, z1): return [q for q in B if q["kind"] == "solid" and q["id"] != "rail" and q["z"] < z1 and q["z"]+q["h"] > z0]
def solve(sh, w, links):
    """elbow positions for wrist w; joint limits: J2 +/-93, J3 10..168 deg (manual p.22, 78)"""
    l1, l2, _ = links; dx, dy = w[0]-sh[0], w[1]-sh[1]; r2 = dx*dx+dy*dy; c = (r2-l1*l1-l2*l2)/(2*l1*l2)
    if abs(c) > 1: return
    for sg in (1, -1):
        e = sg*math.acos(c)
        if not 10 <= abs(math.degrees(e)) <= 168: continue
        a = math.atan2(dy, dx)-math.atan2(l2*math.sin(e), l1+l2*math.cos(e)); a = (a+math.pi) % (2*math.pi)-math.pi
        if abs(math.degrees(a)) <= 93: yield (sh[0]+l1*math.cos(a), sh[1]+l1*math.sin(a))
def clearance(sh, el, wr, d, t, B):
    """smallest gap between arm (and plate) and solids at the arm's height"""
    S = solids(B, t["z"]-15, t["z"]+STACK); best = 1e9
    for p, q in ((sh, el), (el, wr)):
        for k in range(21):
            c = (p[0]+(q[0]-p[0])*k/20, p[1]+(q[1]-p[1])*k/20)
            for s in S:
                if s["id"] not in t["own"]: best = min(best, dbox(c, s)-HALF)
    G = pts(rect((wr[0]+35*d[0], wr[1]+35*d[1]), d, 70, 2*GRIPW)); lw = (127.8, 85.5) if (d[1] != 0) == (t["long"] == "y") else (85.5, 127.8)
    for c, skip in [(c, t["own"]) for c in G]+[(c, t["own"]+t.get("near", [])) for c in pts(rect(t["p"], d, *lw))]:
        for s in S:
            if s["id"] not in skip: best = min(best, dbox(c, s))
    return best
def reach(B, t, yr, xs, links=(L1, L2, TOOL)):
    ok = {}
    for s in xs:
        for d in t["dirs"]:
            wr = (t["p"][0]-links[2]*d[0], t["p"][1]-links[2]*d[1])
            for el in solve((s, yr), wr, links):
                c = clearance((s, yr), el, wr, d, t, B)
                if c >= MARG and c > ok.get(s, (0,))[0]: ok[s] = (c, d)
    return ok
def turn_places(B, yr, xs, links=(L1, L2, TOOL), z=(630, 1303)):
    """where the folded arm can turn from one wall to the other (half circle in front of the shoulder)"""
    S = solids(B, *z); R = links[0]+HALF; out = []
    for s in xs:
        P = [(s+r*math.cos(a), yr+r*math.sin(a)) for a in [math.radians(k) for k in range(-90, 91, 5)] for r in (R*.5, R)]
        if all(dbox(p, q) >= MARG for p in P for q in S): out.append(s)
    return out
def need(B, T, yr, links=None):
    """least rail travel: from the first shoulder position used to the last"""
    xs = range(100, 4500, 10); R = {k: sorted(reach(B, t, yr, xs, links or (L1, L2, TOOL))) for k, t in T.items()}
    if not all(R.values()): return None, R
    return max(0, max(v[0] for v in R.values())-min(v[-1] for v in R.values())), R
def spans(v, step=10):
    v = sorted(v); o = []
    for x in v:
        if o and x-o[-1][1] <= step: o[-1][1] = x
        else: o.append([x, x])
    return [tuple(i) for i in o]
def widths(B, L, yr, z=2100, W=2192):
    r = []
    S = [q for q in solids(B, 0, z)]
    for x in range(5, L, 10):
        lo = max([q["y"]+q["d"] for q in S if q["x"] <= x < q["x"]+q["w"] and q["y"]+q["d"]/2 < yr] or [0]); hi = min([q["y"] for q in S if q["x"] <= x < q["x"]+q["w"] and q["y"]+q["d"]/2 >= yr] or [W])
        r.append((x, lo, hi))
    return r
def checkd(room, B, T, G):
    L, W, H = ROOMS[room]; bad = []; o = {}; yr, x0, tr = G["yr"], G["x0"], G["travel"]
    for p in B:
        if p["x"] < 0 or p["y"] < 0 or p["x"]+p["w"] > L or p["y"]+p["d"] > W or p["z"]+p["h"] > H: bad.append("outside: "+p["id"])
        if p["kind"] == "solid" and "partition" not in p["id"] and p["z"]+p["h"] > H-SVC: bad.append("in duct zone: "+p["id"])
    for i, p in enumerate(B):
        for q in B[i+1:]:
            if p["kind"] == q["kind"] == "zone" or {p["id"], q["id"]} == {"rail", "arm_path"}: continue
            if hit(p, q): bad.append(f"overlap: {p['id']} / {q['id']}")
    xs = range(x0+S0, x0+S0+tr+1, 10); o["reach"] = {}
    for k, t in T.items():
        r = reach(B, t, yr, xs); o["reach"][k] = dict(plate_centre=t["p"], hand_over_height=t["z"], rail_positions=spans(r), best_gap=round(max([v[0] for v in r.values()] or [0])))
    o["turn"] = spans(turn_places(B, yr, xs)); o["turn_extended_arm"] = spans(turn_places(B, yr, xs, XR))
    zs = [t["z"] for t in T.values()]; o["low"], o["high"] = min(zs), max(zs)
    ce = {p["id"]: (p["x"]+p["w"]/2, p["y"]+p["d"]/2, p["z"]+p["h"]/2) for p in B}; o["spin_cyt"] = round(math.dist(ce["microspin"][:2], ce["cytation5"][:2]))
    o["top"] = max(p["z"]+p["h"] for p in B if p["kind"] == "solid" and "partition" not in p["id"])
    return bad, o

def shift(B, T, G, dx):
    for p in B: p["x"] += dx
    for t in T.values(): t["p"] = (t["p"][0]+dx, t["p"][1])
    G["x0"] += dx; return B, T, G
def build(k):
    if k == "D":
        B, T, G = cell()
        B += [top("manual_bench", 4300, 1592, 800, 600, 750, "hand pipettes, screen, small work"), LY.sink(5168), LY.door(5718)]
        return "20hc", "racks on one wall, arm on a rail in the middle, large machines on the other wall", B, T, G
    if k == "D2":                          # everything on the back wall, rail off-centre, front wall empty
        yr = 1219; B, T, G = cell(yr=yr, x0=100, cyx=100, bx2=1050, msx=1750, sx=1300, cmx=2850)
        B = [p for p in B if not p["id"].startswith(("rack", "cytation5", "microspin", "utility"))]
        for p in bay("rack1", 100, 800, 700, ((950, "Cytation shelf"), (1550, "light storage")), ""): p["y"] = 2192-p["y"]-p["d"]; B.append(p)
        B += [b("cytation5", "solid", 292, 1526, 950, 416, 514, 445, "front faces the arm"), top("microspin_frame", 275, 1592, 450, 450, 400, "own heavy frame below the shelf"),
              b("microspin", "solid", 297, 1592, 400, 406, 406, 381, ""), top("manual_bench", 4300, 1592, 800, 600, 750, "hand pipettes, screen"), LY.sink(5168), LY.door(5718)]
        T["cytation5"] = dict(p=(500, 1459), z=1066, long="y", dirs=[(0, 1), (1, 0), (-1, 0)], own=[], near=["cytation5"])
        T["microspin"] = dict(p=(500, 1687), z=645, long="x", dirs=[(0, 1)], own=["microspin"])
        return "20hc", "all machines on one wall, rail off-centre, front wall empty", B, T, G
    if k == "D40":
        B, T, G = cell(starw=1664, starname="star", msx=1950, bx2=1050, w2=900, cmx=3000, x0=350); B, T, G = shift(B, T, G, 1300)
        B = [p for p in B if p["id"] != "utility_cabinet"]
        B += [b("tech_partition_a", "solid", 1200, 900, 0, 80, 1292, 2498), b("tech_partition_lintel", "solid", 1200, 0, 2100, 80, 900, 398),
              b("tech_room_kit", "solid", 50, 1192, 0, 1100, 950, 2000, "power board, UPS, air handling, compressor"),
              b("cell_partition_a", "solid", 5700, 900, 0, 80, 1292, 2498, "separates arm and people"), b("cell_partition_lintel", "solid", 5700, 0, 2100, 80, 900, 398, "interlocked door below"),
              top("manual_bench", 6300, 1492, 2400, 700, 750, "controller PC and manual work"), b("fridge", "solid", 9300, 1542, 0, 600, 650, 1850, "2-8 C medium (estimate)"),
              b("entry_partition_a", "solid", 10220, 900, 0, 80, 1292, 2498), b("entry_partition_lintel", "solid", 10220, 0, 2100, 80, 900, 398),
              b("coat_bench", "solid", 10350, 1692, 0, 700, 500, 1800, "lab coats"), LY.sink(11252), LY.door(11852)]
        return "40hc", "layout D with a STAR and a separate room for people", B, T, G
def strips(B, G, xa, xb):
    """per x: free floor on the front side of the rail, on the back side, and wall to wall over the rail"""
    r = [(x, lo, hi) for x, lo, hi in widths(B, xb, G["yr"]) if x >= xa]; e0, e1 = G["yr"]-RAIL_W//2, G["yr"]+RAIL_W//2
    return dict(over_rail=min((hi-lo, x) for x, lo, hi in r), front_strip=min((e0-lo, x) for x, lo, hi in r), back_strip=min((hi-e1, x) for x, lo, hi in r))
CH = dict(cytation5="Y", microspin="M", starlet="S", star="S", nest="n", cytomat="C", cytomat_transfer="t", cytomat_door="d", rail="=", manual_bench="P", sink="W", door_zone="x", utility_cabinet="U",
          fridge="F", tech_room_kit="U", coat_bench="O", tech_partition_a="|", entry_partition_a="|", cell_partition_a="|")
def topview(room, B, sx=100, sy=200):
    L, W, _ = ROOMS[room]; nx, ny = math.ceil(L/sx), math.ceil(W/sy); g = [["."]*nx for _ in range(ny)]
    for p in sorted(B, key=lambda p: (p["id"] == "rail", p["id"] in ("cytation5", "microspin", "nest"), p["kind"] == "solid")):
        c = CH.get(p["id"]) or ("r" if "shelf1" in p["id"] else None)
        if not c: continue
        for j in range(ny):
            for i in range(nx):
                X, Y = (i+.5)*sx, (j+.5)*sy
                if p["x"] <= X < p["x"]+p["w"] and (p["y"] <= Y < p["y"]+p["d"] or (p["id"] == "nest" and j == int((p["y"]+43)//sy)) or (p["id"] == "rail" and j == int((p["y"]+103)//sy))): g[j][i] = c
    return "\n".join("#"+"".join(r)+"#" for r in reversed(g))
def wallview(room, B, wall, sx=100, sz=200, xmax=None):
    L, W, H = ROOMS[room]; nx, nz = math.ceil((xmax or L)/sx), math.ceil(H/sz); g = [["."]*nx for _ in range(nz)]
    for p in sorted(B, key=lambda p: p["id"] in ("cytation5", "microspin", "nest")):
        if p["kind"] != "solid" or p["id"] == "rail" or "partition" in p["id"] or (p["y"]+p["d"]/2 > W/2) != (wall == "back"): continue
        thin = p["h"] <= 40; c = "I" if "_post" in p["id"] else ("n" if p["id"] == "nest" else "-") if thin else CH.get(p["id"], "?")
        for k in range(nz):
            for i in range(nx):
                X, Z = (i+.5)*sx, (k+.5)*sz
                inx = p["x"] <= X < p["x"]+p["w"] or (c == "I" and i == p["x"]//sx) or (c == "n" and i == int((p["x"]+64)//sx)); inz = k == (p["z"]+20)//sz if thin else p["z"] <= Z < p["z"]+p["h"]
                if inx and inz and not (thin and g[k][i] not in ".-I" and c != "n"): g[k][i] = c
    return "\n".join(f"{(k+1)*sz:5d} "+"".join(g[k]) for k in reversed(range(nz)))
PAIRS_F = (("Cytation rack", 700), ("MicroSpin bay", 650), ("storage rack", 400), ("nothing", 0))
PAIRS_B = (("STARlet with autoload", 1061), ("STARlet without autoload", 831), ("Cytomat, rear to the centre", 600+511+176), ("Cytomat sideways, against the wall", 572), ("cupboard", 400))
def pairs(): return [(bn, bd, fn, fd, 2192-bd-fd, 2192-bd-fd >= CAR_W+50, 2192-bd-fd >= 2*(TURN+MARG), 2192-bd-fd >= 900) for bn, bd in PAIRS_B for fn, fd in PAIRS_F]
LIFT = 50
def heights(o, spare=None):
    lo, hi = o["low"]-15, o["high"]+LIFT; r = []
    for tr in COL:
        for beam in (0, 300):
            base = beam+RAIL_H; r.append((tr, beam, base+ZMIN, base+ZMIN+tr, base+COL[tr], base+ZMIN <= lo and base+ZMIN+tr >= hi))
    return lo, hi, r
if __name__ == "__main__":
    for k in ("D", "D2", "D40"):
        room, name, B, T, G = build(k); bad, o = checkd(room, B, T, G); nd, R = need(B, T, G["yr"]); print("==", k, bad or "no problems", "need", nd, {a: spans(v) for a, v in R.items()})
        for a, v in o.items(): print("  ", a, v)
        a = 1290 if k == "D40" else 0; e = next(p for p in B if p["id"] == "cytomat")["x"]; print(strips(B, G, a, e-200), "past the Cytomat", next(p for p in B if p["id"] == "cytomat")["y"])
        print(topview(room, B)); print(wallview(room, B, "back")); print(wallview(room, B, "front"))
    for r in pairs(): print(r)
    print(heights(checkd(*[build("D")[i] for i in (0, 2, 3, 4)])[1]))
    # tests that fail or are tight
    B, T, G = build("D")[2:]; B.append(b("autoload", "solid", 1000, 1131, 823, 1124, 230, 200)); print("autoload added:", checkd("20hc", B, T, G)[0], spans(turn_places(B, 1045, range(546, 2547, 10))))
    for y in (842, 1219):
        B, T, G = cell(yr=y); nd, R = need(B, T, y); print("rail at", y, nd, {a: spans(v) for a, v in R.items()}, strips(B, G, 0, 2900))
    for lab, kw in (("1.5 m", dict(msx=1550, w2=500, cmx=2650, travel=1500, x0=450)), ("1.0 m", dict(cyx=350, bx2=1150, w2=350, msx=1500, cmx=2350, sx=1100, travel=1000, x0=614))):
        B, T, G = cell(**kw); bad, o = checkd("20hc", B, T, G); print(lab, bad or "no problems", need(B, T, 1045)[0], {a: v["rail_positions"] for a, v in o["reach"].items()}, strips(B, G, 0, 2600)["over_rail"], "gap rack3-cytomat", kw["cmx"]-kw["msx"]-600)
