"""Builds trough.glb from spec.json. Start it with Blender, see ../../common/README.md.

The walls inside come from ../inside.py, where the volumes are worked out too: so the level in the picture fits the walls.
All sizes that can be seen or touched come from spec.json; numbers here are only roundings and what hides below the floor.
"""

import importlib.util
import math
import pathlib
import sys

import bmesh
import bpy

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from shapes import bt, compare_solid

loader = importlib.util.spec_from_file_location("inside", HERE.parent / "inside.py")     # without the package, which needs PyLabRobot
inside = importlib.util.module_from_spec(loader)
loader.loader.exec_module(inside)

v = bt.load_spec(HERE)["values"]
WIDE, LONG, TALL = v["outer width"], v["outer length"], v["outer height"]
FLOOR, MIDDLE = v["cavity floor"], WIDE / 2
SKIN = 1.0                  # the floor of the v is so thick; at its lowest line there is less, as PyLabRobot has it

bt.start()
# Natural polypropylene: milky. What lies behind it is hardly seen, only the liquid where it touches the wall: that shade is drawn by
# ../static/hamilton_liquid.js. (Over 0.5 the viewer does not take it for window glass.)
PP = bt.paint("natural_pp", (0.725, 0.745, 0.745), roughness=0.38, opacity=0.93)
bt.material(PP).use_backface_culling = True         # one skin for each side of a wall is enough


RIB = bt.paint("natural_pp_thick", (0.79, 0.775, 0.715), roughness=0.4, opacity=0.97)       # where it is thick it is warmer and lets less light through
bt.material(RIB).use_backface_culling = True


def loft(name, rings, material):
    """A closed solid through rings of points (x, y, z) that all have the same number of points."""
    mesh = bpy.data.meshes.new(name)
    b = bmesh.new()
    made = [[b.verts.new(p) for p in ring] for ring in rings]
    for low, high in zip(made, made[1:]):
        for i in range(len(low)):
            j = (i + 1) % len(low)
            b.faces.new((low[i], low[j], high[j], high[i]))
    b.faces.new(made[0][::-1])
    b.faces.new(made[-1])
    bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(b, edges=b.edges, dist=1e-4)
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    b.to_mesh(mesh)
    b.free()
    thing = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(thing)
    bt.set_material(thing, material)
    return thing


def ring(outline, z, at_least=0.0):
    """Once around, from the round end along the right side to the back, and back along the left one."""
    right = [(MIDDLE + max(half, at_least), y, z) for y, half in outline[1:]]
    left = [(MIDDLE - max(half, at_least), y, z) for y, half in outline[:0:-1]]
    return right + left + [(MIDDLE, outline[0][0], z)]


def d_shape(inset, corner, z=0.0, steps=24):
    """The outline from outside at the height z: a half circle at the front, two small corners at the back. The trough gets wider to its top."""
    r = v["rim width"] / 2 - v["taper"] * (TALL - z) - inset
    back = LONG - MIDDLE + r
    points = [(MIDDLE - r * math.cos(math.pi * k / steps), MIDDLE - r * math.sin(math.pi * k / steps)) for k in range(steps + 1)]
    for x, turn in ((MIDDLE + r - corner, 0), (MIDDLE - r + corner, 90)):
        for k in range(5):
            a = math.radians(turn + 22.5 * k)
            points.append((x + corner * math.cos(a), back - corner + corner * math.sin(a)))
    return points


shell = loft("trough", [[(x, y, z) for x, y in d_shape(0, v["back corner radius"], z)] for z in (0, TALL)], PP)
# a fine line around the foot
line = bt.extrude("line", d_shape(-1, 1.5, v["skirt height"]), 0.5, (0, 0, v["skirt height"]), material=PP)
line = bt.cut(line, bt.extrude("core", d_shape(0.18, v["back corner radius"], v["skirt height"]), 2, (0, 0, v["skirt height"] - 0.7), material=PP))
shell = bt.cut(shell, line)

free = inside.trough_60ml(divider=False)
rings = [ring(free.outline(1e-3), FLOOR, at_least=0.02)] + [ring(outline, FLOOR + height) for height, outline in free.rings[2:]]
rings.append([(x, y, TALL + 5) for x, y, _ in rings[-1]])
shell = bt.cut(shell, loft("cavity", rings, PP))

# below the floor it is hollow: it stands on its skirt
hollow = bt.extrude("hollow", d_shape(1.2, 0.8), 12, (0, 0, -1), material=PP)
keep = [ring(free.outline(1e-3), FLOOR - 0.58, at_least=0.02), ring(free.outline(v["v height"]), FLOOR - SKIN + v["v height"])]
keep.append([(MIDDLE + (x - MIDDLE) * 1.6, 45 + (y - 45) * 1.13, z + v["v height"] * 0.6) for x, y, z in keep[1]])
shell = bt.cut(shell, bt.cut(hollow, loft("floor", keep, PP)))

# the wall in the middle with its four ribs. Their feet stand in the rising floor
rise = v["v height"] / (free.width_free(v["v height"], 25) / 2)
outer, near = free.width_free(v["v height"], 25) / 2 + 0.3, v["ribs half gap"]
for sign in (-1, 1):
    foot = [(MIDDLE + sign * outer, FLOOR + rise * outer - 0.5), (MIDDLE + sign * near, FLOOR + rise * near - 0.5),
            (MIDDLE + sign * near, v["divider top"]), (MIDDLE + sign * outer, v["divider top"])]
    for first, last in ((v["ribs from"], v["divider from"]), (v["divider to"], v["ribs to"])):
        shell = bt.fuse(shell, bt.extrude("rib", foot[::sign], last - first, (0, first, 0), axis="y", material=RIB))
shell = bt.fuse(shell, bt.box("divider", (2 * outer, v["divider to"] - v["divider from"], v["divider top"] - v["divider bottom"]),
                              (MIDDLE - outer, v["divider from"], v["divider bottom"]), material=RIB))

# raised lines on the inner side of the left wall: a frame that is open at the top, and three small signs that nobody can read
first, last, low, high = v["marks"]


def raised(y, z, long, tall):
    wall = MIDDLE - free.width_free(z + tall / 2 - FLOOR, 25) / 2
    return bt.box("mark", (0.5, long, tall), (wall - 0.25, y, z), material=PP)


frame = [raised(y - 0.15, z, 0.3, (high - low) / 3 + 0.05) for y in (first, first + 0.85, last - 0.85, last) for z in (low + k * (high - low) / 3 for k in range(3))]
signs = [raised(y, high - 1.6, 0.9, 1.1) for y in (last + 2.2, (first + last) / 2 - 0.5, first - 3.1)]
for mark in frame + [raised(first - 0.15, low - 0.25, last - first + 0.3, 0.3)] + signs:
    shell = bt.fuse(shell, mark)

check = bmesh.new()                       # a cut that went wrong leaves a hole, and says nothing
check.from_mesh(shell.data)
bmesh.ops.remove_doubles(check, verts=check.verts, dist=1e-4)
gaps, room = sum(len(edge.link_faces) != 2 for edge in check.edges), check.calc_volume()
check.free()
print("SOLID CHECK", gaps, "open edges,", round(room), "mm3 of plastic")
assert 14000 < room < 24000, "the walls of the trough are not whole"

trough = bt.export("trough", [shell], HERE / "trough.glb")
bt.measure(HERE)
compare_solid(HERE, trough)

if "--render" in bt.arguments():
    bt.render(HERE / "preview" / "corner.png", (52, 38), [trough], lens=85)

