"""Reach checks for a plate sealer in layout D. Imports the project's layoutd.py read-only."""
import sys; sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import math, layoutd as D
from layout import b
STD = (225, 210, 140); EXT = (302, 289, 140); YR = 1045; XS = range(546, 2547, 10)
W, DEP, H, OUT, SEAT, PC = 230, 507, 276, 165, 80, 90
def sealer(xc, front, sgn, z):
    """sgn +1: front looks to +y (rack side), -1: looks to -y (back wall side). returns boxes and target"""
    y0 = front-DEP if sgn > 0 else front; ty = front if sgn > 0 else front-OUT
    B = [b("sealer", "solid", xc-W/2, y0, z, W, DEP, H), b("sealer_tray", "solid", xc-75, ty, z+40, 150, OUT, 40)]
    p = (xc, front+sgn*PC); dirs = [(0, -sgn), (1, 0), (-1, 0)]
    return B, dict(p=p, z=z+SEAT+20, long="y", dirs=dirs, own=["sealer_tray"], near=["sealer"])
def report(name, extra, t, B0, T0, L):
    B = B0+extra; print("--", name, "plate centre", t["p"], "grip z", t["z"])
    bad = [f"{p['id']}/{q['id']}" for p in extra for q in B if p is not q and not {p['id'], q['id']} <= {x['id'] for x in extra} and not (p['kind'] == q['kind'] == 'zone') and D.hit(p, q)]
    print("   overlaps:", bad or "none", "| max z", max(p["z"]+p["h"] for p in extra))
    for ln, links in (("standard", STD), ("extended", EXT)):
        r = D.reach(B, t, YR, XS, links); g = max([v[0] for v in r.values()] or [0]); best = [s for s in r if r[s][0] == g][:1]
        o = {k: (D.spans(D.reach(B, v, YR, XS, links)), round(max([x[0] for x in D.reach(B, v, YR, XS, links).values()] or [0]))) for k, v in T0.items()}
        print(f"   {ln}: sealer from x {D.spans(r)} best gap {g:.0f} at {best} dir {r[best[0]][1] if best else None}; others {o}")
        print(f"      turn places {D.spans(D.turn_places(B, YR, XS, links))}")
room, nm, B, T, G = D.build("D")
nb = [p for p in B if p["id"] != "manual_bench"]
def side(t): t = dict(t); t["dirs"] = [(1, 0), (-1, 0)]; return t
for label, a, base in (("rack 3 shelf", (2050, 650, 1, 1100), nb), ("back wall low", (2540, 1385, -1, 270), nb)):
    e, t = sealer(*a)
    if a[2] < 0: e = [b("sealer_stand", "solid", a[0]-160, 1375, a[3]-40, 320, 530, 40)]+e
    report(label, e, t, base, T, G)
    for ln, l in (("standard", STD), ("extended", EXT)): r = D.reach(base+e, side(t), YR, XS, l); print("      grip on SHORT sides,", ln, D.spans(r), "gap", round(max([v[0] for v in r.values()] or [0])))
e, t = sealer(2540, 1385, -1, 270); big = [b("sealer_big_roll", "solid", 2425, 1385, 270, 230, 507, 334)]
print("turn with large roll, extended:", D.spans(D.turn_places(nb+e+big, YR, XS, EXT)))
print("gaps back wall: left", 2540-115-2124, "right to station zone", 2950-2655, "right to Cytomat body", 3126-2655, "rear", 2192-1385-507, "tray tip y", 1385-165, "arm path edge", YR+117)
print("rack wall: front max for tray 20 mm off arm path", YR-117-20-165, "rear gap then", YR-117-20-165-507)
