"""What all of Hamilton's carriers have in common, for the build.py of each. Runs only in Blender, see ../common/README.md.

The foot that slides on the rails of the deck, the back end with the barcode, the labels, the black plastic. The numbers come from the
spec.json of each carrier; numbers here are roundings and small gaps.
"""

import json
import math
import pathlib
import sys

from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "common"))
import blender_tools as bt

BLACK, POCKET, RAIL, LABEL, INK, PRINT, SCREW, STEEL = ("carrier_black", "pocket_black", "rail_black", "label_white", "label_ink", "label_print",
                                                        "screw_steel", "sheet_steel")


def start():
    bt.start()
    bt.paint(BLACK, (0.038, 0.040, 0.042), roughness=0.5, shine=0.5)
    bt.paint(POCKET, (0.008, 0.008, 0.009), roughness=0.75, shine=0.1)      # deep and narrow; the viewer knows no shadow
    bt.paint(RAIL, (0.030, 0.030, 0.032), roughness=0.38, shine=0.5)
    bt.paint(LABEL, (0.74, 0.74, 0.72), roughness=0.55)
    bt.paint(INK, (0.03, 0.03, 0.03), roughness=0.7, shine=0.2)
    bt.paint(PRINT, (0.55, 0.56, 0.57), roughness=0.6)
    bt.paint(SCREW, (0.42, 0.42, 0.42), metallic=0.8, roughness=0.35)
    bt.paint(STEEL, (0.50, 0.51, 0.52), metallic=0.75, roughness=0.33)


def rail_side(v, high):
    """One side of the foot in cross section, from `high` down to the deck: the groove for the rail. (distance from the side, z)"""
    top, deep = v["groove top"], v["groove depth"]
    arc = [(deep * math.sin(math.radians(a)), top - 3.5 * (1 - math.cos(math.radians(a)))) for a in range(0, 91, 15)]
    return [(0.0, high)] + arc + [(v["foot edge"], 0.0)]


def back_slope(foot, long):
    """The rail begins with a slope, so that the carrier slides in."""
    return bt.cut(foot, bt.extrude("slope", [(long - 12, -0.5), (long + 1, 7.2), (long + 1, -0.5)], 400, (-100, 0, 0), axis="x", material=RAIL))


def seat_of_the_barcode(block, v):
    """Its plate lies in the right side of the block."""
    y0, low, _, high = v["barcode"]
    bt.cut(block, bt.box("seat of the barcode", (4, 20, high - low + 1), (v["block width"] - 2.2, y0 - 0.5, low - 0.5), material=BLACK))


def back_end(v, words):
    """The plate with the barcode, which the robot reads from the right, and the catch below it. The bars say nothing."""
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
    made.append(bt.text(words, 1.5, (x + 1.55, y0 + 2.6, (low + high) / 2), "x", up="-y", thick=0.12, material=INK))
    c0, c_low, c1, c_high = v["catch at the back"]
    x -= 10.8
    return made + [bt.box("catch", (11, c1 - c0 + 1, 4.2), (x, c0 - 1, c_high - 4.2), radius=0.4, material=RAIL),
                   bt.box("catch", (11, c1 - c0 - 1, 4.2), (x, c0 - 1, c_low), radius=0.4, material=RAIL),
                   bt.box("catch", (7, 4, c_high - c_low - 1), (x + 2, c0 - 1, c_low + 0.5), material=POCKET),
                   bt.screw((x + 3.5, c0 + 4, c_high), "z", 1.8, 0.7, material=SCREW)]


def front_labels(v, number, name):
    """On the wide carriers: a white label with the part number, and a dark one with a bright line around it."""
    x0, z0, x1, z1 = v["part label"]
    a, c, b, d = v["name label"]
    dark = bt.panel("name label", b - a, d - c, ((a + b) / 2, 0, (c + d) / 2), "-y", thick=0.16, corner=2, edge=0.03, material=PRINT)
    inner = bt.panel("name label", b - a - 0.9, d - c - 0.9, ((a + b) / 2, 0, (c + d) / 2), "-y", thick=0.24, corner=1.6, edge=0.03, material=BLACK)
    return [bt.panel("part label", x1 - x0, z1 - z0, ((x0 + x1) / 2, 0, (z0 + z1) / 2), "-y", thick=0.2, corner=0.6, edge=0.04, material=LABEL),
            bt.text(f"P/N {number}", 2.6, ((x0 + x1) / 2, -0.2, (z0 + z1) / 2), "-y", thick=0.1, material=INK), dark, inner,
            bt.text(number, 2.15, (a + 3, -0.24, d - 4.6), "-y", thick=0.1, align="left", material=PRINT),
            bt.text(name, 2.15, (a + 3, -0.24, c + 4.2), "-y", thick=0.1, align="left", material=PRINT)]


def wide_foot(v):
    """The lower block of a carrier that is six tracks wide: two rails, a front and a back wall with a wide opening each, no floor."""
    wide, long, block, high = v["block width"], v["length"], v["block length"], v["seam height"] - 0.35      # a fine gap
    side, (left, right), under = rail_side(v, high), v["feet"], v["foot height"]
    outline = side + [(left, 0.0), (left, under), (right, under), (right, 0.0)] + [(wide - x, z) for x, z in side[::-1]]
    foot = bt.extrude("lower block", outline, block, axis="y", material=BLACK)
    x0, z0, x1 = v["front opening"]
    wall = v["front wall"]
    for y in (-5, block - wall):
        bt.cut(foot, bt.plate("opening", (x1 - x0, wall + 5, 100), (x0, y, z0), corner=9, edge=0, axis="y", segments=8, material=POCKET))
    a, b = v["inner walls"]
    bt.cut(foot, bt.box("inside", (b - a, block - 2 * wall, high), (a, wall, under), material=POCKET))
    seat_of_the_barcode(foot, v)
    bt.soften(foot, 0.45, 2)
    seam = bt.box("seam", (wide - 0.7, block - 0.7, 1.0), (0.35, 0.35, high - 0.3), material=POCKET)
    bt.cut(seam, bt.box("inside", (b - a, block - 2 * wall, 3), (a, wall, high - 1.5), material=POCKET))
    rails = [bt.extrude("rail end", [(x, z) for x, z in rail_side(v, 9.0) + [(left, 0.0), (left, 9.0)]], long - block + 1, (0, block - 1, 0), axis="y",
                        material=RAIL),
             bt.extrude("rail end", [(right, 9.0), (right, 0.0)] + [(wide - x, z) for x, z in rail_side(v, 9.0)[::-1]], long - block + 1, (0, block - 1, 0),
                        axis="y", material=RAIL)]
    return [foot, seam] + [back_slope(rail, long) for rail in rails]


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
        found.append({"what": entry["what"], "filled": round(sum(map(within, points)) / len(points), 2)})
    out = max(min(max(max(entry["box"][i] - c.co[i], c.co[i] - entry["box"][i + 3], 0) for i in range(3)) for entry in boxes) for c in whole.data.vertices)
    path = folder / "measured.json"
    told = json.loads(path.read_text(encoding="utf-8"))
    told["solid"], told["bare"] = found, round(out, 2)
    path.write_text(json.dumps(told, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("SOLID", [(f["what"], f["filled"]) for f in found], "out of all boxes", round(out, 2), "mm")
