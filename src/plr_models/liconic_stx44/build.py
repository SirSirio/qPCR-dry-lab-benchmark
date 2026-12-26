"""Builds the GLB files of the Liconic STX44-DF from spec.json. Start it with Blender, see ../common/README.md.

Front = y 0, the side of the people's door. The robot side is the back. The handler inside is drawn as it stands when it
faces the gate. Its shapes are given in its own directions: `ahead` of the turning axis, `left` of the way it looks, and
`h` above the upper side of the shovel.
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
motion = {m["part"]: m for m in spec["motions"]}
FEET, WIDE = v["foot height"], v["width"]
TOP, SPLIT = FEET + v["height without feet"], v["top of the base"]
DOOR_Y, HOUSE_Y, BASE_Y = v["handle in front of the door"], v["front of the housing"], v["front of the base"]
END = v["depth with door handle"]                           # back of the base
BACK = END - v["plate centre behind the upper body"]        # back of the housing
COVER_Y = BACK + v["gate cover depth"]
AXIS_X, AXIS_Y = motion["turntable"]["pivot"][:2]
SHOVEL_Z = motion["lift"]["drawn_at"]
RADIUS, STROKE = v["plate path radius"], v["shovel stroke"]
PLATE_IN = RADIUS - STROKE                                  # middle of a plate on the drawn-in shovel, ahead of the axis
LOW, PITCH, LEVELS = v["lowest level"], v["level pitch"], v["levels"]

bt.start()
WHITE = bt.paint("housing_white", (0.80, 0.793, 0.749), roughness=0.42)       # RAL 9016, a little darker as all whites here
STRIPE = bt.paint("stripe_grey", (0.36, 0.37, 0.38), roughness=0.5)
HANDLE = bt.paint("handle_grey", (0.30, 0.31, 0.32), roughness=0.5)
BLUE = bt.paint("strip_blue", (0.38, 0.62, 0.72), roughness=0.5)
PLINTH = bt.paint("plinth_grey", (0.19, 0.195, 0.20), roughness=0.55)
FRAME = bt.paint("front_frame", (0.62, 0.61, 0.57), roughness=0.5)
BEHIND = bt.paint("housing_white_back", (0.56, 0.555, 0.524), roughness=0.5, shine=0.4)      # the viewer lights the back and the top far more than the front
STEEL = bt.paint("chamber_steel", (0.075, 0.078, 0.080), metallic=0.15, roughness=0.6, shine=0.2)     # steel, but the chamber is dark
GATE = bt.paint("gate_steel", (0.30, 0.305, 0.31), metallic=0.2, roughness=0.5, shine=0.5)
STATION = bt.paint("station_aluminium", (0.40, 0.405, 0.41), metallic=0.2, roughness=0.5, shine=0.5)
PAPER = bt.paint("type_plate", (0.33, 0.34, 0.36), roughness=0.7, shine=0.3)
SHEET = bt.paint("stacker_steel", (0.55, 0.56, 0.57), metallic=0.8, roughness=0.32)
ALU = bt.paint("anodised", (0.58, 0.59, 0.60), metallic=0.45, roughness=0.45)
LIT = bt.paint("digit_red", (0.80, 0.02, 0.03), roughness=0.4, glow=0.9)
UNLIT = bt.paint("digit_dark", (0.045, 0.006, 0.008), roughness=0.4)
EDGE = bt.paint("glass_edge", (0.05, 0.36, 0.27), roughness=0.2)
BELT = bt.paint("belt_wheel", (0.42, 0.33, 0.23), metallic=0.3, roughness=0.6)
GREEN = bt.paint("switch_green", (0.02, 0.42, 0.07), roughness=0.35, glow=0.4)
RED = bt.paint("switch_red", (0.62, 0.03, 0.025), roughness=0.35)
LABEL = bt.paint("label_yellow", (0.80, 0.62, 0.03), roughness=0.6)
SIGN = bt.paint("sign_yellow", (0.80, 0.43, 0.01), roughness=0.6)
DOORGLASS = bt.paint("door_glass", (0.16, 0.23, 0.21), roughness=0.10, opacity=0.14)
LINING = bt.paint("door_lining", (0.23, 0.235, 0.24), metallic=0.2, roughness=0.5, shine=0.4)      # the steel sheet inside the door


def block(name, x, y, z, material, radius=0.0, **more):
    """A box between two values on each axis."""
    return bt.box(name, (x[1] - x[0], y[1] - y[0], z[1] - z[0]), (x[0], y[0], z[0]), radius, material=material, **more)


def sheet(name, x, y, z, material, corner=2.0, edge=0.0, axis="y", segments=6):
    """A flat piece with round corners between two values on each axis."""
    return bt.plate(name, (x[1] - x[0], y[1] - y[0], z[1] - z[0]), (x[0], y[0], z[0]), corner, edge, axis, segments, material)


def screw(at, normal="-y", radius=3.0, head=1.6):
    """A socket screw with few faces: there are 49 of them, and nobody comes closer than half a metre."""
    rim = bt.cylinder("screw", radius, head + 0.2, (0, 0, -0.2), sides=10, material="brushed_steel")
    socket = bt.extrude("socket", [(radius * 0.5 * math.cos(math.radians(a)), radius * 0.5 * math.sin(math.radians(a))) for a in range(0, 360, 60)], 0.15, (0, 0, head),
                        material="dark_inside")
    return bt.on_surface(bt.join("screw", [rim, socket]), at, normal)


def seven_segments(number, left, wide, middle, tall, material, y):
    """One digit of the display, as seven bars, leaning a little like the real ones."""
    on = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc",
          "8": "abcdefg", "9": "abcdfg", "-": "g"}[number]
    t, half = 2.6, tall / 2
    bars = {"a": (0, half - t / 2, 1), "g": (0, 0, 1), "d": (0, -half + t / 2, 1), "f": (-1, half / 2, 0), "b": (1, half / 2, 0),
            "e": (-1, -half / 2, 0), "c": (1, -half / 2, 0)}
    made = []
    for key, (side, up, level) in bars.items():
        w, h = (wide - 2 * t, t) if level else (t, half - t * 0.75)
        x = left + wide / 2 + side * (wide - t) / 2 + up * 0.12
        lit = key in on and material != UNLIT
        made.append(bt.panel("bar", w, h, (x, y, middle + up), thick=0.5, corner=0.6, edge=0, material=material) if lit
                    else bt.box("bar", (w, 0.3, h), (x - w / 2, y - 0.25, middle + up - h / 2), material=UNLIT))
    return made


# ---------------------------------------------------------------------------------------------------- body: housing
body = []
x0, x1, y0, y1, z0, z1 = v["chamber"]
open_x, open_z = v["opening"][:2], v["opening"][2:]
win_x, win_z = v["window"][:2], v["window"][2:]

house = block("house", (0, WIDE), (HOUSE_Y, BACK), (SPLIT, TOP), WHITE)
bt.cut(house, block("chamber", (x0, x1), (y0, y1), (z0, z1), STEEL), inside=STEEL)
floor_y = HOUSE_Y + v["recess of the front frame"]         # the glass door lies in this recess
bt.cut(house, sheet("recess", (14, 471), (HOUSE_Y - 10, floor_y), (SPLIT + 22, TOP - 16), FRAME, 6), inside=FRAME)
bt.cut(house, sheet("opening", open_x, (HOUSE_Y - 10, y0 + 5), open_z, STEEL, v["opening corner radius"], segments=8), inside=STEEL)
# The way through the back wall is a little wider than the window: the corner of a turning plate needs it.
bt.cut(house, sheet("way out", (win_x[0] - 6, win_x[1] + 6), (y1 - 5, BACK + 10), (win_z[0] - 6, win_z[1] + 6), STEEL,
                    v["window corner radius"] + 6), inside=STEEL)
for x, normal in ((0, "-x"), (WIDE, "x")):                  # the front frame is a piece of its own
    bt.seam(house, (x, HOUSE_Y + v["front frame depth"], SPLIT - 5), (x, HOUSE_Y + v["front frame depth"], TOP + 5), normal, 1.2, 1.2)
bt.seam(house, (-5, HOUSE_Y + v["front frame depth"], TOP), (WIDE + 5, HOUSE_Y + v["front frame depth"], TOP), "z", 1.2, 1.2)
body.append(bt.soften(house, 1.2, 2, 60))
seal = sheet("inner seal", (open_x[0] - 7, open_x[1] + 6), (floor_y - 2.6, floor_y + 0.2), (open_z[0] - 7, open_z[1] + 7), "light_grey",
             v["opening corner radius"] + 7, 0.8, segments=8)
bt.cut(seal, sheet("hole", (open_x[0] + 1, open_x[1] - 1), (HOUSE_Y - 9, HOUSE_Y + 30), (open_z[0] + 1, open_z[1] - 1), "light_grey",
                   v["opening corner radius"], segments=8), inside="light_grey")
body.append(seal)
for z in (v["glass"][2] + 128, v["glass"][3] - 128):        # the standing halves of the hinges of the glass door
    body.append(block("hinge", (450, 468), (floor_y - 5, floor_y + 0.2), (z - 24, z + 24), "brushed_steel", 0.6))
for x, y in v["top screws"]:
    body.append(screw((x, y, TOP), "z", 4.5, 0.6))

# the flat cover behind which the gate slides
cx0, cx1, cz0, cz1 = v["gate cover"]
cover = block("gate cover", (cx0, cx1), (BACK - 0.5, COVER_Y), (cz0, cz1), WHITE, 1.5)
bt.cut(cover, block("room for the gate", (cx0 + 4, cx1 - 4), (BACK - 20, COVER_Y - 4), (cz0 + 4, cz1 - 4), "dark_grey"), inside="dark_grey")
bt.cut(cover, sheet("window", win_x, (COVER_Y - 15, COVER_Y + 10), win_z, WHITE, v["window corner radius"], segments=8), inside=WHITE)
body.append(cover)
gap = block("shadow gap", (cx0 - 3, cx1 + 3), (BACK - 0.5, BACK + 1.5), (cz0 - 3, cz1 + 3), "dark_grey")
bt.cut(gap, block("hole", (cx0 + 3, cx1 - 3), (BACK - 20, BACK + 20), (cz0 + 3, cz1 - 3), "dark_grey"), inside="dark_grey")
body.append(gap)
for a in (win_x[0] - 26, win_x[1] + 14):                    # the black guides in which the gate slides
    body.append(block("gate guide", (a, a + 12), (BACK + 4, COVER_Y - 5), (cz0 + 25, cz1 - 14), "black_plastic"))
rim = sheet("window rim", (win_x[0] - 2.5, win_x[1] + 2.5), (COVER_Y - 0.5, COVER_Y + 1.2), (win_z[0] - 2.5, win_z[1] + 2.5), "dark_grey",
            v["window corner radius"] + 2.5, 0.4, segments=8)
bt.cut(rim, sheet("hole", (win_x[0] + 0.5, win_x[1] - 0.5), (COVER_Y - 9, COVER_Y + 9), (win_z[0] + 0.5, win_z[1] - 0.5), "dark_grey",
                  v["window corner radius"], segments=8), inside="dark_grey")
body.append(rim)
for x, z in v["warning signs"]:
    for size, thick, colour in ((34, 0.4, "print_black"), (28, 0.6, SIGN)):
        outline = [(-size / 2, -size * 0.29), (size / 2, -size * 0.29), (0, size * 0.58)]
        body.append(bt.on_surface(bt.extrude("sign", outline, thick, material=colour), (x, COVER_Y, z - 3), "y"))
    body.append(bt.text("!", 12, (x, COVER_Y + 0.6, z), "y", bold=1.2))
for x, z in v["gate cover screws"]:
    body.append(screw((x, COVER_Y, z), "y", 3.6, 1.8))
for x, z in v["back screws"]:
    body.append(screw((x, BACK, z), "y", 4.0, 2.0))

# ---------------------------------------------------------------------------------------------------- body: base
foot_top = v["top of the plinth"]
base = block("base", (0, WIDE), (BASE_Y, END), (foot_top, SPLIT), WHITE, 2.5)
bx0, bx1, bz0, bz1 = v["back plate of the base"]
bt.seam_frame(base, bx1 - bx0, bz1 - bz0, ((bx0 + bx1) / 2, END, (bz0 + bz1) / 2), "y", gap=0.9, depth=1.2)
vx0, vx1, vz0, vz1 = v["back vent"]
count, slot = v["back vent slots"], (vz1 - vz0 - 5) / 2
step = (vx1 - vx0 - 4.5) / (count - 1)
bt.cut(base, bt.join("back vents", [sheet("slot", (vx0 + i * step, vx0 + i * step + 4.5), (END - 6, END + 6), (z, z + slot), "dark_inside", 2.2, segments=2)
                                    for i in range(count) for z in (vz0, vz1 - slot)]), inside="dark_inside")
body.append(base)
for y, z in v["side screws of the base"]:
    body += [screw((0, y, z), "-x", 4.0, 0.6), screw((WIDE, y, z), "x", 4.0, 0.6)]
ix0, ix1, iz0, iz1 = v["mains inlet"]                       # mains socket with switch and fuse, an upright block
inlet = [(-17, iz0 - iz1 + 85 - 8 - 42.5), (-17, 34), (-9, 42.5), (9, 42.5), (17, 34), (17, -34), (9, -42.5), (-9, -42.5), (-17, -34)][1:]
body.append(bt.on_surface(bt.extrude("mains", inlet, 3, edge=0.6, material="black_plastic"), ((ix0 + ix1) / 2, END - 0.5, (iz0 + iz1) / 2), "y"))
body.append(bt.panel("socket", 22, 17, ((ix0 + ix1) / 2, END + 2.5, iz0 + 24), "y", thick=0.4, corner=3, material="dark_inside"))
body.append(bt.panel("switch", 15, 21, ((ix0 + ix1) / 2, END + 2.5, iz1 - 25), "y", thick=2.2, corner=1.5, edge=0.6, material="dark_grey"))
for x, z in v["data connectors"]:
    shell = [(-16, 5.5), (16, 5.5), (13.5, -5.5), (-13.5, -5.5)]
    body.append(bt.on_surface(bt.extrude("shell", [(a * 0.62, c * 0.9) for a, c in shell], 5, edge=0.4, material="brushed_steel"), (x, END - 0.5, z), "y"))
    body.append(bt.on_surface(bt.extrude("pins", [(a * 0.52, c * 0.7) for a, c in shell], 0.4, material="black_plastic"), (x, END + 4.5, z), "y"))
    for side in (-13, 13):
        body.append(bt.cylinder("bolt", 2.4, 4, (x + side, END - 0.5, z), "y", sides=6, material="brushed_steel"))
for x, z in v["round connectors"]:
    body.append(bt.tube("ring", 8, 5.5, 4, (x, END - 0.5, z), "y", 0.5, 24, material="dark_grey"))
    body.append(bt.cylinder("core", 5.6, 2, (x, END - 0.5, z), "y", sides=20, material="black_plastic"))
x, z = v["gas nipple"]
body += [bt.cylinder("nut", 7, 5, (x, END - 0.5, z), "y", 0.6, 6, material="brass"), bt.cylinder("nipple", 3.5, 16, (x, END, z), "y", 0.8, 16, material="brass")]
x, z = v["cable hole"]
body += [bt.tube("grommet", 14, 11, 2.4, (x, END - 0.5, z), "y", 0.6, 32, material="rubber"), bt.cylinder("hole", 11.2, 0.8, (x, END - 0.5, z), "y", sides=32, material="dark_inside")]
lx0, lx1, lz0, lz1 = v["yellow label behind"]
body.append(bt.panel("label", lx1 - lx0, lz1 - lz0, ((lx0 + lx1) / 2, END, (lz0 + lz1) / 2), "y", thick=0.3, sink=0.1, corner=1, edge=0, material=LABEL))
body.append(bt.text("230 V AC", 5, ((lx0 + lx1) / 2, END + 0.3, (lz0 + lz1) / 2), "y"))
for i, (lx0, lx1, lz0, lz1) in enumerate(v["type plates"]):
    body.append(bt.panel("type plate", lx1 - lx0, lz1 - lz0, ((lx0 + lx1) / 2, END, (lz0 + lz1) / 2), "y", thick=0.3, sink=0.1, corner=1, edge=0, material=PAPER))
    if i == 0:
        for words, up in (("LiCONiC AG", 48), ("STX44-DF", 38), ("-20 .. 0 C", 28), ("RS-232", 18)):
            body.append(bt.text(words, 4.2, (lx1 - 4, END + 0.3, lz0 + up), "y", align="left", detail=1))

# plinth: grey sheet in front and at the sides, open behind, where two legs are seen
side = v["plinth set back at the sides"]
plinth = block("plinth", (side, WIDE - side), (BASE_Y + 3, END - 3), (FEET, foot_top + 1), PLINTH, 1.0)
bt.cut(plinth, block("hollow", (side + 58, WIDE - side - 58), (BASE_Y + 30, END + 20), (FEET - 10, foot_top - 2), "dark_grey"), inside="dark_grey")
body.append(plinth)
for x in (34, WIDE - 34):
    body.append(screw((x, BASE_Y + 3, 62), "-y", 3.2, 1.4))
for x in v["foot places x"]:
    for y in v["foot places y"]:
        r = v["foot radius"]
        body.append(bt.revolve("foot", [(0, 0), (r - 2, 0), (r, 2), (r - 1, 5), (r * 0.42, 14), (0, 14)], (x, y, 0), sides=28, material="rubber"))
        body.append(bt.cylinder("spindle", 5, FEET - 12, (x, y, 13), sides=16, material="brushed_steel"))


def front_outline(back):
    """Seen from above: flat front, a large round corner on the right (hinge side), a small one on the left."""
    points = [(0, back), (0, DOOR_Y + 5), (1.5, DOOR_Y + 1.5), (5, DOOR_Y)]
    r = 18
    points += [(WIDE - r + r * math.sin(math.radians(a)), DOOR_Y + r - r * math.cos(math.radians(a))) for a in range(0, 91, 15)]
    return points + [(WIDE, back)]


front = bt.extrude("front panel", front_outline(BASE_Y - 0.8), SPLIT - foot_top, (0, 0, foot_top), "z", 1.2, WHITE)
left, right, low, high = v["vent field"]
rows, tall, narrow = v["vent rows"], v["vent slot height"], v["vent slot width"]
pitch_x, pitch_z = (right - left - narrow) / (v["vent slots in a row"] - 1), (high - low - tall) / (rows - 1)
slots = [sheet("slot", (left + i * pitch_x, left + i * pitch_x + narrow), (DOOR_Y - 5, DOOR_Y + 9), (low + r * pitch_z, low + r * pitch_z + tall), "dark_inside",
               narrow / 2 - 0.05, segments=2) for r in range(rows)
         for i in range(v["vent slots in the two low rows"] if r < 2 else v["vent slots in a row"])]
bt.cut(front, bt.join("slots", slots), inside="dark_inside")
sx0, sx1, sz0, sz1 = v["service port"]
bt.cut(front, sheet("port", (sx0, sx1), (DOOR_Y - 5, DOOR_Y + 8), (sz0, sz1), ALU, 1.5), inside=ALU)
body.append(front)
middle = ((sx0 + sx1) / 2, DOOR_Y + 8, (sz0 + sz1) / 2)
body.append(bt.on_surface(bt.extrude("port shell", [(-4.6, 9), (4.6, 7.6), (4.6, -7.6), (-4.6, -9)], 4, edge=0.4, material="black_plastic"), middle, "-y"))
for up in (-13, 13):
    body.append(bt.cylinder("bolt", 2.2, 4, (middle[0], middle[1], middle[2] + up), "-y", sides=6, material="brushed_steel"))
g0, g1 = v["grey stripe"]
body.append(bt.panel("stripe", g1 - g0, SPLIT - foot_top - 2.4, ((g0 + g1) / 2, DOOR_Y, (SPLIT + foot_top) / 2), thick=0.5, corner=0.3, edge=0, material=STRIPE))
d0, d1, dz0, dz1 = v["display"]
body.append(bt.panel("display", d1 - d0, dz1 - dz0, ((d0 + d1) / 2, DOOR_Y - 0.5, (dz0 + dz1) / 2), thick=0.8, corner=2, material="screen"))
s0, s1 = v["digits span x"]
place = (s1 - s0) / 3
for row, words in zip(v["digit rows z"], ("-20", None, None, None)):
    if v["temperature on the display"] != -20:
        raise ValueError("the digits on the display are drawn for -20")
    for i in range(3):
        body += seven_segments(words[i] if words else "8", s0 + i * place + 1.5, place - 4.5, row, v["digit height"], LIT if words else UNLIT, DOOR_Y - 1.3)
b0, b1 = v["buttons z"]
for (left, right), colour in zip(v["buttons"], (GREEN, RED, "black_plastic")):
    at = ((left + right) / 2, DOOR_Y - 0.5, (b0 + b1) / 2)
    body.append(bt.panel("switch frame", right - left, b1 - b0, at, thick=1.6, corner=1, material="dark_grey"))
    rocker = bt.panel("rocker", right - left - 4, b1 - b0 - 4.5, (at[0], at[1] - 1.6, at[2]), thick=2.6, corner=0.8, edge=0.5, material=colour)
    body.append(bt.turn(rocker, 7, "x", (at[0], at[1] - 1.6, at[2])))
for x, z in v["front screws"]:
    body.append(screw((x, DOOR_Y, z), "-y", 4.4, 2.4))
lx0, lx1, lz0, lz1 = v["yellow label in front"]
body.append(bt.panel("label", lx1 - lx0, lz1 - lz0, ((lx0 + lx1) / 2, DOOR_Y, (lz0 + lz1) / 2), thick=0.3, corner=1, edge=0, material=LABEL))
body.append(bt.text("For authorised", 3, (lx0 + 18, DOOR_Y - 0.3, lz0 + 10.5), align="left", detail=1))
body.append(bt.text("personnel only", 3, (lx0 + 18, DOOR_Y - 0.3, lz0 + 5), align="left", detail=1))
body.append(bt.on_surface(bt.extrude("mark", [(-5, -4), (5, -4), (0, 5)], 0.3, material="print_black"), (lx0 + 9, DOOR_Y - 0.3, lz0 + 7), "-y"))

# ---------------------------------------------------------------------------------------------------- body: transfer station
seat, tx, ty = v["transfer height"], WIDE - v["plate centre from the right side"], END
inner, pad = v["inner width between the pads"] / 2, v["pad width"]
t_top, t_thick = seat - v["transfer plate below the plate"], v["transfer plate thickness"]
half = 127.76 / 2
table = sheet("transfer plate", (tx - inner - pad, tx + inner + pad), (ty - half - 1, ty + half + 2), (t_top - t_thick, t_top), STATION, 2, 0.5, "z")
bt.cut(table, sheet("sensor slot", (tx + 12, tx + 27), (ty - 8, ty + 12), (t_top - 20, t_top + 20), "dark_grey", 3, axis="z"), inside="dark_grey")
body += [table, block("sensor", (tx + 13, tx + 26), (ty - 6, ty + 6), (t_top - 6, t_top - 0.6), "black_plastic", 0.5)]
lip, guide = seat + v["pads above the plate's underside"], v["outer width of the guides"] / 2
guide_top = seat + v["side guides above the plate's underside"]
for sign in (-1, 1):
    a, b = sorted((tx + sign * inner, tx + sign * (inner + pad)))
    body.append(block("rail", (a, b), (ty - half + 2, ty + half - 0.6), (t_top - 0.2, seat), STATION, 0.5))
    # the end pad keeps the plate from sliding out; two pads on each side guide it. All of them are black.
    body.append(block("end pad", (a, b), (ty + half + 0.2, ty + half + 4.5), (t_top - t_thick - 0.8, lip), "black_plastic", 0.5))
    body.append(screw(((a + b) / 2, ty + half + 4.5, seat - 5), "y", 2.4, 0.8))
    for y in [ty + a for a in v["side guides from the middle of the plate"]]:
        near, far = 43.1, guide                       # 43.1: just outside a plate of 85.48
        outline = [(near - 5.9, t_top - t_thick - 0.8), (far, t_top - t_thick - 0.8), (far, guide_top), (far - 1.2, guide_top), (near, seat - 0.8), (near - 5.9, seat - 0.8)]
        outline = [(tx + sign * p, z) for p, z in outline]
        body.append(bt.extrude("side guide", outline, 11, (0, y - 5.5, 0), "y", 0.4, "black_plastic"))
az0, az1 = v["station arm z"]
post_w, post_d = v["station post"]
post = block("post", (tx - post_w / 2, tx + post_w / 2), (ty - post_d / 2, ty + post_d / 2), (az1, t_top - t_thick), STATION, 1.0)
body += [post, block("arm", (tx - 30, tx + 30), (COVER_Y + 14, v["station arm end y"]), (az0, az1), STATION, 1.2),
         block("bracket", (tx - 30, tx + 30), (COVER_Y - 0.2, COVER_Y + 14.5), (845, 914), STATION, 1.2)]
body.append(sheet("height slot", (tx + 3, tx + 8), (ty + post_d / 2 - 1, ty + post_d / 2 + 0.3), (930, 972), "dark_inside", 2.4))
body.append(screw((tx + 5.5, ty + post_d / 2 + 0.3, 950), "y", 5, 4))
for x in (tx - 18, tx + 18):
    body.append(screw((x, COVER_Y + 14.5, 872), "y", 4.6, 4))
cable = [(tx - 8, ty + 6, t_top - t_thick - 1), (tx - 26, ty + 6, 960), (tx - 24, ty - 20, 912), (tx - 60, COVER_Y + 6, 850), (tx - 160, COVER_Y + 4, 790), (tx - 176, BACK + 5, 620),
         (tx - 180, BACK + 5, SPLIT + 8), (tx - 180, END + 6, SPLIT - 4), (tx - 120, END + 10, 315), (tx + 27, END + 14, 315), (tx + 27, END + 6, 315)]
body.append(bt.pipe("sensor cable", cable, 2.6, 8, 28, "mid_grey"))
body.append(bt.panel("plug", 30, 15, (tx + 27, END + 5, 315), "y", thick=16, corner=2, edge=0.8, material="light_grey"))

# ---------------------------------------------------------------------------------------------------- body: inside
inside_from = len(body)
px0, px1, py0, pz0, pz1 = v["stacker plate"]
outline = [(px0, py0 + 9), (px0 + 9, py0), (px1 - 9, py0), (px1, py0 + 9), (px1, 226), (AXIS_X + 102, 292), (AXIS_X + 46, 264), (AXIS_X - 46, 264), (AXIS_X - 102, 292), (px0, 226)]
floor = bt.extrude("stacker plate", outline, pz1 - pz0, (0, 0, pz0), "z", 0.8, ALU)
hole = [(AXIS_X - 32, 236), (AXIS_X + 32, 236), (AXIS_X + 68, 146), (AXIS_X - 68, 146)]
bt.cut(floor, bt.extrude("hole", hole, 60, (0, 0, pz0 - 20)), inside=ALU)
body.append(floor)
for x in (px0 + 18, px1 - 18):
    for y in (py0 + 16, 215):
        body.append(block("post", (x - 6, x + 6), (y - 6, y + 6), (pz0 - 47, pz0), ALU))
    a, b = sorted((x + (60 if x < AXIS_X else -60), 48 if x < AXIS_X else 437))
    body.append(sheet("lower plate", (a, b), (py0 + 4, 262), (pz0 - 55, pz0 - 47), ALU, 8, 0.6, "z"))


def stacker(side, heading):
    """One of the two stackers, drawn looking to the back and then turned to its place. `d` = distance from the turning axis."""
    near, wall_end, back = v["stacker open end from axis"], v["stacker wall end from axis"], v["stacker back from axis"]
    w, tip, top, under = v["stacker inner width"] / 2, v["back strip width"] / 2, v["stacker top"], LOW - v["first level above the stacker's underside"]
    d = lambda distance: AXIS_Y + distance
    x = AXIS_X
    outline = [(-w - 1.5, near), (w + 1.5, near), (w + 1.5, wall_end), (tip, back), (-tip, back), (-w - 1.5, wall_end)]
    outline = [(x + a, d(b)) for a, b in outline]
    pieces = [bt.extrude("stacker base", outline, 9, (0, 0, under), "z", 0.8, ALU)]
    roof = bt.extrude("stacker roof", outline, 1.6, (0, 0, top - 1.6), "z", 0, SHEET)
    bt.cut(roof, sheet("grip", (x - 32, x + 32), (d(140), d(168)), (top - 20, top + 20), SHEET, 13.9, axis="z"), inside=SHEET)
    pieces.append(roof)
    pieces.append(block("back strip", (x - tip, x + tip), (d(back), d(back + 1.6)), (under + 3, top - 2), ALU))
    pieces += [screw((x + s * 9, d(back + 1.6), top - 8), "y", 2.6, 1.2) for s in (-1, 1)]
    for sign in (-1, 1):
        a, b = sorted((x + sign * w, x + sign * (w + 1.5)))
        pieces.append(block("wall", (a, b), (d(near), d(wall_end)), (under + 9, top - 1.6), SHEET))
        for end in (near, wall_end - 1.5):                  # the folded edges of the wall
            c, e = sorted((x + sign * (w + 1.4), x + sign * (w + 7)))
            pieces.append(block("fold", (c, e), (d(end), d(end + 1.5)), (under + 12, top - 4), SHEET))
        out = x + sign * (w + 1.5)
        for level in range(LEVELS):
            z = LOW + PITCH * level
            clip = [(sign * w, z - 3.2), (sign * w, z), (sign * (w - 6), z), (sign * (w - 6), z - 1.2)]
            pieces.append(bt.extrude("clip", [(x + p, q) for p, q in clip], 100, (0, d(near + 5), 0), "y", 0, "black_plastic"))
            for far in (150, 204):
                pieces.append(bt.box("rivet", (0.8, 3.6, 3.6), (out - 0.4, d(far) - 1.8, z - 2.8), material="black_plastic"))
    bright = [p for p in pieces if p.name.startswith(("stacker base", "back strip", "fold"))]       # light also in the films; the folded edges shine
    bt.shade([p for p in pieces if p not in bright], 0.34)
    bt.shade(bright, 0.72)
    return bt.turn(bt.join(f"stacker {side}", pieces), heading - 90, "z", (AXIS_X, AXIS_Y, 0))


LEFT = motion["turntable"]["from"] - motion["turntable"]["to"] + 90        # compass of the handler: 90 = to the gate
first_stacker = len(body)
body += [stacker("left", LEFT), stacker("right", LEFT + 2 * v["stacker angle"])]
for sign in (-1, 1):                                        # black cones that centre the stackers
    for a, b in ((sign * 98, 114), (sign * 135, 114), (sign * 60, 136)):
        body.append(bt.cylinder("pin", 4, 12, (AXIS_X + a, b, pz1), edge=1, sides=12, top_radius=1.5, material="black_plastic"))

kx0, kx1, ky0, ky1 = v["lift column"]
column = block("column", (kx0, kx1), (ky0, ky1), (pz0 - 40, z1 - 8), ALU)
bt.cut(column, block("groove", (kx0 + 9, kx0 + 14), (ky0 - 5, ky0 + 5), (0, 2000), "dark_grey"), block("groove", (kx1 - 14, kx1 - 9), (ky0 - 5, ky0 + 5), (0, 2000), "dark_grey"), inside="dark_grey")
rack = block("rack", (kx0 + 3, kx0 + 15), (298, 310), (pz0 - 40, z1 - 45), ALU, 0.8)
body += [column, block("linear rail", (kx0 + 17, kx1 - 17), (ky0 - 5, ky0 + 1), (pz0 - 30, z1 - 20), "brushed_steel"), rack]
body.append(block("rack holder", (kx0 + 3, kx0 + 15), (300, ky0 + 2), (z1 - 57, z1 - 45), ALU, 0.8))
body.append(sheet("column foot", (kx0 - 8, kx1 + 20), (285, y1 - 1), (pz0 - 52, pz0 - 40), ALU, 6, 0.8, "z"))
body.append(bt.pipe("handler cable", [(kx0 + 8, 380, z1), (kx0 - 6, 340, z1 - 60), (kx0 - 6, 330, z1 - 150), (kx0 - 4, 372, z1 - 110), (kx0 - 4, 384, z1 - 30)], 4, 10, 30, "mid_grey"))

bt.shade(body[inside_from:first_stacker] + body[first_stacker + 2:], 0.4)
# ---------------------------------------------------------------------------------------------------- people's doors
door_low, door_high, lip_y = SPLIT + v["door gap"], TOP, 81 - 0.8
outline = [p for p in front_outline(lip_y)]
door_skin = bt.extrude("door skin", outline, door_high - door_low, (0, 0, door_low), "z", 1.2, WHITE)
bt.cut(door_skin, block("recess", (14, WIDE - 14), (DOOR_Y + 8, 120), (door_low + 20, door_high - 20), LINING), inside=LINING)
door = [door_skin]
magnet = block("magnetic seal", (4, WIDE - 4), (lip_y - 0.2, HOUSE_Y - 1.2), (door_low + 5, door_high - 5), "rubber")
bt.cut(magnet, block("hole", (14, WIDE - 14), (0, 200), (door_low + 17, door_high - 17), "rubber"), inside="rubber")
door.append(magnet)
grip = v["handle width"]
handle = bt.extrude("handle", [(0.2, 33), (0.2, 26), (3, 20), (grip - 4, 0.8), (grip, 0), (grip, 2.6), (grip - 3, 3.4), (4.5, 22), (3.2, 27), (3.2, 33)], door_high - door_low - 6,
                    (0, 0, door_low + 3), "z", 0.6, HANDLE)
door.append(handle)
b0, b1 = v["light blue strip"]
height, centre = door_high - door_low - 2.4, (door_high + door_low) / 2
door.append(bt.panel("grip shade", grip - 6, height, (grip / 2 + 3, DOOR_Y, centre), thick=0.3, corner=0.3, edge=0, material=HANDLE))
door.append(bt.panel("blue strip", b1 - b0, height, ((b0 + b1) / 2, DOOR_Y, centre), thick=0.4, corner=0.3, edge=0, material=BLUE))
door.append(bt.panel("stripe", g1 - g0, height, ((g0 + g1) / 2, DOOR_Y, centre), thick=0.8, corner=0.3, edge=0, material=STRIPE))
n0, n1, nz0, nz1 = v["name plate on the door"]
door.append(bt.panel("name plate", n1 - n0, nz1 - nz0, ((n0 + n1) / 2, DOOR_Y, (nz0 + nz1) / 2), thick=0.6, corner=1, material="print_white"))
door.append(bt.text("LiCONiC", 11, ((n0 + n1) / 2 + 4, DOOR_Y - 0.6, nz0 + 17.5), bold=0.4))
door.append(bt.text("INSTRUMENTS", 4.2, (n1 - 6, DOOR_Y - 0.6, nz0 + 5.8), align="right", material="red_plastic", detail=1))

gx0, gx1, gz0, gz1 = v["glass"]


def green_edge(pane_piece):
    """The narrow faces of a sheet of glass look green, because one sees through its whole width there."""
    pane_piece.data.materials.append(bt.material(EDGE))
    for face in pane_piece.data.polygons:
        if abs(face.normal.y) < 0.9:
            face.material_index = 1
    return pane_piece


pane = (86.3, 91.1)
glass_door = [green_edge(sheet("glass", (gx0, gx1), pane, (gz0, gz1), DOORGLASS, v["opening corner radius"], 0.4, segments=8))]
kx, kz = v["glass knob"]
glass_door += [bt.cylinder("knob foot", 13, 5, (kx, pane[0], kz), "-y", 1, 28, material="black_plastic"),
               block("knob", (kx - 22, kx + 22), (65, 77), (kz - 6.5, kz + 6.5), "black_plastic", 4), bt.cylinder("knob middle", 11, 20, (kx, 82, kz), "-y", 2, 24, material="black_plastic"),
               bt.cylinder("bolt", 5, 10, (kx, pane[1], kz), "y", 0.6, 16, material="brushed_steel")]
for z in (gz0 + 128, gz1 - 128):
    glass_door += [block("hinge leaf", (gx1 - 45, gx1), (pane[0] - 2, pane[0]), (z - 24, z + 24), "brushed_steel", 0.4),
                   bt.cylinder("hinge pin", 2.2, 48, (*motion["glass_door"]["pivot"][:2], z - 24), sides=12, material="brushed_steel")]
    for up in (-13, 13):
        glass_door.append(screw((gx1 - 28, pane[0] - 2, z + up), "-y", 4, 1.2))

lx0, lx1, lz0, lz1 = v["label inside"]
half_way = (lz0 + lz1) / 2
for low, high, words in ((lz0, half_way - 0.4, ("Hazardous chemicals", "located in this", "enclosure")), (half_way + 0.4, lz1, ("Moving parts",))):
    glass_door.append(bt.panel("label", lx1 - lx0, high - low, ((lx0 + lx1) / 2, pane[0], (low + high) / 2), thick=0.3, sink=0.1, corner=1, edge=0, material=LABEL))
    size = 4.2 if len(words) == 1 else 2.6
    for i, line in enumerate(words):
        glass_door.append(bt.text(line, size, ((lx0 + lx1) / 2 + 7, pane[0] - 0.3, (low + high) / 2 + (len(words) / 2 - 0.5 - i) * 4.4), detail=1))
    for size, thick, colour in ((11, 0.4, "print_black"), (8.4, 0.5, LABEL)):
        outline = [(-size / 2, -size * 0.29), (size / 2, -size * 0.29), (0, size * 0.58)]
        glass_door.append(bt.on_surface(bt.extrude("sign", outline, thick, material=colour), (lx0 + 9, pane[0] - 0.2, (low + high) / 2 - 1.5), "-y"))
    glass_door.append(bt.text("!", 5, (lx0 + 9, pane[0] - 0.7, (low + high) / 2 - 0.8), bold=0.5, detail=1))

# ---------------------------------------------------------------------------------------------------- gate
gate_y = (BACK + 12, BACK + 21)
gate = [sheet("gate sheet", (win_x[0] - 13, win_x[1] + 13), gate_y, (win_z[0] - 10, win_z[1] + 10), GATE, 4, 0.6)]
inside_seal = sheet("gate seal", (win_x[0] - 11, win_x[1] + 11), (BACK + 0.4, gate_y[0] + 0.2), (win_z[0] - 9, win_z[1] + 9), "rubber", 18)
bt.cut(inside_seal, sheet("hole", (win_x[0] - 7, win_x[1] + 7), (0, 900), (win_z[0] - 6, win_z[1] + 6), "rubber", 14), inside="rubber")
gate.append(inside_seal)
gate.append(bt.text("www.liconic.com", 8, ((win_x[0] + win_x[1]) / 2 - 41, gate_y[1], win_z[1] - 28), "y", material="dark_grey", detail=1))

# ---------------------------------------------------------------------------------------------------- handler
def part_block(name, ahead, left, h, material, radius=0.0):
    """A box in the directions of the handler (see the top of this file)."""
    return block(name, (AXIS_X - left[1], AXIS_X - left[0]), (AXIS_Y + ahead[0], AXIS_Y + ahead[1]), (SHOVEL_Z + h[0], SHOVEL_Z + h[1]), material, radius)


def part_shape(name, outline, h, material, edge=0.5):
    """A flat shape [(ahead, left), ...] in the directions of the handler."""
    return bt.extrude(name, [(AXIS_X - left, AXIS_Y + ahead) for ahead, left in outline], h[1] - h[0], (0, 0, SHOVEL_Z + h[0]), "z", edge, material)


def rod(name, ahead, left, h, radius, material, sides=16, edge=0.0):
    return bt.cylinder(name, radius, h[1] - h[0], (AXIS_X - left, AXIS_Y + ahead, SHOVEL_Z + h[0]), edge=edge, sides=sides, material=material)


arm_h, wheel_h, table_h = v["lift arm h"], v["belt wheel h"], v["turntable h"]
wheel, gear = v["belt wheel radius"], v["gear radius"]
head = wheel + 4
arm = [(AXIS_X + head * math.sin(math.radians(a)), AXIS_Y - head * math.cos(math.radians(a))) for a in range(0, 181, 15)]
arm = bt.extrude("lift arm", arm + [(118, AXIS_Y + 28), (kx0 + 4, AXIS_Y + 22), (kx0 + 4, AXIS_Y - 22), (150, AXIS_Y - 26)], arm_h[1] - arm_h[0], (0, 0, SHOVEL_Z + arm_h[0]), "z", 0.8, ALU)
z = SHOVEL_Z
lift = [arm, block("carriage", (kx0 + 6, kx1 - 6), (371, ky0 - 5.6), (z - 40, z + 34), ALU, 1.2),
        block("carriage foot", (kx0 + 6, kx1 - 6), (360, 372), (z - 40, z + arm_h[1]), ALU, 0.8),
        bt.cylinder("gear", gear, 11, (kx0 + 3.5, 310.5 + gear, z + 6), "x", 0.8, 36, material="white_plastic"),
        bt.cylinder("lift motor", 19, 44, (kx0 + 17, 310.5 + gear, z + 6), "x", 1.5, 28, material="black_plastic")]
lift.append(block("belt tensioner", (138, 176), (AXIS_Y - 14, AXIS_Y + 14), (z + arm_h[1] - 0.2, z + wheel_h[1] - 1), SHEET, 1.2))
lift.append(bt.cylinder("turn motor", 17, 34, (134, AXIS_Y, z + arm_h[0] - 33.8), edge=1.2, sides=28, material="black_plastic"))
for sign in (-1, 1):                                        # the belt that turns the wheel
    lift.append(bt.pipe("belt", [(130, AXIS_Y + sign * 12, z - 15.5), (AXIS_X - 10, AXIS_Y + sign * (wheel + 1.7), z - 15.5)], 1.4, 6, material="rubber"))

slider_h, reach = v["slider h"], v["slider side reach"]
cx, clen, tower_w = v["crank axis before the turning axis"], v["crank arm"], v["tower width"] / 2
cl = v["crank axis beside the middle"]
long = PLATE_IN + 57
outline = [(-42, -20), (-30, -34), (0, -45), (52, -45), (74, -28), (long, -28), (long, 28), (78, 30), (56, cl + 17), (18, cl + 17), (-14, 48), (-32, 34), (-42, 20)]
turntable = [part_shape("table", outline, table_h, ALU, 0.8),
             bt.cylinder("belt wheel", wheel, wheel_h[1] - wheel_h[0] - 0.4, (AXIS_X, AXIS_Y, z + wheel_h[0] + 0.2), edge=0.4, sides=72, material=BELT),
             part_block("shovel rail", (-44, long - 2), (1, 10), (table_h[1] - 0.2, -3.4), "brushed_steel")]
for side in (-1, 1):                                        # bent sheets that keep a plate straight
    a, b = sorted((side * 44.2, side * 45.6))
    first, last = (6, 70) if side < 0 else (-6, 16)
    turntable.append(part_block("plate guide", (first, last), (a, b), (table_h[1] - 0.2, 9), SHEET))
    for end, way in ((first, -1), (last, 1)):
        turntable.append(part_shape("guide end", [(end, a), (end + way * 6, a + side * 5), (end + way * 6, b + side * 5), (end, b)], (table_h[1] + 1, 9), SHEET, 0))
turntable += [part_block("plate sensor", (-26, -14), (34, 49), (table_h[1] - 0.2, -1.2), "black_plastic", 0.6),
              part_block("end switch", (-36, -26), (17, 27), (table_h[1] - 0.2, -3.4), "dark_grey", 0.6)]
arm17, arm21 = v["crank arm h"]
top = v["tower top h"]


def tower(name, half_a, half_b, h, material):
    c = min(half_a, half_b) * 0.55
    points = [(-half_a, -half_b + c), (-half_a + c, -half_b), (half_a - c, -half_b), (half_a, -half_b + c), (half_a, half_b - c), (half_a - c, half_b), (-half_a + c, half_b), (-half_a, half_b - c)]
    return part_shape(name, [(cx + p, cl + q) for p, q in points], h, material, 0.6)


turntable += [tower("tower", tower_w - 2, tower_w - 1, (table_h[1] - 0.2, 46), ALU), rod("crank shaft", cx, cl, (45, top - 7), 6, "brushed_steel"),
              tower("tower cap", tower_w, tower_w + 1, (top - 7, top), ALU)]
turntable.append(part_block("cap holder", (cx - tower_w + 0.4, cx + tower_w - 4), (cl + tower_w - 3, cl + tower_w), (40, top - 5), ALU, 0.6))

shovel_half, thick = v["shovel width"] / 2, v["shovel thickness"]
bar = PLATE_IN - 78                                         # middle of the slider bar, behind the plate
front_end = PLATE_IN + half - 3
sheet_piece = part_shape("blade", [(bar + 4, -shovel_half + 2), (front_end - 2, -shovel_half), (front_end, -shovel_half + 2), (front_end, shovel_half - 2),
                                    (front_end - 2, shovel_half), (bar + 4, shovel_half - 2)], (-thick, 0), "brushed_steel", 0.3)
shovel = [sheet_piece]
for side in (-1, 1):                                        # the small noses that hold a plate from inside its rim
    a, b = sorted((side * (shovel_half - 7), side * (shovel_half - 1)))
    shovel.append(part_block("nose", (front_end - 5, front_end - 1), (a, b), (-0.2, 1.6), "brushed_steel"))
slide = part_block("slider", (bar - 7, bar + 7), reach, slider_h, "black_plastic", 0.8)
bt.cut(slide, part_block("slot", (bar - 3.9, bar + 3.9), (reach[0] + 4, reach[1] - 1.1), (slider_h[1] - 5, slider_h[1] + 5), "dark_inside"), inside="dark_inside")
hexagon = [(bar - 8, -8), (bar - 8, 18), (bar - 2, 30), (bar + 6, 30), (bar + 6, -22), (bar - 2, -22)]
shovel += [slide, part_shape("slider block", hexagon, (0.1, slider_h[0] + 0.2), ALU, 0.6),
           part_block("block behind", (bar - 8, bar + 3), (-20, 28), (-2.8, 0.3), ALU),
           part_block("shovel carriage", (bar - 20, bar + 5), (-2, 13), (table_h[1] + 0.8, -2.6), "red_plastic", 0.4)]
bt.cut(shovel[-1], part_block("rail gap", (bar - 60, bar + 60), (0.4, 10.6), (-30, -3.0), "dark_grey"), inside="dark_grey")
for a, b in ((1, 8), (1, 1)):
    for left in (0, 11):
        shovel.append(screw((AXIS_X - left, AXIS_Y + bar - 7.1, z + slider_h[0] + b * 0.6 + 0.8), "-y", 1.7, 1))

angle = math.radians(v["crank start angle"])


def on_crank(name, reach, across, h, material, radius):
    """A box along the crank arm, turned to where the crank stands with the shovel drawn in."""
    drawn = part_block(name, (cx - across, cx + across), (cl - reach[1], cl - reach[0]), h, material, radius)
    return bt.turn(drawn, v["crank start angle"], "z", (AXIS_X - cl, AXIS_Y + cx, 0))


pin = (cx + clen * math.sin(angle), cl - clen * math.cos(angle))
crank = [on_crank("crank link", (-6.5, 26), 7, (48, 55), ALU, 1.0), on_crank("crank post", (19, 26), 7, (arm17 + 1, 54.5), ALU, 1.0),
         on_crank("crank arm", (19, clen + 5.5), 5.5, (arm17, arm21), ALU, 1.0),
         bt.cylinder("crank pin", 3.4, arm17 - slider_h[1] + 4, (AXIS_X - pin[1], AXIS_Y + pin[0], z + slider_h[1] - 3.6), sides=20, material="brushed_steel")]
hub = bt.cylinder("shaft hole", 6.3, 40, (AXIS_X - cl, AXIS_Y + cx, z + 30), sides=20)
bt.cut(crank[0], hub, inside="dark_grey")

# ---------------------------------------------------------------------------------------------------- files
bt.shade([p for p in lift + turntable + shovel + crank if RED not in p.data.materials], 0.5)
for piece in body:                                          # the same white paint, darker where it looks to the back or up
    slots = [m.name for m in piece.data.materials]
    if WHITE in slots:
        piece.data.materials.append(bt.material(BEHIND))
        for face in piece.data.polygons:
            if slots[face.material_index] == WHITE and max(face.normal.y, face.normal.z) > 0.7:
                face.material_index = len(slots)

made, boxes = {}, {}
shapes = {"body": body, "door": door, "glass_door": glass_door, "gate": gate, "lift": lift, "turntable": turntable, "shovel": shovel, "crank": crank}
for name, pieces in shapes.items():
    low_corner, high_corner = bt.bounds(*pieces)
    corner = (0, 0, 0) if name == "body" else tuple(round(c, 2) for c in low_corner)
    boxes[name] = (corner, [round(b - a, 2) for a, b in zip(low_corner, high_corner)])
    print("BOX", name, [round(c, 1) for c in low_corner], [round(c, 1) for c in high_corner])
    made[name] = bt.export(name, pieces, HERE / f"{name}.glb", origin=corner)

# Place and box of the parts follow from the shapes, so this script writes them into spec.json itself.
text = json.loads((HERE / "spec.json").read_text(encoding="utf-8"))
for part in text["parts"]:
    part["glb"] = f"{part['name']}.glb"
    part["at"], part["size"] = list(boxes[part["name"]][0]), boxes[part["name"]][1]
(HERE / "spec.json").write_text(json.dumps(text, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def crank_way(degrees):
    """How far the shovel is out, in mm, when the crank has turned by this angle."""
    start = v["crank start angle"]
    return clen * (math.sin(math.radians(start + degrees)) - math.sin(math.radians(start)))


def posed(door=0, glass=0, gate=0, lift=SHOVEL_Z, table=55, crank=0):
    """The machine with its parts at these values, for a picture or a check. Returns name -> thing."""
    things = {"body": made["body"]}
    things["door"] = bt.turn(bt.copy(made["door"]), door, "z", motion["door"]["pivot"])
    things["glass_door"] = bt.turn(bt.copy(made["glass_door"]), glass, "z", motion["glass_door"]["pivot"])
    things["gate"] = bt.copy(made["gate"], by=(0, 0, -gate))
    up, turned, pivot = lift - SHOVEL_Z, table - motion["turntable"]["to"], motion["turntable"]["pivot"]
    things["lift"] = bt.copy(made["lift"], by=(0, 0, up))
    things["turntable"] = bt.copy(made["turntable"])
    things["shovel"] = bt.copy(made["shovel"], by=(0, crank_way(crank), 0))
    things["crank"] = bt.turn(bt.copy(made["crank"]), crank, "z", motion["crank"]["pivot"])
    for name in ("turntable", "shovel", "crank"):
        bt.move(bt.turn(things[name], turned, "z", pivot), (0, 0, up))
    return things


def example_plate(ahead, table, height, tall=17):
    """A plain plate of 127.76 x 85.48 and the largest height of 17, only for pictures and checks: `ahead` of the axis, at this height."""
    plate = bt.box("plate", (84.5, 126.8, tall), (AXIS_X - 42.25, AXIS_Y + ahead - 63.4, height), 1.5, material="blue_paint")
    return bt.turn(plate, table - motion["turntable"]["to"], "z", motion["turntable"]["pivot"])


def clean(things):
    bt.delete(*[thing for name, thing in things.items() if name != "body"])


if "--check" in bt.arguments():
    pairs = tests = 0

    def tree(thing):
        return bt.BVHTree.FromPolygons([w.co for w in thing.data.vertices], [tuple(f.vertices) for f in thing.data.polygons])

    body_tree = tree(made["body"])                          # stands still: made once, which saves most of the time

    def check(words, carry=None, only=None, **pose):
        """Print every pair of parts that cut each other. No pair is left out, except a plate with the shovel that carries it."""
        global pairs, tests
        things = posed(**pose)
        if carry is not None:
            things["plate"] = example_plate(PLATE_IN + crank_way(pose.get("crank", 0)), pose.get("table", 55), pose.get("lift", SHOVEL_Z) + 0.3)
        names = list(things)
        trees = {n: body_tree if n == "body" else tree(t) for n, t in things.items()}
        tests += 1
        for i, one in enumerate(names):
            for other in names[i + 1:]:
                if only and not {one, other} & set(only):
                    continue
                count = 0 if {one, other} == {"plate", "shovel"} else len(trees[one].overlap(trees[other]))     # the noses stand inside its rim
                if count:
                    pairs += 1
                    print("CHECK", words, one, "cuts", other, count)
        clean(things)

    handler = ("lift", "turntable", "shovel", "crank", "plate")
    for degrees in range(0, 176, 25):
        check(f"door {degrees}", only=("door",), door=degrees)
    for degrees in range(0, 91, 15):
        check(f"glass door {degrees}, door 175", only=("glass_door",), door=175, glass=degrees)
        check(f"glass door {degrees}, door 165", only=("glass_door",), door=165, glass=degrees)
    for way in (0, 45, 90, 135):
        check(f"gate {way}", only=("gate",), gate=way)
    first, last = motion["lift"]["from"], motion["lift"]["to"]
    for i in range(12):
        for height in (first, 700, 850, last):
            check(f"turn {i * 5} between the stackers at {height}", True, handler, table=i * 5, lift=height)
    for table in (0, 55):
        for i in range(9):
            check(f"lift step {i} at turn {table}", True, handler, lift=first + (last - first) * i / 8, table=table)
        for degrees in range(0, 121, 8):
            for level in (0, 10, 21):
                for above in (0, v["pick and place movement"]):
                    check(f"shovel {degrees} at turn {table} level {level + 1} raised {above}", True if above else None, handler, table=table, crank=degrees,
                          lift=LOW + PITCH * level - 2.5 + above)
    for i in range(48):
        for lift_at in (SHOVEL_Z, SHOVEL_Z + v["get and put movement"]):
            check(f"turn {i * 4.41:.0f} at {lift_at}", True, handler, table=motion["turntable"]["to"] * i / 47, gate=135, lift=lift_at)
    for degrees in range(0, 121, 5):
        for above in (0, v["get and put movement"]):
            check(f"shovel {degrees} at the gate, raised {above}", True if above else None, handler, table=motion["turntable"]["to"], gate=135, crank=degrees, lift=SHOVEL_Z + above)
    print("CHECK done,", tests, "positions,", pairs, "pairs cut each other")

if "--render" in bt.arguments():
    gate_way, all_round = motion["gate"]["to"], motion["turntable"]["to"]

    def picture(file, view, plate=None, without=(), **pose):
        things = posed(**{k: x for k, x in pose.items() if k not in ("around", "lens")})
        shown = {k: x for k, x in things.items() if k not in without}
        if plate:
            shown["plate"] = things["plate"] = example_plate(*plate)
        around = {"around": [shown[n] for n in pose["around"]]} if "around" in pose else {}
        bt.render(HERE / "preview" / f"{file}.png", view, list(shown.values()), width=760, height=860, **around)
        clean(things)

    picture("closed", (-28, 14))
    picture("open", (-12, 12), door=165, glass=90)
    picture("back", (152, 16))
    picture("handing_out", (150, 34), (RADIUS, all_round, SHOVEL_Z + 12), gate=gate_way, table=all_round, crank=120, lift=SHOVEL_Z + 12, around=("gate", "shovel", "lift"))
    picture("handler", (-140, 32), (PLATE_IN, 55, SHOVEL_Z), without=("body", "door", "glass_door", "gate"))

bt.measure(HERE)
