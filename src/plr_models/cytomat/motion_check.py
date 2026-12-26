"""Plays every `fetch` and `store` of a Cytomat in small steps and looks for parts and plates that cut each other.

    python -m src.plr_models.cytomat.motion_check c450 PATH/TO/blender.exe          (or c425; `--every 4` = every 4th slot)

The places come from the real resource tree, the shapes from the finished GLB files, the search is done by Blender. In all slots stand
plates of 18 mm, the highest that is allowed, so that a shovel that is too thick or goes too deep shows up. Exit code 1 = something cuts.
"""

import json
import pathlib
import subprocess
import sys
import tempfile

PLATE = (127.76, 85.48, 18.0)
TIME_STEP = 0.1                                     # seconds of the film
MOVING = ("shovel", "arm", "lift", "handler", "gate", "plate")
INSIDE_EACH_OTHER = 0.05                            # mm: a plate that stands on its seat touches it; so much smaller is it here


def poses(which: str, every: int = 1) -> dict:
    """Every different position of the moving parts in all transports: name -> 3 x 4 matrix."""
    from pylabrobot.resources import Plate

    from .resource import CytomatC425, CytomatC450
    machine = (CytomatC450 if which == "c450" else CytomatC425)("m")

    def matrix(resource):
        turn, p = resource.get_absolute_rotation().get_rotation_matrix(), resource.get_absolute_location()
        return [[round(turn[i][k], 6) for k in range(3)] + [round(c, 3)] for i, c in enumerate((p.x, p.y, p.z))]
    files = {name: part.mesh["path"] for name, part in machine.parts.items()}
    files["body"] = machine.mesh["path"]
    standing = {name: matrix(part) for name, part in machine.parts.items() if name not in MOVING and name != "door_hose"}
    slots = {name: matrix(nest) for name, nest in machine.nests.items() if name.startswith("slot_")}
    seen, frames = set(), []
    for number in range(1, 2 * machine.levels + 1, every):
        tower, level = machine.tower_and_level(number)
        plate = Plate(f"p{number}", *PLATE, ordered_items={})
        machine.slot(tower, level).assign_child_resource(plate)
        for kind, way in (("fetch", machine.fetch), ("store", machine.store)):
            way = way(tower, level)
            edges = sorted({s.start for s in way} | {s.start + s.seconds for s in way} | {i * TIME_STEP for i in range(int(way.seconds / TIME_STEP) + 1)})
            for time in edges:
                way.show(time)
                places = {name: matrix(machine.parts[name]) for name in MOVING if name != "plate"}
                places["plate"] = matrix(plate)
                key = json.dumps([places, number if places["plate"][1][3] < 300 else 0])      # near the towers it matters which slot is its own
                if key not in seen:
                    seen.add(key)
                    frames.append({"when": f"{kind} {tower}-{level} at {time:.2f} s", "own": f"slot_{number}", "places": places})
        plate.unassign()
    for door, glass in [(a, 0) for a in range(0, 106, 5)] + [(105, a) for a in range(0, 101, 5)]:      # a person opens both doors
        machine.door.turn_to(door)
        machine.glass_door.turn_to(glass)
        frames.append({"when": f"door {door}, glass {glass} deg", "own": "", "places": {n: matrix(machine.parts[n]) for n in ("door", "glass_door")}})
    return {"files": files, "standing": standing, "slots": slots, "frames": frames}


def search(data: dict) -> int:
    """Runs inside Blender."""
    import bpy
    from mathutils import Matrix, Vector
    from mathutils.bvhtree import BVHTree
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "common"))
    import blender_tools as bt
    bt.start()
    shapes = {}
    for name, path in data["files"].items():
        thing = bt.load_glb(path)
        shapes[name] = ([v.co.copy() for v in thing.data.vertices], [tuple(p.vertices) for p in thing.data.polygons])
        bpy.data.objects.remove(thing)
    e, (long, short, high) = INSIDE_EACH_OTHER, PLATE
    corners = [Vector((x, y, z)) for x in (e, long - e) for y in (e, short - e) for z in (e, high - e)]
    shapes["plate"] = (corners, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    trees = {}

    def tree(name, place):
        key = (name, json.dumps(place))
        if key not in trees:
            points, faces = shapes[name]
            m = Matrix([*place, [0, 0, 0, 1]])
            trees[key] = BVHTree.FromPolygons([m @ p for p in points], faces)
        return trees[key]
    here = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0]]
    still = {"body": tree("body", here), **{name: tree(name, place) for name, place in data["standing"].items() if name not in ("door",)}}
    others = {name: tree("plate", place) for name, place in data["slots"].items()}
    heights = {name: (place[0][3], place[2][3]) for name, place in data["slots"].items()}
    found, tested = {}, {}

    def cut(a, place_a, b, place_b=None):
        key = (a, json.dumps(place_a), b, json.dumps(place_b))
        if key not in tested:
            tested[key] = len(tree(a, place_a).overlap(tree(b, place_b) if place_b else still.get(b) or others[b]))
        return tested[key]
    for frame in data["frames"]:
        places = frame["places"]
        names = list(places)
        pairs = [(a, b, None) for a in names for b in still if b not in places] + [(a, b, places[b]) for i, a in enumerate(names) for b in names[i + 1:]]
        if "shovel" in places:
            level = places["shovel"][2][3]
            near = [n for n, (x, z) in heights.items() if n != frame["own"] and abs(z - level) < 90]
            pairs += [(a, n, None) for a in ("shovel", "arm", "plate") for n in near]
        for a, b, place in pairs:
            if cut(a, places[a], b, place):
                found.setdefault((a, "plate in another slot" if b.startswith("slot_") else b), []).append(frame["when"])
    for (a, b), when in found.items():
        print(f"CUT {a} / {b}: {len(when)} positions, first {when[0]}, last {when[-1]}")
    print(f"MOTION {len(data['frames'])} positions, {len(tested)} pairs looked at, {len(found)} pairs that cut")
    return 1 if found else 0


def main() -> int:
    if "bpy" in sys.modules or sys.argv[0].lower().endswith(("blender", "blender.exe")):
        return search(json.loads(pathlib.Path(sys.argv[sys.argv.index("--") + 1]).read_text(encoding="utf-8")))
    which, blender = sys.argv[1], sys.argv[2]
    every = int(sys.argv[sys.argv.index("--every") + 1]) if "--every" in sys.argv else 1
    with tempfile.TemporaryDirectory() as folder:
        file = pathlib.Path(folder) / "poses.json"
        file.write_text(json.dumps(poses(which, every)), encoding="utf-8")
        run = subprocess.run([blender, "--background", "--factory-startup", "--python-exit-code", "1", "--python", str(pathlib.Path(__file__).resolve()),
                              "--", str(file)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = [line for line in run.stdout.splitlines() if line.startswith(("CUT", "MOTION"))]
    print("\n".join(lines) or run.stdout[-2000:] + run.stderr[-2000:])
    return run.returncode if lines else 1


if __name__ == "__main__":
    sys.exit(main())
