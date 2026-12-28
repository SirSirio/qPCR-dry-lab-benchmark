"""Builds the GLB files of the Opentrons OT-2 from spec.json. Start it with Blender, see ../common/README.md.

    blender --background --factory-startup --python-exit-code 1 --python build.py -- [--render] [--check]

Frame of the machine: x = 0 is the left side, y = 0 the front of the closed door, z = 0 the table. The deck starts at
(0, 4.8, 63) and is exactly PyLabRobot's OTDeck. The gantry is drawn at home: right, back, both mounts up.
All sizes that can be seen or touched come from spec.json; numbers here are only roundings, small gaps and hidden things.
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
W, DEEP, TOP = spec["size"]
FRONT, DECK = v["frame front"], v["deck height"]                    # front of the metal frame, upper face of the deck
SLOT_X, SLOT_Y = v["slot 1 corner on the deck"][0], v["slot 1 corner on the deck"][1] + FRONT
MOVES = {motion["part"]: motion for motion in spec["motions"]}
RIGHT = MOVES["carriage"]["drawn_at"]                               # x of the nozzles on the right mount, at home
LEFT = RIGHT + v["left mount from right mount"]
MIDDLE = (LEFT + RIGHT) / 2
ROW = MOVES["beam"]["drawn_at"] + FRONT                             # y of the middle of the eight nozzles, at home

bt.start()
BLACK = bt.paint("frame_black", (0.021, 0.021, 0.022), roughness=0.55, shine=0.45)
POST = bt.paint("post_black", (0.012, 0.012, 0.0125), roughness=0.6, shine=0.3)
ALU = bt.paint("satin_aluminium", (0.50, 0.505, 0.515), metallic=0.45, roughness=0.42)
DECKALU = bt.paint("deck_aluminium", (0.40, 0.405, 0.41), metallic=0.5, roughness=0.46)
RIDGE = bt.paint("ridge_aluminium", (0.64, 0.645, 0.65), metallic=0.35, roughness=0.35)
DEEPALU = bt.paint("engraved_aluminium", (0.20, 0.203, 0.207), metallic=0.4, roughness=0.55)
COVER = bt.paint("cover_aluminium", (0.55, 0.553, 0.56), metallic=0.4, roughness=0.40)
SHADE = bt.paint("inner_aluminium", (0.27, 0.272, 0.277), metallic=0.35, roughness=0.55)
SPRING = bt.paint("spring_steel", (0.035, 0.034, 0.033), metallic=0.6, roughness=0.35)
PIPETTE = bt.paint("pipette_black", (0.016, 0.016, 0.017), roughness=0.5, shine=0.4)
PIPETTE2 = bt.paint("pipette_label", (0.026, 0.026, 0.027), roughness=0.35, shine=0.5)
NOZZLE = bt.paint("nozzle_black", (0.010, 0.010, 0.011), roughness=0.35, shine=0.6)
CLEAR = bt.paint("polycarbonate", (0.86, 0.89, 0.91), roughness=0.08, opacity=0.13)
EDGE = bt.paint("polycarbonate_edge", (0.62, 0.69, 0.72), roughness=0.2, opacity=0.45)
RIBBON = bt.paint("ribbon_cable", (0.36, 0.365, 0.37), roughness=0.6)
BLUE = bt.paint("ring_blue", (0.02, 0.22, 0.80), roughness=0.3, glow=0.9)
DROP = bt.paint("drop_blue", bt.from_hex("#3f7fb5"), roughness=0.4)
INK = bt.paint("print_dark", (0.022, 0.022, 0.023), roughness=0.6, shine=0.4)
PRINT = bt.paint("print_light", (0.62, 0.62, 0.62), roughness=0.7)
YELLOW = bt.paint("sign_yellow", (0.80, 0.55, 0.01), roughness=0.5)
STRIP = bt.paint("led_strip", (0.58, 0.57, 0.52), roughness=0.5)
LIGHT = bt.paint("led_light", (0.80, 0.80, 0.76), roughness=0.4, glow=1.0)
done = {}                                                           # name -> what was exported, for pictures and checks


def export(name, things, clear=(), corner=None):
    """Write NAME.glb with its corner at the lowest x, y, z of what is drawn. That corner goes into spec.json as "at"."""
    low, _ = bt.bounds(*things, *clear)
    at = corner or [round(c, 2) for c in low]
    done[name] = bt.export(name, [*things, *clear], HERE / f"{name}.glb", origin=at)
    return done[name]


def both(things, at=W / 2):
    """The same things again on the other side."""
    return [*things, *[bt.mirror(thing, "x", at) for thing in things]]


def rounded(low_y, high_y, low_z, high_z, radius, steps=10):
    """The outline of a rounded rectangle in y, z."""
    points = []
    for cy, cz, first in ((high_y - radius, high_z - radius, 0), (low_y + radius, high_z - radius, 90),
                          (low_y + radius, low_z + radius, 180), (high_y - radius, low_z + radius, 270)):
        for step in range(steps + 1):
            angle = math.radians(first + 90 * step / steps)
            points.append((cy + radius * math.cos(angle), cz + radius * math.sin(angle)))
    return points


# ------------------------------------------------------------------------------------------- body: the two side frames
body, glass = [], []
wide, sheet, foot = v["side frame width"], v["side frame sheet"], v["side frame bottom"]
radius, window = v["side frame corner radius"], v["side window"]
side = bt.extrude("side frame", rounded(FRONT, DEEP, foot, TOP, radius), wide, (0, 0, 0), "x", material=BLACK)
bt.cut(side, bt.extrude("hollow", rounded(FRONT + sheet, DEEP - sheet, foot + sheet, TOP - sheet, radius - sheet), wide,
                        (sheet + 0.5, 0, 0), "x"), inside=POST)
bt.cut(side, bt.extrude("window", rounded(*window, v["side window corner radius"], 6), 20, (-5, 0, 0), "x"), inside=BLACK)
bt.soften(side, 0.7, 1, 50)
sides = [side]
front_y, back_y, low_z, high_z = v["side cover screws"]
for y in (front_y, back_y):
    for z in (low_z, high_z):
        sides.append(bt.screw((0.1, y, z), "-x", 2.2, 0.5, "dark_metal"))
outline = v["corner post outline"]
for turned in (False, True):                                        # the post in the front and in the back corner
    points = [(x, FRONT + y if not turned else DEEP - y) for x, y in outline]
    post = bt.extrude("corner post", points, v["front strip lower edge"] - DECK, (0, 0, DECK), "z", 0.0, POST)
    sides.append(post)
    for z in (150, 300, 420):
        sides.append(bt.screw((24.5, FRONT + 32.5 if not turned else DEEP - 32.5, z), (0.56, 0.83 if not turned else -0.83, 0), 3.4, 1.4, "dark_metal"))
body += both(sides)
pane = bt.box("side pane", (3, window[1] - window[0] + 20, window[3] - window[2] + 6), (2.6, window[0] - 10, window[2] - 3), material=CLEAR)
glass += both([pane])

# ---------------------------------------------------------------------------- aluminium strips at the front and at the back
crest, strip_low, low = v["aluminium crest"], v["front strip lower edge"], v["aluminium bottom"]
roof_front, roof_back = v["roof window"]
inner = (wide + 0.4, W - 2 * wide - 0.8)
bend = 33


def hook(sign, y0, to_y, z0):
    """Bent sheet: up the front, round the corner, back along the top. sign = 1 front, -1 back."""
    outside = [(y0, z0), (y0, crest - bend)]
    outside += [(y0 + sign * bend * (1 - math.cos(math.radians(a))), crest - bend + bend * math.sin(math.radians(a))) for a in range(9, 91, 9)]
    outside.append((to_y, crest))
    inside = [(to_y, crest - 2), *[(y0 + sign * (2 + (bend - 2) * (1 - math.cos(math.radians(a)))),
                                   crest - bend + (bend - 2) * math.sin(math.radians(a))) for a in range(90, -1, -9)], (y0 + sign * 2, z0)]
    return outside + inside


alu_front = FRONT + 0.4
body.append(bt.extrude("top strip", hook(1, alu_front, roof_front + 6, strip_low), inner[1], (inner[0], 0, 0), "x", 0, ALU))
body.append(bt.extrude("back strip", hook(-1, DEEP - 0.6, roof_back - 6, 610), inner[1], (inner[0], 0, 0), "x", 0, ALU))
for y, sign in ((alu_front, 1), (DEEP - 0.6, -1)):                  # the aluminium below the deck, bent under the machine
    curve = [(y, DECK - 6.8), (y, low + bend)]
    curve += [(y + sign * bend * (1 - math.cos(math.radians(a))), low + bend - bend * math.sin(math.radians(a))) for a in range(9, 91, 9)]
    curve += [(y + sign * 60, low), (y + sign * 60, low + 2), (y + sign * bend, low + 2), (y + sign * 2.5, low + bend), (y + sign * 2.5, DECK - 6.8)]
    body.append(bt.extrude("bottom strip", curve, inner[1], (inner[0], 0, 0), "x", 0, ALU))
body.append(bt.box("bottom plate", (W - 2 * sheet - 2, DEEP - FRONT - 2 * bend, 2), (sheet + 1, FRONT + bend, low + 0.4), material="dark_grey"))
roof = bt.box("roof", (W - 2 * wide - 6, roof_back - roof_front, 3), (wide + 3, roof_front, crest - 1.9), material=CLEAR)
glass.append(roof)
for x in (wide + 4, W - wide - 16):
    for y in (roof_front + 6, roof_back - 14):
        body.append(bt.box("roof clip", (12, 8, 4), (x, y, crest + 0.6), 0.8, material=POST))

left, right, base, tall = v["print opentrons"]
word = bt.text("opentrons", tall * 0.98, (0, 0, 0), "z", up="y", align="left", bold=0.55, material=INK, font="Inter.woff2", detail=3)
(x0, y0, _), (x1, y1, _) = bt.bounds(word)
bt.scale(word, ((right - left) / (x1 - x0), 1, 1), (x0, 0, 0))
bt.move(word, (left - x0, tall / 2, 0))
for vertex in word.data.vertices:                                   # lay the word over the bend of the strip
    x, up, out = vertex.co
    z = base + up
    turn = math.asin(max(0.0, min(1.0, (z - (crest - bend)) / bend)))
    r = bend + out
    vertex.co = (x, alu_front + bend - r * math.cos(turn), crest - bend + r * math.sin(turn) if turn > 0 else z)
body.append(word)

# ---------------------------------------------------------------------------------------------------------------- deck
deck = []


def slot(x, y, z=0.0):
    """A place counted from the corner of slot 1, in the frame of the machine."""
    return SLOT_X + x, SLOT_Y + y, DECK + z


plate_z, thick = DECK - v["deck plate thickness"], v["deck plate thickness"]
fixed = bt.box("fixed deck", (W - 2 * sheet - 1.6, DEEP - FRONT - 2 * sheet - 1.2, thick), (sheet + 0.8, FRONT + sheet + 0.6, plate_z), material=DECKALU)
sliding = [(SLOT_X + x, SLOT_Y + y) for x, y in v["sliding deck outline"]]


def soft_corners(points, radius, steps=5):
    result = []
    for i, here in enumerate(points):
        before, after = points[i - 1], points[(i + 1) % len(points)]
        one = [(a - b) for a, b in zip(before, here)]
        two = [(a - b) for a, b in zip(after, here)]
        one = [c / math.hypot(*one) * radius for c in one]
        two = [c / math.hypot(*two) * radius for c in two]
        centre = [h + a + b for h, a, b in zip(here, one, two)]
        for step in range(steps + 1):
            t = math.radians(90 * step / steps)
            result.append(tuple(c - b * math.cos(t) - a * math.sin(t) for c, a, b in zip(centre, one, two)))
    return result


grow = [(-0.5, -4), (0.5, -4), (0.5, 0.5), (0.5, 0.5), (0.5, 0.5), (-0.5, 0.5)]
bt.cut(fixed, bt.extrude("gap", soft_corners([(x + a, y + b) for (x, y), (a, b) in zip(sliding, grow)], 5), 40, (0, 0, plate_z - 10), "z"), inside="dark_inside")
deck.append(fixed)
plate = bt.extrude("sliding deck", soft_corners(sliding, 5), thick, (0, 0, plate_z), "z", 0.5, DECKALU)
hx0, hy0, hx1, hy1 = v["deck handle"]
bt.cut(plate, bt.plate("handle", (hx1 - hx0, hy1 - hy0, 20), slot(hx0, hy0, -4.2), corner=14, edge=0), inside=DEEPALU)
bt.cut(plate, bt.plate("handle", (hx1 - hx0 - 3, hy1 - hy0 - 3, 20), slot(hx0 + 1.5, hy0 + 1.5, -12), corner=12.5, edge=0), inside="dark_inside")
deck.append(plate)
for x, y in v["deck screws"]:
    deck.append(bt.cylinder("washer", 6.1, 0.5, slot(x, y, -0.2), edge=0.2, sides=24, material=RIDGE))
    deck.append(bt.screw(slot(x, y, 0.3), "z", 2.6, 0.5, "dark_metal", "y"))

ridge, (long, short), high = v["ridge width"], v["ridge lengths"], v["ridge height"]
px, py = v["slot pitch"]
sx, sy = v["slot size"]
(gap0, gap1), (hole0, hole1) = v["clip from the right end of a ridge"], v["clip from the front end of a ridge"]
ridges, springs = [], []


def bar(size, x, y):
    ridges.append(bt.box("ridge", (*size, high + 0.2), slot(x, y, -0.2), 0.7, 1, RIDGE, edges="top"))


def along_x(x, y, spring):
    """The ridge in front of a slot, or behind the last one (without a spring)."""
    if not spring:
        return bar((long, ridge), x, y)
    bar((long - gap1, ridge), x, y)
    bar((gap0, ridge), x + long - gap0, y)
    springs.append(bt.box("spring", (gap1 - gap0 - 0.6, ridge * 0.62, high * 0.8), slot(x + long - gap1 + 0.3, y + 0.5, -0.1), 0.6, 1, SPRING))


def along_y(x, y, spring):
    """The ridge beside a slot."""
    if not spring:
        return bar((ridge, short), x, y)
    bar((ridge, short - hole1), x, y + hole1)
    bar((ridge, hole0), x, y)
    springs.append(bt.box("spring", (ridge * 0.62, hole1 - hole0 - 0.6, high * 0.8), slot(x + 0.5, y + hole0 + 0.3, -0.1), 0.6, 1, SPRING))


ends_x, ends_y = (sx - long) / 2, (sy - short) / 2
for row in range(5):
    for column in range(3):
        if row == 4 and column == 2:
            continue
        along_x(column * px + ends_x, row * py - ridge, row < 4 and not (row == 3 and column == 2))
for row in range(4):
    for column in range(4):
        if row == 3 and column == 3:
            continue
        along_y(column * px - ridge, row * py + ends_y, column > 0)
deck += [bt.join("ridges", ridges), bt.join("springs", springs)]

for number in range(1, 12):                                         # the engraved numbers, 31 mm high
    column, row = (number - 1) % 3, (number - 1) // 3
    digits = bt.text(str(number), 30.5, slot(column * px + 63.9, row * py + 45, 0), "z", up="y", thick=0.12, bold=2.6, material=DEEPALU, detail=2)
    inside = bt.text(str(number), 30.5, slot(column * px + 63.9, row * py + 45, 0.06), "z", up="y", thick=0.12, bold=0.2, material=DECKALU, detail=2)
    deck += [digits, inside]
body += deck

a, b, c, d = v["door stop"]
stop = bt.box("door stop", (b - a, d - c, v["door stop height"]), (a, FRONT + c, DECK), 2.5, 2, POST)
body += both([stop, bt.box("switch", (8, 2, 7), (52.1, FRONT + 1.0, DECK + 8), 0.5, material=BLACK)])

x, y, z = 545, alu_front, 41                                        # the yellow sign on the front, seen on the real machine
sign = bt.extrude("sign", [(-9, -7.5), (9, -7.5), (0, 8.1)], 0.3, (x, y - 0.3, z), "y", 0, YELLOW)
rim = bt.extrude("sign", [(-10.4, -8.4), (10.4, -8.4), (0, 9.7)], 0.2, (x, y - 0.2, z), "y", 0, "print_black")
body += [rim, sign, bt.text("!", 8.5, (x, y - 0.3, z - 1.6), bold=0.7)]

# ---------------------------------------------------------------------------- button, feet, window at the front, connectors
x, z, size = v["button"]
body += [bt.revolve("button ring", [(6.8, 0), (size / 2, 0), (size / 2, 1.6), (size / 2 - 1.6, 2.6), (9.9, 2.6), (9.4, 1.5), (6.8, 1.5)],
                    (x, FRONT, z), "-y", 40, material="brushed_steel"),
         bt.cylinder("button", 7.2, 2.2, (x, FRONT, z), "-y", 0.5, 32, material="brushed_steel"),
         bt.tube("button light off", 9.5, 7.2, 1.7, (x, FRONT, z), "-y", sides=40, material="lamp_off")]
feet = v["feet"]
body.append(bt.feet(feet, 14, foot + sheet + 1))
body.append(bt.join("foot screws", [bt.cylinder("rod", 5, 8, (x, y, foot - 5), sides=16, material="dark_metal") for x, y in feet]))

x0, x1, z0, z1 = v["window"]
glass_thick = v["window thickness"]


def pane_front(name, z_low, z_high, round_top, notch=None):
    """A clear pane in front of the machine, with a line of brighter plastic on its rim."""
    r = 11.0
    points = [(x0, z_low), (x1, z_low)] if not notch else [(x0, z_low), *notch, (x1, z_low)]
    if round_top:
        points += [(x1 - r + r * math.cos(math.radians(a)), z_high - r + r * math.sin(math.radians(a))) for a in range(0, 91, 15)]
        points += [(x0 + r + r * math.cos(math.radians(a)), z_high - r + r * math.sin(math.radians(a))) for a in range(90, 181, 15)]
    else:
        points += [(x1, z_high), (x0, z_high)]
    thing = bt.extrude(name, points, glass_thick, (0, 0.1, 0), "y", 0, CLEAR)
    thing.data.materials.append(bt.material(EDGE))
    for face in thing.data.polygons:
        if abs(face.normal.y) < 0.5:
            face.material_index = 1
    return thing


glass.append(pane_front("window", z0 + 0.4, z1, True))
s0, s1, sz = v["window screws"]
for x in (s0, s1):
    body.append(bt.cylinder("washer", 6.2, 1.0, (x, 0.3, sz), "-y", 0.3, 24, material=RIDGE))
    body.append(bt.screw((x, -0.5, sz), "-y", 3.4, 0.9, "brushed_steel"))
h0, h1 = v["hinge x"]
hz0, hz1 = v["hinge z"]
axis_z, axis_y = MOVES["door"]["pivot"][2], MOVES["door"]["pivot"][1]


def hinge_leaf(z_low, z_high, knuckles):
    """One half of a hinge: a plate on the pane, its knuckles on the axis, two screws."""
    pieces = [bt.box("leaf", (h1 - h0, 3.4, z_high - z_low), (h0, -3.4, z_low), 0.8, 1, POST)]
    for first, last in knuckles:
        pieces.append(bt.cylinder("knuckle", 3.3, last - first, (first, axis_y, axis_z), "x", 0.4, 20, material=POST))
        near = z_low if z_low > axis_z else z_high
        pieces.append(bt.box("web", (last - first, 3.0, abs(near - axis_z) + 1), (first, -3.3, min(near, axis_z) - (0 if near > axis_z else 1)), material=POST))
    middle = (z_low + z_high) / 2
    for x in (h0 + 6, h1 - 6):
        pieces.append(bt.screw((x, -3.3, middle), "-y", 3.3, 1.1, "dark_metal"))
    return pieces


body += both(hinge_leaf(axis_z + 5.2, hz1, [(h0, h0 + 9), (h1 - 9, h1)]))

# the back: electronics box with vents at the top left, clear pane, connectors on the left side
e0, e1, ez = v["electronics box"]
box = bt.plate("electronics", (e1 - e0 + 1, 24, crest - 40 - ez), (e0, DEEP - 26, ez), corner=14, axis="y", segments=6, material=POST)
body.append(box)
hub = bt.box("usb hub", (92, 14, 22), (e0 + 36, DEEP - 39.5, ez + 1), 2, 2, POST)
body.append(hub)
for i in range(4):
    x = e0 + 46 + i * 22.5
    body.append(bt.box("usb", (13, 6, 0.4), (x, DEEP - 37, ez + 0.8), material="dark_metal"))
    body.append(bt.text(f"USB-{i + 1}", 3.0, (x + 6.5, DEEP - 39.5, ez + 14), material=PRINT, detail=1))
louvres = []
for i in range(15):
    louvres.append(bt.turn(bt.box("vent", (3, 0.6, 26), (e0 + 40 + i * 9.5, DEEP - 2.4, ez + 60), material="dark_inside"), 35, "y", (e0 + 41 + i * 9.5, 0, ez + 73)))
body.append(bt.join("vents", louvres))
back_pane = bt.box("back pane", (W - 2 * wide + 8, 3, 610 - DECK), (wide - 4, DEEP - 5.4, DECK), material=CLEAR)
bt.cut(back_pane, bt.box("away", (e1 - e0 + 20, 20, 300), (e0 - 20, DEEP - 15, ez + 6)))
glass.append(back_pane)
for z, size in ((205, (0.8, 13, 26)), (149, (0.8, 14, 14))):        # power switch and network on the left side, near the back
    body.append(bt.box("connector", size, (-0.35, 535 - size[1] / 2, z), 0.3, material="dark_grey" if z > 200 else "light_grey"))
body.append(bt.box("rocker", (0.9, 9, 20), (-0.45, 530.5, 208), 0.4, material=POST))
body.append(bt.box("network", (0.4, 10, 9), (-0.45, 530, 151), material="dark_inside"))
body.append(bt.tube("power", 8, 6.2, 0.45, (0.05, 535, 131), "-x", sides=32, material="dark_metal"))
body.append(bt.cylinder("power", 6.2, 0.3, (0.05, 535, 131), "-x", sides=24, material="dark_inside"))

# ------------------------------------------------------------------------------- body: what carries the gantry on both sides
shelf_x, shelf_low, shelf_high = v["gantry shelf"]
rail_low, rail_high = v["gantry upper rail"]
panel_low, panel_high = v["side panel"]
y0, y1 = FRONT + 56, DEEP - 56
rails = [bt.box("side panel", (1.5, DEEP - FRONT - 20, panel_high - panel_low), (6.2, FRONT + 10, panel_low), material=SHADE),
         bt.box("shelf", (shelf_x - 6.2, y1 - y0, 1.8), (6.2, y0, shelf_low), material=SHADE),
         bt.box("lip", (1.8, y1 - y0, shelf_high - shelf_low), (shelf_x - 1.8, y0, shelf_low), 0.4, 1, ALU),
         bt.box("upper rail", (12, y1 - y0, rail_high - rail_low), (14, y0, rail_low), 0.8, 1, SHADE),
         bt.box("steel rail", (6, y1 - y0, 7), (26, y0, rail_low + 7), 0.6, 1, "brushed_steel"),
         bt.box("groove", (0.4, y1 - y0, 3), (25.8, y0, rail_high - 6), material="dark_inside"),
         bt.box("bracket", (31, 3, 110), (7, y0 - 3, shelf_low), 1, material=POST),
         bt.box("bracket", (31, 3, 110), (7, y1, shelf_low), 1, material=POST),
         bt.box("belt", (6, y1 - y0 - 24, 1.5), (30, y0 + 12, rail_high + 12), material="rubber"),
         bt.box("belt", (6, y1 - y0 - 24, 1.5), (30, y0 + 12, rail_high + 26), material="rubber"),
         bt.cylinder("pulley", 7.6, 9, (28.5, y0 + 14, rail_high + 19.8), "x", 0.6, 24, material=ALU),
         bt.cylinder("pulley", 7.6, 9, (28.5, y1 - 14, rail_high + 19.8), "x", 0.6, 24, material=ALU),
         bt.box("strip carrier", (8, y1 - y0 - 6, 7), (shelf_x - 12, y0 + 3, shelf_low - 7), 1, 1, ALU),
         bt.box("light strip", (5, y1 - y0 - 14, 0.6), (shelf_x - 10.5, y0 + 7, shelf_low - 7.4), material=STRIP)]
chips = [bt.box("chip", (2.4, 3.4, 0.4), (shelf_x - 9.2, y0 + 12 + i * 16.6, shelf_low - 7.7), material="lamp_off") for i in range(27)]
body += both([*rails, bt.join("chips", chips)])
body.append(bt.box("camera", (26, 14, 20), (W / 2 - 13, FRONT + 16, strip_low - 6), 2, 2, POST))
body.append(bt.cylinder("lens", 4.2, 3, (W / 2, FRONT + 27, strip_low - 5.5), (0, 0.45, -0.9), 0.6, 24, material="screen"))

glow = [bt.box("glow", (4.4, y1 - y0 - 15, 0.5), (shelf_x - 10.2, y0 + 7.5, shelf_low - 8.4), material=LIGHT)]
export("body", body, glass, (0, 0, 0))
export("lights", both(glow))
x, z, _ = v["button"]
export("button_light", [bt.tube("ring", 9.35, 7.3, 0.4, (x, FRONT - 1.75, z), "-y", sides=40, material=BLUE)])

# ---------------------------------------------------------------------------------------------------------------- door
door_low = v["door bottom"]
door = [*both(hinge_leaf(hz0, axis_z - 5.2, [(h0 + 9.4, h1 - 9.4)]))]
c0, c1, cz0, cz1 = v["door corner piece"]
door += both([bt.box("corner piece", (c1 - c0, 3.2, cz1 - cz0), (c0, -3.1, cz0), 0.9, 1, POST)])
export("door", door, [pane_front("door", door_low, axis_z - 0.4, False, [tuple(p) for p in v["door handle notch"]])])

# ---------------------------------------------------------------------------------------------------------------- beam
bx0, bx1, bz0, bz1 = v["beam face"]
face_y = ROW + v["beam face behind the nozzles"]
deep = v["beam depth"]
beam = [bt.box("beam face", (bx1 - bx0, 2, bz1 - bz0), (bx0, face_y, bz0), 0.9, 2, COVER),
        bt.box("beam foot", (bx1 - bx0, 34, 2), (bx0, face_y, bz0), 0.9, 2, COVER),
        bt.box("beam", (bx1 - bx0 - 20, deep - 14, 40), (bx0 + 10, face_y + 6, bz0 + 24), 1.5, 1, SHADE),
        bt.box("beam groove", (bx1 - bx0 - 30, 6, 0.4), (bx0 + 15, face_y + 14, bz0 + 63.8), material="dark_inside"),
        bt.box("X rail", (bx1 - bx0 - 40, 9, 7), (bx0 + 20, face_y + 24, bz0 + 63.5), 0.6, 1, "brushed_steel")]
for x in (bx0 - 0.5, bx1 - 2.5):                                    # black end pieces and the rollers on the side rails
    beam.append(bt.box("end piece", (3, deep - 8, bz1 - bz0 + 6), (x, face_y + 3, bz0 + 2.5), 1, 1, POST))
arms = [bt.box("arm", (10, 40, 14), (33.4, face_y + 12, rail_low + 1), 1, 1, POST),
        bt.box("truck", (7, 34, 12), (32.4, face_y + 15, rail_low + 4.6), 1, 1, "dark_metal"),
        bt.box("belt clamp", (9, 16, 5), (31, face_y + 24, rail_high + 10.4), 0.6, 1, POST),
        bt.box("clamp arm", (4, 10, 32), (40, face_y + 27, rail_low + 6), 0.6, 1, POST)]
bt.cut(arms[1], bt.box("rail hole", (4.4, 60, 7.8), (28, face_y, rail_low + 6.6)), inside=POST)
beam += both(arms)
m0, m1, mz0, mz1 = v["X motor"]
shaft_z, shaft_y = v["drive shaft height"] + 3, face_y + 46
beam += [bt.box("motor", (m1 - m0 - 14, 42, 42), (m0 + 6, shaft_y - 21, shaft_z - 14), 2, 1, "black_plastic"),
         bt.box("motor end", (6, 42, 42), (m0, shaft_y - 21, shaft_z - 14), 2, 1, ALU),
         bt.box("motor plate", (6, 44, 45), (m1 - 8, shaft_y - 22, shaft_z - 15), 1, 1, ALU),
         bt.cylinder("coupling", 9, 22, (m1 + 6, shaft_y, shaft_z + 4), "x", 1, 28, material=ALU),
         bt.cylinder("shaft", 4, bx1 - m1 - 30, (m1 - 2, shaft_y, shaft_z + 4), "x", 0.4, 20, material="brushed_steel"),
         bt.box("bearing", (5, 26, 50), (bx1 - 34, shaft_y - 13, bz1 - 6), 1, 1, POST)]
for x in (m1 + 12, m1 + 20):
    beam.append(bt.tube("coupling slit", 9.05, 8, 0.8, (x, shaft_y, shaft_z + 4), "x", sides=28, material="dark_inside"))
beam += [bt.box("X belt", (bx1 - bx0 - 60, 6, 1.4), (bx0 + 30, face_y + 10, bz1 - 9), material="rubber")]
export("beam", beam)

# ------------------------------------------------------------------- flat cable along the left side; its bend goes half the way
loop_x, loop_r, run = 27.5, 24.0, 92.0
zc = (shelf_low + rail_low) / 2 + 3
bend_y = 232.0
outline = [(bend_y + run, zc + loop_r)] + [(bend_y - loop_r * math.sin(math.radians(a)), zc + loop_r * math.cos(math.radians(a))) for a in range(0, 181, 10)] \
    + [(bend_y + run, zc - loop_r)]
back = [(bend_y + run, zc - loop_r + 0.8)] + [(bend_y - (loop_r - 0.8) * math.sin(math.radians(a)), zc + (loop_r - 0.8) * math.cos(math.radians(a))) for a in range(180, -1, -10)] \
    + [(bend_y + run, zc + loop_r - 0.8)]
export("cable", [bt.extrude("flat cable", outline + back, 9, (loop_x - 4.5, 0, 0), "x", 0, RIBBON)])

# ------------------------------------------------------------------------------------------------- carriage with its cover
half, cz_low, cz_top = v["carriage cover width"] / 2, v["carriage cover bottom"], v["carriage cover top"]
cover_y, cover_deep = ROW - v["carriage cover front before the nozzles"], v["carriage cover depth"]
shell = bt.box("cover", (2 * half, cover_deep, cz_top - cz_low), (MIDDLE - half, cover_y, cz_low), 3.0, 3, COVER, edges="z")
bt.cut(shell, bt.box("hollow", (2 * half - 3.2, cover_deep, cz_top - cz_low + 20), (MIDDLE - half + 1.6, cover_y + 1.6, cz_low - 10)), inside=SHADE)
# above the lower edge of the beam the cover ends in front of it
bt.cut(shell, bt.box("beam room", (2 * half + 10, 60, 400), (MIDDLE - half - 5, face_y - 1.4, bz0 - 5)), inside=SHADE)
carriage = [shell]
ring_z, outer, inner_r = v["carriage logo ring"]
at = (MIDDLE, cover_y, ring_z)
carriage.append(bt.on_surface(bt.tube("logo ring", outer, inner_r, 0.35, (0, 0, -0.05), sides=72, start=98, end=442, material=INK), at))
drop = [(17.2 * math.sin(math.radians(t)), -4.2 - 0 + -17.2 * math.cos(math.radians(t))) for t in range(-118, 119, 8)]
drop.append((0, 21.5))
carriage.append(bt.on_surface(bt.extrude("drop", [(x * 0.82, y * 0.82) for x, y in drop], 0.4, (0, 0, -0.05), "z", 0, INK), at))
inner_drop = [(13.2 * math.sin(math.radians(t)), -4.2 - 13.2 * math.cos(math.radians(t))) for t in range(-78, 96, 8)]
wave = [(11.5, 1.5), (8.5, 4.2), (4.5, 3.2), (0.5, -1.0), (-4.5, -4.6), (-9.5, -5.2)]
carriage.append(bt.on_surface(bt.extrude("water", [(x * 0.82, y * 0.82) for x, y in inner_drop + wave], 0.5, (0, 0, -0.05), "z", 0, DROP), at))
roof_plate = bt.box("top plate", (2 * half - 8, 72, 3), (MIDDLE - half + 4, cover_y + 4, cz_top - 8), material=SHADE)
wall = bt.box("back plate", (2 * half - 8, 3, cz_top - 8 - bz1 - 14), (MIDDLE - half + 4, face_y - 6, bz1 + 14), material=SHADE)
carriage += [roof_plate, wall,
             bt.box("over the beam", (92, 52, 6), (MIDDLE - 46, face_y - 6, bz1 + 34), 1, 1, ALU) if False else
             bt.box("rail truck", (60, 22, 10), (MIDDLE - 30, face_y + 18, bz0 + 67.5), 1, 1, "dark_metal")]
bt.cut(carriage[-1], bt.box("rail hole", (80, 10.6, 5), (MIDDLE - 40, face_y + 23.2, bz0 + 66.5)), inside=POST)
carriage.append(bt.box("carrier", (60, 24 + 4, 4), (MIDDLE - 30, face_y - 4, bz0 + 77.6), 0.6, 1, ALU))
for sign, x in ((-1, LEFT), (1, RIGHT)):                            # rails of the mounts, motors on top
    rail_x = x + sign * 35.2
    carriage.append(bt.box("Z rail", (4, 9, bz0 - 14 - cz_low + 90), (rail_x - 2, ROW - 4.5, cz_low + 8), 0.5, 1, "brushed_steel"))
    carriage.append(bt.box("Z rail base", (6.6, 26, bz0 - 14 - cz_low + 90), (x + sign * 42.4 - 3.3 - (1.6 if sign > 0 else -1.6), ROW - 13, cz_low + 8), 0.6, 1, SHADE))
    carriage.append(bt.box("Z motor", (30, 36, 34), (x + sign * 28 - 15, ROW - 20, cz_top - 44), 2, 1, "black_plastic"))
export("carriage", carriage)

# ------------------------------------------------------------------------------- mounts: plate, black cover, flat cable, screws
mount_low = DECK + v["P20 nozzle heights"][1] + v["mount cover bottom over the P20 nozzles"]
thickness = v["mount cover thickness"]
top = DECK + v["P20 nozzle heights"][1] + v["P20 height"] - 6


def mount(name, x, sign):
    """sign = -1: the plate stands on the left of the pipette."""
    face = x + sign * 16.2                                          # the pipette ends 16 mm from its nozzles
    profile = [(0, mount_low + 16), (thickness - 4, mount_low + 34), (thickness, mount_low + 40), (thickness, top), (0, top)]
    points = [(face + sign * a, z) for a, z in profile]
    cover = bt.extrude("mount cover", points, 52, (0, ROW - 26, 0), "y", 1.2, POST)
    lower = bt.extrude("mount", [(face, mount_low), (face + sign * 7, mount_low), (face + sign * 9, mount_low + 4), (face + sign * 9, mount_low + 24), (face, mount_low + 24)],
                       34, (0, ROW - 17, 0), "y", 0.8, POST)
    wheel_x, z = face + sign * 1.5, mount_low + 74                  # clear plastic with the two upper screws, white flat cable around it
    ring = bt.tube("flat cable", 15.5, 14.7, 9, (face + sign * 2, ROW - 31, z), "x" if sign > 0 else "-x", sides=40, material=RIBBON)
    hub = bt.cylinder("clear plastic", 6.5, 9, (face + sign * 2, ROW - 31, z), "x" if sign > 0 else "-x", 0.6, 24, material=EDGE)
    screw = bt.screw((face + sign * 11, ROW - 31, z), "x" if sign > 0 else "-x", 2.8, 1, "brushed_steel")
    truck = bt.box("slider", (3.4, 22, 60), (min(face + sign * thickness, face + sign * (thickness + 3.4)), ROW - 11, mount_low + 90), 0.6, 1, "dark_metal")
    bt.cut(truck, bt.box("rail hole", (4.6, 10, 80), (x + sign * 35.2 - 2.3, ROW - 5, mount_low + 80)), inside=POST)
    export(name, [cover, lower, ring, hub, screw, truck])


mount("mount_left", LEFT, -1)
mount("mount_right", RIGHT, 1)

# ----------------------------------------------- pipettes: the end of the back nozzle at 0, 0, 0; the plate looks to the left (-x)
PITCH = v["nozzle pitch"]
CENTRE = -3.5 * PITCH                                               # y of the middle of the eight nozzles
FACE = v["nozzles from the face"]
BODY_DEEP = v["pipette body"][1]


def pipette(model, high, bottom, seam, radii, plate_screws):
    """One 8-channel GEN2 pipette. All heights are over the end of the nozzles, as in the drawing of the white paper."""
    name, words = model, spec["pipettes"][model]["label"]
    stem, stem_deep = v["pipette stem height"], v["pipette stem depth"]
    shoulder = high - stem
    left = FACE - v["housing thickness"]                            # the housing goes from here to +16
    r_low, r_high = radii

    def stadium(inset, deep, z0, z1, label, colour=PIPETTE, round_r=11.0, edge=1.0):
        lo, hi = left + inset, FACE - inset
        d = deep / 2
        points = [(lo + 3, CENTRE - d), (hi - round_r, CENTRE - d)]
        points += [(hi - round_r + round_r * math.sin(math.radians(t)), CENTRE - d + round_r * (1 - math.cos(math.radians(t)))) for t in range(15, 91, 15)]
        points += [(hi - round_r + round_r * math.cos(math.radians(t)), CENTRE + d - round_r * (1 - math.sin(math.radians(t)))) for t in range(0, 91, 15)]
        points += [(lo + 3, CENTRE + d), (lo, CENTRE + d - 3), (lo, CENTRE - d + 3)]
        return bt.extrude(label, points, z1 - z0, (0, 0, z0), "z", edge, colour)

    upper = stadium(0, BODY_DEEP, seam + 0.5, shoulder, "housing")
    skirt = stadium(0.7, BODY_DEEP - 1.5, bottom, seam, "skirt")
    bt.cut(skirt, stadium(2.6, BODY_DEEP - 6, bottom - 5, bottom + 14, "pocket", round_r=9.5, edge=0), inside=NOZZLE)
    joint = stadium(1.4, BODY_DEEP - 3, seam - 1, seam + 1.5, "joint", "dark_inside")
    neck = bt.box("stem", (31, stem_deep, stem + 4), (-15, CENTRE - stem_deep / 2, shoulder - 4), 2.4, 2, PIPETTE, edges="z")
    front = bt.box("stem front", (25, 1.0, stem - 3), (-12, CENTRE - stem_deep / 2 - 0.5, shoulder + 0.4), 0.4, 1, COVER)
    cap = bt.box("cap", (31.6, stem_deep, 5), (-15.6, CENTRE - stem_deep / 2, high - 5), 1, 1, NOZZLE)
    pieces = [upper, skirt, joint, neck, front, cap]
    # the aluminium plate on the side of the mount, in two pieces with a step, and its screws
    thick = left + FACE                                             # from the housing to the outer face
    low_plate = bt.extrude("plate", [(-FACE, bottom + 17), (left + 0.4, bottom + 14), (left + 0.4, 63), (-FACE + 1.4, 63), (-FACE, 60)], 40, (0, CENTRE - 20, 0), "y", 0.8, COVER)
    high_plate = bt.box("plate", (thick - 1.2, 41, high - 63 - 12), (-FACE + 1.2, CENTRE - 20.5, 63.4), 0.8, 1, COVER)
    pieces += [low_plate, high_plate]
    for y, z in plate_screws:
        pieces.append(bt.cylinder("screw hole", 2.3, 0.4, (-FACE + 0.1 + (1.2 if z > 63 else 0), CENTRE + y, z), "-x", sides=20, material="dark_metal"))
        pieces.append(bt.cylinder("screw hole", 1.4, 0.2, (-FACE - 0.25 + (1.2 if z > 63 else 0), CENTRE + y, z), "-x", sides=6, material="dark_inside"))
    lw, lh, under = v["pipette label"]
    label_z = shoulder - under
    pieces.append(bt.panel("label", lw, lh, (FACE, CENTRE, label_z), "x", thick=0.3, corner=1.2, material=PIPETTE2))
    number, generation = words.split()
    for at, normal, scale in (((FACE + 0.3, CENTRE, label_z), "x", 1.0), ((left - 0.02, CENTRE, bottom + 6.5), "-x", 0.8)):
        side_sign = 1 if normal == "x" else -1
        pieces.append(bt.text(number, 5.4 * scale, (at[0], at[1] - side_sign * 1.0, at[2]), normal, align="right", material=PRINT, bold=0.15, detail=1))
        pieces.append(bt.text(generation, 3.6 * scale, (at[0], at[1] + side_sign * 0.6, at[2] - 0.8 * scale), normal, align="left", material=PRINT, bold=0.35, detail=1))
    nozzles = []
    for i in range(8):
        y = -i * PITCH
        nozzles.append(bt.revolve("nozzle", [(0, 0), (r_low - 0.3, 0), (r_low, 0.4), (r_low + 0.12, 2.4), (r_low - 0.25, 2.7), (r_low - 0.25, 3.4), (r_low + 0.15, 3.7),
                                             (r_high, bottom - 2.2), (r_high + 0.5, bottom - 2), (r_high + 0.5, bottom + 15), (0, bottom + 15)], (0, y, 0), sides=20, material=NOZZLE))
    pieces.append(bt.join("nozzles", nozzles))
    export(name, pieces)
    # ejector: the plate around the nozzles in the lower opening of the housing. It pushes the tips off.
    ejector = stadium(3.3, BODY_DEEP - 7.4, bottom + 0.6, bottom + 4.6, "ejector", PIPETTE2, 8.8, 0.5)
    bt.cut(ejector, bt.join("holes", [bt.cylinder("hole", r_high + 0.9, 20, (0, -i * PITCH, bottom - 5), sides=20) for i in range(8)]), inside=NOZZLE)
    export(name + "_ejector", [ejector, *[bt.cylinder("rod", 1.5, 9.0, (9.5, CENTRE + y, bottom + 4.2), sides=12, material="brushed_steel") for y in (-32, 32)]])
    # plunger: the bar with eight pistons that the motor in the stem moves. Hidden in the housing.
    pistons = [bt.cylinder("piston", 0.5 if r_high < 2.5 else 1.6, 20, (0, -i * PITCH, bottom + 40), sides=10, material="brushed_steel") for i in range(8)]
    export(name + "_plunger", [bt.box("bar", (14, 72, 6), (-7, CENTRE - 36, bottom + 58), 1, 1, ALU), bt.cylinder("spindle", 3, 60, (0, CENTRE, bottom + 63), sides=16, material="brushed_steel"), *pistons])


pipette("p20_multi_gen2", v["P20 height"], *v["P20 housing bottom and seam"], v["P20 nozzle radii"], [(-12, 34), (0, 34), (12, 34), (-12, 88), (12, 88)])
pipette("p300_multi_gen2", v["P300 height"], *v["P300 housing bottom and seam"], v["P300 nozzle radii"], [(-12, 33), (0, 33), (12, 33), (-12, 76), (12, 76)])

boxes = {name + ".glb": [[round(c, 2) for c in corner] for corner in bt.bounds(thing)] for name, thing in done.items()}
if "--boxes" in bt.arguments():
    pathlib.Path(bt.arguments()[bt.arguments().index("--boxes") + 1]).write_text(json.dumps(boxes, indent=1), encoding="utf-8")
bt.measure(HERE)
print("BUILD DONE", sum(bt.triangles(t) for t in done.values()), "triangles")
