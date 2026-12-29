"""Builds carrier.glb from spec.json. Start it with Blender, see ../../common/README.md.

One block of black plastic: five pockets from above, two long windows through it, a foot that slides on the rails of the deck, a handle
at the front (y = 0) and the barcode at the back, where the robot reads it. All sizes that can be seen or touched come from spec.json;
numbers here are roundings and small gaps.
"""

import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "common"))
import blender_tools as bt

v = bt.load_spec(HERE)["values"]
WIDE, LONG, BLOCK, TALL, FOOT = v["width"], v["length"], v["block length"], v["height"], v["foot height"]
MIDDLE = WIDE / 2

bt.start()
BLACK = bt.paint("carrier_black", (0.040, 0.040, 0.042), roughness=0.5, shine=0.5)
POCKET = bt.paint("pocket_black", (0.008, 0.008, 0.009), roughness=0.75, shine=0.1)      # deep and narrow; the viewer knows no shadow
RAIL = bt.paint("rail_black", (0.030, 0.030, 0.032), roughness=0.38, shine=0.5)
LABEL = bt.paint("label_white", (0.74, 0.74, 0.72), roughness=0.55)
INK = bt.paint("label_ink", (0.03, 0.03, 0.03), roughness=0.7, shine=0.2)
SCREW = bt.paint("screw_steel", (0.42, 0.42, 0.42), metallic=0.8, roughness=0.35)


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
y0, low, y1, high = v["barcode"]
bt.cut(block, bt.box("seat of the barcode", (4, 20, high - low + 1), (WIDE - 2.2, y0 - 0.5, low - 0.5), material=BLACK))
bt.cut(block, *[bt.cylinder("hole", 1.0, 14, (MIDDLE, y, v["window bottom"] - 8), sides=14) for y in v["holes in the sill"]], inside=POCKET)
bt.soften(block, 0.45, 2)
seats = [bt.extrude("seat", d_shape(left + 0.4, y - play + 0.4, wide - 0.8, long - 0.8, 1.6), v["seat"] - v["pocket bottom"] + 0.5,
                    (0, 0, v["pocket bottom"] - 0.5), edge=0.2, material=POCKET) for y in v["pocket places"]]

# ---------------------------------------------------------------------------------------------------- the foot: it slides on the rails
top, deep, edge = v["groove top"], v["groove depth"], v["foot edge"]
arc = [(deep * math.sin(math.radians(a)), top - 3.5 * (1 - math.cos(math.radians(a)))) for a in range(0, 91, 15)]
side = [(0.25, FOOT + 0.4), (0.25, FOOT - 0.4), (0.0, FOOT - 0.8)] + arc + [(edge, 0.0)]
foot = bt.extrude("foot", side + [(WIDE - x, z) for x, z in side[::-1]], LONG, axis="y", material=RAIL)
slope = [(485.0, -0.5), (LONG + 1, 7.2), (LONG + 1, -0.5)]
bt.cut(foot, bt.extrude("slope", slope, 40, (-8, 0, 0), axis="x", material=RAIL))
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

# ---------------------------------------------------------------------------------------------------- the back end
plate_x = WIDE - 2.2
back = [bt.box("barcode plate", (1.4, y1 - y0, high - low), (plate_x, y0, low), radius=0.35, material=BLACK),
        bt.panel("barcode", y1 - y0 - 1.6, high - low - 3, (plate_x + 1.4, (y0 + y1) / 2, (low + high) / 2), "x", thick=0.2, corner=1, edge=0.05,
                 material=LABEL)]
z, k = low + 5.5, 0
while z < high - 5.5:                                       # bars of different width; they say nothing
    bar = (0.45, 0.9, 0.45, 1.3, 0.45, 0.45, 0.9)[k % 7]
    back.append(bt.box("bar", (0.12, 7.2, bar), (plate_x + 1.55, y0 + 4.2, z), material=INK))
    z, k = z + bar + (0.6, 0.45, 1.0, 0.5)[k % 4], k + 1
back.append(bt.text("RGT_CAR5X60", 1.5, (plate_x + 1.55, y0 + 2.6, (low + high) / 2), "x", up="-y", thick=0.12, material=INK))
c0, c_low, c1, c_high = v["catch at the back"]
back += [bt.box("catch", (11, c1 - c0 + 1, 4.2), (9.5, c0 - 1, c_high - 4.2), radius=0.4, material=RAIL),
         bt.box("catch", (11, c1 - c0 - 1, 4.2), (9.5, c0 - 1, c_low), radius=0.4, material=RAIL),
         bt.box("catch", (7, 4, c_high - c_low - 1), (11.5, c0 - 1, c_low + 0.5), material=POCKET),
         bt.screw((13, c0 + 4, c_high), "z", 1.8, 0.7, material=SCREW)]

carrier = bt.export("trough_carrier", [block, *seats, foot, handle, *label, *back], HERE / "carrier.glb")
bt.measure(HERE)

if "--render" in bt.arguments():
    bt.render(HERE / "preview" / "front.png", (52, 22), [carrier], width=1100, lens=85)
    near_the_back = [(x, y, z) for x in (0, WIDE) for y in (400, LONG) for z in (0, TALL)]
    bt.render(HERE / "preview" / "back.png", (140, 25), [carrier], around=near_the_back)
