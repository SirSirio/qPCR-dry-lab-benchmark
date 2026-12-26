"""Builds the GLB files of the Cytation 5 from spec.json. Start it with Blender, see ../common/README.md.

The housing is a barrel: `solid` cuts it out of its outline from the side (y, z) and its outline from the front (x, z).
The same solid, a few mm smaller, gives the sunk front panel, the gaps, the doors and the rooms inside.
"""

import json
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "common"))
import blender_tools as bt

spec = bt.load_spec(HERE)
v = spec["values"]
WIDE, DEEP, HIGH = spec["size"]
SEAM, LOW = v["seam height"], v["shell bottom"]
LEFT, RIGHT = v["front panel left and right"]
SUNK, ROOF = v["front panel depth"], HIGH - v["roof panel depth"]
motion = {m["part"]: m for m in spec["motions"]}

bt.start()
WHITE = bt.paint("shell_white", (0.72, 0.72, 0.71), roughness=0.5, shine=0.7)
SOFT = bt.paint("white_in_hollow", (0.60, 0.60, 0.595), roughness=0.6, shine=0.4)       # the viewer knows no shadow: hollows are painted
SHADOW = bt.paint("white_in_shadow", (0.42, 0.42, 0.42), roughness=0.7, shine=0.2)      # a little darker, steps and gaps more
DEEP_SHADOW = bt.paint("white_in_deep_shadow", (0.20, 0.20, 0.20), roughness=0.8, shine=0.1)      # around the flap: shows as a dark gap when it is shut
GAP = bt.paint("gap", (0.035, 0.035, 0.037), roughness=0.9, shine=0.0)
GLASS = bt.paint("aperture_glass", (0.55, 0.60, 0.62), roughness=0.15)
BLUE = bt.paint("maker_blue", bt.from_hex("#1b8fd0"), roughness=0.5)
ROOM = bt.paint("inside_black", (0.010, 0.010, 0.011), roughness=0.8, shine=0.2)
CARRIER = bt.paint("anodised_black", (0.014, 0.014, 0.017), metallic=0.2, roughness=0.5, shine=0.5)
METAL = bt.paint("back_black", (0.018, 0.018, 0.021), metallic=0.2, roughness=0.6, shine=0.4)


# ---------------------------------------------------------------------------------------------------- the barrel
def between(table, z):
    """Read a table of (height, value) pairs at a height."""
    if z <= table[0][0]:
        return table[0][1]
    for (a, p), (b, q) in zip(table, table[1:]):
        if z <= b:
            return p + (q - p) * (z - a) / (b - a)
    return table[-1][1]


def smooth(table, step=5.0):
    """The same table with many more points on a soft curve, so that the housing has no flat bands."""
    fine = []
    for i in range(len(table) - 1):
        (za, a), (zb, b) = table[i], table[i + 1]
        slope_a = (b - table[i - 1][1]) / (zb - table[i - 1][0]) if i else (b - a) / (zb - za)
        slope_b = (table[i + 2][1] - a) / (table[i + 2][0] - za) if i + 2 < len(table) else (b - a) / (zb - za)
        count = max(1, round((zb - za) / step))
        for k in range(count):
            s, h = k / count, zb - za
            value = ((1 + 2 * s) * (1 - s) ** 2 * a + s * (1 - s) ** 2 * h * slope_a + s * s * (3 - 2 * s) * b - s * s * (1 - s) * h * slope_b)
            fine.append((za + s * h, value))
    return fine + [tuple(table[-1])]


FRONT, BACK, SIDES = (smooth(v[name]) for name in ("side profile front", "side profile back", "front profile inset"))


def front_y(z):
    return between(FRONT, z)


def back_y(z):
    return DEEP - between(BACK, z)


def solid(front=0.0, top=0.0, back=0.0, sides=(0.0, WIDE), low=LOW):
    """The housing as one block, made smaller by these distances in front, at the top and at the back."""
    rows = [low, *(p[0] for p in FRONT if p[0] > low + 1)]
    fade = lambda z: min(1.0, max(0.0, (z - 90) / 60))                  # the back panel runs out to nothing at the bottom
    down = lambda z: low + (z - low) * (HIGH - top - low) / (HIGH - low)
    outline = [(front_y(z) + front, down(z)) for z in rows] + [(back_y(z) - back * fade(z), down(z)) for z in reversed(rows)]
    block = bt.extrude("solid", outline, sides[1] - sides[0], (sides[0], 0, 0), "x", material=WHITE)
    if sides == (0.0, WIDE):
        rim = [(x, z) for z, x in SIDES] + [(WIDE - x, z) for z, x in reversed(SIDES)]
        bt.common(block, bt.extrude("front outline", rim, DEEP + 40, (0, -20, 0), "y", material=WHITE))
    return block


def rounded(x0, x1, z0, z1, corner, y0, y1, material=WHITE):
    """A block through y0 to y1 with rounded lower corners; its top stays open (sharp)."""
    turn = [(math.cos(math.radians(a)), math.sin(math.radians(a))) for a in range(0, 91, 9)]
    points = [(x0 + corner - corner * c, z0 + corner - corner * s) for c, s in turn]            # lower left, going down
    points += [(x1 - corner + corner * s, z0 + corner - corner * c) for c, s in turn]
    points += [(x1, z1), (x0, z1)]
    return bt.extrude("rounded", points, y1 - y0, (0, y0, 0), "y", material=material)


