"""What all of Hamilton's carriers have in common, for the build.py of each. Runs only in Blender, see ../common/README.md.

The foot that slides on the rails of the deck, the back end with the barcode, the labels, the black plastic. The numbers come from the
spec.json of each carrier; numbers here are roundings and small gaps.
"""

import bisect
import json
import math
import pathlib
import random
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "common"))
import blender_tools as bt

BLACK, POCKET, RAIL, LABEL, INK, PRINT, SCREW, DARK = ("carrier_black", "pocket_black", "rail_black", "label_white", "label_ink", "label_print",
                                                       "screw_steel", "label_dark")
SHEET, SHINE, LATCH, DISC, SEAT = "sheet_steel", "steel_edge", "catch_latch", "catch_disc", "seat_black"
BRUSHED = [f"{SHEET}_{k}" for k in range(4)]                                # the same steel, a little lighter or duller from line to line
LETTERS = {"font": "Inter.woff2", "bold": 0.16}                             # near to the bold sans serif of the real labels


def start():
    bt.start()
    bt.paint(BLACK, (0.038, 0.040, 0.042), roughness=0.46, shine=0.6)
    bt.paint(POCKET, (0.008, 0.008, 0.009), roughness=0.75, shine=0.1)      # deep and narrow; the viewer knows no shadow
    bt.paint(RAIL, (0.030, 0.030, 0.032), roughness=0.42, shine=0.45)
    bt.paint(SEAT, (0.018, 0.018, 0.019), roughness=0.55, shine=0.3)        # flat, and seen from above, where the lamp hangs
    bt.paint(LABEL, (0.74, 0.74, 0.72), roughness=0.55)
    bt.paint(INK, (0.03, 0.03, 0.03), roughness=0.7, shine=0.2)
    bt.paint(PRINT, (0.70, 0.71, 0.72), roughness=0.6)
    bt.paint(DARK, (0.018, 0.018, 0.020), roughness=0.22, shine=0.7)        # a foil, smoother than the block
    bt.paint(SCREW, (0.66, 0.66, 0.66), metallic=0.85, roughness=0.24)
    bt.paint(SHINE, (0.92, 0.92, 0.91), metallic=0.25, roughness=0.18)       # a cut edge of steel: always the brightest line
    for name, (light, dull) in zip(BRUSHED, ((0.70, 0.30), (0.74, 0.25), (0.66, 0.33), (0.78, 0.27))):
        bt.paint(name, (light, light * 1.005, light * 1.01), metallic=0.6, roughness=dull)
    bt.paint(LATCH, (0.70, 0.68, 0.60), roughness=0.5)
    bt.paint(DISC, (0.42, 0.40, 0.37), roughness=0.55)


# ---------------------------------------------------------------------------------------------------- edges and steel
def round_edges(thing, radius, segments, where):
    """Rounds the sharp edges for which `where(middle, direction)` is true. The light on them is what makes a black block look solid."""
    b = bmesh.new()
    b.from_mesh(thing.data)
    bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-4)
    picked = [e for e in b.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(40)
              and where((e.verts[0].co + e.verts[1].co) / 2, (e.verts[1].co - e.verts[0].co).normalized())]
    bmesh.ops.bevel(b, geom=picked, offset=radius, segments=segments, profile=0.5, affect="EDGES", clamp_overlap=True)
    b.to_mesh(thing.data)
    b.free()
    return thing


def upright_corners(thing, wide, long, radius):
    """The four corners that stand upright. Do it first, while the block is still whole: later the ends of these corners go wrong."""
    return round_edges(thing, radius, 5, lambda p, way: abs(way.z) > 0.99 and min(p.x, wide - p.x) < 0.01 and min(p.y, long - p.y) < 0.01)


def brush(sheet, wide, step=1.3):
    """Makes the upper side of a sheet look brushed along its length: narrow strips of slightly different steel. And its cut edges shine."""
    lines = random.Random(7)                                # the same sheet every time
    b = bmesh.new()
    b.from_mesh(sheet.data)
    top = max(v.co.z for v in b.verts)
    bmesh.ops.triangulate(b, faces=b.faces)                 # a face with a bay in it is not cut well
    cuts = [step]
    while cuts[-1] < wide:
        bmesh.ops.bisect_plane(b, geom=[*b.verts, *b.edges, *b.faces], plane_co=(cuts[-1], 0, 0), plane_no=(1, 0, 0), dist=1e-4)
        cuts.append(cuts[-1] + step * lines.uniform(0.55, 1.6))
    steels = [lines.randrange(len(BRUSHED)) for _ in cuts]
    for face in b.faces:
        middle = face.calc_center_median()
        flat = face.normal.z > 0.99 and middle.z > top - 0.01
        face.material_index = steels[bisect.bisect(cuts, middle.x)] if flat else len(BRUSHED)
    bmesh.ops.dissolve_limit(b, angle_limit=math.radians(1), verts=[], edges=b.edges, delimit={"MATERIAL"})
    sheet.data.materials.clear()                            # before the faces come: this sets all of them to the first steel
    for name in (*BRUSHED, SHINE):
        sheet.data.materials.append(bt.material(name))
    b.to_mesh(sheet.data)
    b.free()
    return sheet


