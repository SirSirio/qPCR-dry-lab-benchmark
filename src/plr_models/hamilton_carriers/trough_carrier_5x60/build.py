"""Builds carrier.glb from spec.json. Start it with Blender, see ../../common/README.md.

One block of black plastic: five pockets from above, two long windows through it, a foot that slides on the rails of the deck, a handle
at the front (y = 0) and the barcode at the back, where the robot reads it. All sizes that can be seen or touched come from spec.json;
numbers here are roundings and small gaps.
"""

import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import shapes as s
from shapes import bt

v = bt.load_spec(HERE)["values"]
WIDE, LONG, BLOCK, TALL, FOOT = v["block width"], v["length"], v["block length"], v["height"], v["foot height"]
MIDDLE = WIDE / 2
s.start()
BLACK, POCKET, RAIL, LABEL, INK = s.BLACK, s.POCKET, s.RAIL, s.LABEL, s.INK


def d_shape(x, y, wide, long, corner, steps=20):
    """A pocket from above: a half circle at the front, two rounded corners at the back. (x, y) is its left front corner."""
    r = wide / 2
    points = [(x + r - r * math.cos(math.pi * k / steps), y + r - r * math.sin(math.pi * k / steps)) for k in range(steps + 1)]
    for a, turn in ((x + wide - corner, 0), (x + corner, 90)):
        points += [(a + corner * math.cos(math.radians(turn + 22.5 * k)), y + long - corner + corner * math.sin(math.radians(turn + 22.5 * k)))
                   for k in range(5)]
    return points


# ---------------------------------------------------------------------------------------------------- the block
block = bt.box("block", (WIDE, BLOCK, TALL - FOOT), (0, 0, FOOT), material=BLACK)
play = v["pocket play"]
left, wide, long = v["trough left"] - play, v["trough width"] + 2 * play, v["trough length"] + 2 * play
for y in v["pocket places"]:
    bt.cut(block, bt.extrude("pocket", d_shape(left, y - play, wide, long, 2.0), 60, (0, 0, v["pocket bottom"]), material=POCKET), inside=POCKET)
for first, last in zip(v["window from"], v["window to"]):
    bt.cut(block, bt.plate("window", (60, last - first, v["window top"] - v["window bottom"]), (-15, first, v["window bottom"]),
                           corner=v["window corner radius"], edge=0, axis="x", segments=8, material=BLACK))
x0, z0, x1, z1 = v["front label"]
recess = bt.plate("recess", (x1 - x0 + 2.4, 3.0, 60), (x0 - 1.2, -1.5, z1 + 1.2 - 60), corner=6, edge=0, axis="y", segments=6, material=BLACK)
bt.cut(block, recess)
s.seat_of_the_barcode(block, v)
bt.cut(block, *[bt.cylinder("hole", 1.0, 14, (MIDDLE, y, v["window bottom"] - 8), sides=14) for y in v["holes in the sill"]], inside=POCKET)
bt.soften(block, 0.45, 2)
seats = [bt.extrude("seat", d_shape(left + 0.4, y - play + 0.4, wide - 0.8, long - 0.8, 1.6), v["seat"] - v["pocket bottom"] + 0.5,
                    (0, 0, v["pocket bottom"] - 0.5), edge=0.2, material=POCKET) for y in v["pocket places"]]

# ---------------------------------------------------------------------------------------------------- the foot: it slides on the rails
side = [(0.25, FOOT + 0.4), (0.25, FOOT - 0.4)] + s.rail_side(v, FOOT - 0.8)
foot = bt.extrude("foot", side + [(WIDE - x, z) for x, z in side[::-1]], LONG, axis="y", material=RAIL)
s.back_slope(foot, LONG)
bt.cut(foot, bt.box("back step", (40, 20, 20), (-8, 492, 8.5), material=RAIL))
bt.cut(foot, bt.box("slot", (6, 2, 14), (WIDE - 4.5, v["notch in the foot"], -1), material=RAIL))
bt.soften(foot, 0.25, 1)

# ---------------------------------------------------------------------------------------------------- the handle
reach, tip, thick = v["handle reach"], v["handle tip height"], v["handle thickness"]
outside = [(1.5, 71), (0.05, 70), (-0.6, 66.6), (-2.4, 63.8), (-5.2, 62.0), (-9.0, 61.1), (-13.0, 60.4), (-16.6, 59.0), (-19.8, 56.6),
           (-22.3, 53.2), (-23.8, 49.2), (-reach, 45.0), (-reach, tip + 0.8), (-reach + 0.8, tip)]
within = [(-reach + thick - 0.7, tip), (-reach + thick, tip + 0.7), (-reach + thick, 47.6), (-20.2, 51.2), (-18.2, 54.1), (-15.2, 56.2),
          (-11.8, 57.0), (-8.3, 56.2), (-5.2, 54.3), (-2.6, 51.7), (-0.4, 48.6), (1.5, 47.2)]
handle = bt.extrude("handle", (outside + within)[::-1], WIDE, axis="x", material=BLACK)
for corner in handle.data.vertices:                         # it gets narrower towards its tip
    way = max(0.0, min(1.0, (-corner.co.y - 7.0) / 16.0))
    way = way * way * (3 - 2 * way)
    corner.co.x = MIDDLE + (corner.co.x - MIDDLE) * (1 - way * (1 - v["handle tip width"] / WIDE))
bt.soften(handle, 0.5, 2, angle=50)

# ---------------------------------------------------------------------------------------------------- labels
front = 1.5                                                 # the bottom of the recess for the label
label = [bt.panel("label", x1 - x0, z1 - z0, ((x0 + x1) / 2, front, (z0 + z1) / 2), "-y", thick=0.25, corner=4, edge=0.05, material=LABEL),
         bt.text("RGT_CAR5X60", 2.6, (x0 + 9.4, front - 0.25, (z0 + z1) / 2), "-y", up="-x", thick=0.06, material=INK),
         bt.text("53646-01", 2.2, (x0 + 4.6, front - 0.25, (z0 + z1) / 2), "-y", up="-x", thick=0.06, material=INK)]
a, c, b, d = v["side label"]
label += [bt.panel("side label", b - a, d - c, (WIDE, (a + b) / 2, (c + d) / 2), "x", thick=0.25, corner=1.5, edge=0.05, material=LABEL),
          bt.text("P/N 53646-01", 2.0, (WIDE + 0.0, (a + b) / 2 + 0.2, (c + d) / 2), "x", up="-y", thick=0.3, material=INK)]

back = s.back_end(v, "RGT_CAR5X60")

carrier = bt.export("trough_carrier", [block, *seats, foot, handle, *label, *back], HERE / "carrier.glb")
bt.measure(HERE)
s.compare_solid(HERE, carrier)

if "--render" in bt.arguments():
    bt.render(HERE / "preview" / "front.png", (52, 22), [carrier], width=1100, lens=85)
    near_the_back = [(x, y, z) for x in (0, WIDE) for y in (400, LONG) for z in (0, TALL)]
    bt.render(HERE / "preview" / "back.png", (140, 25), [carrier], around=near_the_back)