def slope(z):
    """The direction in which the front looks at this height."""
    return (0, -1, (front_y(z + 6) - front_y(z - 6)) / 12)


body = []
shell = bt.soften(solid(), 6, 3, 50)

# The front, the roof and the back lie a little deeper than the two sides.
sunk = rounded(LEFT, RIGHT, v["front panel bottom"], HIGH + 30, v["front panel corner"], -30, 257, material=SHADOW)
bt.cut(shell, bt.cut(sunk, solid(SUNK, v["roof panel depth"], 0, (-5, WIDE + 5), LOW - 5), inside=WHITE))
sunk = bt.box("sunk back", (RIGHT - LEFT, DEEP, HIGH), (LEFT, 256, 60), material=SHADOW)
bt.cut(shell, bt.cut(sunk, solid(-20, v["roof panel depth"], 6, (-5, WIDE + 5), LOW - 5), inside=WHITE))

# The upper shell sits on the lower one: a gap that follows the sunk front.
a, b, c, d = 2.2, SUNK + 2.2, LEFT + 2, RIGHT - 2
core = [(a, a), (c, a), (c, b), (d, b), (d, a), (WIDE - a, a), (WIDE - a, DEEP - a), (d, DEEP - a), (d, DEEP - 8.4), (c, DEEP - 8.4),
        (c, DEEP - a), (a, DEEP - a)]
gap = bt.box("gap", (WIDE + 20, DEEP + 20, 1.4), (-10, -10, SEAM - 0.7))
bt.cut(shell, bt.cut(gap, bt.extrude("core", core, 10, (0, 0, SEAM - 5))), inside=GAP)

# ---------------------------------------------------------------------------------------------------- top door
x0, x1 = v["top door left and right"]
z0, door_back = v["top door bottom"], v["top door back"]
thick = v["top door thickness"]


def door_shape(grow, deep, front=SUNK, roof=None):
    """The bent door as a skin of the housing: `grow` larger than the door, `deep` mm thick."""
    roof = v["roof panel depth"] if roof is None else roof
    skin = bt.cut(solid(front, roof, 0, (x0 - 20, x1 + 20)), solid(front + deep, roof + deep, 0, (x0 - 30, x1 + 30), LOW - 5))
    return bt.common(skin, rounded(x0 - grow, x1 + grow, z0 - grow, HIGH + 30, v["top door corner"], -30, door_back + grow))


bt.cut(shell, door_shape(1.5, 8.2, SUNK - 6, v["roof panel depth"] - 6 + 0.01), inside=GAP)         # 1.5 mm wide, 2 mm deep
bt.cut(shell, door_shape(0.9, thick + 0.8), inside=WHITE)
for step, (grow, deep) in enumerate(((-7, 15), (-12, 20), (-17, 40))):      # the frame goes in by steps
    bt.cut(shell, door_shape(grow, deep, SUNK + 4, v["roof panel depth"] + 4), inside=(SOFT, SHADOW, ROOM)[step])
room = bt.common(solid(32, 30, 0, (x0 + 4, x1 - 4)), bt.box("room", (300, door_back - 12, 145), (100, 0, z0 - 8)))
bt.cut(shell, room, inside=ROOM)
bt.cut(shell, bt.box("hinge gap", (x1 - x0 - 14, 5, 5), (x0 + 7, door_back + 0.4, ROOF - 3)), inside="dark_inside")

door = bt.soften(door_shape(0, thick), 1.6, 2, 50)
h0, h1, h2, h3 = v["handle"]
hollow = bt.plate("handle", (h1 - h0, 60, h3 - h2), (h0, front_y((h2 + h3) / 2) + SUNK + v["handle depth"] - 60, h2), corner=99, edge=2.5,
                  axis="y", segments=10)
bt.cut(door, hollow, inside=SOFT)
bt.soften(door, 1.2, 2, 55)
inner = bt.panel("inner panel", x1 - x0 - 22, 92, ((x0 + x1) / 2, front_y(355) + SUNK + thick + 0.4, 356), (0, 1, -0.17), thick=0.8,
                 corner=5, material="light_grey")
top_door = [door, inner]

# What is seen through this door: the seat of the reader's own filter cube, a black block, the type plate.
wall_y = door_back - 13
seat = bt.extrude("cube seat", [(-22, -4), (-14, -16), (14, -16), (22, -4), (22, 14), (-22, 14)], 5, (258, wall_y - 14, 305), "z",
                  material="brushed_steel")
inside = [bt.panel("type plate", 66, 20, (248, wall_y, 394), "-y", material="light_grey"),
         bt.text("BioTek Cytation 5", 3, (248, wall_y - 1.2, 396), "-y"),
         bt.panel("small label", 16, 7, (258, wall_y, 366), "-y", material="light_grey"),
         seat, bt.box("cube holder", (44, 3, 26), (236, wall_y - 3, 305), 1, material="brushed_steel"),
         bt.cylinder("stud", 4, 9, (258, wall_y - 14, 310), sides=20, material="aluminium"),
         bt.box("optics block", (46, 90, 92), (x0 + 6, wall_y - 92, z0 - 6), 3, material="dark_grey")]