def cap_screw(at, radius, high, key):
    """A steel screw with a round head that stands up, and a hexagon in it. `key`: across the flats."""
    x, y, z = at
    head = bt.cylinder("cap screw", radius, high, at, edge=0.35, sides=28, material=SCREW)
    return bt.cut(head, bt.cylinder("socket", key / math.sqrt(3), high, (x, y, z + high * 0.45), sides=6, material=POCKET), inside=POCKET)


def flat_screw(at, radius):
    """A screw that lies in the surface: a bright ring with a dark hexagon."""
    x, y, z = at
    ring = bt.cylinder("flat screw", radius, 0.45, (x, y, z), edge=0.2, sides=28, material=SCREW)
    return bt.cut(ring, bt.cylinder("socket", radius * 0.5, 2, (x, y, z + 0.12), sides=6, material=POCKET), inside=POCKET)


# ---------------------------------------------------------------------------------------------------- the foot
def rail_side(v, high):
    """One side of the foot in cross section, from `high` down to the deck: the groove for the rail. (distance from the side, z)"""
    top, deep = v["groove top"], v["groove depth"]
    arc = [(deep * math.sin(math.radians(a)), top - 3.5 * (1 - math.cos(math.radians(a)))) for a in range(0, 91, 15)]
    return [(0.0, high)] + arc + [(v["foot edge"], 0.0)]


def back_slope(foot, long):
    """The rail begins with a slope, so that the carrier slides in."""
    return bt.cut(foot, bt.extrude("slope", [(long - 12, -0.5), (long + 1, 7.2), (long + 1, -0.5)], 400, (-100, 0, 0), axis="x", material=RAIL))


def wide_foot(v):
    """The lower block of a carrier that is six tracks wide: two feet, a front wall with a wide opening, a back wall with a long hole, no floor."""
    wide, long, block, high = v["block width"], v["length"], v["block length"], v["seam height"] - 0.35     # a fine gap
    (left, right), under = v["feet"], v["foot height"]
    foot = bt.box("lower block", (wide, block, high - under), (0, 0, under), material=BLACK)
    upright_corners(foot, wide, block, v["corner radius"])
    x0, z0, x1 = v["front opening"]
    wall = v["front wall"]
    bt.cut(foot, bt.plate("opening", (x1 - x0, wall + 5, 100), (x0, -5, z0), corner=9, edge=0, axis="y", segments=8, material=POCKET))
    a, low, c, top = v["back hole"]
    bt.cut(foot, bt.plate("back hole", (c - a, wall + 10, top - low), (a, block - wall - 5, low), corner=(top - low) / 2 - 0.01, edge=0, axis="y",
                          segments=10, material=POCKET))
    a, b = v["inner walls"]
    bt.cut(foot, bt.box("inside", (b - a, block - 2 * wall, 200), (a, wall, -50), material=POCKET))
    seat_of_the_barcode(foot, v)
    round_edges(foot, 0.8, 2, lambda p, way: p.z > high - 0.01 or (p.y < 0.01 and x0 - 0.1 < p.x < x1 + 0.1 and p.z > z0 - 0.1))
    round_edges(foot, 0.5, 2, lambda p, way: p.y > block - 0.01 and p.z > low - 0.1)
    # the left foot has its groove outside, the right one inside: so both hang on the same side of their rail
    side = [(0.0, under + 0.3)] + rail_side(v, under)[1:]
    outer = [(wide - 0.3, 0.0), (wide, 2.2), (wide, under + 0.3)]
    feet = [bt.extrude("left foot", side + [(left - 0.5, 0.0), (left, 0.5), (left, under + 0.3)], long - 0.5, axis="y", material=BLACK),
            bt.extrude("right foot", [(right + x, z) for x, z in side] + outer, block - 0.5, axis="y", material=BLACK)]
    bt.cut(feet[0], bt.box("step", (40, 20, 20), (-5, block, 9.0), material=RAIL))
    back_slope(feet[0], long)
    seam = bt.box("seam", (wide - 1.6, block - 1.6, 1.0), (0.8, 0.8, high - 0.3), material=POCKET)
    bt.cut(seam, bt.box("inside", (b - a, block - 2 * wall, 3), (a, wall, high - 1.5), material=POCKET))
    return [foot, seam] + feet


