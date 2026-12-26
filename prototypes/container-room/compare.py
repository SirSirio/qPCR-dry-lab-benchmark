"""Typical jobs in the room versions F (picture reader beside the pipetting robot, loaded by its gripper) and G (both readers on shelves).
Counts distance, hand-overs, turns and how often the pipetting robot must stop to move a plate. Best rail positions. No times: real speeds are not known."""
import json, os, itertools
H = os.path.dirname(os.path.abspath(__file__))
def load(k): return [s for s in json.load(open(os.path.join(H, f"layout_{k}.json")))["stations"] if s["full_path_at_shoulder_x"]]
def leg(S, a, b):
    get = lambda n: [s for s in S if s["station"] == n or s["station"] == n+", plate turned"]; o = []
    for p, q in itertools.product(get(a), get(b)):
        for x, y in itertools.product(p["full_path_at_shoulder_x"], q["full_path_at_shoulder_x"]):
            if p["grip"] == q["grip"]: o.append((abs(x-y), abs(p["seat_height"]-q["seat_height"]), 0))
        if p["grip"] != q["grip"]:
            for t in {s["station"] for s in S if s["station"].startswith("turning")}:
                for u, v in itertools.product(get(t), get(t)):
                    if u["grip"] == p["grip"] and v["grip"] == q["grip"]:
                        for x, m, n, y in itertools.product(p["full_path_at_shoulder_x"], u["full_path_at_shoulder_x"], v["full_path_at_shoulder_x"], q["full_path_at_shoulder_x"]):
                            o.append((abs(x-m)+abs(m-n)+abs(n-y), abs(p["seat_height"]-u["seat_height"])+abs(u["seat_height"]-q["seat_height"]), 1))
    return min(o, key=lambda c: c[0]+c[1]+500*c[2])
W, M = "Cytomat warm, above", "MicroSpin"
# a job is a list of arm legs plus the number of plate moves the pipetting robot makes itself
A, Bn, N = "pipetting robot, spot A", "pipetting robot, spot B", "STARlet nest"
JOBS = {"new sample plate: picture, then waste": {"f": ([(N, "waste bin")], 2), "g": ([(Bn, "Cytation 5"), ("Cytation 5", "waste bin")], 1)},
        "plate from incubator: picture, and back": {"f": ([(W, N), (N, W)], 2), "g": ([(W, "Cytation 5"), ("Cytation 5", W)], 0)},
        "plate from robot: Tecan, then waste": {"f": ([(N, "Tecan reader"), ("Tecan reader", "waste bin")], 1), "g": ([(Bn, "Tecan reader"), ("Tecan reader", "waste bin")], 1)},
        "incubator, robot, incubator": {"f": ([(W, N), (N, W)], 2), "g": ([(W, A), (Bn, W)], 2)},
        "incubator, centrifuge, incubator": {"f": ([(W, M), (M, W)], 0), "g": ([(W, M), (M, W)], 0)},
        "tips to the robot": {"f": ([("tips 2", N)], 1), "g": ([("tips 2", A)], 1)}}
if __name__ == "__main__":
    S = {k: load(k) for k in "fg"}
    for n, j in JOBS.items():
        for k in "fg":
            r = [leg(S[k], *x) for x in j[k][0]]
            print(f"{n:40s} {k.upper()}: rail {sum(c[0] for c in r):5.0f} mm | up/down {sum(c[1] for c in r):5.0f} mm | arm moves {len(r)+sum(c[2] for c in r)} (turns {sum(c[2] for c in r)}) | robot's own moves {j[k][1]}")