inside += [bt.screw((x, wall_y, z), "-y", 2.2, 1) for x, z in ((226, 410), (238, 410), (230, 348), (241, 348))]
body += bt.shade(inside, 0.55)
sx, wide_s, low_s, deep_s = v["hollow under the top door"]                       # a shallow hollow for the finger
half_round = [(0, -1), *((math.cos(a * 0.1745), math.sin(a * 0.1745)) for a in range(-8, 9)), (0, 1)]
scoop = bt.scale(bt.revolve("scoop", half_round, axis="z", sides=48), (wide_s / 2, 12, low_s))
bt.cut(shell, bt.move(scoop, (sx, front_y(z0 - 5) + SUNK + deep_s - 12, z0)), inside=SOFT)

# ---------------------------------------------------------------------------------------------------- the opening for the plate
f0, f1, fz0, fz1 = v["door frame"]
o0, o1, oz0, oz1 = v["opening"]
hinge_y, hinge_z = v["flap hinge"]
floor_low, floor_high = front_y(fz0) + SUNK + 13, front_y(fz1) + SUNK + 16        # how deep the frame is cut, below and above


def frame_y(z):
    return floor_low + (floor_high - floor_low) * (z - fz0) / (fz1 - fz0)


frame = bt.plate("frame", (f1 - f0, 140, fz1 - fz0), (f0, -60, fz0), corner=2.5, axis="y", edge=0)
bt.common(frame, bt.extrude("slanted", [(-70, fz0 - 5), (floor_low, fz0 - 5), (floor_high, fz1 + 5), (-70, fz1 + 5)], 200, (f0 - 20, 0, 0), "x"))
bt.cut(shell, frame, inside=DEEP_SHADOW)
q0, q1, qz0, qz1, rim_y = v["opening rim"]
rim = bt.plate("rim", (q1 - q0, 18, qz1 - qz0), (q0, rim_y, qz0), corner=9, axis="y", edge=2, material=WHITE)
bt.cut(shell, bt.box("chamber", (130, 215, oz1 - oz0 + 6), (o0 - 5, 44, oz0 - 3)), inside=ROOM)
for thing in (rim, shell):
    bt.cut(thing, bt.box("way", (o1 - o0, 60, oz1 - oz0), (o0, 0, oz0)), inside=SOFT if thing is rim else ROOM)
block_x, block_z = v["opening block"]
body += [rim, bt.box("block", (o1 - block_x + 4, 22, oz1 - block_z + 2), (block_x, rim_y + 1.5, block_z), 0.8, material=SOFT)]

# ---------------------------------------------------------------------------------------------------- button, switch, print, roof
bx, bz = v["eject button"]
c0, c1 = v["eject channel"]
channel = bt.plate("channel", (bx + 14 - f1 + 30, 60, c1 - c0), (f1 - 30, front_y(bz) + SUNK - 54, c0), corner=(c1 - c0) / 2, edge=1.5, axis="y")
bt.cut(channel, bt.box("keep frame", (40, 200, 60), (f1 - 40, -100, c0 - 10)))
bt.cut(shell, channel, inside=SOFT)
face = front_y(bz) + SUNK + 6
r = v["eject button radius"]
bt.cut(shell, bt.cylinder("hole", r + 1, 30, (bx, face - 4, bz), "y", sides=40), inside="black_plastic")
body += [bt.tube("button ring", r + 1, r - 1.2, 7, (bx, face - 1, bz), "y", 0.6, 40, material="black_plastic"),
         bt.cylinder("button", r - 1.6, 6, (bx, face + 1.5, bz), "y", 0.8, 40, material="black_plastic"),
         bt.cylinder("dark lamp", 1.7, 1, (bx, face + 1.2, bz), "y", sides=20, material="lamp_off")]
s0, s1, sz0, sz1 = v["power switch"]
r0, r1, rz0, rz1 = v["power switch recess"]
depth_y = front_y((rz0 + rz1) / 2) + 9
bt.cut(shell, bt.plate("switch recess", (r1 - r0, 80, rz1 - rz0), (r0, depth_y - 80, rz0), corner=4, edge=2, axis="y"), inside=SOFT)
middle = ((s0 + s1) / 2, (sz0 + sz1) / 2)
body += [bt.panel("switch frame", s1 - s0, sz1 - sz0, (middle[0], depth_y, middle[1]), "-y", thick=2.5, corner=1.5, material="black_plastic")]
rocker = bt.panel("rocker", s1 - s0 - 5, sz1 - sz0 - 4, (middle[0], depth_y - 2.2, middle[1]), "-y", thick=2.5, corner=1, material="black_plastic")
bt.turn(rocker, 7, "z", (middle[0], depth_y - 2, 0))
body += [rocker, bt.box("I", (1.2, 1.2, 6), (middle[0] - 5.5, depth_y - 4.6, middle[1] - 3), material="print_white"),
         bt.tube("O", 2.6, 1.7, 1.4, (middle[0] + 4.5, depth_y - 5, middle[1]), "y", sides=20, material="print_white")]