# ---------------------------------------------------------------------------------------------------- the back end
def seat_of_the_barcode(block, v):
    """Its plate lies in the right side of the block."""
    y0, low, _, high = v["barcode"]
    bt.cut(block, bt.box("seat of the barcode", (4, 20, high - low + 1), (v["block width"] - 2.2, y0 - 0.5, low - 0.5), material=BLACK))


def back_end(v, words):
    """The plate with the barcode, which the robot reads from the right. The bars say nothing."""
    y0, low, y1, high = v["barcode"]
    x = v["block width"] - 2.2
    made = [bt.box("barcode plate", (1.4, y1 - y0, high - low), (x, y0, low), radius=0.35, material=BLACK),
            bt.panel("barcode", y1 - y0 - 1.6, high - low - 3, (x + 1.4, (y0 + y1) / 2, (low + high) / 2), "x", thick=0.2, corner=1, edge=0.05,
                     material=LABEL)]
    z, k = low + 5.5, 0
    while z < high - 5.5:
        bar = (0.45, 0.9, 0.45, 1.3, 0.45, 0.45, 0.9)[k % 7]
        made.append(bt.box("bar", (0.12, 7.2, bar), (x + 1.55, y0 + 4.2, z), material=INK))
        z, k = z + bar + (0.6, 0.45, 1.0, 0.5)[k % 4], k + 1
    made.append(bt.text(words, 1.6, (x + 1.55, y0 + 2.5, (low + high) / 2), "x", up="-y", thick=0.12, material=INK, font="Inter.woff2", bold=0.08))
    return made + catch(v)


def catch(v):
    """The part under the barcode by which the loader takes the carrier: a plate with two screws, an open chamber with a small latch, and below it
    the end of the rail with a light disc and two feet."""
    x0, y0, x1, y1, top = v["catch"]
    wide, deep, middle = x1 - x0, y1 - y0, (x0 + x1) / 2
    plate, floor = top - 3.2, top - 11.0                    # the chamber is between them
    rail = [(x0 + x, z) for x, z in rail_side(v, floor)] + [(middle - 4.7, 0.0), (middle - 4.7, 1.9), (middle - 3.7, 2.9), (middle + 3.7, 2.9),
                                                            (middle + 4.7, 1.9), (middle + 4.7, 0.0)] + [(x1 - x, z) for x, z in rail_side(v, floor)[::-1]]
    made = [bt.box("catch", (wide, deep + 1, 3.2), (x0, y0 - 1, plate), radius=0.35, material=RAIL),
            bt.box("chamber", (wide - 3, 3, plate - floor + 1), (x0 + 1.5, y0 - 1, floor - 0.5), material=POCKET),
            bt.extrude("rail end", rail, deep + 0.6, (0, y0 - 1, 0), axis="y", material=RAIL),
            bt.box("bright edge", (wide - 4.4, 0.25, 0.3), (x0 + 2.2, y1 - 0.42, floor - 0.28), material=PRINT),
            bt.box("latch", (4.2, 2.4, 2.7), (middle - 1.2, y1 - 3.0, floor), radius=0.3, material=LATCH),
            bt.cylinder("disc", 2.7, 0.3, (middle, y1 - 0.5, floor - 4.0), axis="y", edge=0.1, sides=28, material=DISC)]
    made += [bt.box("post", (2.2, deep - 3, plate - floor + 0.4), (x, y0 + 1, floor - 0.2), radius=0.2, material=RAIL) for x in (x0 + 1.6, x1 - 4.2)]
    made += [bt.cylinder("pin", 0.8, plate - floor, (x, y1 - 3.5, floor), sides=12, material=RAIL) for x in (middle - 3.6, middle + 5.4)]
    return made + [flat_screw((x, y0 + deep / 2, top), 2.3) for x in (x0 + wide * 0.31, x1 - wide * 0.17)]


# ---------------------------------------------------------------------------------------------------- labels
def dots(x, z, size, count=12):
    """A small square pattern such as on the real labels. It is made up and says nothing. On the front, its lower left corner at (x, z)."""
    made_up, one = random.Random(3), size / count
    b = bmesh.new()
    for i in range(count):
        for k in range(count):
            if i == 0 or k == 0 or (i + k) % 2 == 0 and (i == count - 1 or k == count - 1) or 0 < i < count - 1 and 0 < k < count - 1 and made_up.random() < 0.5:
                a, c = x + i * one, z + k * one
                b.faces.new([b.verts.new(p) for p in ((a, -0.26, c), (a + one, -0.26, c), (a + one, -0.26, c + one), (a, -0.26, c + one))])
    mesh = bpy.data.meshes.new("dots")
    b.to_mesh(mesh)
    b.free()
    thing = bpy.data.objects.new("dots", mesh)
    bpy.context.scene.collection.objects.link(thing)
    bt.set_material(thing, INK)
    return thing


