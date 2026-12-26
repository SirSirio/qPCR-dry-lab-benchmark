"""Room layouts: boxes in mm. Origin = inside front-left floor corner of the FITTED room.
x along the length (left to right), y from the front wall to the back wall, z up."""
import json, math
ROOMS = {"20hc": (5718, 2192, 2498), "40hc": (11852, 2192, 2498)}
SVC = 150      # zone under the ceiling kept for ducts, cable tray and lights
BODY = 1000    # depth a person needs at a machine front (ASR A1.2, 5.1.2)
ESC = 900      # main escape route, up to 5 people (ASR A2.3 table 1)

def b(id, kind, x, y, z, w, d, h, note=""):
    return dict(id=id, kind=kind, x=x, y=y, z=z, w=w, d=d, h=h, note=note)

# kind: solid = blocks everything; zone = floor or air that must stay free of solids
def top(id, x, y, w, d, h, note=""):  # table: 40 mm top, free space below
    return b(id, "solid", x, y, h-40, w, d, 40, note)
def sink(x): return b("sink", "solid", x, 1692, 0, 500, 500, 900, "hand wash and eyewash (estimate)")
def cytomat(x, y):  # rear (plate transfer) faces left
    return [top("cytomat_stand", x+170, y, 592, 570, 600, "stand height is an estimate"),
            b("cytomat", "solid", x+170, y, 600, 592, 570, 1101, "rotated: its rear points to -x"),
            b("cytomat_transfer", "zone", x, y, 0, 170, 570, 2101, "plate lift and hand-over"),
            b("cytomat_door", "zone", x+762, y, 0, 550, 570, 1701, "front door swing and loading")]
def spin(x, y=1592):
    return [top("microspin_stand", x, y, 600, 600, 750, "own floor stand"),
            b("microspin", "solid", x+97, y+20, 750, 406, 406, 381)]