b0, b1, bz0, bz1 = v["blue bar"]
high = (bz0 + bz1) / 2
bar = bt.extrude("blue bar", [(front_y(z) + SUNK - 0.35, z) for z in (bz0, high, bz1)] +
                 [(front_y(z) + SUNK + 1, z) for z in (bz1, high, bz0)], b1 - b0, (b0, 0, 0), "x", material=BLUE)


def printed(words, width, left, z, y, material):
    """Bold narrow letters, as wide as in the maker's photo."""
    line = bt.text(words, v["print capital"], (left, y, z), slope(z), align="left", bold=0.30, material=material, font="Inter.woff2")
    (x_from, _, _), (x_to, _, _) = bt.bounds(line)
    return bt.scale(line, (width / (x_to - x_from), 1, 1), (x_from, 0, 0))


w_biotek, w_cytation, w_agilent = v["print widths"]
body += [bar, printed("Agilent", w_agilent, b1 - 4 - w_agilent, high, front_y(high) + SUNK - 0.4, "print_white")]
for words, width, z in zip(("BioTek", "Cytation 5"), (w_biotek, w_cytation), v["print heights"]):
    body.append(printed(words, width, v["print left"], z, front_y(z) + SUNK - 0.05, "print_black"))

rx, ry, rr = v["roof inlet"]
bt.cut(shell, bt.tube("inlet gap", rr, rr - 1.2, 6, (rx, ry, ROOF - 2)), inside=GAP)
bt.cut(shell, bt.cylinder("inlet hollow", rr - 1.2, 6, (rx, ry, ROOF - 1)), inside=SOFT)
for side in (-1, 1):
    body += [bt.tube("inlet rim", 7.5, 5, 2, (rx + side * 12, ry, ROOF - 1.4), edge=0.8, sides=32, material=WHITE),
             bt.cylinder("inlet plug", 5, 1, (rx + side * 12, ry, ROOF - 1.2), sides=24, material="light_grey")]
body += [bt.box("roof pad", (p1 - p0, 14, 6), (p0, 440, ROOF - 3.6), 1.5, material=WHITE) for p0, p1 in v["roof pads"]]

# ---------------------------------------------------------------------------------------------------- feet and right side
size, pad = v["foot depth"], v["foot pad height"]
for p0, p1 in v["front feet"]:
    for y in (front_y(LOW) + 4, back_y(LOW) - 4 - size):
        body += [bt.box("foot", (p1 - p0, size, LOW + 1 - pad), (p0, y, pad), 2.5, material=WHITE),
                 bt.cylinder("foot pad", 13, pad + 1, ((p0 + p1) / 2, y + size / 2, 0), edge=1, sides=32, material="rubber")]
bulge = bt.extrude("bulge", v["right side bulge"], 40, (WIDE - 40.2, 0, 0), "x", material=WHITE)
bt.common(bulge, bt.extrude("bulge face", [(370, 0), (WIDE - 6, 0), (WIDE - 3, 60), (WIDE - 0.4, 125), (WIDE - 0.6, 165), (WIDE - 3, 215), (370, 215)], DEEP, (0, 0, 0), "y"))
body.append(bt.soften(bulge, 2, 2, 50))

# ---------------------------------------------------------------------------------------------------- side door and what is behind it
d0, d1, dz0, dz1 = v["side door"]
t = v["side door thickness"]


def side_plate(grow, outside, inside):
    """A piece of the left wall in the shape of the door, from `outside` to `inside` mm behind the wall."""
    rows = [dz0 - 8, *(z for z, _ in SIDES if dz0 - 8 < z < dz1 + 8), dz1 + 8]
    inset = lambda z: between(SIDES, z)
    skin = bt.extrude("skin", [(inset(z) + outside, z) for z in rows] + [(inset(z) + inside, z) for z in reversed(rows)], DEEP, (0, 0, 0), "y",
                      material=WHITE)
    return bt.common(skin, bt.plate("shape", (120, d1 - d0 + 2 * grow, dz1 - dz0 + 40 + grow), (-60, d0 - grow, dz0 - 40), corner=12, axis="x", edge=0),
                     bt.box("above", (120, 400, 300), (-60, 60, dz0 - grow)))


bt.cut(shell, side_plate(1.5, -20, 4), inside=GAP)
bt.cut(shell, side_plate(0.9, -20, t + 0.8), inside=WHITE)
bt.cut(shell, bt.box("imaging room", (194, d1 - d0 - 14, 142), (2, d0 + 7, 28)), inside=ROOM)
panel = bt.soften(side_plate(0, 0.1, t), 1.2, 2, 50)
g0, g1, gz0, gz1 = v["side door handle"]
at_x = between(SIDES, (gz0 + gz1) / 2)
bt.cut(panel, bt.plate("grip", (60, g1 - g0, gz1 - gz0), (at_x + 5.5 - 60, g0, gz0), corner=99, edge=2, axis="x", segments=8), inside=SOFT)
ky, kz = v["side door knob"]
side_door = [panel, bt.cylinder("knob", 6, 9, (at_x - 1, ky, kz), "x", 1, 24, material="black_plastic"),
             bt.cylinder("latch", 3, 10, (at_x + t - 1, ky, kz), "x", 0.5, 16, material="brushed_steel")]
