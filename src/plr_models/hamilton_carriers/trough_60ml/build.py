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
PP = bt.paint("natural_pp", (0.70, 0.745, 0.775), roughness=0.36, opacity=0.93)
bt.material(PP).use_backface_culling = True         # one skin for each side of a wall is enough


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


def d_shape(inset, corner, steps=24):
    """The outline from outside: a half circle at the front, two small corners at the back."""
    r, back = MIDDLE - inset, LONG - inset
    points = [(MIDDLE - r * math.cos(math.pi * k / steps), MIDDLE - r * math.sin(math.pi * k / steps)) for k in range(steps + 1)]
    for x, turn in ((MIDDLE + r - corner, 0), (MIDDLE - r + corner, 90)):
        for k in range(5):
            a = math.radians(turn + 22.5 * k)
            points.append((x + corner * math.cos(a), back - corner + corner * math.sin(a)))
    return points


shell = bt.extrude("trough", d_shape(0, v["back corner radius"]), TALL, material=PP)
free = inside.trough_60ml(divider=False)
rings = [ring(free.outline(1e-3), FLOOR, at_least=0.02)] + [ring(outline, FLOOR + height) for height, outline in free.rings[2:]]
rings.append([(x, y, TALL + 5) for x, y, _ in rings[-1]])
shell = bt.cut(shell, loft("cavity", rings, PP))

# below the floor it is hollow: it stands on its skirt
hollow = bt.extrude("hollow", d_shape(1.2, 0.8), 12, (0, 0, -1), material=PP)
keep = [ring(free.outline(1e-3), FLOOR - 0.58, at_least=0.02), ring(free.outline(v["v height"]), FLOOR - SKIN + v["v height"])]
keep.append([(MIDDLE + (x - MIDDLE) * 1.6, 45 + (y - 45) * 1.13, z + v["v height"] * 0.6) for x, y, z in keep[1]])
shell = bt.cut(shell, bt.cut(hollow, loft("floor", keep, PP)))

# a fine line around the foot
line = bt.extrude("line", d_shape(-1, 1.5), 0.5, (0, 0, v["skirt height"]), material=PP)
line = bt.cut(line, bt.extrude("core", d_shape(0.18, v["back corner radius"]), 2, (0, 0, v["skirt height"] - 0.7), material=PP))
shell = bt.cut(shell, line)

# the wall in the middle with its four ribs. Their feet stand in the rising floor
rise = v["v height"] / (MIDDLE - v["wall at the v"])
outer, near = MIDDLE - 0.35, v["ribs half gap"]
for sign in (-1, 1):
    foot = [(MIDDLE + sign * outer, FLOOR + rise * outer - 0.5), (MIDDLE + sign * near, FLOOR + rise * near - 0.5),
            (MIDDLE + sign * near, v["divider top"]), (MIDDLE + sign * outer, v["divider top"])]
    for first, last in ((v["ribs from"], v["divider from"]), (v["divider to"], v["ribs to"])):
        shell = bt.fuse(shell, bt.extrude("rib", foot[::sign], last - first, (0, first, 0), axis="y", material=PP))
shell = bt.fuse(shell, bt.box("divider", (2 * outer, v["divider to"] - v["divider from"], v["divider top"] - v["divider bottom"]),
                              (MIDDLE - outer, v["divider from"], v["divider bottom"]), material=PP))

# raised lines on the inner side of the left wall
at = v["marks"]
wall = MIDDLE - free.width_free(at - FLOOR, 25) / 2
for y, z, deep, high in ((13.5, at, 6.5, 0.7), (22.0, at, 4.5, 0.7), (28.0, at, 6.0, 0.7), (20.4, 44.5, 0.8, 12), (26.8, 44.5, 0.8, 12)):
    shell = bt.fuse(shell, bt.box("mark", (0.55, deep, high), (wall - 0.3, y, z), material=PP))

trough = bt.export("trough", [shell], HERE / "trough.glb")
bt.measure(HERE)
compare_solid(HERE, trough)

if "--render" in bt.arguments():
    bt.render(HERE / "preview" / "corner.png", (52, 38), [trough], lens=85)

