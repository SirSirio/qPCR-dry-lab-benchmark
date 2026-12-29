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
s.upright_corners(block, WIDE, BLOCK, v["corner radius"])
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
s.round_edges(block, 0.6, 2, lambda p, way: abs(p.z - TALL) < 0.01)
s.round_edges(block, 0.5, 2, lambda p, way: min(p.x, WIDE - p.x) < 0.01 and v["window bottom"] - 0.1 < p.z < v["window top"] + 0.1)
s.round_edges(block, 0.4, 2, lambda p, way: p.y < 0.01 and x0 - 1.3 < p.x < x1 + 1.3 and p.z < z1 + 2)
seats = [bt.extrude("seat", d_shape(left + 0.4, y - play + 0.4, wide - 0.8, long - 0.8, 1.6), v["seat"] - v["pocket bottom"] + 0.5,
                    (0, 0, v["pocket bottom"] - 0.5), edge=0.2, material=POCKET) for y in v["pocket places"]]

# ---------------------------------------------------------------------------------------------------- the foot: it slides on the rails
side = [(0.25, FOOT + 0.4), (0.25, FOOT - 0.4)] + s.rail_side(v, FOOT - 0.8)
foot = bt.extrude("foot", side + [(WIDE - x, z) for x, z in side[::-1]], BLOCK, axis="y", material=RAIL)
bt.cut(foot, bt.box("slot", (6, 2, 14), (WIDE - 4.5, v["notch in the foot"], -1), material=RAIL))
bt.soften(foot, 0.25, 1)

# ---------------------------------------------------------------------------------------------------- the handle
reach, tip, thick = v["handle reach"], v["handle tip height"], v["handle thickness"]


def smooth(points, pieces=4):
    """A soft curve through all points (Catmull and Rom). Its first and last point only give the direction."""
    found = []
    for a, b, c, d in zip(points, points[1:], points[2:], points[3:]):
        for k in range(pieces):
            t = k / pieces
            found.append(tuple(0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - u) * t * t + (3 * q - p - 3 * r + u) * t ** 3) for p, q, r, u in zip(a, b, c, d)))
    return found + [points[-2]]


outside = smooth([(0.3, 82), (0.3, 75), (0.0, 69.5), (-1.8, 64.6), (-6.2, 61.9), (-12.0, 60.6), (-17.6, 58.4), (-21.8, 54.0), (-24.0, 48.2), (-reach, 42.5), (-reach, tip + 1),
                  (-reach, tip - 4)]) + [(-reach + 0.35, tip + 0.3), (-reach + 1.0, tip)]
within = [(-reach + thick - 0.9, tip), (-reach + thick - 0.3, tip + 0.3)] + smooth(
    [(-reach + thick, tip - 4), (-reach + thick, tip + 1), (-reach + thick, 45.0), (-20.4, 50.4), (-17.2, 54.7), (-12.2, 57.0), (-7.0, 56.0), (-3.2, 53.0), (-0.9, 49.6), (0.2, 47.9),
     (1.5, 46.0)]) + [(3.0, 48.4), (3.0, 75.0)]
handle = bt.extrude("handle", (outside + within)[::-1], WIDE, axis="x", material=BLACK)
for corner in handle.data.vertices:                         # it gets narrower towards its tip
    way = max(0.0, min(1.0, (-corner.co.y - 7.0) / 16.0))
    way = way * way * (3 - 2 * way)
    corner.co.x = MIDDLE + (corner.co.x - MIDDLE) * (1 - way * (1 - v["handle tip width"] / WIDE))
bt.soften(handle, 0.6, 3, angle=60)

# ---------------------------------------------------------------------------------------------------- labels
front = 1.5                                                 # the bottom of the recess for the label
label = [bt.panel("label", x1 - x0, z1 - z0, ((x0 + x1) / 2, front, (z0 + z1) / 2), "-y", thick=0.25, corner=4, edge=0.05, material=LABEL),
         bt.text("RGT_CAR5X60", 2.5, (x0 + 9.4, front - 0.25, (z0 + z1) / 2), "-y", up="-x", thick=0.06, material=INK, **s.LETTERS),
         bt.text("53646-01", 2.4, (x0 + 4.4, front - 0.25, (z0 + z1) / 2), "-y", up="-x", thick=0.06, material=INK, **s.LETTERS)]
a, c, b, d = v["side label"]
label += [bt.panel("side label", b - a, d - c, (WIDE, (a + b) / 2, (c + d) / 2), "x", thick=0.25, corner=1.5, edge=0.05, material=LABEL),
          bt.text("P/N 53646-01", 2.1, (WIDE + 0.24, (a + b) / 2 + 0.1, (c + d) / 2), "x", up="-y", thick=0.1, material=INK, font="Inter.woff2", bold=0.1)]

back = s.back_end(v, "RGT_CAR5X60")

carrier = bt.export("trough_carrier", [block, *seats, foot, handle, *label, *back], HERE / "carrier.glb")
bt.measure(HERE)
s.compare_solid(HERE, carrier)

if "--render" in bt.arguments():
    bt.render(HERE / "preview" / "front.png", (52, 22), [carrier], width=1100, lens=85)
    near_the_back = [(x, y, z) for x in (0, WIDE) for y in (400, LONG) for z in (0, TALL)]
    bt.render(HERE / "preview" / "back.png", (140, 25), [carrier], around=near_the_back)