ribs = [bt.box("rib", (3, 1.6, 104), (t + 13.5, y, 30), material=WHITE) for y in range(int(d0) + 14, int(d1) - 8, 19)]
ribs += [bt.box("rib", (3, d1 - d0 - 28, 1.6), (t + 13.5, d0 + 14, z), material=WHITE) for z in range(30, 135, 17)]
backing = bt.extrude("rib base", [(between(SIDES, z) + t - 1.5, z) for z in (30, 66, 90, 110, 134)] +
                     [(t + 14, 134), (t + 14, 30)], d1 - d0 - 28, (0, d0 + 14, 0), "y", material=WHITE)
side_door += [backing, *ribs]

optics = []
tx, ty, tz = v["turret place"]
optics.append(bt.cylinder("turret", 25, 36, (tx, ty - 18, tz), "y", 2, 36, material="dark_grey"))
optics.append(bt.cylinder("turret axle", 9, 60, (tx, ty - 10, tz), "y", 1, 24, material="dark_metal"))
for place, ring in enumerate(("red_plastic", "yellow_plastic", "lamp_green", None, "red_plastic", None)):
    pieces = [bt.cylinder("mount", 13, 6, (0, 0, 24), edge=0.8, sides=28, material="black_plastic")]
    if ring:
        pieces += [bt.cylinder("objective", 12, 22, (0, 0, 29), edge=0.6, sides=28, material="black_plastic"),
                   bt.cylinder("ring", 12.2, 2, (0, 0, 40), sides=28, material=ring),
                   bt.cylinder("nose", 10, 9, (0, 0, 51), edge=0.5, sides=28, top_radius=5.5, material="brushed_steel")]
    one = bt.turn(bt.join("objective", pieces), -60 + 60 * place, "y")
    optics.append(bt.move(one, (tx, ty, tz)))
cube_y, cube_z = v["cube slide place"]
wide, deep_c, tall = v["imaging cube size"]
optics.append(bt.box("slide rail", (150, 8, 5), (36, cube_y + 12, cube_z - 12), material="dark_metal"))
body += bt.shade(optics, 0.6)

slide = [bt.plate("slide", (134, deep_c + 10, 5), (26, cube_y - 5, cube_z - 5), corner=5, edge=0.8, material=CARRIER)]
bt.cut(slide[0], bt.plate("grip", (6, 22, 20), (29, cube_y + 4, cube_z - 12), corner=3, edge=0), inside=CARRIER)
for i, colour in enumerate(("lamp_off", "lamp_blue", "lamp_green", "lamp_red")):
    x = 38.5 + i * (wide + 1.6)
    lens = bt.paint(f"lens_{i}", {0: (0.02, 0.02, 0.02), 1: (0.05, 0.03, 0.45), 2: (0.02, 0.32, 0.30), 3: (0.45, 0.06, 0.02)}[i], roughness=0.15)
    y_, top_z, split = cube_y, cube_z + tall, cube_z + 0.45 * tall
    slide += [bt.box("LED cube", (wide, deep_c, split - cube_z - 4.6), (x, y_, cube_z + 4), 0.8, 1, material=CARRIER),
              bt.box("filter cube", (wide, deep_c, top_z - split), (x, y_, split), 0.8, 1, material=CARRIER),
              bt.box("cube foot", (wide - 1, deep_c - 1, 4.2), (x + 0.5, y_ + 0.5, cube_z), material="aluminium"),
              bt.box("joint", (wide - 1.2, deep_c - 1.2, 1), (x + 0.6, y_ + 0.6, split - 0.8), material=GAP),
              bt.panel("label", wide - 6, 15, (x + wide / 2, y_, cube_z + 15), "-y", thick=0.4, corner=1.5, material="light_grey"),
              bt.panel("top label", wide - 6, 15, (x + wide / 2, y_ + 14, top_z), "z", thick=0.4, corner=1.5, material="light_grey"),
              bt.panel("number plate", wide - 1, 4, (x + wide / 2, y_ - 2.4, cube_z), "z", thick=0.4, corner=0.5, material="print_white"),
              bt.text(str(i + 1), 2.8, (x + wide / 2, y_ - 2.4, cube_z + 0.45), "z"),
              *(bt.screw((x + wide / 2 + s * (wide / 2 - 3.4), y_, top_z - 5), "-y", 2, 1.2) for s in (-1, 1)),
              bt.tube("window rim", 9, 7.6, 1.4, (x + wide / 2, y_ - 1, split + 14), "y", sides=28, material=CARRIER),
              bt.cylinder("window", 7.6, 1, (x + wide / 2, y_ - 0.5, split + 14), "y", sides=28, material=lens)]

