"""Builds carrier.glb from spec.json. Start it with Blender, see ../../common/README.md.

Two blocks of black plastic on each other. For each plate a flat piece is screwed on, with a raised middle on which the wells stand, and at
its corners four clamps with steel springs. All sizes that can be seen or touched come from spec.json; numbers here are roundings, and the
form of the springs.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import shapes as s
from shapes import bt

v = bt.load_spec(HERE)["values"]
s.start()
WIDE, BLOCK, SEAM, TOP = v["block width"], v["block length"], v["seam height"], v["block top"]
LEDGE, SEAT, HIGH, WALL = v["ledge"], v["pedestal"], v["clamp top"], v["clamp wall"]
first = v["places"][0]
SPRING = bt.paint("spring_steel", (0.62, 0.62, 0.60), metallic=0.6, roughness=0.28)

upper = bt.box("upper block", (WIDE, BLOCK, TOP - SEAM), (0, 0, SEAM), material=s.BLACK)
s.upright_corners(upper, WIDE, BLOCK, v["corner radius"])
s.round_edges(upper, 0.8, 2, lambda p, way: p.z > TOP - 0.01 or p.z < SEAM + 0.01)


def clamp():
    """The clamp at the front left corner: a corner post with two arms, each with a window, and a spring behind each window."""
    along_x, along_y = v["clamp legs"]
    x, y, r = 0.0, v["clamps in y"][0], v["clamp corner radius"]
    body = bt.plate("clamp", (along_x + 20, along_y + 20, HIGH - TOP + 0.3), (x, y, TOP - 0.3), corner=r, edge=0, segments=6, material=s.BLACK)
    bt.cut(body, bt.plate("room", (60, 60, 40), (x + WALL, y + WALL, TOP - 5), corner=r - WALL, edge=0, segments=6, material=s.BLACK),
           bt.box("end", (40, 60, 40), (x + along_x, y - 5, TOP - 5), material=s.BLACK), bt.box("end", (60, 40, 40), (x - 5, y + along_y, TOP - 5), material=s.BLACK))
    bt.cut(body, bt.box("window", (12, 10, 13.2), (x + 5.8, y - 5, TOP - 1), material=s.BLACK), bt.box("window", (10, 13, 13.2), (x - 5, y + 7.6, TOP - 1), material=s.BLACK))
    bt.soften(body, 0.3, 1)
    # a strip of steel stands behind each window, leans to the plate and away again at the top, so that a plate slides in from above
    strip = [(0.1, 0), (1.5, 11.5), (0.2, 18.4), (-0.3, 18.4), (1.0, 11.5), (-0.4, 0)]
    beside_y = bt.extrude("spring", [(x + WALL + 0.35 + a, TOP + b) for a, b in strip], 7.6, (0, y + 8.6, 0), axis="y", material=SPRING)
    beside_x = bt.extrude("spring", [(y + WALL + 0.2 + a * 0.75, TOP + b) for a, b in strip], 7.6, (x + 7.4, 0, 0), axis="x", material=SPRING)
    return bt.join("clamp", [body, beside_x, beside_y])


def place(y):
    (a, b), (c, d) = v["ledge in x"], v["ledge in y"]
    # flat, with a corner cut out for each clamp
    ledge = bt.plate("ledge", (b - a, d - c, LEDGE - TOP + 0.2), (a, c + y, TOP - 0.2), corner=1, edge=0, segments=3, material=s.SEAT)
    along_x, along_y = v["clamp legs"]
    for x0 in (-10, WIDE - along_x - 2):
        for y0 in (v["clamps in y"][0] - 10, v["clamps in y"][1] - along_y - 2):
            bt.cut(ledge, bt.box("corner", (along_x + 12, along_y + 12, 20), (x0, y0 + y, TOP - 5), material=s.SEAT))
    made = [bt.soften(ledge, 0.4, 1), bt.box("ledge", (124.2, 82.4, LEDGE - TOP - 0.3), (5, 10.8 + y, TOP - 0.2), radius=0.3, material=s.SEAT)]
    (a, b), (c, d) = v["pedestal in x"], v["pedestal in y"]
    pedestal = bt.plate("pedestal", (b - a, d - c, SEAT - LEDGE + 0.2), (a, c + y, LEDGE - 0.2), corner=3, edge=0, segments=5, material=s.SEAT)
    made.append(s.round_edges(pedestal, 0.5, 2, lambda p, way: p.z > SEAT - 0.01))
    side, *ys = v["strip places"]                           # low strips behind the ends of the clamps: there a deep skirt stands
    made += [bt.box("strip", (side - 2.2 + 0.1, q - p, v["strips"] - LEDGE + 0.2), (x0, p + y, LEDGE - 0.2), radius=0.25, material=s.SEAT)
             for x0 in (2.2, WIDE - side - 0.1) for p, q in (ys[:2], ys[2:])]
    x, one, two = v["side screws"]
    made += [s.flat_screw((sx, sy + y, LEDGE), 2.2) for sx in (x, WIDE - x) for sy in (one, two)]
    x, deep = v["front screw"]
    return made + [s.flat_screw((x, deep + y, LEDGE), 2.0)]


pieces = []
corner = clamp()
middle_y = sum(v["clamps in y"]) / 2
four = [corner, bt.mirror(corner, "x", WIDE / 2)]
four += [bt.mirror(one, "y", middle_y) for one in four]
for at in v["places"]:
    pieces += place(at - first) + [bt.copy(one, by=(0, at - first, 0)) for one in four]
labels = s.front_labels(v, "182090", "PLT_CAR_L5AC_A00")
back = s.back_end(v, "PLT_CAR_L5AC_A00")

carrier = bt.export("plate_carrier", [*s.wide_foot(v), upper, *pieces, *labels, *back], HERE / "carrier.glb")
bt.measure(HERE)
s.compare_solid(HERE, carrier)

if "--render" in bt.arguments():
    bt.render(HERE / "preview" / "front.png", (43, 28), [carrier], width=1000, height=740, lens=60)
    bt.render(HERE / "preview" / "place.png", (43, 35), [carrier], around=[(x, y, z) for x in (0, WIDE) for y in (0, 100) for z in (45, 100)], lens=70)