def cyt(x, w=800, y0=1492):
    return [top("cytation_bench", x, y0, w, 2192-y0, 750, "own stiff bench"),
            b("cytation5", "solid", x+(w-416)//2, 1526, 750, 416, 514, 445, "152 mm free behind")]
def star(x, w, tw, name):
    return [top(name+"_table", x, 1292, tw, 900, 750, "height is an estimate"),
            b(name, "solid", x+(tw-w)//2, 1361, 750, w, 781, 903, "50 mm to the wall behind"),
            b(name+"_autoload", "solid", x+(tw-w)//2, 1131, 750, w, 230, 200, "loading trays; box height is an estimate")]
def door(L): return b("door_zone", "zone", L-900, 0, 0, 900, 1000, 2100, "keep clear inside the exit")

LAY = {
 "A": ("20hc", "line along the back wall", [*spin(50), *star(700, 1124, 1250, "starlet"),
      b("arm_zone", "zone", 2000, 1131, 0, 900, 1061, 2348, "free floor for an arm"),
      *cytomat(2950, 1572), *cyt(4300), b("controller_pc", "solid", 4320, 1700, 0, 200, 400, 450, "under the bench"), sink(5168), door(5718)]),
 "B": ("20hc", "machines around one arm position", [*star(150, 1124, 1250, "starlet"),
      b("arm_zone", "zone", 1450, 930, 0, 950, 550, 2348, "free floor for an arm"),
      *cyt(1450, 560), *spin(2080), *cytomat(2450, 930),
      b("storage", "solid", 2700, 1692, 0, 700, 500, 1800, "consumables, UPS"),
      top("pc_bench", 3850, 1592, 1200, 600, 750, "controller PC and manual work"),
      b("pc", "solid", 4350, 1750, 750, 600, 300, 500, "screen"), sink(5168), door(5718)]),
 "C": ("40hc", "40 ft with technical room and entry room", [
      b("tech_partition_a", "solid", 1200, 900, 0, 80, 1292, 2498), b("tech_partition_lintel", "solid", 1200, 0, 2100, 80, 900, 398),
      b("tech_room_kit", "solid", 50, 1192, 0, 1100, 950, 2000, "power board, UPS, air handling, compressor"),
      *spin(1450), *star(2400, 1664, 1800, "star"),
      b("arm_zone", "zone", 4250, 1131, 0, 1000, 1061, 2348, "free floor for an arm"),
      *cytomat(5300, 1572), *cyt(6900),
      top("pc_bench", 7850, 1492, 1400, 700, 750, "controller PC and manual work"),
      b("pc", "solid", 8250, 1700, 750, 600, 300, 500, "screen"),
      b("fridge", "solid", 9300, 1542, 0, 600, 650, 1850, "2-8 C medium (estimate)"), 
      b("entry_partition_a", "solid", 10220, 900, 0, 80, 1292, 2498), b("entry_partition_lintel", "solid", 10220, 0, 2100, 80, 900, 398),
      b("coat_bench", "solid", 10350, 1692, 0, 700, 500, 1800, "lab coats"), sink(11252), door(11852)]),
}
def hit(p, q):
    return all(p[a] < q[a]+q[s] and q[a] < p[a]+p[s] for a, s in (("x","w"),("y","d"),("z","h")))
def check(k):
    room, name, bx = LAY[k]; L, W, H = ROOMS[room]; bad = []; out = {}
    for p in bx:
        if p["x"] < 0 or p["y"] < 0 or p["x"]+p["w"] > L or p["y"]+p["d"] > W or p["z"]+p["h"] > H: bad.append("outside: "+p["id"])
        if p["kind"] == "solid" and "partition" not in p["id"] and p["z"]+p["h"] > H-SVC: bad.append("in duct zone: "+p["id"])
    for i, p in enumerate(bx):
        for q in bx[i+1:]:
            if p["kind"] == q["kind"] == "zone": continue
            if hit(p, q): bad.append(f"overlap: {p['id']} / {q['id']}")
    # aisle: free depth from the front wall below 2100 mm, scanned every 10 mm
    sol = [p for p in bx if p["kind"] == "solid" and p["z"] < 2100]
    al = [(min([p["y"] for p in sol if p["x"] <= x < p["x"]+p["w"]] or [W]), x) for x in range(0, L, 10)]
    out["min_aisle_mm"], out["at_x_mm"] = min(al)
    out["aisle_ge_1000_at_starlet"] = min(p["y"] for p in sol if "autoload" in p["id"]) >= BODY
    out["escape_ok"] = out["min_aisle_mm"] >= ESC
    out["top_mm"] = max(p["z"]+p["h"] for p in bx if p["kind"] == "solid" and "partition" not in p["id"])
    fl = [p for p in bx if p["kind"] == "solid" and p["z"] < 2100 and p["id"] != "controller_pc"]
    occ = sum(any(p["x"] <= x < p["x"]+p["w"] and p["y"] <= y < p["y"]+p["d"] for p in fl) for x in range(5, L, 10) for y in range(6, W, 10))
    out["floor_m2"] = round(L*W/1e6, 2); out["free_floor_m2"] = round(L*W/1e6 - occ/1e4, 2)
    arm = next(p for p in bx if p["id"] == "arm_zone"); out["arm_zone_mm"] = (arm["w"], arm["d"])
    cx, cy = arm["x"]+arm["w"]/2, arm["y"]+arm["d"]/2; dist = {}
    for p in bx:
        if p["id"] in ("starlet","star","cytation5","microspin","cytomat_transfer"):
            nx = min(max(cx, p["x"]), p["x"]+p["w"]); ny = min(max(cy, p["y"]), p["y"]+p["d"]); dist[p["id"]] = round(math.hypot(nx-cx, ny-cy))
    out["arm_centre"] = (cx, cy); out["nearest_edge_mm"] = dist
    t = next(p for p in bx if p["id"] == "cytomat_transfer"); pc = (t["x"]+170-105, t["y"]+570-226.5)
    out["cytomat_plate_centre"] = pc; out["arm_to_cytomat_plate_mm"] = round(math.hypot(pc[0]-cx, pc[1]-cy))
    ce = {p["id"]: (p["x"]+p["w"]/2, p["y"]+p["d"]/2) for p in bx}
    out["microspin_to_cytation_mm"] = round(math.dist(ce["microspin"], ce["cytation5"]))
    return bad, out
def sketch(k, sx=100, sy=200):
    room, name, bx = LAY[k]; L, W, _ = ROOMS[room]; nx, ny = math.ceil(L/sx), math.ceil(W/sy)
    g = [["."]*nx for _ in range(ny)]
    ch = dict(starlet="S", star="S", starlet_autoload="a", star_autoload="a", microspin_stand="M", cytomat="C", cytomat_transfer="t", cytomat_door="d",
              cytation_bench="Y", arm_zone="+", sink="W", door_zone="x", pc_bench="P", storage="O", fridge="F", tech_room_kit="U", coat_bench="O",
              starlet_table="s", star_table="s", tech_partition_a="|", entry_partition_a="|")
    for p in sorted(bx, key=lambda p: (p["kind"] == "solid", p["z"])):
        c = ch.get(p["id"])
        if c:
            for j in range(ny):
                for i in range(nx):
                    X, Y = (i+.5)*sx, (j+.5)*sy
                    if p["x"] <= X < p["x"]+p["w"] and p["y"] <= Y < p["y"]+p["d"]: g[j][i] = c
    return "\n".join("#"+"".join(r)+"#" for r in reversed(g))
if __name__ == "__main__":
    for k in LAY:
        bad, out = check(k); print("==", k, LAY[k][0], LAY[k][1]); print("problems:", bad or "none")
        for a, v in out.items(): print("  ", a, v)
        print(sketch(k))
    # what if: other sizes
    for w, nm in ((1387, "STARlet + CO-RE 96"), (1664, "STAR"), (1927, "STAR + CO-RE 96")):
        free = 5718 - (w+126) - 650 - 762 - 550 - 800 - 550 - 100; print(nm, "in layout A: left for the arm zone", free)
    std = 2393-200; print("standard height net", std, "under ducts", std-SVC)
    json.dump({k: dict(room=LAY[k][0], name=LAY[k][1], boxes=LAY[k][2], check=dict(problems=check(k)[0], **check(k)[1])) for k in LAY}, open("layouts.json", "w"), indent=1)