# ---------------------------------------------------------------------------------------------------- back
f_0, f_1, bz_0, bz_1 = v["back frame"]
p0, p1, pz0, pz1 = v["back plate"]
plate_y = lambda z: 478 + (z - pz0) * 14 / (pz1 - pz0)          # the plate leans with the housing
deep_frame = bt.plate("back frame", (f_1 - f_0, 120, bz_1 - bz_0), (f_0, 440, bz_0), corner=20, edge=0, axis="y", segments=8, material=SHADOW)
bt.common(deep_frame, bt.extrude("leaning", [(plate_y(0) - 5, 0), (600, 0), (600, 500), (plate_y(500) - 5, 500)], 400, (0, 0, 0), "x", material=SOFT))
bt.cut(shell, deep_frame)
back = bt.plate("back plate", (p1 - p0, 3, pz1 - pz0), (p0, plate_y(pz0) - 2, pz0), corner=9, edge=0.6, axis="y", material=METAL)
fx, fz, fr = v["fan"]
slots = []
for i in range(-7, 8):
    half = (fr * fr - (i * 6) ** 2) ** 0.5 if abs(i * 6) < fr else 8
    slots.append(bt.box("slot", (2.8, 20, 2 * half), (fx + i * 6 - 1.4, plate_y(pz0) - 10, fz - half)))
q0, q1, qz0, qz1 = v["back slots"]
count = 25
for i in range(count):
    low = qz0 + (14 if min(i, count - 1 - i) < 3 else 0)
    slots.append(bt.box("slot", (3, 20, qz1 - low), (q0 + i * (q1 - q0 - 3) / (count - 1), plate_y(pz0) - 10, low)))
bt.cut(back, bt.join("slots", slots), inside="dark_inside")
on_back = [back, bt.box("behind the slots", (p1 - p0 - 8, 0.6, pz1 - pz0 - 8), (p0 + 4, plate_y(pz0) - 2.8, pz0 + 4), material="dark_inside")]
y = plate_y(pz0) + 1
on_back.append(bt.panel("warnings", 100, 32, (201, y, 239), "y", thick=0.4, corner=3, material="print_white"))
for i in range(3):
    outer = bt.extrude("warning", [(-8, -6), (8, -6), (0, 8)], 0.4, (0, 0, 0), "z", material="print_black")
    bt.cut(outer, bt.extrude("hole", [(-5.6, -4.6), (5.6, -4.6), (0, 5.4)], 4, (0, 0, -2), "z"))
    on_back += [bt.on_surface(outer, (237 - i * 21, y + 0.4, 238), "y"),
                bt.panel("dot", 2, 5, (237 - i * 21, y + 0.4, 237), "y", thick=0.35, corner=1, material="print_black")]
on_back.append(bt.panel("small label", 24, 14, (136, y, 247), "y", thick=0.4, corner=1, material="light_grey"))
for x, z in ((235, 369), (160, 369), (235, 353), (160, 353), (236, 265), (160, 265), (276, 265), (118, 265), (273, 134), (120, 134)):
    on_back.append(bt.screw((x, y, z), "y", 3.4, 1.8, material="dark_metal"))
for x, z in v["back bumpers"]:
    long = v["back bumper length"][0 if z > 200 else 1]
    on_back += [bt.cylinder("bumper base", 13, 4, (x, y - 1, z), "y", 1, 28, material="rubber"),
                bt.cylinder("bumper", 9.5, long, (x, y, z), "y", 2.5, 28, top_radius=7.5, material="rubber")]
e0, e1, ez0, ez1 = v["gas box"]
on_back.append(bt.panel("cover without gas", e1 - e0, ez1 - ez0, ((e0 + e1) / 2, y, (ez0 + ez1) / 2), "y", thick=1.2, corner=3, material="dark_grey"))
e0, e1, ez0, ez1 = v["camera port box"]
port = ((e0 + e1) / 2, (ez0 + ez1) / 2)
on_back += [bt.panel("camera box", e1 - e0, ez1 - ez0, (port[0], y, port[1]), "y", thick=1.2, corner=3, material="black_plastic"),
            bt.box("USB3 rim", (13, 3, 15), (port[0] + 1, y, port[1] - 14), 0.6, 1, material="brushed_steel"),
            bt.box("USB3", (10, 0.6, 11.6), (port[0] + 2.5, y + 2.7, port[1] - 12.3), material="dark_inside"),
            *(bt.box("small slot", (3, 0.5, 12), (port[0] - 22 + 7 * i, y + 1, port[1] + 14), material="dark_inside") for i in range(7))]
lean = -2.45
body += [bt.turn(piece, lean, "x", (0, plate_y(pz0), pz0)) for piece in on_back]

k0, k1, kz0, kz1 = v["connector column"]
bt.cut(shell, bt.plate("column", (k1 - k0, 120, kz1 - kz0), (k0, 486, kz0), corner=9, edge=2, axis="y"), inside=SHADOW)
body.append(bt.box("connector plate", (k1 - k0 - 12, 3, kz1 - kz0 - 12), (k0 + 6, 484, kz0 + 6), 1, 1, material=METAL))
ports = v["connectors"]
for name in ("dispenser port", "joystick port"):
    x, z = ports[name]
    body += [bt.panel("D plate", 12.5, 46, (x, 487, z), "y", thick=1, corner=4, material="brushed_steel"),
             bt.panel("D shell", 9, 36, (x, 488, z), "y", thick=5, corner=4, material="brushed_steel"),
             bt.panel("D pins", 6.5, 32, (x, 493, z), "y", thick=0.3, corner=3, material="dark_inside"),
             bt.screw((x, 488, z + 21), "y", 2.4, 4), bt.screw((x, 488, z - 21), "y", 2.4, 4)]
