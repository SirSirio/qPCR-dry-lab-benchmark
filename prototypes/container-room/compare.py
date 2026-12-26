"""How far the arm travels for typical jobs: layout E against layout F. Shortest choice of rail position at each stop. No speeds, only distance."""
import json, os, itertools
H = os.path.dirname(os.path.abspath(__file__))
def load(k): return [s for s in json.load(open(os.path.join(H, f"layout_{k}.json")))["stations"] if s["full_path_at_shoulder_x"]]
def job(S, stops):
    """state: rail x, plate grip. A pick decides the grip; a place needs the same grip, or a turning place in between"""
    get = lambda n: [s for s in S if s["station"] == n]; turn = sorted({s["station"] for s in S if s["station"].startswith("turning")})
    best = None
    def leg(a, b): # cheapest (rail, height, regrips) from station a to b
        o = []
        for p, q in itertools.product(get(a), get(b)):
            for x, y in itertools.product(p["full_path_at_shoulder_x"], q["full_path_at_shoulder_x"]):
                if p["grip"] == q["grip"]: o.append((abs(x-y), abs(p["seat_height"]-q["seat_height"]), 0))
                else:
                    for t in turn:
                        for u, v in itertools.product(get(t), get(t)):
                            if u["grip"] == p["grip"] and v["grip"] == q["grip"]:
                                for m, n in itertools.product(u["full_path_at_shoulder_x"], v["full_path_at_shoulder_x"]):
                                    o.append((abs(x-m)+abs(m-n)+abs(n-y), abs(p["seat_height"]-u["seat_height"])+abs(u["seat_height"]-q["seat_height"]), 1))
        return min(o, key=lambda c: c[0]+c[1]+500*c[2])
    r = [leg(a, b) for a, b in zip(stops, stops[1:])]; return [sum(c[i] for c in r) for i in range(3)]
W = "Cytomat warm, above"; N = "STARlet nest"
J = {"incubator - centrifuge - incubator": ([W, "MicroSpin", W],)*2, "incubator - STARlet - incubator": ([W, N, W],)*2,
     "empty tubes - capper - STARlet - capper": (["empty tubes, middle", "IntelliXcap 96", N, "IntelliXcap 96"], ["empty tubes 2", "IntelliXcap 96", N, "IntelliXcap 96"]),
     "STARlet - reader - STARlet": ([N, "Cytation 5", N], []), "STARlet - sealer - freezer": ([N, "Sealer a4S", "Freezer STX44-DF"],)*2}
for n, (e, f) in J.items(): print(f"{n:42s} E rail {{}} mm, height {{}} mm, turns {{}}".format(*job(load("e"), e)), "| F", "none: the STARlet does it" if not f else "rail {} mm, height {} mm, turns {}".format(*job(load("f"), f)))
