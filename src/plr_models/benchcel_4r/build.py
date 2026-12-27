"""Builds the GLB files of the BenchCel 4R from spec.json. Start it with Blender, see ../common/README.md.

The robot is drawn where it stands at x = 0, z = 0, arms straight up, fingers open. Shapes of the robot and of the racks
count from their own middle; `MID` and `STACKS` say where that middle is. A stack, its rack and its clamps are drawn once,
for stack 1; spec.json places the same files four times.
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
WIDTH, DEPTH = v["width"], v["depth"]
MID, LINE = WIDTH / 2, v["centre line from front"]          # x of the middle; y through rails, robot and plates
PITCH = v["stack pitch"]
STACKS = [MID + PITCH * (i - 1.5) for i in range(4)]
PLATE, PLATE_TOP, BOX_FRONT = v["rail plate bottom"], v["rail plate top"], v["box front from front"]
TOP, HEAD, LIP = v["height on risers without racks"], v["head bottom"], v["head lip bottom"]
PIVOT = v["arm pivot height"]

bt.start()
# Judged in the lab's viewer (src/plr_look: a studio light with shadows), beside the dealer's photos. Without that look the whites are very bright.
GREY = bt.paint("anodised_grey", (0.225, 0.243, 0.28), metallic=0.4, roughness=0.45)
PALE = bt.paint("anodised_pale", (0.32, 0.337, 0.37), metallic=0.5, roughness=0.4)
WHITE = bt.paint("box_white", (0.82, 0.825, 0.835), metallic=0.0, roughness=0.45)
FRONT = bt.paint("robot_white", (0.83, 0.83, 0.83), metallic=0.0, roughness=0.4)
SHEET = bt.paint("rack_steel", (0.65, 0.635, 0.6), metallic=0.9, roughness=0.28)
STEEL = bt.paint("part_steel", (0.5, 0.5, 0.49), metallic=0.6, roughness=0.4)
LID = bt.paint("clear_lid", (0.72, 0.73, 0.74), metallic=0.0, roughness=0.25)
CLEAR = bt.paint("clear_shield", (0.10, 0.12, 0.13), roughness=0.2, opacity=0.05, shine=0.15)
ORANGE = bt.paint("finger_orange", bt.from_hex("#dd6a14"), metallic=0.2, roughness=0.4)


def screw(*where, **more):
    return bt.screw(*where, material=STEEL, **more)


SIGN = bt.paint("sign_yellow", bt.from_hex("#f5b800"), roughness=0.5)


def shift(points, dx, dz=0):
    return [(x + dx, z + dz) for x, z in points]


def both_sides(right):
    """An outline that is the same on the left. `right` runs from the top down, x counted from the middle."""
    return right + [(-x, z) for x, z in reversed(right) if x > 0.01]


def arc(radius, first, last, steps, middle=(0, 0)):
    """Points on a circle. 0 = to the right, 90 = up."""
    return [(middle[0] + radius * math.cos(math.radians(first + (last - first) * i / steps)),
             middle[1] + radius * math.sin(math.radians(first + (last - first) * i / steps))) for i in range(steps + 1)]


def smooth(points, steps=4):
    """A soft curve through measured points (Catmull-Rom). The first and the last point stay."""
    points = [tuple(p) for p in points]
    ends = [points[0], *points, points[-1]]
    curve = []
    for a, b, c, d in zip(ends, ends[1:], ends[2:], ends[3:]):
        for i in range(steps):
            t = i / steps
            curve.append(tuple(0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t + (3 * q - p - 3 * r + s) * t ** 3)
                               for p, q, r, s in zip(a, b, c, d)))
    return curve + [points[-1]]


def sheet(name, outline, low, high, axis, material, edge=0.0):
    """A flat piece: its outline, and from where to where it goes along the third axis."""
    at = {"x": (low, 0, 0), "y": (0, low, 0), "z": (0, 0, low)}[axis]
    return bt.extrude(name, outline, high - low, at, axis, edge, material)


def back_twin(thing):
    """The same at the back of the robot, mirrored at the line through the plates."""
    return bt.mirror(thing, "y", LINE)


# ---------------------------------------------------------------------------------------------------- body: feet, rail plate
body = []
foot_x, foot_front, foot_back = v["foot rectangle"]
foot_top = v["foot plate thickness"]
half = (foot_back - foot_front) / 2
bulge = v["foot bulge"] - foot_x
radius = (half * half + bulge * bulge) / (2 * bulge)
opening = math.degrees(math.asin(half / radius))
foot_mid = (foot_front + foot_back) / 2
foot = [(0, foot_front), *arc(radius, -opening, opening, 14, (foot_x + bulge - radius, foot_mid)), (0, foot_back)]
outer, inner, front, back = v["pillar"]
half, bulge = (back - front) / 2, inner - outer - 14
radius = (half * half + bulge * bulge) / (2 * bulge)
opening = math.degrees(math.asin(half / radius))
pillar = [(outer, front + 3), (outer + 3, front), *arc(radius, -opening, opening, 14, (inner - radius, (front + back) / 2)),
          (outer + 3, back), (outer, back - 3)]
left_foot = [sheet("foot", foot, 0, foot_top, "z", GREY, 0.8), sheet("pillar", pillar, foot_top - 1, PLATE + 1, "z", GREY)]
bt.cut(left_foot[0], bt.box("groove", (8, 116, 11), (-3, foot_mid - 58, 2)), inside=GREY)
left_foot.append(bt.box("bar", (3.6, 114, 8), (0.6, foot_mid - 57, 2.5), 0.8, 1, material=STEEL))
left_foot.append(bt.cylinder("clamp screw", 3.6, 1, (47, foot_front - 0.2, 6.5), "y", sides=12, material="dark_inside"))
body += left_foot + [bt.mirror(piece, "x", MID) for piece in left_foot]

body.append(bt.box("rail plate", (WIDTH, DEPTH, PLATE_TOP - PLATE), (0, 0, PLATE), 0.8, 1, material=GREY))
for x in STACKS:
    body.append(bt.cylinder("screw", 4.6, 0.3, (x, LINE + 2, PLATE_TOP), sides=16, material=STEEL))
rail_top, rail_width, step = v["rail top"], v["rail width"], v["rail hole pitch"]
for y in v["rails from front"]:
    body.append(bt.box("rail", (WIDTH - 6, rail_width, rail_top - PLATE_TOP), (3, y - rail_width / 2, PLATE_TOP), 1.2, 1, edges="x",
                       material=STEEL))
    count = int((WIDTH - 20) // step)
    first = MID - step * (count - 1) / 2
    body.append(bt.join("rail holes", [bt.cylinder("hole", 2.8, 0.12, (first + i * step, y, rail_top), sides=8, material="dark_inside")
                                       for i in range(count)]))
body.append(bt.panel("name plate", 40, 5.5, (32.6, 0, 164.2), corner=1, thick=0.4, material="light_grey"))

# ---------------------------------------------------------------------------------------------------- body: the white box
box = bt.box("box", (WIDTH, DEPTH - 0.4 - BOX_FRONT, HEAD + 1 - PLATE_TOP), (0, BOX_FRONT, PLATE_TOP - 0.5), 1.2, 2, edges="z", material=WHITE)
bt.cut(box, bt.box("belt slot", (WIDTH - 56, 20, 10), (28, BOX_FRONT - 5, PLATE_TOP - 1)), inside="dark_inside")
for normal, y in (("-y", BOX_FRONT), ("y", DEPTH - 0.4)):
    bt.seam(box, (MID, y, PLATE_TOP + 11), (MID, y, HEAD - 1), normal, 0.9, 1.2)
for x, normal in ((0, "-x"), (WIDTH, "x")):
    for y in (BOX_FRONT + 3.5, DEPTH - 3):
        bt.seam(box, (x, y, PLATE_TOP + 1), (x, y, HEAD - 1), normal, 0.6, 1)
body.append(box)
for xs, zs, normal, y in ((*v["front screws"], "-y", BOX_FRONT), (*v["back screws"], "y", DEPTH - 0.4)):
    body += [screw((x, y, z), normal, 3.2, 0.4 if normal == "y" else 1.4) for x in xs for z in zs]
for x, z in v["round covers"]:                               # clear plastic lids over the two air regulators
    lid = [bt.cylinder("lid", v["round cover radius"], 0.9, (x, BOX_FRONT + 0.1, z), "-y", 0.3, 40, material=LID),
           bt.plate("tab", (20, 0.8, 15), (x + 24, BOX_FRONT - 0.7, z - 12), 6, 0.2, "y", 4, LID)]
    body += lid

# Connectors at the back. The back looks to +y, so its left side is at large x.
y = DEPTH - 0.4
left, right, low, high = v["connector plate"]
place = v["connectors"]
body.append(bt.panel("connector plate", right - left, high - low, ((left + right) / 2, y, (low + high) / 2), "y", thick=0.5, corner=17, material=WHITE))
rim = bt.panel("connector rim", right - left + 1.4, high - low + 1.4, ((left + right) / 2, y, (low + high) / 2), "y", thick=0.3, corner=17.6,
               material="dark_grey")
body.append(rim)


def fitting(name, width, height, thick, material, corner=0.8, at=None, lift=0.0):
    x, z = at or place[name]
    return bt.panel(name, width, height, (x, y + lift, z), "y", thick=thick, corner=corner, edge=0.2, material=material)


x, z = place["air"]
body += [bt.cylinder("air", 7.4, 8, (x, y, z), "y", 1, 24, material=ORANGE), bt.cylinder("air hole", 3, 8.2, (x, y, z), "y", sides=16, material="dark_inside")]
x, z = place["power"]
body += [fitting("power", 26, 58, 2.6, "black_plastic", 2), fitting("fuse", 8, 4, 2.9, "red_plastic", at=(x, z + 18)),
         fitting("switch", 16, 10, 4.4, "dark_grey", at=(x, z + 0.6)), fitting("inlet", 20, 15, 2.8, "dark_inside", 3, at=(x, z - 15))]
x, z = place["ethernet"]
body += [fitting("ethernet", 16.5, 19, 2.2, STEEL), fitting("socket", 11.5, 9, 2.4, "dark_inside", at=(x, z - 1))]
x, z = place["serial"]
body += [fitting("serial", 19, 10, 3.5, STEEL, 3), fitting("pins", 15.5, 6.5, 3.7, "light_grey", 2, at=(x, z))]
body += [bt.cylinder("post", 2.4, 4.5, (x + side * 12.8, y, z), "y", sides=6, material=STEEL) for side in (-1, 1)]
x, z = place["pendant"]
GREEN = bt.paint("terminal_green", bt.from_hex("#4fa35c"), roughness=0.6)
body.append(fitting("pendant", 33, 16.5, 4, GREEN, 1.5))
body += [fitting("contact", 3, 6, 4.2, "dark_inside", 0.3, at=(x + 4.1 * (i - 2), z - 1)) for i in range(5)]
body += [screw((x, y + 0.4, z), "y", 2, 0.8) for x, z in ((849.9, 327.8), (824.8, 327.5), (849.4, 189.1), (824.4, 188.5))]
body.append(fitting("type label", 49, 31, 0.4, "light_grey", 2, at=(788, 301)))
body += [bt.text(words, 2.6, (788, y + 0.4, z), "y") for words, z in (("BenchCel 4R", 309), ("100-240 V  50/60 Hz  5 A", 301), ("Fuse 5 x 20 mm  250 V  5 A", 293))]
body += [bt.text(words, 3.4, (790, y, z), "y") for words, z in (("AIR", 336), ("ETHERNET", 238), ("SERIAL", 219), ("PENDANT", 201))]

out = v["flap stands out"]                                   # two black lids over the cable openings
left, right, low, high = v["back flap"]
flaps = [bt.box("back flap", (right - left, 3, high - low), (left, y - 0.2, low), 1.2, 1, material="black_plastic")]
flaps.append(bt.extrude("back lid", [(y, low + 8), (y + out + 0.4, low + 8), (y + 6, high - 6), (y, high - 6)], right - left - 16, (left + 8, 0, 0), "x",
                        0.8, "black_plastic"))
front, back, low, high = v["side flap"]
flaps.append(bt.box("side flap", (3, back - front, high - low), (-2.8, front, low), 1.2, 1, material="black_plastic"))
flaps.append(bt.extrude("side lid", [(0, low + 8), (-out, low + 8), (-6, high - 6), (0, high - 6)][::-1], back - front - 16, (0, front + 8, 0), "y",
                        0.8, "black_plastic"))
body += flaps

# ---------------------------------------------------------------------------------------------------- body: the stacker heads
half, mouth, (shallow, deep) = v["opening half width"], v["opening mouth half width"], v["opening depth"]
back_edge = [tuple(p) for p in v["opening back bulge"]]
hole = [(-mouth, -20), (-mouth, shallow - 2), (-mouth - 2, shallow), (-half + 9, shallow), (-half + 2.6, shallow + 2.6), (-half, shallow + 9),
        (-half, deep - 9), (-half + 6, deep), *back_edge, (half - 7, deep), (half, deep - 7), (half, shallow + 9), (half - 2.6, shallow + 2.6),
        (half - 9, shallow), (mouth + 2, shallow), (mouth, shallow - 2), (mouth, -20)]
module_width = 2 * PITCH
corner, valley = smooth(v["head corner"], 3), smooth(v["head valley"], 3)
front_edge = corner + valley + [(module_width - x, y) for x, y in reversed(valley[:-1])] + [(module_width - x, y) for x, y in reversed(corner)]
module = front_edge + [(module_width, DEPTH - 1.5), (module_width - 1.5, DEPTH), (1.5, DEPTH), (0, DEPTH - 1.5)]
centres = (PITCH / 2, 1.5 * PITCH)
for m in range(2):
    x0 = MID + (m - 1) * module_width + (0.25 if m else -0.25)
    head = bt.extrude("stacker head", shift(module, x0), TOP - 0.6 - HEAD, (0, 0, HEAD), "z", material=PALE)
    bt.cut(head, *[bt.extrude("hole", shift(hole, x0 + c), 200, (0, 0, 480), "z") for c in centres], inside=PALE)
    wide_bevel, tall_bevel = v["mouth bevel"]               # the lobes get narrower towards their lower corners
    bevels = []
    for c in centres:
        right = [(mouth - 1, HEAD - 1), (mouth + wide_bevel, HEAD - 1), (mouth, HEAD + tall_bevel), (mouth - 1, HEAD + tall_bevel)]
        bevels.append(bt.extrude("bevel", shift(right, x0 + c), 60, (0, -20, 0), "y"))
        bevels.append(bt.extrude("bevel", shift([(-x, z) for x, z in reversed(right)], x0 + c), 60, (0, -20, 0), "y"))
    bt.cut(head, *bevels, inside=PALE)
    body.append(bt.soften(head, 1.6, 2, 50))
    lip = [(min(max(x, 4), module_width - 4), max(y, 0) + 2.5) for x, y in front_edge]
    lip = bt.extrude("lip", shift(lip + [(module_width - 4, BOX_FRONT + 1), (4, BOX_FRONT + 1)], x0), HEAD + 1 - LIP, (0, 0, LIP), "z", material="black_plastic")
    wide_hole = [(x + math.copysign(wide_bevel + 1.5, x), y) if abs(x) < mouth + 3 and y < 9 else (x, y) for x, y in hole]
    bt.cut(lip, *[bt.extrude("hole", shift(wide_hole, x0 + c), 200, (0, 0, 480), "z") for c in centres], inside="black_plastic")
    body.append(lip)
    for i, c in enumerate(centres):
        cover = [(x + i * PITCH, y) for x, y in v["head cover outline"]]
        body.append(bt.extrude("head cover", shift(cover[::-1], x0), 1, (0, 0, TOP - 1), "z", 0.3, WHITE))
        dots = [bt.cylinder("dot", 2.6, 0.1, (x0 + i * PITCH + x, y, TOP), sides=10, material="mid_grey") for x, y in v["head cover screws"]]
        dots += [bt.cylinder("dot", 3.8, 0.1, (x0 + i * PITCH + x, y, TOP - 0.6), sides=12, material="dark_metal") for x, y in v["head screws"]]
        body.append(bt.join("head screws", dots))
        bx, by = v["button place"]
        r_out, r_in = v["button radii"]
        body.append(bt.cylinder("button", r_in, 0.3, (x0 + i * PITCH + bx, by, TOP), sides=24, material="light_grey"))
        body.append(bt.tube("button ring", r_out, r_in, 0.12, (x0 + i * PITCH + bx, by, TOP), sides=24, material="lamp_off"))
inner = []
for c in STACKS:                                             # what is seen inside an opening
    for side in (-1, 1):
        wall = c + side * half
        inner.append(bt.box("tray", (half - 65, 96, 17), (min(wall, c + side * 65), 29, LIP), 0.6, 1, material="black_plastic"))
        inner.append(bt.box("clamp drive", (2.5, 36, 18), (wall - (2.5 if side > 0 else 0), LINE - 18, 581), 0.6, 1, material="dark_metal"))
        inner.append(bt.cylinder("lock pin", 2.6, 5, (wall, LINE + 34, 593), "-x" if side > 0 else "x", 0.8, 12, material=STEEL))
        inner.append(bt.cylinder("lock pin", 2.6, 5, (wall, LINE - 34, 593), "-x" if side > 0 else "x", 0.8, 12, material=STEEL))
    inner.append(bt.box("plate sensor", (11, 5, 16), (c + 38, deep - 4, 578), 0.5, 1, material="black_plastic"))
    inner.append(screw((c + 43.5, deep - 4, 583), "-y", 2, 0.5))
body += bt.shade(inner, 0.6)

# ---------------------------------------------------------------------------------------------------- carriage
half, (front, back) = v["carriage half width"], v["carriage depth"]
cx, cz = v["carriage corner"]
r = v["cradle radius"]
SKIN = 1.3                                                  # white panels on the front stand on the grey body


def carriage_outline(inset=0.0):
    side = [(half - inset, PLATE_TOP + 0.5 + inset), (half - inset, 213), (half - 1.4 - inset, 228), (half - 4.6 - inset, 239), (cx + 1.2 - inset, 245.5 - inset)]
    angle = math.degrees(math.asin((cx - inset * 1.6) / (r + inset)))
    cradle = arc(r + inset, -90 + angle, -90 - angle, 24, (0, PIVOT))
    return side + cradle + [(-x, z) for x, z in reversed(side)]


carriage = [bt.extrude("carriage", shift(carriage_outline(), MID), back - front - SKIN, (0, front + SKIN, 0), "y", 0.8, GREY)]
bt.cut(carriage[0], *[bt.box("groove", (300, rail_width + 3, 20), (MID - 150, y - rail_width / 2 - 1.5, rail_top + 1 - 20)) for y in v["rails from front"]],
       inside="dark_grey")
bt.seam(carriage[0], (MID - half, front + 6, 184), (MID - half, back - 4, 184), "-x", 0.7, 1)
bt.seam(carriage[0], (MID + half, front + 6, 184), (MID + half, back - 4, 184), "x", 0.7, 1)
carriage.append(bt.extrude("front panel", shift(carriage_outline(2.9), MID), SKIN + 0.3, (0, front, 0), "y", 0.4, FRONT))
sx, sz = v["carriage screws"]
carriage += [screw((MID + side * sx, front, sz), "-y", 2.7, 0.3) for side in (-1, 1)]
left, right, low, high = v["print on the carriage"]
letters, x = [], 0.0                                       # small capitals, as on the machine
for piece, tall in (("B", 1), ("ENCH", 0.76), ("C", 1), ("EL", 0.76), (" 4", 1), ("R", 0.76)):
    size = (high - low) * tall
    letters.append(bt.text(piece.strip(), size, (x + (1.6 if piece[0] == " " else 0), front, low + size / 2), align="left", font="Inter.woff2"))
    x = bt.bounds(letters[-1])[1][0] + 0.55
name = bt.join("print", letters)
(x0, _, _), (x1, _, _) = bt.bounds(name)
bt.scale(name, ((right - left) / (x1 - x0), 1, 1), (x0, 0, 0))
carriage.append(bt.move(name, (MID + left - x0, 0, 0)) or name)
carriage.append(bt.box("orange line", (62, 0.3, 0.5), (MID + left, front - 0.25, low - 2), material=ORANGE))
carriage.append(bt.text("Agilent Technologies", 2.6, (MID + 60, front, 178.5), align="right", font="Inter.woff2"))
low_y, high_y, low, high = v["warning sign"]
for side in (-1, 1):                                        # the white side of the column comes down over the flank of the carriage
    x = MID + side * v["column half width"]
    carriage.append(bt.box("sign", (0.9, high_y - low_y, high - low + 2), (x - 0.9 * (side > 0), low_y, low), 0.2, 1, material=WHITE))
    face, looks = x, "x" if side > 0 else "-x"
    middle = (low_y + high_y) / 2
    for size, lift, colour in ((15.5, 0.15, "print_black"), (13.6, 0.3, SIGN)):
        triangle = [(middle - size, low + 6 + (15.5 - size) * 0.6), (middle + size, low + 6 + (15.5 - size) * 0.6), (middle, low + 6 + size * 1.72)]
        carriage.append(bt.extrude("triangle", triangle, lift, (face - (lift if side < 0 else 0), 0, 0), "x", material=colour))
    carriage.append(bt.text("!", 13, (face + side * 0.3, middle, low + 15), looks, bold=0.4))

front, back = v["column depth"]
half, recess, column_top = v["column half width"], v["column recess half width"], v["column top"]
for side in (-1, 1):
    x = MID + side * (half + recess) / 2
    pillar = bt.box("column", (half - recess, back - front, column_top - 232), (x - (half - recess) / 2, front, 232), 1.2, 2, edges="z", material=FRONT)
    bt.cut(pillar, bt.box("hollow", (half - recess - 2, 60, 400), (x - (half - recess) / 2 + (2 if side < 0 else 0), front + 16, 200)), inside=FRONT)
    if side < 0:                                             # a slot for a cable at the foot of the left pillar
        bt.cut(pillar, bt.plate("slot", (12, 40, 30), (MID - recess - 7, front - 20, 233), 3, 0, "y", 4), inside="dark_grey")
    carriage.append(pillar)
carriage.append(bt.box("column back", (2 * half - 4, 2, column_top - 205), (MID - half + 2, back - 6, 200), material=PALE))
for side in (-1, 1):                                        # screws in the cradle, seen when the head is up
    for y in (34, 92):
        angle = math.radians(27)
        place_z = PIVOT - r * math.cos(angle)
        carriage.append(bt.cylinder("cradle screw", 3.2, 0.5, (MID + side * r * math.sin(angle), y, place_z), (-side * math.sin(angle), 0, math.cos(angle)),
                                    sides=14, material=STEEL))

# ---------------------------------------------------------------------------------------------------- head
front, back = v["head depth"]
half = v["head half width"]


def head_outline(inset=0.0):
    top = [(x * (half - inset) / half, z - inset) for x, z in smooth(v["head top outline"], 3)]
    circle = [(x, PIVOT + (z - PIVOT) * 0.985) for x, z in arc(half - inset, -90, 0, 16, (0, PIVOT))]      # round about the pivot
    right = circle[:-1] + [(half - inset, PIVOT)] + top
    return right + [(-x, z) for x, z in reversed(right[1:-1])]


head = [bt.extrude("head", shift(head_outline(), MID), back - front - 2 * SKIN, (0, front + SKIN, 0), "y", 2.2, GREY)]
skin = bt.extrude("head panel", shift(head_outline(3), MID), SKIN + 0.3, (0, front, 0), "y", 0.3, FRONT)
for side in (-1, 1):
    bt.seam(skin, (MID + side * 72, front, 276.4), (MID + side * 30, front, 286), "-y", 0.6, 0.8)
panel = [skin, bt.cylinder("hub", v["hub radius"], front - 15.6, (MID, front + 0.5, PIVOT), "-y", 0.6, 48, material=PALE)]
panel += [screw((MID + side * x, front, z), "-y", 2.7, 0.7) for side in (-1, 1) for x, z in v["head panel screws"]]
panel.append(screw((MID, front, 226), "-y", 2.7, 0.7))
head += panel + [back_twin(piece) for piece in panel]
head.append(bt.cylinder("small hole", 2.6, 0.15, (MID + 40, 80, 431.9), (0.32, 0, 0.95), sides=12, material="dark_inside"))

# ---------------------------------------------------------------------------------------------------- arms
outer = v["arm outer face from front"]
thick, thin = v["arm thickness"]
inside, inside_tip, step = outer + thick, outer + thin, v["arm step height"]
TIP = PIVOT + v["arm tip joint from pivot"]
sides = [tuple(v["arm outline"][0]), *smooth(v["arm outline"][1:], 3)]
tip_radius, bottom = sides[0][0], v["arm bottom radius"]
low_angle = math.degrees(math.asin(sides[-1][0] / bottom))
outline = arc(tip_radius, 180, 0, 14, (0, TIP)) + sides[1:] + arc(bottom, -90 + low_angle, -90 - low_angle, 24, (0, PIVOT))[1:-1] \
    + [(-x, z) for x, z in reversed(sides[1:])]
arm = bt.extrude("arm", shift(outline, MID), inside - outer, (0, outer, 0), "y", 0.7, GREY)
bt.cut(arm, bt.box("step", (60, 40, 200), (MID - 30, inside_tip, step)), inside=GREY)
bt.cut(arm, bt.cylinder("pocket", tip_radius - 2.2, 20, (MID, outer + 2.8, TIP), "y", sides=32), inside="mid_grey")
pieces = [arm]
rib = arc(6, 180, 0, 8, (0, 446.7)) + [(8.5, 400), (13, 372), (20, 340), (20, 330), (-20, 330), (-20, 340), (-13, 372), (-8.5, 400)]
pieces.append(bt.extrude("rib", shift(rib, MID), 1.2, (0, outer - 0.5, 0), "y", 0.4, GREY))
cover = smooth(v["arm cover outline"], 3)
low_angle = math.degrees(math.asin(cover[-1][0] / (bottom - 3)))
cover = arc(cover[0][0], 165, 15, 6, (0, 382.6)) + cover[1:] + arc(bottom - 3, -90 + low_angle, -90 - low_angle, 24, (0, PIVOT))[1:-1] \
    + [(-x, z) for x, z in reversed(cover[1:])]
pieces.append(bt.extrude("arm cover", shift(cover, MID), 1.8, (0, outer - 1.4, 0), "y", 0.4, FRONT))
(w1, z1), (w2, z2) = v["arm window"]
pieces.append(bt.extrude("window", shift([(-w1, z1), (w1, z1), (w2, z2), (3, z2 + 1.2), (-3, z2 + 1.2), (-w2, z2)], MID), 0.6, (0, outer - 1.6, 0), "y",
                         material="mid_grey"))
screws = v["arm screws"]
pieces.append(screw((MID + screws[0][0], outer - 1.4, screws[0][1]), "-y", 2.7, 0.2))
pieces += [screw((MID + x, outer, z), "-y", 1.7, 0.4) for x, z in screws[1:]]
for side in (-1, 1):                                        # the two belts that keep the fingers level
    pieces.append(bt.box("belt", (2.6, 0.5, step - 366), (MID + side * 9.5 - 1.3, inside - 0.4, 366), material="rubber"))
    pieces.append(bt.box("belt", (2.6, 0.5, TIP - 13 - step), (MID + side * 9.5 - 1.3, inside_tip - 0.45, step), material="rubber"))
pieces.append(bt.tube("belt wheel", tip_radius - 2.4, 12.8, inside_tip - outer - 5.4, (MID, outer + 3, TIP), "y", sides=40, material="rubber"))
keyhole = arc(7, 125, 415, 20) + [(4.2, 8.5), (6.8, 12.6), (4.5, 14.6), (0, 15.6), (-4.5, 14.6), (-6.8, 12.6), (-4.2, 8.5)]
pieces.append(bt.extrude("bracket", shift(keyhole, MID, TIP), inside_tip - outer - 3.4, (0, outer + 3.2, 0), "y", 0.4, STEEL))
pieces.append(bt.cylinder("dot", 1.2, 0.1, (MID, inside_tip - 0.1, TIP + 12.2), "y", sides=10, material="dark_grey"))
pieces.append(bt.tube("ring", 12.6, 6.6, inside_tip - outer - 5, (MID, outer + 3.2, TIP), "y", 0.4, 40, material=ORANGE))     # the belt pulley
arms = pieces + [back_twin(piece) for piece in pieces]

# ---------------------------------------------------------------------------------------------------- fingers
GRIP = TIP - v["fingers below tip joint"]
pin = v["finger pin half distance"]
widest = v["pin gap when open"] + v["gripper open, plate, stack"][0] - v["gripper limits"][0]
pin_end = LINE - widest / 2                                 # where the points of the front pins stand at the end of their way
bar_front, bar_back = inside_tip + 0.35, pin_end - 4.6
neck = [(-6, TIP - 11.8), (6, TIP - 11.8), (5.5, TIP - 9), (-5.5, TIP - 9)]
bar = [(-pin, GRIP - 3.7), (pin, GRIP - 3.7), (pin + 2.7, GRIP - 2.4), (pin + 3.6, GRIP), (pin + 2.7, GRIP + 2.8), (pin, GRIP + 3.9), (12.5, GRIP + 7.6),
       (8.5, GRIP + 9.5), (-8.5, GRIP + 9.5), (-12.5, GRIP + 7.6), (-pin, GRIP + 3.9), (-pin - 2.7, GRIP + 2.8), (-pin - 3.6, GRIP), (-pin - 2.7, GRIP - 2.4)]
finger = [bt.extrude("neck", shift(neck, MID), bar_back - inside_tip + 1.5, (0, inside_tip - 1.5, 0), "y", material=ORANGE),
          bt.extrude("finger", shift(bar[::-1], MID), bar_back - bar_front, (0, bar_front, 0), "y", 0.6, ORANGE)]
for side in (-1, 1):
    finger.append(bt.cylinder("pin", 2.1, pin_end - bar_back + 0.2, (MID + side * pin, bar_back - 0.2, GRIP), "y", sides=14, top_radius=0.5,
                              material=STEEL))
finger_back = [back_twin(piece) for piece in finger]

# ---------------------------------------------------------------------------------------------------- rack, drawn at stack 1
C = STACKS[0]
SEAT = v["rack seat height"]
wide, deep = (s / 2 for s in v["rack outer size"])
t, RACK_TOP, RACK_LOW = v["rack sheet"], v["height on risers with 660 mm racks"], v["rack bottom"]
y0, y1 = LINE - deep, LINE + deep

# The front sheet: a strip on the left that widens downwards, and an arch.
arch = [tuple(v["rack front arch"][0]), *smooth(v["rack front arch"][1:], 2)]
front_sheet = [(-wide, RACK_LOW), (-48, RACK_LOW), (-48, 613), (-46, 622), *arch, (43, 626), (48, 613), (48, RACK_LOW), (wide, RACK_LOW)] \
    + [tuple(p) for p in reversed(v["rack front outline"][:2] + smooth(v["rack front outline"][2:], 2))]
rack = [sheet("rack front", shift(front_sheet, C), y0, y0 + t, "y", SHEET)]
arch = smooth(v["rack back arch"], 2)
opening = [tuple(v["rack back opening"][0]), *smooth(v["rack back opening"][1:], 2)]
back_sheet = [(-wide, RACK_LOW), (-48, RACK_LOW), (-48, 610), (-45, 624), *[(-x, z) for x, z in arch[:-1]], *reversed(arch), (45, 624), (48, 610),
              (48, RACK_LOW), (wide, RACK_LOW), (wide, RACK_TOP - 1), (-wide, RACK_TOP - 1)]
rack.append(sheet("rack back", shift(back_sheet, C), y1 - t, y1, "y", SHEET))
bt.cut(rack[-1], sheet("V", shift([(-x, z) for x, z in opening[:-1]] + list(reversed(opening)), C), y1 - 20, y1 + 20, "y", SHEET), inside=SHEET)
rack.append(bt.box("rack handle", (92, 2.2, 15), (C - 46, y1 - 0.2, RACK_TOP - 15.5), 0.9, 2, material=SHEET))
rack.append(bt.box("rack pad", (4, 50, 4.5), (C - wide - 0.4, LINE - 25, RACK_TOP - 4.5), 1, 1, material="rubber"))

slot_half, slot_low, slot_top = v["rack side slot"]
slit, hinge = v["rack tab slits"]
finger_y = v["shelf fingers from centre line"]
under = SEAT + 3


def side_wall(outline, x):
    """A side wall without its tab: the tab is the clamp and moves by itself."""
    wall = sheet("rack side", outline, x, x + t, "x", SHEET)
    cutters = [bt.box("tab place", (20, 2 * slit + 1.4, hinge - 500), (x - 10, LINE - slit - 0.7, 500))]
    cutters += [bt.box("shelf notch", (20, 8.4, under - 500), (x - 10, LINE + s * (finger_y + 0.2) - 4.2, 500)) for s in (-1, 1)]
    bt.cut(wall, bt.fuse(*cutters), inside=SHEET)
    top_of_slot = [(LINE - slot_half, hinge - 1), (LINE + slot_half, hinge - 1), (LINE + slot_half - 1.5, hinge + 3), (LINE + 6, slot_top), (LINE - 6, slot_top),
                   (LINE - slot_half + 1.5, hinge + 3)]
    bt.cut(wall, sheet("slot top", top_of_slot, x - 10, x + 10, "x", SHEET), inside=SHEET)
    return wall


left_wall = side_wall([(y0, RACK_LOW), (y1, RACK_LOW), (y1, RACK_TOP), (y0, RACK_TOP)], C - wide)
slot_side = smooth(v["rack left wall slot"], 2)
drop = [(LINE + w, z) for w, z in slot_side[:-1]] + [(LINE - w, z) for w, z in reversed(slot_side[1:])]
bt.cut(left_wall, sheet("drop", drop, C - wide - 10, C - wide + 10, "x", SHEET), inside=SHEET)
rack.append(left_wall)
curve = smooth(v["rack right wall front edge"], 2)
curve[-1] = (y0, curve[-1][1])
rack.append(side_wall([(y0, RACK_LOW), (y1, RACK_LOW), (y1, RACK_TOP), *curve], C + wide - t))
for x, y in ((-57, y0 - 4.5), (57, y0 - 4.5), (-57, y1 - 1.5), (57, y1 - 1.5)):         # small feet, bent outwards
    rack.append(bt.box("rack foot", (15, 6, 1.5), (C + x - 7.5, y, RACK_LOW), 0.3, 1, material=SHEET))


def clamp(side):
    """The springy tab of a side wall with the bar that grips the lowest plate. side: -1 left, 1 right."""
    x = C + side * wide - (t if side > 0 else 0)
    low = RACK_LOW + 1.3
    tab = sheet("tab", [(LINE - slit, low), (LINE + slit, low), (LINE + slit, hinge - 0.7), (LINE - slit, hinge - 0.7)], x, x + t, "x", SHEET)
    slot = [(LINE - 7, slot_low), (LINE + 7, slot_low), (LINE + slot_half, slot_low + 6), (LINE + slot_half, hinge + 9), (LINE - slot_half, hinge + 9),
            (LINE - slot_half, slot_low + 6)]
    bt.cut(tab, sheet("slot", slot, x - 10, x + 10, "x", SHEET), inside=SHEET)
    things = [tab]

    def block(name, near, far, y_low, y_high, z_low, z_high, material):
        a, b = sorted((C + side * near, C + side * far))
        return bt.box(name, (b - a, y_high - y_low, z_high - z_low), (a, y_low, z_low), 0.4, 1, material=material)

    things.append(block("grip bar", 63.95, 66.4, LINE - 21.4, LINE + 21.4, 586.5, 595, LID))
    things.append(block("grip base", 64.15, 66.4, LINE - 20, LINE + 20, low, 586, "black_plastic"))
    things += [block("grip spring", 64.1, 66.5, LINE + s * 20.9 - 0.8, LINE + s * 20.9 + 0.8, low + 3, 597, ORANGE) for s in (-1, 1)]
    look = "-x" if side > 0 else "x"
    things += [bt.cylinder("rivet", radius, 0.3, (C + side * 64.3, LINE + dy, 580), look, sides=12, material=STEEL)
               for dy, radius in ((-8, 2.4), (0, 3.4), (8, 2.4))]
    return things


def shelf(side):
    """Two fingers on one bar; drawn pulled back into the wall."""
    reach, pulled = v["shelf reach over the plate edge"], motions["shelf_1_left"]["to"]
    near = 127.76 / 2 - reach + pulled
    top = v["shelf height"]
    a, b = sorted((C + side * near, C + side * 78.2))
    things = [bt.box("shelf finger", (b - a, 4.6, 2.2), (a, LINE + s * finger_y - 2.3, top - 2.2), 0.5, 1, material="white_plastic") for s in (-1, 1)]
    a, b = sorted((C + side * 75.5, C + side * 78.2))
    things.append(bt.box("shelf bar", (b - a, 2 * finger_y + 4, 3), (a, LINE - finger_y - 2, top - 4.6), 0.4, 1, material="white_plastic"))
    return things


def shield(side):
    """The clear safety shield of one pair of stacks: a sheet in front, a ledge on the stacker heads, a wing at the outer end."""
    beside, ahead = v["shield overhang"]
    low, high = v["shield heights"]
    thick = v["shield thickness"]
    outer, inner = (-beside, MID - 0.4) if side < 0 else (WIDTH + beside, MID + 0.4)
    towards = 1 if side < 0 else -1
    front_sheet = [(inner, low), (inner, high), (outer + towards * 9, high), (outer, high - 9), (outer, low)]
    things = [bt.extrude("shield", front_sheet if side > 0 else front_sheet[::-1], thick, (0, -ahead, 0), "y", material=CLEAR)]
    left, right = min(outer, inner), max(outer, inner)
    ledge = [(left, -ahead + thick), (right, -ahead + thick), (right, 47)]
    for c in (STACKS[1], STACKS[0]) if side < 0 else (STACKS[3], STACKS[2]):
        lobe = c + 107.95
        ledge += [(min(right, lobe - 8), 55), (lobe - 18, 57)] if c in (STACKS[1], STACKS[3]) else [(lobe + 18, 57), (lobe + 8, 53), (lobe - 8, 53), (lobe - 18, 57)]
        ledge += [(c + x, y) for x, y in v["shield ledge at a stack"]]
    ledge += [(left + 22, 57), (left + 12, 55), (left, 47)]
    things.append(bt.extrude("ledge", ledge, high - TOP - 0.15, (0, 0, TOP + 0.15), "z", material=CLEAR))
    things.append(bt.box("wing", (thick - 0.5, 47 + ahead - thick, high - LIP - 5), (left if side < 0 else right - thick + 0.5, -ahead + thick, LIP + 5), material=CLEAR))
    x = outer + towards * 22                                # the warning stickers of the maker's video
    for size, lift, colour in ((13, 0.2, "print_black"), (11.2, 0.35, SIGN)):
        triangle = [(x - size, 402 - size * 0.58), (x + size, 402 - size * 0.58), (x, 402 + size * 1.15)]
        things.append(bt.extrude("triangle", triangle[::-1], lift, (0, -ahead - lift + 0.2 if colour == "print_black" else -ahead - 0.35 + 0.2, 0), "y", material=colour))
    return things


motions = {m["part"]: m for m in spec["motions"]}
clamp_left, clamp_right, shelf_left, shelf_right = clamp(-1), clamp(1), shelf(-1), shelf(1)
r_out, r_in = v["button radii"]
bx, by = v["button place"]
lamp_corner = (MID - module_width + bx, by, TOP)
lamps = {colour: [bt.tube(f"lamp_{colour}", r_out, r_in + 0.1, 0.5, lamp_corner, sides=24, edge=0.15, material=f"lamp_{colour}")] for colour in ("green", "blue", "red")}

# ---------------------------------------------------------------------------------------------------- files
pieces = {"body": body, "carriage": carriage, "head": head, "arms": arms, "finger_front": finger, "finger_back": finger_back, "rack": rack,
          "clamp_left": clamp_left, "clamp_right": clamp_right, "shelf_left": shelf_left, "shelf_right": shelf_right, "shield_left": shield(-1), "shield_right": shield(1),
          **{f"lamp_{colour}": things for colour, things in lamps.items()}}
made, boxes = {}, {}
flank = bt.join("carriage without its column", [bt.copy(thing) for thing in carriage if not thing.name.startswith("column")])
flank.hide_render = True
for name, things in pieces.items():
    low_corner, high_corner = bt.bounds(*things)
    corner_at = (0, 0, 0) if name == "body" else tuple(round(c, 2) for c in low_corner)
    boxes[name] = (corner_at, [round(b - a, 2) for a, b in zip(low_corner, high_corner)])
    made[name] = bt.export(name, things, HERE / f"{name}.glb", origin=corner_at)

# Place and box of the parts follow from the shapes, so this script writes them into spec.json itself.
text = json.loads((HERE / "spec.json").read_text(encoding="utf-8"))
drawn = {}                                                  # part -> (GLB, how far it stands from where it was drawn)
for part in text["parts"]:
    file = pathlib.Path(part.get("glb") or part["colours"]["green"]).stem
    number = next((int(piece) for piece in part["name"].split("_") if piece.isdigit()), 1)
    by_x = PITCH * (number - 1)
    at, size = boxes[file]
    part["at"], part["size"] = [round(at[0] + by_x, 2), at[1], at[2]], size
    if "glb" in part:
        drawn[part["name"]] = (file, by_x)
(HERE / "spec.json").write_text(json.dumps(text, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def held_plate(x, z, theta, low=0.0):
    """A plain standard plate where the gripper holds it. It is 1 mm smaller all round, so that touching does not count."""
    a = math.radians(theta)
    along, up = MID + x - v["arm tip joint from pivot"] * math.sin(a), PIVOT + z + v["arm tip joint from pivot"] * math.cos(a)
    under = up - v["fingers below tip joint"] - v["robot grip above plate underside"] + low
    return bt.box("plate", (125.76, 83.48, 12.2), (along - 62.88, LINE - 41.74, under + 1), material="light_grey")


def posed(x=0.0, z=0.0, theta=0.0, grip=0.25, clamp=0.0, shelf=0.0, racks=(1, 2, 3, 4), shields=True):
    """The machine with its parts at these places, for a picture or a check. Returns part name -> thing."""
    things = {"body": made["body"]}
    for name, (file, by_x) in drawn.items():
        number = next((int(piece) for piece in name.split("_") if piece.isdigit()), None)
        if number and not name.startswith("shelf") and number not in racks or name.startswith("shield") and not shields:
            continue
        thing = things[name] = bt.copy(made[file], by=(by_x, 0, 0))
        motion = motions.get(name)
        if name.startswith("clamp"):
            bt.turn(thing, clamp, motion["axis"], motion["pivot"])
        elif name.startswith("shelf"):
            bt.move(thing, (shelf if motion["axis"] == "x" else -shelf, 0, 0))
        elif not number and not name.startswith("shield"):
            if name.startswith("finger"):
                bt.move(thing, (0, grip if motion["axis"] == "y" else -grip, 0))
                bt.turn(thing, -theta, "-y", (MID, LINE, TIP))                # level again
            if name.startswith(("finger", "arms")):
                bt.turn(thing, theta, "-y", motions["arms"]["pivot"])
            bt.move(thing, (x, 0, 0 if name == "carriage" else z))
    return things


if "--check" in bt.arguments():
    def report(label, plate=False, low=0.0, **pose):
        things = posed(**pose)
        if plate:
            things["plate"] = held_plate(pose.get("x", 0), pose.get("z", 0), pose.get("theta", 0), low)
        found = []
        names = list(things)
        robot = ("carriage", "head", "arms", "finger_front", "finger_back")
        for i, one in enumerate(names):
            for other in names[i + 1:]:
                if other == "plate" and one.startswith("finger"):
                    continue                                        # the pins hold it
                if other == "plate" or (one in robot) or (other in robot) or one.split("_")[1:2] == other.split("_")[1:2] or one == "body":
                    mine = things[one]
                    if (one, other) == ("carriage", "head"):        # the column goes up into the head: that is meant to be
                        mine = bt.copy(flank, by=(pose.get("x", 0), 0, 0))
                    hits = bt.overlaps(mine, things[other])
                    if mine is not things[one]:
                        bt.delete(mine)
                    if hits:
                        found.append(f"{one}-{other} {hits}")
        print("CHECK", label, "; ".join(found) or "clear")
        bt.delete(*[thing for name, thing in things.items() if name != "body"])

    report("home")
    for theta in (-115, -100, -75, -50, -25, 25, 50, 75, 100, 115):
        report(f"theta {theta}", x=300 if theta < 0 else -300, theta=theta)
    for z in (-1.5, 30, 60, 95.4, 104):
        report(f"stack 1, z {z}", x=-1.5 * PITCH, z=z, grip=0.25)
    report("closed, stack 2", x=-0.5 * PITCH, z=95.4, grip=6.25)
    # with a plate: up into stack 1, at the lowest place of the exchange, and on the way to a place on the left
    for z in (0, 10, 40, 74.7, 95.4):
        report(f"plate under stack 1, z {z}", plate=True, x=-1.5 * PITCH, z=z, grip=4.0, clamp=1.8, shelf=0)
    for theta, z in ((0, 10), (20, 10), (40, 10), (60, 10), (80, 15), (107, 20), (107, 0)):
        report(f"plate on its way, theta {theta}", plate=True, x=-357.5, z=z, theta=theta, grip=4.0)
        report(f"plate on its way right, theta {-theta}", plate=True, x=357.5, z=z, theta=-theta, grip=4.0)
    for theta, z in ((60, 10), (75, 60), (75, 104), (90, 35), (107, 20)):       # it swings 140 mm further in, then drives over the place
        report(f"plate swings, theta {theta}, z {z}", plate=True, x=-217.5, z=z, theta=theta, grip=4.0)
    for value in (0.5, 1):
        report(f"clamps {value}", clamp=1.8 * value)
        report(f"shelves {value}", shelf=5 * value)
        report(f"both {value}", clamp=1.8 * value, shelf=5 * value)
if "--render" in bt.arguments():
    pictures = {"front": ((0, 6), {}), "corner": ((35, 18), {}), "back": ((205, 14), {}),
                "hand_over": ((-25, 14), dict(x=-357.5, z=0.5, theta=107, grip=4.0)),
                "at_stack_1": ((20, 10), dict(x=-1.5 * PITCH, z=95.4, grip=4.0))}
    for file, (view, pose) in pictures.items():
        things = posed(**pose)
        extra = [held_plate(pose["x"], pose["z"], pose.get("theta", 0))] if pose else []
        bt.render(HERE / "preview" / f"{file}.png", view, list(things.values()) + extra, samples=128)
        bt.delete(*extra)
        bt.delete(*[thing for name, thing in things.items() if name != "body"])
bt.measure(HERE)
