"""Builds the GLB files of the plate sealer a4S from spec.json. Start it with Blender, see ../common/README.md.

Everything is drawn in the frame of the machine with x = 0 in the MIDDLE and moved to its place at the end.
The tray is drawn outside first, as it stands in the photos, and then pushed in: closed is the drawn position.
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
MIDDLE, W, REAR, LOW, TOP = v["middle"], v["body half width"], v["body rear"], v["body bottom"], v["height with feet"]
SEAT, TRAVEL = v["seat height"], v["tray travel"]
POST_FRONT, POST_BACK = v["post front"], v["post back"]
FACE, KINK, TOP_BACK = v["fascia half width"], v["fascia kink height"], v["fascia top back"]
OPEN_W, OPEN_LOW, OPEN_TOP = v["opening half width"], v["opening bottom"], v["opening top"]
SLOT_W, SLOT_FRONT, SILL = v["roll slot half width"], v["roll slot front"], v["roll slot sill"]
FONT = "Inter.woff2"  # a plain sans serif, as on the real screen and labels
SHEET = 1.5         # thickness of the painted steel sheets

bt.start()
WHITE = bt.paint("coat_white", bt.from_hex("#c6c5c2"), roughness=0.55, shine=0.6)
GREY = bt.paint("front_grey", bt.from_hex("#8f8e8c"), roughness=0.60)
ZINC = bt.paint("blue_zinc", bt.from_hex("#93a4ae"), metallic=0.5, roughness=0.42)
INSIDE = bt.paint("inside_steel", bt.from_hex("#27333b"), metallic=0.4, roughness=0.6)
DARK_ZINC = bt.paint("dark_zinc", bt.from_hex("#3c4f5b"), metallic=0.55, roughness=0.45)
ALU = bt.paint("cast_aluminium", (0.46, 0.46, 0.45), metallic=0.55, roughness=0.50)
NYLON = bt.paint("white_nylon", bt.from_hex("#dcdcda"), roughness=0.38, shine=0.6)
FILM = bt.paint("film_silver", bt.from_hex("#b3b6b9"), metallic=0.2, roughness=0.30)
FILM_EDGE = bt.paint("film_edge", bt.from_hex("#7a8088"), metallic=0.2, roughness=0.55, shine=0.5)
FILM_EDGE_2 = bt.paint("film_edge_line", bt.from_hex("#8a9098"), metallic=0.2, roughness=0.55, shine=0.5)
CARD = bt.paint("cardboard", bt.from_hex("#a98a63"), roughness=0.85)
RED = bt.paint("arrow_red", bt.from_hex("#8d2f2a"), roughness=0.7)
UI_BACK, UI_BAR, UI_BLUE = (bt.paint("ui_back", bt.from_hex("#1d2330"), roughness=0.25, glow=0.5),
                            bt.paint("ui_bar", bt.from_hex("#1277b8"), roughness=0.25, glow=0.6),
                            bt.paint("ui_blue", bt.from_hex("#114a8c"), roughness=0.25, glow=0.6))
UI_DEEP = {name: bt.paint(f"{name}_deep", bt.from_hex(code), roughness=0.25, glow=0.6)      # lower half of a button: darker, like glass
           for name, code in (("ui_blue", "#0a2f60"), ("ui_green", "#0b5a26"), ("ui_red", "#7f201b"), ("ui_cool", "#154c96"), ("ui_pale", "#4a6683"))}
UI_RIM = bt.paint("ui_rim", bt.from_hex("#2f7fc0"), roughness=0.25, glow=0.6)
UI_GREEN, UI_RED, UI_COOL, UI_PALE = (bt.paint("ui_green", bt.from_hex("#127a35"), roughness=0.25, glow=0.7),
                                      bt.paint("ui_red", bt.from_hex("#b3342c"), roughness=0.25, glow=0.7),
                                      bt.paint("ui_cool", bt.from_hex("#1f6fd0"), roughness=0.25, glow=0.7),
                                      bt.paint("ui_pale", bt.from_hex("#5f7f9c"), roughness=0.25, glow=0.5))
UI_WINDOW, UI_TITLE, UI_TITLE_2 = (bt.paint("ui_window", bt.from_hex("#c3d6e2"), roughness=0.3, glow=0.5), bt.paint("ui_title", bt.from_hex("#a03c52"), roughness=0.3, glow=0.6),
                                   bt.paint("ui_title_error", bt.from_hex("#c01818"), roughness=0.3, glow=0.7))
UI_TEXT, UI_YELLOW, UI_CYAN = (bt.paint("ui_text", (0.8, 0.8, 0.8), roughness=0.4, glow=0.8),
                               bt.paint("ui_yellow", bt.from_hex("#dfe04a"), roughness=0.4, glow=0.8),
                               bt.paint("ui_cyan", bt.from_hex("#27a9ea"), roughness=0.4, glow=0.8))


def block(name, x, y, z, material, radius=0.0, **more):
    """A box between two values on every axis."""
    return bt.box(name, (x[1] - x[0], y[1] - y[0], z[1] - z[0]), (x[0], y[0], z[0]), radius, material=material, **more)


def counter_screw(at, normal, radius=3.0):
    """A small cross-head screw sunk into the sheet, as everywhere on the housing."""
    rim = bt.cylinder("rim", radius + 0.5, 0.25, (0, 0, -0.1), sides=12, material="dark_grey")
    head = bt.cylinder("head", radius, 0.35, (0, 0, -0.1), sides=12, material="brushed_steel")
    cross = [bt.box("cross", s, (-s[0] / 2, -s[1] / 2, 0.22), material="dark_inside") for s in ((radius * 1.1, 0.7, 0.1), (0.7, radius * 1.1, 0.1))]
    return bt.on_surface(bt.join("screw", [rim, head, *cross]), at, normal)


def bright_screw(at, normal, radius, up="z"):
    """A shiny cross-head screw in a round recess, as on the tray and its white bar."""
    pieces = [bt.cylinder("recess", radius + 1.0, 0.15, sides=20, material="mid_grey"), bt.cylinder("head", radius, 0.4, sides=16, material="aluminium")]
    pieces += [bt.box("cross", (w, d, 0.1), (-w / 2, -d / 2, 0.39), material="dark_inside") for w, d in ((radius * 1.3, 0.8), (0.8, radius * 1.3))]
    return bt.on_surface(bt.join("bright screw", pieces), at, normal, up)


def print_on(what, height, at, normal, up="z", align="centre", material="print_black", bold=0.0, detail=1):
    """Flat letters without a back and without sides, 0.3 mm in front of the surface: they look the same and cost little."""
    out = bt._direction(normal)
    return bt.text(what, height, [p + 0.35 * o for p, o in zip(at, out)], normal, up, 0, align, material, bold, detail=detail, font=FONT)


def flat_ring(name, outer, inner, at, axis, material, sides=48):
    """A ring without thickness."""
    def make(b):
        rings = [[b.verts.new((q * math.cos(2 * math.pi * k / sides), q * math.sin(2 * math.pi * k / sides), 0)) for k in range(sides)] for q in (inner, outer)]
        for k in range(sides):
            b.faces.new((rings[0][k], rings[1][k], rings[1][(k + 1) % sides], rings[0][(k + 1) % sides]))
    return bt.on_surface(bt._object(name, make, material), at, axis)


# ---------------------------------------------------------------------------------------------------- housing
body = []
cover = block("cover", (-W, W), (POST_BACK, REAR - 1), (LOW, TOP), WHITE, 1.8, edges="y")
bt.cut(cover, block("inside", (-W + SHEET, W - SHEET), (0, 600), (0, TOP - SHEET), "dark_grey"), inside="dark_grey")
bt.cut(cover, block("roll slot", (-SLOT_W, SLOT_W), (SLOT_FRONT, 600), (200, 300), WHITE), inside=WHITE)
support_y, support_z = v["upper roll support"]
for x in (-SLOT_W - 5, SLOT_W - 5):         # the notches in which the ends of the axle go down
    bt.cut(cover, block("notch", (x, x + 10), (support_y - 7, support_y + 7), (250, 300), WHITE), inside=WHITE)
front, back, bottom, top = v["hatch box"]
bt.cut(cover, block("hatch hole", (-W - 5, -W + 5), (front + 7, back - 7), (bottom + 6, top - 7), WHITE), inside=WHITE)
seat_of_hatch = block("hatch seat", (-W - 5, -W + 1.1), (front, back), (bottom, top), WHITE)
bt.cut(cover, seat_of_hatch, inside=WHITE)
slots = []
for side, groups in ((-1, v["vents left"]), (1, v["vents right"])):
    for first, columns, distance, lowest, rows in groups:
        for c in range(columns):
            for r in range(rows):
                y, z = first + c * distance, lowest + r * v["vent pitch"]
                slots.append(bt.plate("slot", (4, v["vent slot length"], 2.2), (side * W - 2, y, z - 1.1), 1.0, 0, "x", 1))
for first in v["vents top"]:
    for i in range(7):
        slots.append(bt.plate("slot", (2.2, v["vent slot length"], 4), ((i - 3) * 6.7 - 1.1, first, TOP - 2), 1.0, 0, "z", 1))
bt.cut(cover, bt.join("slots", slots), inside="dark_inside")
body.append(cover)
for side in (-1, 1):                        # dark air behind the slots: nobody looks through the machine
    body.append(block("behind vents", (side * (W - 3.6) - 0.5, side * (W - 3.6) + 0.5), (212, 500), (40, 268), "dark_inside"))
    body.append(block("behind vents", (side * (W - 3.6) - 0.5, side * (W - 3.6) + 0.5), (62, 122), (170, 240), "dark_inside"))
body.append(block("behind top vents", (-30, 30), (66, 124), (TOP - 4, TOP - 3), "dark_inside"))

rear = block("rear plate", (-W + 0.6, W - 0.6), (REAR - 2.5, REAR), (LOW, TOP - 0.4), WHITE, 0.6)
bt.cut(rear, block("slot", (-SLOT_W, SLOT_W), (400, 600), (SILL, 400), WHITE), inside=WHITE)
low, high = v["roll slot notch"]
bt.cut(rear, block("notch", (-SLOT_W - 10, SLOT_W + 10), (400, 600), (low, high), WHITE), inside=WHITE)
body.append(rear)

for side in (-1, 1):                        # the two white posts between the grey front and the side panels
    x = (FACE, W) if side > 0 else (-W, -FACE)
    post = block("post", x, (POST_FRONT, POST_BACK - 0.7), (LOW, TOP), WHITE, 2.2, segments=3)
    body.append(post)
    for z in v["post screw heights"]:
        body.append(bt.on_surface(bt.cylinder("hole", 3.6, 0.2, (0, 0, -0.1), sides=20, material="dark_grey"), (side * W, v["post screw depth"], z), "x" if side > 0 else "-x"))
        body.append(counter_screw((side * (W + 0.1), v["post screw depth"], z), "x" if side > 0 else "-x", 2.4))
    for y, z in v["side screws"]:
        body.append(counter_screw((side * W, y, z), "x" if side > 0 else "-x"))
    for x, y in v["top screws"]:
        body.append(counter_screw((side * x, y, TOP), "z", 2.6))
for x, z in v["back screws"]:
    body.append(counter_screw((-x, REAR, z), "y", 2.6))         # the list was read from behind: its x points to the left
body.append(bt.feet([(s * v["feet side"], y) for s in (-1, 1) for y in v["feet depths"]], v["feet radius"], LOW + 1))
body.append(block("bottom", (-W + 2, W - 2), (POST_BACK, REAR - 3), (LOW + 0.5, LOW + 2.5), DARK_ZINC))

# ---------------------------------------------------------------------------------------------------- grey front
profile = [(0, LOW), (0, KINK), (TOP_BACK, TOP), (POST_BACK - 1, TOP), (POST_BACK - 1, LOW)]
face = bt.extrude("front", profile, 2 * FACE, (-FACE, 0, 0), "x", material=GREY)
bt.soften(face, 3.0, 3, 25)
bt.cut(face, block("hollow", (-90, 90), (22, 80), (LOW + 8, 150), GREY), inside=GREY)
bt.cut(face, block("opening", (-OPEN_W, OPEN_W), (-20, 30), (OPEN_LOW, OPEN_TOP), GREY), inside=GREY)
tab = v["door tab inner side"]
for side in (-1, 1):                        # shallow steps in which the two corner tabs of the door lie
    x = sorted((side * (tab - 0.7), side * OPEN_W))
    bt.cut(face, block("tab", x, (-20, 3.4), (OPEN_TOP - 1, v["door top"] + 0.7), GREY), inside=GREY)
SLOPE = math.hypot(TOP_BACK, TOP - KINK)
OUT, UP = (0, -(TOP - KINK) / SLOPE, TOP_BACK / SLOPE), (0, TOP_BACK / SLOPE, (TOP - KINK) / SLOPE)


def on_slope(x, z, proud=0.0):
    """The point of the leaning face at this height, `proud` mm in front of it."""
    y = TOP_BACK * (z - KINK) / (TOP - KINK)
    return x, y + OUT[1] * proud, z + OUT[2] * proud


screen_z = (v["screen top"] + v["screen bottom"]) / 2
screen_w, screen_h = 2 * v["screen half width"], (v["screen top"] - v["screen bottom"]) / UP[2]
pocket = bt.plate("pocket", (screen_w, screen_h, 4), (-screen_w / 2, -screen_h / 2, -1.6), 0.8, 0)
bt.cut(face, bt.on_surface(pocket, on_slope(0, screen_z), OUT, UP), inside="black_plastic")
body.append(face)

# The picture on the touch screen, after the maker's figure of it (manual page 17): 763 x 457 dots.
DOT = (screen_w - 3) / 763


def dots(x0, y0, x1, y1):
    """Middle and size on the screen of a field given in the dots of the figure."""
    return ((x0 + x1) / 2 - 381.5) * DOT, (228.5 - (y0 + y1) / 2) * DOT, (x1 - x0) * DOT, (y1 - y0) * DOT


def on_screen(thing, level):
    """Something drawn flat around the middle of the screen."""
    return bt.on_surface(thing, on_slope(0, screen_z, -1.5 + level), OUT, UP)


def field(where, material, rim=None, level=0.3, corner=2.0):
    """A coloured field. Every layer stands 0.3 mm over the one below, otherwise the two flicker in the viewer."""
    x, y, w, h = dots(*where)
    made = [bt.plate("field", (w, h, 0.35), (x - w / 2, y - h / 2, 0.3), corner, 0, material=material)]
    if material in UI_DEEP:
        made.append(bt.plate("lower half", (w - 0.6, h * 0.5, 0.35), (x - w / 2 + 0.3, y - h / 2 + 0.3, 0.6), corner, 0, material=UI_DEEP[material]))
    if rim:
        made.append(bt.plate("rim", (w + 1, h + 1, 0.35), (x - w / 2 - 0.5, y - h / 2 - 0.5, 0), corner + 0.5, 0, material=rim))
    return [on_screen(m, level) for m in made]


def words(what, x, y, height, material=None, align="centre", bold=0.0, level=1.25):
    """`height` = height of a capital letter in dots."""
    a, b, _, _ = dots(x, y, x, y)
    line = print_on(what, height * DOT, (a, b, 0), "z", "y", align, material or UI_TEXT, bold)
    return on_screen(line, level)


body.append(on_screen(bt.plate("glass", (screen_w - 0.4, screen_h - 0.4, 0.2), (-screen_w / 2 + 0.2, -screen_h / 2 + 0.2, -0.1), 0.6, 0, material="screen"), 0))
body += field((0, 0, 763, 457), UI_BACK, level=-0.25, corner=0.1) + field((0, 0, 763, 54), UI_BAR, level=0.05, corner=0.1)
for where in ((34, 68, 250, 131), (34, 148, 250, 333), (274, 148, 491, 333), (274, 370, 491, 435), (516, 370, 733, 435)):
    body += field(where, UI_BLUE, UI_RIM)
body += [words("Seal count:37", 12, 27, 17, align="left", level=0.7), words("AZENTA", 750, 27, 17, UI_CYAN, "right", level=0.7), words("Protocol", 142, 100, 20, UI_CYAN),
         words("Current Protocol:", 272, 88, 13, align="left", level=0.4), words("None", 272, 113, 13, align="left", level=0.4),
         words("2.0 sec", 382, 240, 28), words("Set Temperature", 142, 351, 13, level=0.4),
         words("Set Time", 382, 351, 13, level=0.4), words("Power saving ON", 382, 402, 14)]
arrow = bt.extrude("eject", [(-4, 0), (4, 0), (0, 4.6)], 0.3, (dots(624, 0, 624, 0)[0], dots(0, 398, 0, 398)[1], 0), material=UI_CYAN)
body += [on_screen(arrow, 1.3), on_screen(bt.box("eject", (8, 1.2, 0.3), (dots(624, 0, 624, 0)[0] - 4, dots(0, 414, 0, 414)[1], 0), material=UI_CYAN), 1.3)]
lamps = {f"status_{name}": field((34, 370, 250, 435), colour) + [words(f"Status:{name.capitalize()}", 142, 402, 15, text)]
         for name, colour, text in (("heating", UI_RED, UI_TEXT), ("ready", UI_GREEN, UI_YELLOW), ("cooling", UI_COOL, UI_TEXT))}
lamps.update({f"seal_button_{name}": field((516, 88, 733, 333), colour) + [words("Seal", 624, 210, 32, text)]
              for name, colour, text in (("ready", UI_GREEN, UI_YELLOW), ("busy", UI_PALE, UI_TEXT))})


def corners(where, material, level):
    """Two specks inside a field. They give all variants of one lamp the same box, whatever is written in them."""
    x, y, w, h = dots(*where)
    return [on_screen(bt.box("speck", (0.3, 0.3, 0.1), (x + sx * (w / 2 - 3) - 0.15, y + sy * (h / 2 - 3) - 0.15, 0), material=material), level) for sx, sy in ((-1, -1), (1, 1))]


lamps.update({f"set_temperature_{name}": [words(f"{name}°C" if name.isdigit() else "- - -", 142, 240, 32, UI_YELLOW)] + corners((34, 148, 250, 333), UI_BLUE, 0.4)
              for name in next(p for p in spec["parts"] if p["name"] == "set_temperature")["colours"]})
WINDOW = (152, 83, 585, 357)               # where the machine shows its messages, over the other fields
for name, title in (("warning", UI_TITLE), ("error", UI_TITLE_2)):
    window = field(WINDOW, UI_WINDOW, UI_RIM, level=1.7) + field((152, 83, 585, 153), title, level=2.05) + field((289, 304, 438, 349), UI_BLUE, UI_RIM, level=2.0)
    window += [words(name.capitalize(), 368, 118, 26, level=2.95), words("OK", 363, 327, 17, level=2.95)]
    window += [on_screen(bt.box("line", (w * DOT, 1.0, 0.3), (dots(x, 0, x, 0)[0], dots(0, y, 0, y)[1], 0), material=UI_BACK), 2.4) for x, y, w in ((186, 190, 365), (186, 218, 340), (186, 246, 270))]
    lamps[f"message_{name}"] = window
body.append(print_on("AZENTA", 4.6, on_slope(-60, 174), OUT, UP, "left"))
body.append(print_on("LIFE SCIENCES", 1.9, on_slope(-60, 168.8), OUT, UP, "left", detail=0))

# ---------------------------------------------------------------------------------------------------- label on the left side
y0, y1, z0, z1 = v["loading label"]
middle_y, left = (y0 + y1) / 2, -W - 0.05
frame = bt.plate("frame", (0.3, y1 - y0, z1 - z0), (left - 0.2, y0, z0), 3, 0, "x", 4, "print_black")
bt.cut(frame, bt.plate("inner", (4, y1 - y0 - 1.8, z1 - z0 - 1.8), (left - 2, y0 + 0.9, z0 + 0.9), 2.4, 0, "x", 4))
body.append(frame)
for i, line in enumerate(("FILM ROLL", "LOADING", "DIRECTION")):
    body.append(print_on(line, 7.4, (left, middle_y, z1 - 11 - 11.5 * i), "-x", bold=0.5))
ring_z = z0 + 35
for outer, inner in ((23, 21.2), (7.5, 6)):
    body.append(bt.tube("ring", outer, inner, 0.25, (left, middle_y, ring_z), "-x", sides=48, material="print_black"))
end = (middle_y + 25, z0 + 8)               # the film leaves the roll on the side of the front and goes down to the back
body.append(bt.pipe("film line", [(left, middle_y - 22, ring_z - 2), (left, middle_y - 18, ring_z - 14), (left, middle_y - 4, ring_z - 22), (left, *end)], 0.8, 8, 8, "print_black"))
body.append(bt.extrude("tip", [(0, -3), (6, 0), (0, 3)], 0.25, (left - 0.2, end[0] - 1, end[1]), "x", material="print_black"))

# ---------------------------------------------------------------------------------------------------- back
def backside(box):
    """(middle x, middle z, width, height) of a thing on the back. Its x is given from the front."""
    x0, x1, z0, z1 = box
    return (x0 + x1) / 2, (z0 + z1) / 2, x1 - x0, z1 - z0


x, z, w, h = backside(v["back switch"])
body.append(bt.panel("switch frame", w, h, (x, REAR, z), "y", thick=1.8, corner=1.5, material="black_plastic"))
rocker = bt.extrude("rocker", [(0, -13.5), (0, 13.5), (4, 13.5), (1.0, 0), (2.4, -13.5)], 17, (x - 8.5, REAR + 0.6, z), "x", material="dark_grey")
body += [bt.scale(rocker, (1, 0.6, 1), (0, REAR, 0)), bt.text("I", 4, (x, REAR + 2.2, z + 6.5), "y", material="print_white"), bt.text("O", 4, (x, REAR + 1.9, z - 6.5), "y", material="print_white")]
x, z, w, h = backside(v["back socket"])
body.append(bt.panel("socket", w, h, (x, REAR, z), "y", thick=2.4, corner=2.5, material="black_plastic"))
hollow = bt.extrude("hollow", [(-12, -7), (-12, 5), (-8, 9), (8, 9), (12, 5), (12, -7)], 0.12, (x, REAR + 2.4, z + 6), "y", material="dark_inside")
body.append(hollow)
for dx, dz in ((-7, 5), (0, 9), (7, 5)):
    body.append(block("pin", (x + dx - 1, x + dx + 1), (REAR + 2.4, REAR + 2.9), (z + dz - 3, z + dz + 3), "brushed_steel"))
body.append(bt.panel("fuse drawer", 21, 8, (x, REAR + 2.4, z - 10), "y", thick=0.5, corner=1, material="dark_grey"))
x, z, w, h = backside(v["back usb"])
body += [bt.panel("usb", w, h, (x, REAR, z), "y", thick=0.8, corner=1, material="black_plastic"), bt.panel("usb rim", 9, 8.4, (x, REAR + 0.8, z), "y", thick=0.4, corner=1, material="aluminium"),
         bt.panel("usb hole", 7, 6.4, (x, REAR + 1.2, z), "y", thick=0.05, corner=0.6, material="dark_inside")]
x, z, w, h = backside(v["back serial"])
body += [bt.panel("serial flange", w, h, (x, REAR, z), "y", thick=0.8, corner=3, material="aluminium")]
shell = bt.extrude("serial", [(-9, 4), (9, 4), (7.6, -4), (-7.6, -4)], 2.3, (x, REAR + 0.5, z), "y", material="brushed_steel")
body += [bt.soften(shell, 1.2, 2), bt.extrude("serial face", [(-7.8, 3), (7.8, 3), (6.6, -3), (-6.6, -3)], 0.1, (x, REAR + 2.8, z), "y", material="black_plastic")]
body += [bt.cylinder("nut", 2.6, 2.2, (x + s * 12.5, REAR + 0.6, z), "y", sides=6, material="brushed_steel") for s in (-1, 1)]
x, z, w, h = backside(v["back plate label"])
body.append(bt.panel("type plate", w, h, (x, REAR, z), "y", thick=0.2, corner=1, sink=0.1, edge=0, material="light_grey"))
body += [print_on(line, 2.4, (x + w / 2 - 4, REAR + 0.2, z + 11 - 5 * i), "y", align="left", detail=0)
         for i, line in enumerate(("Automated Roll Heat Sealer", "4ti-0665", "100-240 V AC   700 W", "RS-232   USB"))]

# ---------------------------------------------------------------------------------------------------- roll bay
wall = 1.5
bay = [block("bay side", (SLOT_W, SLOT_W + wall), (SLOT_FRONT, REAR - 2.6), (SILL - 10, TOP - SHEET - 0.1), DARK_ZINC)]
bay.append(bt.mirror(bay[0]))
bay.append(block("bay front", (-SLOT_W - wall, SLOT_W + wall), (SLOT_FRONT - wall, SLOT_FRONT - 0.05), (SILL + 8, TOP - SHEET - 0.1), DARK_ZINC))
floor = block("bay floor", (-SLOT_W + 0.1, SLOT_W - 0.1), (SLOT_FRONT, REAR - 2.6), (SILL - 10, SILL - 8.5), ZINC)
for x, y, w, d in ((-40, 440, 18, 12), (22, 440, 18, 12), (-10, 455, 36, 14)):
    bt.cut(floor, bt.plate("hole", (w, d, 10), (x, y, SILL - 14), 5, 0), inside="dark_inside")
body += [*bay, floor]
for y, z in v["film rods"]:
    body.append(bt.cylinder("rod", 3, 2 * SLOT_W - 0.2, (-SLOT_W + 0.1, y, z), "x", sides=16, material="brushed_steel"))
low_y, low_z = v["lower roll support"]
for side in (-1, 1):
    for y, z in (v["upper roll support"], v["lower roll support"]):      # half round white rests for the axle
        rest = bt.cylinder("rest", 12, 3.4, (0, 0, 0), sides=40, material=NYLON)
        bt.cut(rest, bt.box("upper half", (30, 30, 10), (-15, 3, -2)), bt.plate("groove", (11, 30, 10), (-5.5, -5.5, -2), 5.4, 0))
        body.append(bt.on_surface(rest, (side * (SLOT_W - 0.05), y, z), "-x" if side > 0 else "x"))
    path = [(REAR - 2.7, low - 2), (REAR - 2.7, high), (low_y + 46, high - 2), (low_y + 26, low_z + 23), (low_y - 9, low_z + 21), (low_y - 9, low_z - 2),
            (low_y + 9, low_z - 2), (low_y + 11, low_z + 9), (low_y + 28, low_z + 12), (low_y + 48, low - 4)]
    body.append(bt.extrude("way in", path, 0.4, (side * SLOT_W - 0.2 - side * 0.2, 0, 0), "x", material="black_plastic"))

for side in (-1, 1):
    out_of_wall, x = "-x" if side > 0 else "x", side * SLOT_W
    body.append(block("seam", tuple(sorted((x - side * 0.4, x))), (SLOT_FRONT + 59, SLOT_FRONT + 60), (SILL, TOP - 3), "dark_inside"))
    for y, z in ((345, 252), (345, 205), (372, 232), (410, 255), (440, 240), (405, 180), (450, 170), (490, 165)):
        body.append(bt.cylinder("nut", 2.6, 1.2, (x, y, z), out_of_wall, sides=6, material=ZINC))

# ---------------------------------------------------------------------------------------------------- inside, seen through the door and the hatch
inner = [block("floor", (-104, 104), (56, 326), (28, 30), INSIDE), block("front beam", (-89, 89), (24, 26), (28, 56), DARK_ZINC),
         block("front floor", (-89, 89), (26, 56), (28, 30), INSIDE),
         block("roof", (-106, 106), (58, 326), (262, 264), INSIDE)]
window = block("right wall", (76, 77.5), (60, 326), (30, 262), INSIDE)
bt.cut(window, bt.plate("window", (10, 60, 34), (70, 118, 88), 3, 0, "x"), inside=INSIDE)
back_wall = block("back wall", (-107, 107), (327, 328.5), (30, 262), INSIDE)
bt.cut(back_wall, block("way for the carrier", (-54, 54), (320, 340), (20, 126), INSIDE), inside=INSIDE)
inner += [window, back_wall]
rail = bt.soften(block("guide", (-20, 20), (66, 470), (37, 57), ALU), 2.5, 2)
inner += [rail, block("guide foot", (-29, 29), (74, 460), (30, 36.9), ZINC)]
inner += [bt.screw((s * 14.5, 66, 51), "-y", 2.6, 0.8) for s in (-1, 1)] + [bt.cylinder("spindle", 4.5, 1, (0, 66, 41), "-y", sides=20, material="dark_metal")]
inner += [block("motor", (34, 72), (150, 192), (30.5, 58), "black_plastic", 2), block("motor cap", (34, 72), (142, 150), (30.5, 58), ALU, 2),
          block("board", (-100, -48), (95, 200), (34, 35.6), "lamp_off"), block("plug", (-92, -84), (120, 146), (35.6, 44), "black_plastic"),
          block("plug", (-92, -80), (152, 164), (35.6, 46), NYLON)]
guides = [bt.cylinder("guide post", 4, 122, (s * 57, y, 140), "z", sides=20, material="brushed_steel") for s in (-1, 1) for y in (95, 183)]
for side in (-1, 1):                        # spring hinges of the door
    x = side * 50.5
    inner += [block("hinge", (x - 5, x + 5), (11.5, 23.9), (43.5, 50), "aluminium", 0.8), bt.cylinder("hinge screw", 4.4, 2.6, (x, 18, 50), edge=1, sides=20, material="brushed_steel")]
    inner.append(bt.pipe("spring", [(side * 45, 15, 45.5), (side * 40, 14, 45), (side * 36, 16, 47)], 0.7, 8, material="brushed_steel"))
bt.shade(inner, 0.45)                       # the viewer knows no shadow inside a housing
bt.shade(guides, 0.45)
body += inner + guides

# ---------------------------------------------------------------------------------------------------- door
hinge_y, hinge_z = v["door hinge"]
gap, crease, slit, thick = 0.6, v["door crease"], v["door slit"], 2.4
half = OPEN_W - gap
outline = [(0, crease), (0, v["door top"]), (thick, v["door top"]), (thick, crease + 1), (hinge_y + 2.4, slit + 1.5), (hinge_y + 0.6, slit)]
door_plate = bt.extrude("door panel", outline, 2 * half, (-half, 0, 0), "x", material=GREY)
bt.cut(door_plate, block("middle", (-tab, tab), (-10, 10), (OPEN_TOP - 0.7, 200), GREY), inside=GREY)
door = [bt.soften(door_plate, 0.7, 2)]
door.append(block("inner lip", (-half + 3, half - 3), (thick - 0.1, thick + 1.6), (OPEN_TOP - 5, OPEN_TOP - 2.5), GREY))
for x in (-9.8, 6.4):                       # the bar of the tray slides along these two ribs and pushes the door open
    ribs = [(thick - 0.2, v["door ribs"][0][1]), *v["door ribs"], (hinge_y + 1.6, slit + 2), (thick - 0.2, crease + 2)]
    door.append(bt.extrude("rib", ribs, 3.4, (x, 0, 0), "x", material=GREY))
for side in (-1, 1):
    cheek = [(thick - 0.2, v["door cheeks"][0][1]), *v["door cheeks"], (hinge_y + 1.2, slit + 1), (thick - 0.2, crease)]
    door.append(bt.extrude("cheek", cheek, 2.4, (side * (half - 1.3) - 1.2, 0, 0), "x", material=GREY))

# ---------------------------------------------------------------------------------------------------- tray, drawn outside
centre, (fx, fy) = -v["plate in front"], v["frame half size"]
under = SEAT - v["frame thickness"]
tray_frame = bt.plate("frame", (2 * fx, 2 * fy, v["frame thickness"]), (-fx, centre - fy, under), 5, 0.6, material=ALU)
px, py = v["pocket half size"]
bt.cut(tray_frame, bt.plate("pocket", (2 * px, 2 * py, 10), (-px, centre - py, SEAT - 2), 5, 0), inside=ALU)
tray_screws = [(sx * x, centre + sy * y, top, radius) for sx in (-1, 1) for sy in (-1, 1) for x, y, top, radius in ((44.8, 53, SEAT, 2.8), (31.5, 41, SEAT - 2, 3.4))]
bt.cut(tray_frame, *[bt.cylinder("recess", radius + 1, 6, (x, y, top - 0.9), sides=20) for x, y, top, radius in tray_screws], inside="mid_grey")
tray = [tray_frame] + [bright_screw((x, y, top - 0.9), "z", radius, "y") for x, y, top, radius in tray_screws]
plate_x, plate_y = 85.48 / 2 + 0.4, 127.76 / 2 + 0.4
a, b = v["lugs beside"]
for sx in (-1, 1):
    for sy in (-1, 1):
        lug = bt.extrude("lug", [(plate_x, 0), (fx, 0), (fx, v["lug top"] - SEAT + 0.5), (plate_x + 3.6, v["lug top"] - SEAT + 0.5), (plate_x, 4)],
                         b - a, (0, centre + min(sy * a, sy * b), SEAT - 0.5), "y", material=ALU)
        tray.append(lug if sx > 0 else bt.scale(lug, (-1, 1, 1)))
c, d = v["lugs before"]
for sy in (-1, 1):
    for sx in (-1, 1):
        lug = bt.extrude("lug", [(plate_y, 0), (fy, 0), (fy, v["lug top"] - SEAT + 0.5), (plate_y + 3.6, v["lug top"] - SEAT + 0.5), (plate_y, 4)],
                         d - c, (min(sx * c, sx * d), 0, SEAT - 0.5), "x", material=ALU)
        tray.append(bt.move(lug if sy > 0 else bt.scale(lug, (1, -1, 1)), (0, centre, 0)))


for sx in (-1, 1):
    x = sorted((sx * (px + 1), sx * (fx - 0.7)))
    tray.append(block("fine line", x, (centre - 0.2, centre + 0.2), (SEAT - 0.2, SEAT + 0.05), "mid_grey"))

carrier_x, carrier_end = v["carrier half width"], 110
plate = block("carrier", (-carrier_x, carrier_x), (centre - fy, carrier_end), (under - 3, under - 0.05), ALU, 0.4, segments=1)
tray.append(plate)
bar_low, bar_step, bar_top = v["bar heights"]
bar_front, bar_x = -v["bar front"], v["bar half width"]
for side in (-1, 1):
    x = sorted((side * (carrier_x - 1.4), side * carrier_x))
    tray.append(block("skirt", x, (centre - fy, carrier_end), (v["carrier bottom"], under - 2.9), ZINC))
    for y in (centre + 12.5, centre + 33.5):
        tray.append(bright_screw((side * carrier_x, y, 66), "x" if side > 0 else "-x", 2.2))
step = 39.5
bar = bt.extrude("bar", [(-bar_x, bar_step), (-bar_x, bar_top), (bar_x, bar_top), (bar_x, bar_step), (step, bar_step), (step - 2, bar_low), (2 - step, bar_low), (-step, bar_step)],
                 -bar_front + centre - fy - 0.05, (0, bar_front, 0), "y", material=NYLON)
tray.append(bt.soften(bar, 0.8, 2))
for x in v["bar screws"]:
    for side in (-1, 1):
        tray += [bt.on_surface(bt.cylinder("ring", 3.6, 0.15, (0, 0, -0.05), sides=20, material="light_grey"), (side * x, bar_front, v["bar screw height"]), "-y"),
                 bright_screw((side * x, bar_front, v["bar screw height"]), "-y", 2.4)]
tray.append(block("slider", (-18, 18), (66.5, carrier_end - 2), (57.4, under - 3.1), "dark_metal", 1))

# The gripper unit stands on the same carrier behind the plate. It pulls the film out of the roll when the tray goes out.
g, (gx, bend, plate_top) = v["gripper front"], v["gripper plate"]
slot_x, slot_z = v["gripper slot"]
unit_top = v["gripper top"]
tray += [block("foot", (-gx, gx), (g - 14, g + 1.4), (under, under + 1.4), ZINC), block("foot", (-gx, gx), (g, g + 1.4), (under, bend), ZINC)]
tray += [bright_screw((s * x, g - 7, under + 1.4), "z", 2.4, "y") for s in (-1, 1) for x in (18, 38)]
tray += [block("arrow plate", (-gx, gx), (g - 1, g + 0.6), (bend - 0.3, plate_top), ALU), block("jaw below", (-gx, gx), (g + 0.6, g + 34), (bend, plate_top - 1), ALU),
         block("jaw above", (-gx - 9, gx + 9), (g + 5, g + 34), (slot_z + 2, unit_top), ALU, 0.8), block("mouth", (-slot_x, slot_x), (g + 2, g + 33), (plate_top - 1, slot_z + 2), "dark_inside"),
         block("lip", (-slot_x, slot_x), (g - 0.4, g + 5), (slot_z + 1, slot_z + 4), "black_plastic", 0.8)]
for side in (-1, 1):
    tray += [block("jaw end", tuple(sorted((side * gx, side * (gx + 7)))), (g + 6, g + 30), (bend - 8, slot_z + 1.9), ALU, 0.6),
             block("bracket", tuple(sorted((side * gx, side * (gx + 1.4)))), (g + 6, g + 30), (under, bend - 8), ZINC)]
ax, a_low, a_high = v["gripper arrows"]
for side in (-1, 1):
    points = [(-1.8, 0), (1.8, 0), (1.8, 7), (4, 7), (0, a_high - a_low), (-4, 7), (-1.8, 7)]
    inside = [(-1.0, 0.8), (1.0, 0.8), (1.0, 7.8), (2.4, 7.8), (0, a_high - a_low - 1.6), (-2.4, 7.8), (-1.0, 7.8)]
    mark = bt.extrude("arrow", points, 0.3, (side * ax, g - 1.25, a_low), "y", material=RED)
    bt.cut(mark, bt.extrude("in", inside, 4, (side * ax, g - 3, a_low), "y"))
    tray.append(mark)
for piece in tray:
    bt.move(piece, (0, TRAVEL, 0))

# ---------------------------------------------------------------------------------------------------- heating block with cups and blade
hot, (h_front, h_back), hx = v["heater bottom"], v["heater depth"], v["heater half width"]
heater = [block("coated plate", (-hx, hx), (h_front, h_back), (hot, hot + 12), "black_plastic", 1.2), block("block", (-hx + 3, hx - 3), (h_front + 3, h_back - 3), (hot + 11.9, hot + 24), "dark_metal", 1)]
carrier = block("holder", (-65, 65), (62, 212), (hot + 24, hot + 31), "dark_grey", 1)
bt.cut(carrier, *[bt.cylinder("hole", 5.2, 30, (s * 57, y, hot + 14), sides=20) for s in (-1, 1) for y in (95, 183)], inside="dark_inside")
heater.append(carrier)
for y, material in zip(v["cup depths"], ("light_grey", "black_plastic")):      # clear cups in front, black ones at the back
    for side in (-1, 1):
        x, low_end = side * v["cup half distance"], v["cup bottom"]
        heater.append(bt.revolve("cup", [(0, low_end + 1), (3.2, low_end), (2.4, low_end + 2.6), (3.2, low_end + 4.4), (2.4, low_end + 6.5), (2.6, low_end + 12), (0, low_end + 12)],
                                 (x, y, 0), sides=20, material=material))
        heater.append(bt.cylinder("pin", 1.6, hot + 24 - low_end - 11.9, (x, y, low_end + 11.9), sides=12, material="brushed_steel"))
heater.append(block("blade", (-44, 44), (h_back + 5.6, h_back + 6.6), (hot - 1, hot + 24), "brushed_steel"))

bt.shade(heater, 0.6)

# ---------------------------------------------------------------------------------------------------- film
film_half = v["film width"] / 2


def film_roll(diameter, y, z):
    """The roll with its two hand wheels and the axle."""
    r, core = diameter / 2, v["core diameter"] / 2
    made = [bt.tube("film", r, core, 2 * film_half, (-film_half, y, z), "x", 0.0, 96, material=FILM)]
    for side in (-1, 1):
        made.append(bt.tube("side", r - 0.4, core, 0.1, (side * (film_half - 0.02), y, z), "x" if side > 0 else "-x", sides=96, material=FILM_EDGE))
        for part in (0.13, 0.21, 0.34, 0.41, 0.55, 0.63, 0.71, 0.86, 0.93):     # a few of the fine lines in the cut edge of the film
            a = core + (r - core) * part
            made.append(flat_ring("line", a + 0.35, a, (side * (film_half + 0.38), y, z), "x" if side > 0 else "-x", FILM_EDGE_2))
        made.append(bt.tube("core", core - 0.1, core - 4, film_half - 1, (side * 0.5, y, z), "x" if side > 0 else "-x", sides=48, material=CARD))
        wheel_r, wheel_t = v["roll wheel diameter"] / 2, v["roll wheel thickness"]
        wheel = bt.cylinder("wheel", wheel_r, wheel_t, edge=1, sides=80, material="black_plastic")
        for vertex in wheel.data.vertices:              # ten soft dents around the rim, for the fingers
            t = math.atan2(vertex.co.y, vertex.co.x)
            keep = 1 - 2.2 * (1 - math.cos(10 * t)) / wheel_r
            vertex.co.x, vertex.co.y = vertex.co.x * keep, vertex.co.y * keep
        made.append(bt.on_surface(wheel, (side * (film_half + 0.8), y, z), "x" if side > 0 else "-x"))
        made.append(bt.cylinder("hub", 11, 5.5, (side * (film_half + 0.7 + wheel_t), y, z), "x" if side > 0 else "-x", 1, 24, material="black_plastic"))
    made.append(bt.cylinder("axle", 5, 2 * SLOT_W - 1, (-SLOT_W + 0.5, y, z), "x", 0.5, 24, material="brushed_steel"))
    return made


def film_web(diameter, y, z):
    """The film: down from the front of the roll, over the rear rod, around it and forward into the machine."""
    r, reach = diameter / 2 + 0.3, 3.3      # radius of the film on the roll and around the rod
    rod_y, rod_z = v["film rods"][1]
    far = math.hypot(y - rod_y, z - rod_z)
    # A line that touches both circles on opposite sides. `n` points from the middle of the roll to where the film leaves it.
    towards_roll, spread = math.atan2(z - rod_z, y - rod_y), math.acos(-(r + reach) / far)
    n = min((math.cos(towards_roll + s * spread), math.sin(towards_roll + s * spread)) for s in (1, -1))
    points = [(y + r * n[0], z + r * n[1])]
    first = math.atan2(-n[1], -n[0])        # on the rod: from above, around the back, to straight below
    points += [(rod_y + reach * math.cos(a), rod_z + reach * math.sin(a)) for a in (first + (-math.pi / 2 - first) * t / 8 for t in range(9))]
    points += [(SLOT_FRONT + 6, rod_z - reach), (SLOT_FRONT - 24, rod_z)]
    pieces, thickness = [], 0.35
    for (ya, za), (yb, zb) in zip(points, points[1:]):
        length = math.hypot(yb - ya, zb - za)
        ny, nz = -(zb - za) / length * thickness / 2, (yb - ya) / length * thickness / 2
        strip = [(ya + ny, za + nz), (yb + ny, zb + nz), (yb - ny, zb - nz), (ya - ny, za - nz)]
        pieces.append(bt.extrude("web", strip, 2 * film_half, (-film_half, 0, 0), "x", material=FILM))
    return pieces


ROLLS = {"full": (v["roll diameter"], *v["upper roll support"]), "half": (v["half roll diameter"], *v["upper roll support"]),
         "small": (v["small roll diameter"], *v["lower roll support"])}

# ---------------------------------------------------------------------------------------------------- adapter B on the tray, the side with 384 holes up
def adapter_b(foot):
    """It stands on its block for PCR plates, between the lugs. A flat plate lies on the platform; its skirt hangs beside it."""
    (bx, by), (ax, ay) = v["adapter B, block half size"], v["adapter B, plate half size"]
    ledge, platform, top_end = (foot + v[f"adapter B, {what}"] for what in ("ledge", "platform", "height"))
    arm_x, arm_y = v["adapter B, arms of the corners"]
    y = TRAVEL + centre
    made = [bt.plate("block", (2 * bx, 2 * by, v["adapter B, block height"] + 0.1), (-bx, y - by, foot), 4, 0.6, segments=4, material=ALU),
            bt.plate("ledge", (2 * ax, 2 * ay, ledge - foot - v["adapter B, block height"]), (-ax, y - ay, foot + v["adapter B, block height"]), 5, 0.6, segments=4, material=ALU),
            bt.plate("platform", (75, 117, platform - ledge + 0.1), (-37.5, y - 58.5, ledge - 0.1), 3, 0.5, segments=3, material=ALU)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            outline = [(ax, ay - 2), (ax - 2, ay), (ax - arm_x, ay), (ax - arm_x, plate_y + 0.2), (plate_x + 0.2, plate_y + 0.2), (plate_x + 0.2, ay - arm_y), (ax, ay - arm_y)]
            guide = bt.extrude("corner", [(sx * a, sy * c) for a, c in outline], top_end - ledge + 0.1, (0, y, ledge - 0.1), edge=0.6, material=ALU)
            made.append(guide)

    def wells(b):
        for i in range(16):
            for j in range(24):
                at = ((i - 7.5) * 4.5, y + (j - 11.5) * 4.5)
                b.faces.new([b.verts.new((at[0] + 1.6 * math.cos(math.pi * k / 3), at[1] + 1.6 * math.sin(math.pi * k / 3), platform + 0.12)) for k in range(6)])
    made.append(bt._object("wells", wells, "dark_metal"))
    return made


# The film on a sealed plate, in the frame of the plate: long side along x, corner at 0. PyLabRobot puts it on the plate later.
film_long, film_wide = v["film length per seal"], v["film width"]
FILM_ON_PLATE = bt.paint("film_on_plate", bt.from_hex("#cdd0d3"), metallic=0.25, roughness=0.22)
sealed = [bt.plate("sheet", (film_long, film_wide, 0.25), (0, 0, 0), 1, 0, segments=2, material=FILM_ON_PLATE)]

# ---------------------------------------------------------------------------------------------------- inspection door
hatch_plate = block("hatch sheet", (-W - 0.05, -W + 1.0), (front + 0.7, back - 0.7), (bottom + 0.7, top - 0.7), WHITE, 0.4, segments=1)
knob_y, knob_z = v["hatch knob"]
hatch_back = block("hatch back", (-W + 1.02, -W + 1.3), (front + 8, back - 8), (bottom + 7, top - 8), WHITE)
bt.shade(hatch_back, 0.35)                  # its inner side is seen through the open front door
hatch = [hatch_plate, hatch_back, bt.cylinder("knob", 5.2, v["hatch knob reach"] - 0.7, (-W, knob_y, knob_z), "-x", 0.8, 24, material="brushed_steel"),
         bt.cylinder("knob screw", 2.6, 0.7, (-W - v["hatch knob reach"] + 0.75, knob_y, knob_z), "-x", 0.2, 16, material="dark_metal")]

# ---------------------------------------------------------------------------------------------------- files
groups = {"body": body, "door": door, "tray": tray, "heater": heater, "hatch": hatch, "adapter": adapter_b(SEAT + 0.06), **lamps}
for name, roll in ROLLS.items():
    ending = "" if name == "full" else f"_{name}"
    groups[f"film_roll{ending}"], groups[f"film{ending}"] = film_roll(*roll), film_web(*roll)
made, boxes = {}, {}
for name, pieces in groups.items():
    for piece in pieces:
        bt.move(piece, (MIDDLE, 0, 0))
    low_corner, high_corner = bt.bounds(*pieces)
    corner = (0, 0, 0) if name == "body" else tuple(round(c, 2) for c in low_corner)
    boxes[name] = (list(corner), [round(b - a, 2) for a, b in zip(low_corner, high_corner)])
    made[name] = bt.export(name, pieces, HERE / f"{name}.glb", origin=corner)
    if name != "body":
        for piece in pieces:
            bt.delete(piece)
print("TRIANGLES", sum(bt.triangles(m) for m in made.values()), "BYTES", sum((HERE / f"{n}.glb").stat().st_size for n in made))

bt.export("seal_film", sealed, HERE / "seal_film.glb")

# Place and box of the parts follow from the shapes, so this script writes them into spec.json itself.
text = json.loads((HERE / "spec.json").read_text(encoding="utf-8"))
for part in text["parts"]:
    first = part["name"] if "glb" in part else pathlib.Path(next(iter(part["colours"].values()))).stem
    part["at"], part["size"] = boxes[first]
for choice, entry in text["roll_choices"].items():
    entry["diameter"], centre_y, centre_z = ROLLS[choice]
    entry["pivot"] = [MIDDLE, centre_y, centre_z]
    for what in ("roll", "film"):
        entry[f"{what}_at"], entry[f"{what}_size"] = boxes[pathlib.Path(entry[what]).stem]
(HERE / "spec.json").write_text(json.dumps(text, indent=1) + "\n", encoding="utf-8", newline="\n")
bt.measure(HERE)                            # compares the numbers of spec.json with the finished files

motion = {m["part"]: m for m in spec["motions"]}


def door_for(out):
    """The same as `door_angle` in resource.py: how far the bar of the tray holds the door open."""
    way = v["door follows the tray"]
    for (a, first), (b, last) in zip(way, way[1:]):
        if out <= b:
            return first + (last - first) * (out - a) / (b - a)
    return way[-1][1]


def posed(out=0, down=0, hatch_off=0, roll="full", status="ready", seal="ready", turned=0, door_angle=None, set_to="170", message=None, adapter=False):
    """The machine with its parts at these places, for a picture or a check."""
    ending = "" if roll == "full" else f"_{roll}"
    names = dict(door="door", tray="tray", heater="heater", hatch="hatch", roll=f"film_roll{ending}", film=f"film{ending}", status=f"status_{status}", seal=f"seal_button_{seal}", set_to=f"set_temperature_{set_to}")
    if message:
        names["message"] = f"message_{message}"
    if adapter:
        names["adapter"] = "adapter"
    things = {key: bt.copy(made[name]) for key, name in names.items()}
    bt.turn(things["door"], door_for(out) if door_angle is None else door_angle, "x", motion["door"]["pivot"])
    for name in ("tray", "adapter"):
        if name in things:
            bt.move(things[name], (0, -out, 0))
    bt.move(things["heater"], (0, 0, -down))
    bt.move(things["hatch"], (-hatch_off, 0, 0))
    bt.turn(things["roll"], turned, "x", (MIDDLE, *ROLLS[roll][1:]))
    return {"body": made["body"], **things}


if "--check" in bt.arguments():
    pairs = lambda t, *names: " ".join(f"{a}/{b} {bt.overlaps(t[a], t[b])}" for a, b in names)
    for out in (0, 25, 45, 50, 52, 54, 56, 58, 60, 62, 64, 66, 69, 73, 78, 85, 95, 110, 130, 160, 200, 232):
        t = posed(out, adapter=True)
        # the highest plate the maker allows, as a plain box on the tray
        t["plate"] = bt.box("plate", (85.48, 127.76, v["highest plate"]), (MIDDLE - 42.74, TRAVEL + centre - 63.88 - out, SEAT + 0.1))
        print("CHECK tray", out, "door", round(door_for(out), 1), pairs(t, ("plate", "body"), ("plate", "door"), ("plate", "tray"), ("plate", "heater"), ("adapter", "body"), ("adapter", "door"), ("adapter", "tray"), ("adapter", "heater"), ("tray", "body"), ("tray", "door"), ("door", "body"), ("tray", "heater"), ("tray", "film")))
        bt.delete(*[t[k] for k in t if k != "body"])
    for down in (0, 10, 20, 31):
        t = posed(0, down)
        print("CHECK heater", down, pairs(t, ("heater", "body"), ("heater", "tray"), ("heater", "film"), ("hatch", "body"), ("hatch", "heater")))
        bt.delete(*[t[k] for k in t if k != "body"])
    for roll in ROLLS:
        for turned in (0, 13, 77):
            t = posed(0, 0, roll=roll, turned=turned)
            print("CHECK roll", roll, turned, pairs(t, ("roll", "body"), ("roll", "film"), ("film", "body")))
            bt.delete(*[t[k] for k in t if k != "body"])
if "--render" in bt.arguments():
    for file, view, pose, more in (("closed", (-35, 22), {}, {}), ("open", (30, 27), {"out": TRAVEL}, {}), ("back", (152, 27), {}, {}),
                                   ("adapter", (32, 34), {"out": TRAVEL, "adapter": True}, {"around": [(MIDDLE - 75, -190, 40), (MIDDLE + 90, 20, 170)]}), ("half_open", (-32, 24), {"out": 63, "status": "heating", "seal": "busy", "message": "warning"}, {})):
        t = posed(**pose)
        bt.render(HERE / "preview" / f"{file}.png", view, list(t.values()), **more)
        bt.delete(*[t[k] for k in t if k != "body"])