x, z = ports["USB port"]
body += [bt.panel("USB", 12, 11, (x, 487, z), "y", thick=3, corner=1, material="brushed_steel"),
         bt.panel("USB hole", 8.4, 7.8, (x, 490, z), "y", thick=0.3, corner=1, material="dark_inside")]
x, z = ports["power inlet"]
body += [bt.tube("power", 12, 9, 9, (x, 486, z), "y", 0.8, 32, material="black_plastic"), bt.cylinder("power hole", 9, 3, (x, 486, z), "y", sides=24, material="dark_inside"),
         *(bt.cylinder("pin", 1.2, 5, (x + dx, 487, z + dz), "y", sides=10, material="brass") for dx, dz in ((-3.5, 2), (3.5, 2), (0, -4)))]
body.insert(0, shell)

# ---------------------------------------------------------------------------------------------------- plate carrier, drawn inside
way = motion["carrier"]["to"]
mid, cy = v["carrier middle"], v["plate middle when out"] + way             # middle of the plate
half, top, bar, seat_z = v["carrier width"] / 2, v["carrier top"], v["carrier bar height"], v["plate seat"]
front = cy - v["carrier front from plate middle"]
wall, rear = cy + v["wall behind the plate"], cy + 119
arm0, arm1 = v["rail arm"]
rise, risen = (cy + a for a in v["raised rails from plate middle"])
rail = v["raised rails"]
pocket_x, pocket_y = v["pocket"]
tray = bt.box("tray", (2 * half, rear - front, bar), (mid - half, front, top - bar), 1.0, 2, material=CARRIER)
bt.cut(tray, bt.box("pocket", (pocket_x, pocket_y, 10), (mid - pocket_x / 2, cy - pocket_y / 2, seat_z)), inside=CARRIER)
gap0, gap1 = v["carrier window"]                                            # free beside the plate
hold, block, shoulder, end = v["carrier corner blocks"]                     # the four corners that carry it
c = 4                                                                       # slanted corners
light = [(mid - hold + c, front + 9), (mid + hold - c, front + 9), (mid + hold, front + 9 + c), (mid + hold, cy + block), (gap1, cy + block + c),
         (gap1, cy + shoulder - c), (mid + hold, cy + shoulder), (mid + hold, cy + end - c), (mid + hold - c, cy + end), (mid - hold + c, cy + end),
         (mid - hold, cy + end - c), (mid - hold, cy + shoulder), (gap0, cy + shoulder - c), (gap0, cy + block + c), (mid - hold, cy + block),
         (mid - hold, front + 9 + c)]
bt.cut(tray, bt.extrude("light way", light, 20, (0, 0, top - 14)), inside=CARRIER)
ax, ay, ar = v["carrier aperture"]
bt.cut(tray, bt.cylinder("aperture", ar, 20, (mid + ax, cy + ay, top - 14), sides=32), inside=CARRIER)
bt.soften(tray, 0.5, 1, 50)
carrier = [tray, bt.cylinder("glass", ar, 1.5, (mid + ax, cy + ay, top - 2.6), sides=32, material=GLASS)]
for x0_, x1_ in ((rail[0], rail[1]), (rail[2], rail[3])):
    arm = bt.extrude("arm", [(rise - 1, arm0), (rise - 1, top - 1), (rise, top), (risen, arm1), (rear, arm1), (rear, arm0)], x1_ - x0_, (x0_, 0, 0), "x",
                     material=CARRIER)
    carrier.append(bt.soften(arm, 0.5, 1, 40))
cross = bt.box("cross", (rail[2] - rail[1] - 0.2, rear - wall, arm1 - arm0 - 1.4), (rail[1] + 0.1, wall, arm0), 0.8, 1, material=CARRIER)
bt.cut(cross, bt.plate("trough pocket", (46, 18, 30), (mid - 27, wall + 22, arm0 + 6), corner=5, edge=0), inside=ROOM)
carrier += [cross, bt.screw((mid + 32, cy + 76, arm1 - 1.4), "z", 5, 2.4, up="y")]
carrier += [bt.screw((mid + s * (half - 5), front, top - bar / 2), "-y", 1.7, 0.5) for s in (-1, 1)]

# ---------------------------------------------------------------------------------------------------- flap, drawn closed
length, lean = v["flap length"], v["flap lean when closed"]
outer = hinge_y - 8
side_gap = (f1 - f0 - v["flap width"]) / 2
bar0, bar1 = v["flap bar"]
lid = bt.box("lid", (f1 - f0 - 2 * side_gap, 6, length), (f0 + side_gap, outer, hinge_z - 1.5), 1.4, 2, material=WHITE)
bt.cut(lid, bt.box("hollow", (f1 - f0 - 2 * side_gap - 5.2, 10, length - 8), (f0 + side_gap + 2.6, outer + 2.6, hinge_z + 2)), inside=WHITE)
turned, r_roller = motion["flap"]["to"], v["flap roller radius"]
upright = [lid, bt.box("black bar", (112, 1.4, bar1 - bar0), (o0 + 4, outer + 2.5, hinge_z + bar0), 0.3, 1, material="black_plastic")]
upright += [bt.screw((x, outer + 3.8, hinge_z + bar0 + 9), "y", 2.8, 1.2) for x in (195.5, 204, 269)]
upright += [bt.box("rib", (f1 - f0 - 2 * side_gap - 8, 1.6, 2.2), (f0 + side_gap + 4, outer + 2.4, hinge_z + a), 0.4, 1, material=WHITE) for a in (22, 31, 38)]
upright.append(bt.box("axle holder", (3.6, 16.5, 26), (187.3, outer + 3.5, hinge_z + 39.5), 1.5, 2, material="black_plastic"))
flap = [bt.turn(piece, lean, "x", (0, hinge_y, hinge_z)) for piece in upright]
axles = []
for y, z in v["flap rollers"]:
    axles += [bt.cylinder("roller", r_roller, 7, (180, y, z), "x", 1.2, 32, material="rubber"),
              bt.cylinder("roller hub", 3.6, 1, (179.4, y, z), "x", 0.3, 20, material="brushed_steel"),
              bt.cylinder("roller screw", 1.6, 0.3, (179.2, y, z), "x", sides=6, material="dark_inside")]
