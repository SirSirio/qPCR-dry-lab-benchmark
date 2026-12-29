"""Builds carrier.glb from spec.json. Start it with Blender, see ../../common/README.md.

Two blocks of black plastic on each other, with five holes from above that go down to the deck, and a sheet of steel on top on which the
racks stand. Small steel pins stand beside the racks. All sizes that can be seen or touched come from spec.json; numbers here are roundings.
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


def holes(thing, inside, corner):
    """The hole of each rack with the two notches for its clips."""
    for place in v["rack places"]:
        y = place - first
        hole = bt.plate("hole", (x1 - x0, y1 - y0, 80), (x0, y0 + y, SEAM - 10), corner=corner, edge=0, segments=4, material=inside)
        notch = bt.box("notch", (n1 - n0, n3 - n2, 30), (n0, n2 + y, LOW - 14), material=inside)
        bt.cut(thing, hole, notch)
    return thing


upper = holes(bt.box("upper block", (WIDE, BLOCK, LOW - SEAM), (0, 0, SEAM), material=s.BLACK), s.POCKET, 4)
y, z = v["small hole"]
bt.cut(upper, bt.cylinder("small hole", 1.3, 6, (WIDE - 4, y, z), axis="x", sides=16, material=s.POCKET))
bt.soften(upper, 0.45, 2)

edge = v["sheet inset"]
sheet = bt.plate("sheet", (WIDE - 2 * edge, BLOCK - 2 * edge, TOP - LOW), (edge, edge, LOW), corner=v["sheet corner radius"], edge=0.5, material=s.STEEL)
holes(sheet, s.STEEL, 3)


def pin(x, y):
    """A steel pin with a slot on top."""
    body = bt.cylinder("pin", 3.2, v["pin height"], (x, y, TOP), edge=0.5, sides=24, material=s.SCREW)
    return bt.cut(body, bt.box("slot", (4.6, 1.0, 2), (x - 2.3, y - 0.5, TOP + v["pin height"] - 0.9), material=s.POCKET))


a, b, deep = v["pins in front"]
pins = [pin(a, deep), pin(b, deep)] + [pin(x, y) for y in v["pins between the racks"] for x in v["pins at the sides"]]
labels = s.front_labels(v, "182085", "TIP_CAR_480_A00")
back = s.back_end(v, "TIP_CAR_480_A00")

carrier = bt.export("tip_carrier", [*s.wide_foot(v), upper, sheet, *pins, *labels, *back], HERE / "carrier.glb")
bt.measure(HERE)
s.compare_solid(HERE, carrier)

if "--render" in bt.arguments():
    bt.render(HERE / "preview" / "front.png", (40, 33), [carrier], width=1000, height=780, lens=60)
    near_the_back = [(x, y, z) for x in (0, WIDE) for y in (360, v["length"]) for z in (0, 125)]
    bt.render(HERE / "preview" / "back.png", (145, 28), [carrier], around=near_the_back)