def narrow(words, height, x, z, share=0.86):
    """Letters like those on the real labels: bold and narrow. (x, z): where the line begins, and the middle of its height."""
    line = bt.text(words, height, (x, -0.24, z), "-y", thick=0.1, align="left", material=PRINT, **LETTERS)
    return bt.scale(line, (share, 1, 1), (x, 0, z))


def front_labels(v, number, name):
    """On the wide carriers: a white label with the part number, and a dark one with a bright line around it."""
    x0, z0, x1, z1 = v["part label"]
    a, c, b, d = v["name label"]
    line = bt.panel("name label", b - a, d - c, ((a + b) / 2, 0, (c + d) / 2), "-y", thick=0.16, corner=1.8, edge=0.03, material=PRINT)
    inner = bt.panel("name label", b - a - 0.7, d - c - 0.7, ((a + b) / 2, 0, (c + d) / 2), "-y", thick=0.24, corner=1.5, edge=0.03, material=DARK)
    middle = (c + d) / 2
    return [bt.panel("part label", x1 - x0, z1 - z0, ((x0 + x1) / 2, 0, (z0 + z1) / 2), "-y", thick=0.2, corner=1.1, edge=0.04, material=LABEL),
            bt.text(f"P/N {number}", 2.9, (x0 + 3, -0.2, (z0 + z1) / 2), "-y", thick=0.1, align="left", material=INK, **LETTERS),
            dots(x1 - 7.4, (z0 + z1) / 2 - 2.6, 5.2), line, inner,
            narrow(number, 2.7, a + 2.4, middle + 2.9), narrow(name, 2.7, a + 2.4, middle - 2.9, (b - a - 5) / (2.17 * len(name)))]


# ---------------------------------------------------------------------------------------------------- the collision check
def compare_solid(folder, whole):
    """How well the boxes under `solid` in spec.json fit the finished shape; written into measured.json, which a test reads.

    "filled": the share of points in the box that lie in the shape. "bare": corners of the shape that stand out of all boxes, in mm.
    """
    folder = pathlib.Path(folder)
    boxes = json.loads((folder / "spec.json").read_text(encoding="utf-8"))["solid"]
    tree = BVHTree.FromPolygons([c.co for c in whole.data.vertices], [tuple(p.vertices) for p in whole.data.polygons])

    def within(point):
        """Counts how often a slanted ray goes in and out. Three of them vote, because the pieces of a shape may overlap."""
        votes = 0
        for way in (Vector((0.013, 0.021, 1)), Vector((1, 0.017, 0.011)), Vector((0.019, 1, 0.023))):
            deep, at = 0, Vector(point)
            for _ in range(60):
                hit, normal, _, far = tree.ray_cast(at, way.normalized())
                if hit is None:
                    break
                deep += 1 if normal.dot(way) > 0 else -1
                at = hit + way.normalized() * 1e-3
            votes += deep > 0
        return votes >= 2
    found = []
    for entry in boxes:
        low, high = entry["box"][:3], entry["box"][3:]
        grid = [[a + (b - a) * (k + 0.5) / 6 for k in range(6)] for a, b in zip(low, high)]
        points = [(x, y, z) for x in grid[0] for y in grid[1] for z in grid[2]]
        found.append({"what": entry["what"], "box": entry["box"], "filled": round(sum(map(within, points)) / len(points), 2)})
    out = max(min(max(max(entry["box"][i] - c.co[i], c.co[i] - entry["box"][i + 3], 0) for i in range(3)) for entry in boxes) for c in whole.data.vertices)
    crooked = [face for face in whole.data.polygons if face.area > 20
               and any(whole.data.corner_normals[i].vector.dot(face.normal) < 0.6 for i in face.loop_indices)]
    assert not crooked, f"{len(crooked)} large flat faces are shaded as if they were round, one at {tuple(crooked[0].center)}"
    path = folder / "measured.json"
    told = json.loads(path.read_text(encoding="utf-8"))
    told["solid"], told["bare"] = found, round(out, 2)
    path.write_text(json.dumps(told, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("SOLID", [(f["what"], f["filled"]) for f in found], "out of all boxes", round(out, 2), "mm")