flap += [bt.turn(piece, -turned, "x", motion["flap"]["pivot"]) for piece in axles]

# ---------------------------------------------------------------------------------------------------- files
made, boxes = {}, {}
for name, pieces in (("body", body), ("carrier", carrier), ("flap", flap), ("top_door", top_door), ("side_door", side_door), ("cube_slide", slide)):
    low_corner, high_corner = bt.bounds(*pieces)
    corner = (0, 0, 0) if name == "body" else tuple(round(c, 2) for c in low_corner)
    boxes[name] = (corner, [round(b - a, 2) for a, b in zip(low_corner, high_corner)])
    made[name] = bt.export(name, pieces, HERE / f"{name}.glb", origin=corner)
    print("PART", name, "box", [round(c, 1) for c in low_corner], [round(c, 1) for c in high_corner], "triangles", bt.triangles(made[name]))
lamps = {}
for colour in ("green", "blue", "red"):
    shine = bt.cylinder("shine", 1.8, 0.8, (bx, face + 0.6, bz), "y", 0.2, 20, material=f"lamp_{colour}")
    low_corner, high_corner = bt.bounds(shine)
    boxes["eject_lamp"] = (tuple(round(c, 2) for c in low_corner), [round(b - a, 2) for a, b in zip(low_corner, high_corner)])
    lamps[colour] = bt.export(f"lamp_{colour}", [shine], HERE / f"lamp_{colour}.glb", origin=boxes["eject_lamp"][0])

# Place and box of the parts follow from the shapes, so this script writes them into spec.json itself.
text = json.loads((HERE / "spec.json").read_text(encoding="utf-8"))
for part in text["parts"]:
    part["at"], part["size"] = list(boxes[part["name"]][0]), boxes[part["name"]][1]
(HERE / "spec.json").write_text(json.dumps(text, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
bt.measure(HERE)


def flap_angle(mm):
    """How far the carrier has pushed the flap open."""
    return between(v["flap angle by carrier way"], mm)


def posed(carrier=0.0, top=0.0, side=0.0, cubes=0.0, lamp="blue"):
    """The machine with its parts at these values, for a picture or a check. The flap follows the carrier."""
    things = {"body": made["body"]}
    for name, value in (("carrier", carrier), ("flap", flap_angle(carrier)), ("top_door", top), ("side_door", side), ("cube_slide", cubes)):
        m, one = motion[name], bt.copy(made[name])
        if m["kind"] == "slide":
            things[name] = bt.move(one, [value * a for a in bt.AXES[m["axis"]]])
        else:
            things[name] = bt.turn(one, value, m["axis"], m["pivot"])
    things["lamp"] = bt.copy(lamps[lamp])
    return things


if "--check" in bt.arguments():
    def look(what, value, pairs, **pose):
        things = posed(**pose)
        hits = {f"{a}-{b}": bt.overlaps(things[a], things[b]) for a, b in pairs}
        print("CHECK", what, value, "clear" if not any(hits.values()) else hits)
        bt.delete(*(t for n, t in things.items() if n != "body"))
    for mm in range(0, 173, 2):
        look("carrier", mm, (("carrier", "body"), ("flap", "body"), ("carrier", "flap")), carrier=mm)
    for angle in range(0, 91, 5):
        look("top door", angle, (("top_door", "body"),), top=angle)
    for angle in (0, 3, 6, 10, 20, 30, 40, 50, 60, 70, 86):
        look("side door", angle, (("side_door", "body"), ("side_door", "cube_slide")), side=angle)
    for mm in range(0, 127, 14):
        look("cube slide", mm, (("cube_slide", "body"), ("cube_slide", "side_door")), side=86, cubes=mm)
if "--render" in bt.arguments():
    for file, view, pose in (("closed", (-28, 20), {}), ("plate_out", (-32, 24), {"carrier": way}), ("doors_open", (-48, 24), {"carrier": way, "top": 90, "side": 86, "cubes": 126}),
                             ("back", (155, 18), {}), ("flap_half_way", (-40, 12), {"carrier": 40})):
        things = posed(**pose)
        bt.render(HERE / "preview" / f"{file}.png", view, list(things.values()))
        bt.delete(*(t for n, t in things.items() if n != "body"))
