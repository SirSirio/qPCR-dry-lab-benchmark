"""Builds carrier.glb from spec.json. Start it with Blender, see ../../common/README.md.

Two blocks of black plastic on each other, with five holes from above that go down to the deck, and a sheet of steel on top on which the
racks stand. Small cap screws stand beside the racks and keep them in place. All sizes that can be seen or touched come from spec.json; numbers here are roundings.
"""

import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import shapes as s
from shapes import bt

v = bt.load_spec(HERE)["values"]
s.start()
WIDE, BLOCK, SEAM = v["block width"], v["block length"], v["seam height"]
LOW, TOP = v["sheet bottom"], v["sheet top"]
(x0, x1), (y0, y1) = v["hole in x"], v["hole in y"]
n0, n1, n2, n3 = v["notch for the clip"]
first = v["rack places"][0]


def holes(thing, inside, corner, more=0.0):
    """The hole of each rack with the two notches for its clips. `more`: so much wider on every side."""
    for place in v["rack places"]:
        y = place - first
        hole = bt.plate("hole", (x1 - x0 + 2 * more, y1 - y0 + 2 * more, 80), (x0 - more, y0 + y - more, SEAM - 10), corner=corner, edge=0, segments=4,
                        material=inside)
        notch = bt.box("notch", (n1 - n0 + 2 * more, n3 - n2 + 2 * more, 30), (n0 - more, n2 + y - more, LOW - 14), material=inside)
        bt.cut(thing, hole, notch)
    return thing


upper = s.upright_corners(bt.box("upper block", (WIDE, BLOCK, LOW - SEAM), (0, 0, SEAM), material=s.BLACK), WIDE, BLOCK, v["corner radius"])
holes(upper, s.POCKET, 4)
y, z = v["small hole"]
bt.cut(upper, bt.cylinder("small hole", 1.3, 6, (WIDE - 4, y, z), axis="x", sides=16, material=s.POCKET))
s.round_edges(upper, 0.8, 2, lambda p, way: p.z > LOW - 0.01 or p.z < SEAM + 0.01)

edge = v["sheet inset"]
sheet = bt.plate("sheet", (WIDE - 2 * edge, BLOCK - 2 * edge, TOP - LOW), (edge, edge, LOW), corner=v["sheet corner radius"], edge=0, segments=9,
                 material=s.SHINE)
holes(sheet, s.SHINE, 3)
s.round_edges(sheet, 0.35, 2, lambda p, way: p.z > TOP - 0.01)
s.brush(sheet, WIDE)
# between two strips there can be a hair of a gap: it shall show steel, too, so a second sheet lies inside the first
under = bt.plate("under", (WIDE - 2 * edge - 2, BLOCK - 2 * edge - 2, TOP - LOW - 0.5), (edge + 1, edge + 1, LOW + 0.44),
                 corner=v["sheet corner radius"] - 1, edge=0, segments=9, material=s.BRUSHED[2])
holes(under, s.BRUSHED[2], 3, more=0.8)


def pin(x, y):
    return s.cap_screw((x, y, TOP), v["pin width"] / 2, v["pin height"], 2.5)


a, b, deep = v["pins in front"]
pins = [pin(a, deep), pin(b, deep)] + [pin(x, y) for y in v["pins between the racks"] for x in v["pins at the sides"]]
labels = s.front_labels(v, "182085", "TIP_CAR_480_A00")
back = s.back_end(v, "TIP_CAR_480_A00")

carrier = bt.export("tip_carrier", [*s.wide_foot(v), upper, under, sheet, *pins, *labels, *back], HERE / "carrier.glb")
bt.measure(HERE)
s.compare_solid(HERE, carrier)

if "--render" in bt.arguments():
    bt.render(HERE / "preview" / "front.png", (40, 33), [carrier], width=1000, height=780, lens=60)
    near_the_back = [(x, y, z) for x in (0, WIDE) for y in (360, v["length"]) for z in (0, 125)]
    bt.render(HERE / "preview" / "back.png", (145, 28), [carrier], around=near_the_back)
