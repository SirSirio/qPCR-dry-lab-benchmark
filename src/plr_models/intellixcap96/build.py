"""Builds the GLB files of the IntelliXcap 96 and of the LVL rack, tube and cap from spec.json. Start it with Blender,
see ../common/README.md.

Millimetres, in the frame of the machine: x to the right, y = 0 is the front, z up. The machine is drawn with the door
closed, the tray at home and the head up. All sizes come from spec.json; numbers here are only small details of a shape.
"""

import json
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "common"))
import blender_tools as bt
import bmesh

spec = bt.load_spec(HERE)
v = spec["values"]
W, D, H = spec["size"]
MIDDLE = W / 2
PITCH = v["cap pitch"]
CENTRE = v["tray centre at home y"]         # middle of the rack when the tray is in: also the middle of the head
COLUMNS = [MIDDLE + (i - 5.5) * PITCH for i in range(12)]
ROWS = [CENTRE + (i - 3.5) * PITCH for i in range(8)]

FONT = "Inter.woff2"                        # a free font that comes with Blender, close to the maker's plain letters

bt.start()
SHELL = bt.paint("shell_white", (0.80, 0.80, 0.795), roughness=0.42)
BLACK = bt.paint("glossy_black", (0.006, 0.0065, 0.009), roughness=0.16, shine=0.5)
SMOKED = bt.paint("tinted_glass", (0.018, 0.017, 0.016), roughness=0.08, opacity=0.36)
DECK = bt.paint("deck_black", (0.016, 0.016, 0.017), roughness=0.50, shine=0.4)
SILL = bt.paint("sill_grey", (0.13, 0.125, 0.12), metallic=0.4, roughness=0.5)
WALL = bt.paint("inner_wall", (0.50, 0.47, 0.42), roughness=0.60)
CAVE = bt.paint("inner_dark", (0.030, 0.030, 0.032), roughness=0.80, shine=0)
POCKET = bt.paint("rear_pocket", (0.030, 0.030, 0.034), roughness=0.7, shine=0.2)
REAR = bt.paint("rear_grey", (0.070, 0.070, 0.077), roughness=0.55, shine=0.5)
SHEET = bt.paint("sheet_metal", (0.50, 0.485, 0.45), metallic=0.35, roughness=0.42)
SHEET_LIGHT = bt.paint("sheet_light", (0.62, 0.595, 0.55), metallic=0.35, roughness=0.42)
SHEET_DARK = bt.paint("sheet_dark", (0.42, 0.41, 0.385), metallic=0.35, roughness=0.42)
TRAY = bt.paint("machined_tray", (0.30, 0.302, 0.30), metallic=0.3, roughness=0.55)
MILLED = bt.paint("milling_marks", (0.33, 0.332, 0.33), metallic=0.3, roughness=0.48)
BRASS = bt.paint("sleeve_brass", (0.62, 0.42, 0.13), metallic=0.35, roughness=0.28)
SEAM = bt.paint("seam_grey", (0.22, 0.22, 0.22), roughness=0.8, shine=0)
SCREEN = bt.paint("screen_glass", (0.004, 0.005, 0.009), roughness=0.12)
LILAC = bt.paint("screen_lilac", bt.from_hex("#9d94cf"), glow=0.6)
WHITE = bt.paint("screen_white", (0.75, 0.75, 0.78), glow=0.6)
PLAY = bt.paint("screen_green", bt.from_hex("#2fae2f"), glow=0.6)
TEAL = bt.paint("screen_teal", bt.from_hex("#2f9fa3"), glow=0.6)
PALE = bt.paint("screen_pale", bt.from_hex("#d5dcea"), glow=0.6)
SAND = bt.paint("screen_sand", bt.from_hex("#f6c453"), glow=0.6)
BUTTON = bt.paint("screen_button", (0.055, 0.055, 0.06), roughness=0.4, glow=0.3, shine=0.3)
STANDBY = bt.paint("screen_standby", (0.022, 0.022, 0.022), roughness=0.4, shine=0.3)
ALARM = bt.paint("screen_alarm", (0.70, 0.02, 0.02), glow=0.6)
CAP = bt.paint("lvl_blue", bt.from_hex("#1f7fe0"), roughness=0.45)
CLEAR = bt.paint("clear_plastic", (0.72, 0.75, 0.78), roughness=0.15, opacity=0.40)
RACK = bt.paint("rack_black", (0.010, 0.010, 0.012), roughness=0.38, shine=0.5)
FILM = bt.paint("orange_film", (0.32, 0.085, 0.01), roughness=0.3)
for lamp, colour in (("green", (0.02, 0.72, 0.34)), ("orange", (0.80, 0.27, 0.01)), ("red", (0.78, 0.015, 0.01))):
    bt.paint(f"slot_{lamp}", colour, glow=1.0)
    for name, part in (("near", 0.42), ("middle", 0.24), ("far", 0.12)):       # its light on the inner walls
        bt.paint(f"glow_{lamp}_{name}", [c * part for c in colour], roughness=0.8, glow=0.8, shine=0)


def span(name, x, y, z, **more):
    """A box from its limits: x = (from, to) and so on."""
    size = (x[1] - x[0], y[1] - y[0], z[1] - z[0])
    return bt.box(name, size, (x[0], y[0], z[0]), more.pop("radius", 0), more.pop("segments", 2), **more)


def both(thing):
    """The thing and its mirror image on the other side of the machine."""
    return [thing, bt.mirror(thing, "x", MIDDLE)]


def fit(line, left, right):
    """Our font is wider or narrower than the maker's: stretch a line of print to its true width."""
    (x0, _, _), (x1, _, _) = bt.bounds(line)
    return bt.move(bt.scale(line, ((right - left) / (x1 - x0), 1, 1), (x0, 0, 0)), (left - x0, 0, 0))


def front_only(thing):
    """Of a very thin piece on the front only the face to the front is ever seen. Its narrow sides would glitter as single points."""
    shape = bmesh.new()
    shape.from_mesh(thing.data)
    bmesh.ops.delete(shape, geom=[face for face in shape.faces if face.normal.y > -0.9], context="FACES")
    shape.to_mesh(thing.data)
    shape.free()
    return thing


def funnel(outer, inner, y_out, y_in, top_out, top_in):
    """Cutter for the slanted frame around the front glass and around the rear panel: wide outside, narrow inside."""
    low, high = sorted((y_out, y_in))
    block = bt.extrude("funnel", [(inner, -20), (W - inner, -20), (W - inner, top_in), (inner, top_in)], high - low, (0, low, 0), "y")
    for vertex in block.data.vertices:
        if abs(vertex.co.y - y_out) < 1e-3:
            vertex.co.x = outer if vertex.co.x < MIDDLE else W - outer
            if vertex.co.z > 0:
                vertex.co.z = top_out
    return block


# ---------------------------------------------------------------------------------------------------- body
body = []
left, right = v["front glass x"][0], W - v["front glass x"][0]
glass_y, glass_top = v["front glass y"], v["front glass top"]
top, bottom, edge = v["housing top"], v["housing bottom"], v["housing edge radius"]
rear_y = v["rear panel y"]

shell = bt.box("shell", (W, D, top + 40), (0, 0, -40), edge, 3, SHELL)
bt.cut(shell, span("floor", (-5, W + 5), (-5, D + 5), (-50, bottom)), inside=SHELL)
bt.cut(shell, span("inside", (left, right), (glass_y - 3, rear_y + 3), (0, glass_top)), inside=CAVE)
bt.cut(shell, funnel(edge - 1, left, -1, glass_y, top - edge + 1, glass_top), inside=SHELL)
bt.cut(shell, funnel(edge - 1, left, D + 1, rear_y, top - edge + 1, glass_top), inside=SHELL)
seam_z, seam_y = v["side seam z"], v["side seam y"]
slot_y, slot_z, slot = v["light slot y"], v["light slot z"], v["light slot height"] / 2
inner_y = v["inner light line y"]
for a, b in ((-1, 1.2), (W - 1.2, W + 1)):
    bt.cut(shell, span("seam", (a, b), (2, seam_y), (seam_z - 0.35, seam_z + 0.35)), inside=SEAM)
    bt.cut(shell, span("seam", (a, b), (seam_y - 0.35, seam_y + 0.35), (5, seam_z + 0.35)), inside=SEAM)
    bt.cut(shell, span("notch", (a, b), (seam_y - 3, seam_y + 0.5), tuple(v["side notch z"])), inside="dark_inside")
for a, b in ((-1, left + 1), (right - 1, W + 1)):
    bt.cut(shell, span("seam", (a, b), (-1, glass_y + 1), (seam_z - 0.35, seam_z + 0.35)), inside=SEAM)
    bt.cut(shell, span("slot", (a, b), tuple(slot_y), (slot_z - slot, slot_z + slot)), inside="dark_inside")
body.append(shell)
body += both(span("slot unlit", (1.6, left - 1), (slot_y[0] + 0.6, slot_y[1] - 0.6), (slot_z - 1.1, slot_z + 1.1), material="lamp_off"))
line_x, line_z = v["inner light line x"], v["inner light line z"]
ledge = span("light ledge", (left + 0.2, line_x), (inner_y[0] - 2, inner_y[1] + 1), (line_z - 7, line_z + 27), material=CAVE)
bt.cut(ledge, span("groove", (line_x - 4, line_x + 1), tuple(inner_y), (line_z - slot, line_z + slot)), inside="dark_inside")
body += both(ledge)
hide = json.loads((HERE / "spec.json").read_text(encoding="utf-8"))["parts"]
hide = next(part["hide_by"][2] for part in hide if part["name"] == "lamp")
# A dark block behind the light side walls. The lamps that are not lit wait inside it, out of sight.
body += both(span("dark block", (left + 0.2, line_x + 6), (inner_y[0] - 4, inner_y[1] + 1.5), (v["deck top"] + hide - 3, 300), material=CAVE))
body += both(span("line unlit", (line_x - 3.5, line_x - 1.4), (inner_y[0] + 0.6, inner_y[1] - 0.6), (line_z - 1.1, line_z + 1.1), material="lamp_off"))

# Base, feet, deck and the front sill
x0, x1 = v["base plate x"]
base_top = bottom + 0.2
body.append(bt.extrude("base", [(x0 + 8, 4), (x1 - 8, 4), (x1, 12), (x1, v["base plate y"][1]), (x0, v["base plate y"][1]), (x0, 12)],
                       9.0 - v["base plate bottom"], (0, 0, v["base plate bottom"]), edge=0.6, material=DECK))
body.append(span("base step", (x0 + 2, x1 - 2), (v["sill front y"], v["base plate y"][1] - 2), (8.5, base_top), material=DECK))
body.append(bt.feet([(x, y) for x in v["feet x"] for y in v["feet y"]], v["foot radius"], v["base plate bottom"] + 0.5))
deck, channel = v["deck top"], v["channel x"]
sill_y = v["sill front y"]
plate = span("deck", (left, right), (sill_y + 1.5, 338), (base_top - 0.5, deck), material=DECK)
bt.cut(plate, span("channel", tuple(channel), (0, 330), (v["channel floor"], deck + 5)), inside=DECK)
body.append(plate)
sill = span("sill", (left + 4, right - 4), (sill_y, sill_y + 1.8), (bottom - 1, deck), material=SILL)
bt.cut(sill, span("notch", tuple(channel), (0, 40), (v["channel floor"], deck + 5)), inside=SILL)
body.append(bt.soften(sill, 0.3))
for x in (46, 210):                                     # the two stickers against trapped fingers
    body.append(bt.panel("sticker", 24, 17, (x, 32, deck), "z", "y", 0.15, 1, 0, material="print_white"))
    for grow, colour, high in ((1.0, "print_black", 0.25), (0.8, "yellow_plastic", 0.35)):
        triangle = bt.extrude("triangle", [(-7.5 * grow, -4.4 * grow), (7.5 * grow, -4.4 * grow), (0, 8.4 * grow)], 0.1, (0, 0, high), material=colour)
        body.append(bt.on_surface(triangle, (x, 30.5, deck), "z", "y"))
    body.append(bt.on_surface(bt.box("sign", (1.4, 4.6, 0.1), (-0.7, -1.6, 0.5), material="print_black"), (x, 30.5, deck), "z", "y"))

# What is seen inside: posts at the glass, light side walls, dark back with rails, spindle and motor
post_x, post_y = v["front post x"], v["front post y"]
window = v["upper window bottom"]
body += both(span("post", (post_x[0] + 0.3, post_x[1]), tuple(post_y), (bottom, window - 0.6), radius=0.5, segments=1, material=BLACK))
body += both(span("post", (post_x[0] + 0.3, post_x[1]), (glass_y + 4.3, post_y[1]), (window - 0.6, 300), material=BLACK))
for height in (40, 112, 138):
    body += both(bt.screw((post_x[1], 22, height), "x", 2.4, 1.0))
(near, far), (y_near, y_far) = v["inner wall angle x"], v["inner wall y"]
walls = both(bt.extrude("side wall", [(left + 0.2, y_near), (near, y_near), (far, y_far), (far, y_far + 1.5), (left + 0.2, y_far + 1.5)],
                        300 - deck, (0, 0, deck - 0.2), material=WALL))
body += walls
inside = []
for y, z in ((96, 50), (96, 66), (96, 104)):
    x = near + (far - near) * (y - y_near) / (y_far - y_near)
    body += both(bt.screw((x - 0.2, y, z), (1, -0.13, 0), 2.0, 0.6, "dark_metal"))
back = v["back wall y"]
inside.append(span("back wall", (left + 0.2, right - 0.2), (back, back + 3), (30, 300), material=CAVE))
rail_y, rail_low = v["rail y"], v["rail bottom"]
for x in v["rail x"]:
    inside.append(span("rail", (x - 4.3, x + 4.3), (rail_y, rail_y + 14), (rail_low, 299), radius=0.5, segments=1, material=SHEET))
inside.append(span("cross plate", (63, 197), (rail_y + 16, rail_y + 20), (79.5, 108), material=SHEET))
inside.append(bt.cylinder("spindle", 4, 230, (122, rail_y + 9, 60), sides=20, material="brushed_steel"))
inside.append(bt.cylinder("motor", 26, 34, (98, rail_y + 42, 42), edge=1.5, sides=36, material="light_grey"))
inside.append(bt.cylinder("pulley", 24, 8, (98, rail_y + 42, 77), edge=1, sides=36, material="dark_metal"))
inside.append(span("motor bracket", (124, 148), (rail_y + 30, rail_y + 56), (40, 78), radius=1, segments=1, material="dark_metal"))
body += bt.shade(inside, 0.7)

# The black front: opaque print above, tinted glass below it, screen, print
print_low = v["black print bottom"]
body.append(bt.plate("black front", (right - left, 4, glass_top - print_low), (left, glass_y, print_low), 0.5, 0.3, "y", 2, BLACK))
body.append(bt.plate("upper window", (right - left, 4, print_low - window), (left, glass_y, window), 0.5, 0, "y", 2, SMOKED))
for z in v["print stripes"]:
    body.append(span("stripe", (left + 0.3, right - 0.3), (glass_y - 0.1, glass_y + 0.1), (z - 0.9, z + 0.9), material=BLACK))
(sx0, sx1), (sz0, sz1) = v["screen glass x"], v["screen glass z"]
body.append(front_only(bt.panel("screen glass", sx1 - sx0, sz1 - sz0, ((sx0 + sx1) / 2, glass_y, (sz0 + sz1) / 2), thick=0.15, corner=2, edge=0, material=SCREEN)))
for words, what in (("INTELLIXCAP 96", "name print"), ("AZENTA", "maker print")):
    (a, b), (low, high) = v[f"{what} x"], v[f"{what} z"]
    body.append(fit(bt.text(words, high - low, (a, glass_y, (low + high) / 2), align="left", material="print_white", font=FONT, detail=3), a, b))
a, b = v["maker print x"]
body.append(fit(bt.text("LIFE SCIENCES", 1.7, (a, glass_y, 243.8), align="left", material="print_white", detail=2, font=FONT), a, a + 21))

# Emergency stop: brass collar, green ring, red knob
ex, ey, knob, low = v["emergency stop x"], v["emergency stop y"], v["emergency stop knob radius"], v["emergency stop knob bottom"]
collar = v["emergency stop collar radius"]
body.append(bt.revolve("collar", [(0, top - 0.5), (collar, top - 0.5), (collar, top + 0.8), (10.2, top + 5.2), (10.2, low - 1.6), (0, low - 1.6)],
                       (ex, ey, 0), sides=40, material="brass"))
body.append(bt.cylinder("ring", 10.6, 1.8, (ex, ey, low - 1.7), sides=40, material="lamp_green"))
red = bt.cylinder("knob", knob, H - low, (ex, ey, low), edge=1.6, sides=40, material="red_plastic")
body.append(red)
for i in range(20):                                     # the grip of the knob
    rib = bt.box("rib", (1.1, 1.2, 8.5), (-0.55, -knob - 0.25, low + 2), material="red_plastic")
    body.append(bt.move(bt.turn(rib, i * 18), (ex, ey, 0)))

# Rear panel: hand slot, label, pocket with the connectors, power inlet with switch
rear = span("rear panel", (left - 0.2, right + 0.2), (rear_y - 3, rear_y), (bottom, glass_top + 0.2), material=REAR)
(px0, px1), (pz0, pz1) = v["rear pocket x"], v["rear pocket z"]
step_x, step_z, floor_z = px0 + 0.60 * (px1 - px0), pz0 + 0.53 * (pz1 - pz0), pz0 + 0.28 * (pz1 - pz0)
pocket = [(px0, pz1), (px0, step_z), (step_x, step_z), (step_x, floor_z), (px1, floor_z), (px1, pz1)]
(hx0, hx1), (hz0, hz1) = v["rear hand slot x"], v["rear hand slot z"]
bt.cut(rear, bt.extrude("pocket", pocket, 10, (0, rear_y - 6, 0), "y"), inside=POCKET)
bt.cut(rear, bt.plate("hand slot", (hx1 - hx0, 10, hz1 - hz0), (hx0, rear_y - 6, hz0), 8, 0, "y"), inside=REAR)
bt.seam_frame(rear, px1 - px0 + 14, pz1 - pz0 + 22, ((px0 + px1) / 2, rear_y, (pz0 + pz1) / 2 + 3), "y", corner=6, gap=0.5, depth=1.0)
body.append(rear)
for x0_, x1_, z0_, z1_ in ((108, 120, 138.2, 138.7), (108, 120, 141.8, 142.3), (108, 108.5, 138.2, 142.3), (119.5, 120, 138.2, 142.3), (104, 108, 140, 140.5), (120, 124, 140, 140.5),
                           (57, 70, 140, 140.5), (60, 60.5, 140.5, 142.5), (63, 63.5, 138, 140)):      # simple signs: serial plug, USB
    body.append(span("sign", (x0_, x1_), (rear_y - 0.05, rear_y + 0.25), (z0_, z1_), material="light_grey"))
box = span("pocket box", (px0 - 3, px1 + 3), (rear_y - 30, rear_y - 2.5), (floor_z - 3, pz1 + 3), material=REAR)
bt.cut(box, bt.extrude("hollow", pocket, 30, (0, rear_y - 27, 0), "y"), inside=POCKET)
body.append(box)
hand = span("hand box", (hx0 - 2, hx1 + 2), (rear_y - 28, rear_y - 2.5), (hz0 - 2, hz1 + 2), material="dark_grey")
bt.cut(hand, bt.plate("hollow", (hx1 - hx0, 30, hz1 - hz0), (hx0, rear_y - 25, hz0), 8, 0, "y"), inside="dark_inside")
body.append(hand)
body.append(span("serial plug", (99, 130), (rear_y - 20, rear_y - 8), (pz1 - 6, pz1 + 0.5), radius=0.8, segments=1, material="brushed_steel"))
body.append(span("serial core", (105, 124), (rear_y - 18, rear_y - 10), (pz1 - 6.3, pz1 - 5), material="black_plastic"))
body.append(span("usb plug", (57, 69), (rear_y - 20, rear_y - 9), (pz1 - 5, pz1 + 0.5), radius=0.5, segments=1, material="brushed_steel"))
inlet_x, inlet_z = px0 + 41, step_z - 25                # middle of the power inlet
body.append(bt.panel("inlet", 28, 46, (inlet_x, rear_y, inlet_z), "y", thick=1.8, corner=1.5, material="black_plastic"))
body.append(bt.panel("switch", 19, 13, (inlet_x, rear_y + 1.8, inlet_z + 12), "y", thick=1.6, corner=1, material=BLACK))
body.append(bt.text("O", 3.2, (inlet_x + 5, rear_y + 3.4, inlet_z + 12), "y", material="print_white"))
body.append(bt.text("I", 3.2, (inlet_x - 5, rear_y + 3.4, inlet_z + 12), "y", material="print_white"))
body.append(bt.panel("socket", 22, 16, (inlet_x, rear_y + 1.8, inlet_z - 10), "y", thick=0.2, corner=3, material="dark_inside"))
for x, z in ((-6, -11.5), (0, -7.5), (6, -11.5)):
    body.append(span("pin", (inlet_x + x - 1, inlet_x + x + 1), (rear_y + 1, rear_y + 2.6), (inlet_z + z - 2, inlet_z + z + 2), material="brushed_steel"))
(lx0, lx1), (lz0, lz1) = v["rear label x"], v["rear label z"]
body.append(bt.panel("rear label", lx1 - lx0, lz1 - lz0, ((lx0 + lx1) / 2, rear_y, (lz0 + lz1) / 2), "y", thick=0.3, corner=4, material="print_white"))
body.append(bt.panel("type plate", 44, 24, (163, rear_y, 157), "y", thick=0.3, corner=1, material="black_plastic"))
for i, long_line in enumerate((34, 26, 30, 18)):        # the print on it cannot be read in any picture: only lines
    body.append(span("line", (182 - long_line, 182), (rear_y + 0.25, rear_y + 0.4), (163 - 4 * i, 164 - 4 * i), material="light_grey"))
for x, z in ((23, 294), (233, 294), (209, 236), (47, 236), (229, 150), (23, 150), (229, 18), (200, 18), (56, 18), (23, 18)):
    body.append(bt.screw((x, rear_y, z), "y", 3.2, 0.8))

# ---------------------------------------------------------------------------------------------------- door
low = v["door closed bottom"]
door_y, thick = v["door closed front y"], v["door thickness"]
wide = v["door width"]
door = [bt.plate("door glass", (wide, thick, v["door height"]), (MIDDLE - wide / 2, door_y, low), 2, 0.4, "y", 3, SMOKED)]
(bx0, bx1), (by0, by1), (bz0, bz1) = v["door bar x"], v["door bar y"], v["door bar above door bottom"]
door.append(span("bar", (bx0, bx1), (door_y + thick, by1), (low + bz0, low + bz1), radius=0.8, segments=1, material=BLACK))
pin_y, pin_z = (by0 + by1) / 2, low + (bz0 + bz1) / 2
kx0, kx1 = v["door knob x"]
for a, b, axis in ((bx0, kx0, "-x"), (bx1, kx1, "x")):
    door.append(bt.cylinder("knob", 3.6, abs(b - a), (a, pin_y, pin_z), axis, 1.2, 20, material="brushed_steel"))
ay0, ay1 = v["door arm y closed"]
arm_top = v["door arm top above door bottom"]
hook = [(pin_y - 5, bz0), (15, bz0), (18, bz0 + 4.5), (38, bz0 + 8), (ay1, bz0 + 19), (ay1, arm_top - 28), (ay1 + 2.5, arm_top - 18), (ay1 + 1, arm_top - 6),
        (ay1 - 6, arm_top), (ay0 + 3, arm_top - 2), (ay0 + 0.7, arm_top - 13), (ay0 + 0.7, bz0 + 24), (ay0 - 3, bz0 + 15), (20, bz0 + 11), (pin_y - 5, bz0 + 11)]
ax0, ax1 = v["door arm x"]
arm = bt.soften(bt.extrude("arm", hook, ax1 - ax0, (ax0, 0, low), "x", material="black_plastic"), 0.6, 1, 50)
door += both(arm)
rod_y, rod_z = v["door rod y closed"], v["door rod height closed"]
rx0, rx1 = v["door rod x"]
door.append(bt.cylinder("rod", 2.6, rx1 - rx0, (rx0, rod_y, rod_z), "x", 0.5, 16, material="brushed_steel"))
tz0, tz1 = v["door tab z closed"]
for x in v["door tab x"]:
    door.append(span("lug", (x - 6.5, x + 6.5), (rod_y - 3.5, rod_y + 1), (rod_z - 4, tz0 + 17), radius=0.8, segments=1, material="black_plastic"))
    door.append(span("tab", (x - 6.5, x + 6.5), (rod_y - 2, rod_y - 0.5), (tz0 + 16, tz1), material="brass"))
    door.append(bt.screw((x, rod_y - 3.5, tz0 + 10), "-y", 3.6, 1.4))

# ---------------------------------------------------------------------------------------------------- tray
seat, wide, deep = v["stage height"], v["stage width"], v["tray depth"]
tx0, tx1, ty0, ty1 = MIDDLE - wide / 2, MIDDLE + wide / 2, CENTRE - deep / 2, CENTRE + deep / 2
step = v["tray bottom step"]
tray = [span("tray plate", (tx0, tx1), (ty0, ty1), (step, seat), radius=0.6, segments=1, material=TRAY)]
tray.append(span("tray slab", tuple(v["tray slab x"]), (ty0, ty1), (v["tray slab bottom"], step + 0.5), radius=0.4, segments=1, material=TRAY))
long, short = v["rack long"] / 2 + 0.5, v["rack short"] / 2 + 0.5
cx, cy = v["tray corner length"]
for side in (-1, 1):
    for end in (-1, 1):
        a, b = sorted((MIDDLE + side * wide / 2, MIDDLE + side * (wide / 2 - cx)))
        c, d = sorted((CENTRE + end * deep / 2, CENTRE + end * (deep / 2 - cy)))
        corner = span("corner", (a, b), (c, d), (seat - 0.5, v["tray corner top"]), material=TRAY)
        bt.cut(corner, span("rack", (MIDDLE - long, MIDDLE + long), (CENTRE - short, CENTRE + short), (seat - 2, seat + 20)), inside=TRAY)
        bt.cut(corner, bt.cylinder("hole", 3.0, 5, (MIDDLE + side * (wide / 2 - 5.5), CENTRE + end * (deep / 2 - 4.7), v["tray corner top"] - 0.6), sides=20), inside=TRAY)
        tray.append(bt.soften(corner, 0.6, 1))
        tray.append(bt.screw((MIDDLE + side * (wide / 2 - 5.5), CENTRE + end * (deep / 2 - 4.7), v["tray corner top"] - 0.55), "z", 2.6, 0.5, up="y"))
    a, b = sorted((MIDDLE + side * wide / 2, MIDDLE + side * (wide / 2 - 4)))
    tray.append(span("side guide", (a, b), (ty0 + cy, ty1 - cy), (seat - 0.5, v["tray side guide top"]), radius=0.4, segments=1, material=TRAY))
marks = []                                              # the milling tool left bows in the plate
for i in range(14):
    marks.append(bt.tube("mark", 9 + 9 * i, 6 + 9 * i, 0.12, (MIDDLE - 30, CENTRE - 60, seat - 0.05), sides=72, start=0, end=180, material=MILLED))
marks = bt.join("marks", marks)
bt.common(marks, span("inner field", (tx0 + 17, tx1 - 17), (ty0 + 1.5, ty1 - 1.5), (seat - 2, seat + 2)))
tray.append(marks)
sheet = v["tray sheet z"]
tray.append(span("sheet", (tx0, tx1), (ty1 - 0.5, ty1 + v["tray sheet length"]), tuple(sheet), material=DECK))

# ---------------------------------------------------------------------------------------------------- head
head = []
(gx0, gx1), (gz0, gz1), beam_y = v["head beam x"], v["head beam z"], v["head beam y"]
back_y = 2 * CENTRE - beam_y                            # the head lies evenly around the rack
head.append(span("beam", (gx0, gx1), (beam_y, back_y), (gz0, gz1), radius=0.6, segments=1, material=SHEET))
head.append(span("motor block", (56, 200), (ROWS[0] + 5, back_y - 4), (gz1, gz1 + 62), material=CAVE))
for x in COLUMNS:
    head.append(bt.cylinder("motor", 3.9, 40, (x, ROWS[0], gz1), sides=12, material="dark_metal"))
(lz0, lz1) = v["driver sleeve z"]
end, bit = v["cap driver end z"], v["driver bit length"]
(cz0, cz1), (mz0, mz1) = v["cartridge z"], v["cartridge plate z"]
drivers, rods = [], []
for x in COLUMNS:
    for y in ROWS:
        rods.append(bt.cylinder("rod", v["driver rod radius"], gz0 - lz1 + 9, (x, y, lz1 - 8.5), sides=6, material="brushed_steel"))
        drivers.append(bt.cylinder("sleeve", v["driver sleeve radius"], lz1 - lz0 + 0.5, (x, y, lz0 - 0.5), sides=8, material=BRASS))
        drivers.append(bt.cylinder("driver", v["cap driver radius"], cz0 - end + 0.5, (x, y, end), sides=8, material=BLACK))
        drivers.append(bt.cylinder("bit", 1.7, bit, (x, y, end - bit), sides=6, top_radius=1.9, material="dark_grey"))
head += rods
holder = [(CENTRE - 48, mz1), (CENTRE - 48, mz0 + 8), (CENTRE - 45, mz0), (CENTRE + 48, mz0), (CENTRE + 48, mz1)]
ox0, ox1 = v["frame opening x"]
drivers.append(bt.extrude("cartridge holder", holder, ox1 - ox0 - 5, (ox0 + 2.5, 0, 0), "x", 0.3, SHEET))

fx0, fx1 = v["frame x"]
f_top, f_y = v["frame top"], v["frame front y"]
bends, bend_y = v["frame bend heights"], v["frame bend y"]
front = [(f_y, f_top), *zip(bend_y, bends)]
(oz0, oz1), chamfer = v["frame opening z"], v["frame opening chamfer z"]
sx0, sx1 = v["frame opening bottom x"]
opening = bt.extrude("opening", [(ox0, oz1), (ox0, chamfer), (sx0, oz0), (sx1, oz0), (ox1, chamfer), (ox1, oz1)], 40, (0, 40, 0), "y")
for (y_a, z_a), (y_b, z_b), tone in zip(front, front[1:], (SHEET, SHEET_LIGHT, SHEET_DARK)):
    face = bt.extrude("frame", [(y_a, z_a - 0.02), (y_b, z_b + 0.02), (y_b + 2.6, z_b + 0.02), (y_a + 2.6, z_a - 0.02)], fx1 - fx0, (fx0, 0, 0), "x", material=tone)
    head.append(bt.cut(face, opening, inside=tone, keep=True))
bt.delete(opening)
head += both(span("cheek", (fx0, fx0 + 2.2), (f_y + 2, back_y - 10), (bends[1], f_top), material=SHEET))
for x in v["frame screw x"]:
    head.append(bt.screw((x, f_y, v["frame screw z"]), "-y", 2.8, 1.6, "dark_metal"))
deep = v["cartridge depth"] / 2
inner = fx0 + 3
drivers.append(span("cartridge", (inner, W - inner), (CENTRE - deep + 3, CENTRE + deep), (cz0, cz1), radius=0.8, segments=1, material="black_plastic"))
wing = bt.extrude("wing", [(inner, cz1), (inner, 101), (inner + 26, 101), (inner + 36, cz1)], 4, (0, CENTRE - deep + 2.2, 0), "y", 0.4, "black_plastic")
drivers += both(wing)

ribbon_x = v["ribbon x"]


def ribbon(foot, y):
    """A flat cable that hangs in a bow from the beam to the frame. `foot` = x of its lower end."""
    top, steps = sum(ribbon_x) / 2 - 2.3, 9
    path = []
    for i in range(steps + 1):                          # it leaves the beam straight down and bows outwards
        a = math.radians(90 * i / steps)
        path.append((top + (foot - top) * (1 - math.cos(a)), gz0 + 0.5 - (gz0 - f_top + 1.5) * math.sin(a)))
    return bt.extrude("ribbon", path + [(x + 4.6, z) for x, z in reversed(path)], 0.6, (0, y, 0), "y", material="light_grey")


head += both(ribbon(60.5, f_y + 5)) + both(ribbon(46.5, f_y + 34))
curtain_y = CENTRE + v["cartridge depth"] / 2 + 0.8
head.append(span("light curtain", (55, 201), (curtain_y, curtain_y + 4), (92, 105), radius=0.8, segments=1, material="black_plastic"))
head.append(span("film", (74, 182), (curtain_y - 0.3, curtain_y + 0.5), (94.5, 101), material=FILM))
head += both(span("curtain leg", (inner, inner + 5), (curtain_y, curtain_y + 4), (92, bends[1] + 8), material="dark_metal"))

bt.shade(head, 1.15)
bt.shade([d for d in drivers if d.name.split(".")[0] != "sleeve"], 1.0)

# ---------------------------------------------------------------------------------------------------- lamp and screen
lamps = {}
for colour in ("green", "orange", "red"):
    bars = both(span("slot", (0.8, left - 0.3), (slot_y[0] + 0.3, slot_y[1] - 0.3), (slot_z - 1.35, slot_z + 1.35), material=f"slot_{colour}"))
    bars += both(span("line", (line_x - 3.8, line_x - 0.6), (inner_y[0] + 0.3, inner_y[1] - 0.3), (line_z - 1.35, line_z + 1.35), material=f"slot_{colour}"))
    floor_z, x = v["deck top"] + 0.4, line_x + 0.3
    for name, low, high in (("near", floor_z, 62), ("middle", 62, 84), ("far", 84, 108)):
        gap = 2 if name == "near" else 0                # the bright line itself stays free
        for a, b in ((low, line_z - gap), (line_z + gap, high)) if gap else ((low, high),):
            bars += both(span("glow", (x, x + 0.4), (inner_y[0] - 1.5, inner_y[1] + 0.5), (a, b), material=f"glow_{colour}_{name}"))
    lamps[colour] = bars

(qx0, qx1), (qz0, qz1) = v["screen picture x"], v["screen picture z"]
SCREEN_Y = glass_y - 0.3                               # the picture stands a hair in front of the screen glass
mid_x, mid_z = (qx0 + qx1) / 2, (qz0 + qz1) / 2


def picture(title, *things):
    """The lit screen: dark ground, lilac bar with its text, and what stands below it."""
    ground = bt.panel("ground", qx1 - qx0, qz1 - qz0, (mid_x, SCREEN_Y, mid_z), thick=0.1, corner=0, edge=0, sink=0, material=SCREEN)
    bar = bt.panel("bar", qx1 - qx0, 4.6, (mid_x, SCREEN_Y, qz1 - 2.3), thick=0.2, corner=0, edge=0, sink=0, material=LILAC)
    return [ground, bar, write(title, 2.2, qx0 + 3, qz1 - 2.4, "left", 0.2), *things]


def write(words, height, x, z, align="centre", proud=0.1):
    return bt.text(words, height, (x, SCREEN_Y - proud, z), align=align, thick=0.12, material=WHITE, detail=2, font=FONT)


def flat(outline, x, z, colour, proud=0.1):
    return bt.extrude("sign", outline, 0.12, (x, SCREEN_Y - proud - 0.12, z), "y", material=colour)


def disc(radius, x, z, colour, proud=0.1, sides=28, hole=0):
    make = bt.tube("ring", radius, hole, 0.12, (x, SCREEN_Y - proud, z), "-y", sides=sides, material=colour) if hole else \
        bt.cylinder("disc", radius, 0.12, (x, SCREEN_Y - proud, z), "-y", sides=sides, material=colour)
    return make


def busy(word):
    """Hourglass and tube, as the manual shows them during decapping and recapping (pages 60 and 63)."""
    x, z = mid_x - 9, mid_z - 7
    glass = [(-5.4, -9), (5.4, -9), (5.4, -6), (1.1, 0), (5.4, 6), (5.4, 9), (-5.4, 9), (-5.4, 6), (-1.1, 0), (-5.4, -6)]
    ends = [flat([(-7, a), (7, a), (7, a + 1.8), (-7, a + 1.8)], x, z, TEAL, 0.2) for a in (-10.6, 8.8)]
    sand = [flat([(-4.4, -8.6), (4.4, -8.6), (3.6, -5.6), (0, -3.6), (-3.6, -5.6)], x, z, SAND, 0.2), flat([(-2.2, 3.4), (2.2, 3.4), (0.5, 0.4), (-0.5, 0.4)], x, z, SAND, 0.2)]
    tube = [(-2, 7), (-2, -7), (-1.4, -9), (0, -10), (1.4, -9), (2, -7), (2, 7)]
    inside = [(-1.4, 2), (-1.4, -7), (0, -9.2), (1.4, -7), (1.4, 2)]
    return picture(word, write(word, 3, mid_x, qz1 - 11), flat(glass, x, z, PALE), *ends, *sand, flat(tube, mid_x + 12, z, PALE), flat(inside, mid_x + 12, z, TEAL, 0.2),
                   flat([(-2.4, 7), (2.4, 7), (2.4, 10.6), (-2.4, 10.6)], mid_x + 12, z, "light_grey"))


def button(words, x, z, wide, high=5.6):
    """A grey button with its lilac rim, as in the manual."""
    rim = bt.panel("rim", wide, high, (x, SCREEN_Y - 0.1, z), thick=0.12, corner=1.2, edge=0, sink=0, material=LILAC)
    face = bt.panel("face", wide - 0.8, high - 0.8, (x, SCREEN_Y - 0.2, z), thick=0.12, corner=0.9, edge=0, sink=0, material=BUTTON)
    return [rim, face, write(words, 2.3, x, z, proud=0.32)]


def home(title, *more):
    """The start screen: start button, information, standby, settings."""
    return picture(title, disc(9.5, mid_x, mid_z - 1, PLAY), flat([(-3.6, -5.2), (5.6, 0), (-3.6, 5.2)], mid_x, mid_z - 1, WHITE, 0.25),
                   disc(4.2, qx1 - 11, qz1 - 13, LILAC, hole=3.5), flat([(-0.35, -2), (0.35, -2), (0.35, 0.7), (-0.35, 0.7)], qx1 - 11, qz1 - 13, WHITE), disc(0.45, qx1 - 11, qz1 - 11.3, WHITE, sides=10), flat(moon, qx0 + 11, qz0 + 8, LILAC),
                   flat(gear, qx1 - 11, qz0 + 8, LILAC), disc(1.5, qx1 - 11, qz0 + 8, SCREEN, 0.25, 12), *more)


moon = [(4 * math.cos(math.radians(a)), 4 * math.sin(math.radians(a))) for a in range(95, 356, 20)]
moon += [(1.6 + 3.4 * math.cos(math.radians(a)), 1.6 + 3.4 * math.sin(math.radians(a))) for a in range(300, 149, -25)]
gear = [((4.2 if i % 4 < 2 else 3.1) * math.cos(math.pi * i / 16), (4.2 if i % 4 < 2 else 3.1) * math.sin(math.pi * i / 16)) for i in range(32)]
screens = {
    "home": home("Cartridge 10    No Caps on pins"),
    "home_caps": home("Cartridge 10    Caps on pins"),
    "scanning": picture("Scanning height", write("Scanning height", 3, mid_x, mid_z + 11), write("Please wait...", 3, mid_x, mid_z + 5)),
    "decapping": busy("Decapping"),
    "recapping": busy("Recapping"),
    "standby": [bt.panel("ground", qx1 - qx0, qz1 - qz0, (mid_x, SCREEN_Y, mid_z), thick=0.1, corner=0, edge=0, sink=0, material=SCREEN),
                bt.panel("grey", qx1 - qx0 - 2, qz1 - qz0 - 2, (mid_x, SCREEN_Y, mid_z), thick=0.2, corner=0, edge=0, sink=0, material=STANDBY),
                write("Press to leave Standby", 2.3, mid_x, mid_z, proud=0.2)],
    # Red = "error code is displayed on screen". The box is drawn like the error box on page 72; its words are ours.
    "error": picture("Cartridge 10", bt.panel("rim", 66, 30, (mid_x, SCREEN_Y - 0.1, mid_z - 1), thick=0.12, corner=1.5, edge=0, sink=0, material=LILAC),
                     bt.panel("box", 65, 29, (mid_x, SCREEN_Y - 0.2, mid_z - 1), thick=0.12, corner=1.2, edge=0, sink=0, material=SCREEN),
                     bt.panel("title", 65, 6, (mid_x, SCREEN_Y - 0.3, mid_z + 10.5), thick=0.12, corner=0.5, edge=0, sink=0, material=ALARM),
                     write("Error", 2.6, mid_x - 30, mid_z + 10.5, "left", 0.42), write("The machine has stopped", 2.6, mid_x, mid_z + 1, proud=0.32),
                     *button("OK", mid_x + 22, mid_z - 10, 14)),
    "recovery": picture("Cartridge 10", *[thing for i, words in enumerate(("Eject Caps", "Screw head Up", "Initialization (Restart)", "Safety Door Up", "Open Tray"))
                                          for thing in button(words, mid_x - 6, qz1 - 10 - 9.2 * i, 62, 7.6)],
                        flat([(-0.9, -4), (0.9, -4), (0.9, 0), (3, 0), (0, 4), (-3, 0), (-0.9, 0)], qx1 - 12, mid_z + 11, LILAC),
                        flat([(-0.9, 4), (0.9, 4), (0.9, 0), (3, 0), (0, -4), (-3, 0), (-0.9, 0)], qx1 - 12, mid_z - 5, LILAC)),
}

# ---------------------------------------------------------------------------------------------------- rack, tube and cap (each around x = y = 0)
long, short = v["rack long"], v["rack short"]
low_part, deck_top, inset = v["rack lower part"], v["rack deck top"], v["rack upper inset"]
rack_body = bt.plate("rack", (long - 0.2, short, low_part), (-long / 2 + 0.2, -short / 2, 0), 3, 0.5, "z", 4, RACK)
hx, hy, cut_corner = long / 2 - inset, short / 2 - inset, 7
upper = bt.extrude("upper", [(-hx, -hy), (hx, -hy), (hx, hy), (-hx + cut_corner, hy), (-hx, hy - cut_corner)], deck_top - low_part + 1, (0, 0, low_part - 1),
                   material=RACK)
bt.cut(upper, span("well", (-6.1 * PITCH, 6.1 * PITCH), (-4.1 * PITCH, 4.1 * PITCH), (low_part + 4.5, 40)), inside=RACK)
for side in (-1, 1):                                    # the four openings in the deck beside the tubes
    for y in (-17, 17):
        bt.cut(upper, span("pocket", (side * 58.6 - 2, side * 58.6 + 2), (y - 7, y + 7), (low_part + 3, 40)), inside="dark_inside")
upper = bt.soften(upper, 0.5, 1, 50)
holes = [bt.extrude("well", [(4.2 * math.cos(math.pi * k / 4), 4.2 * math.sin(math.pi * k / 4)) for k in range(8)], 0.15,
                    ((i - 5.5) * PITCH, (j - 3.5) * PITCH, low_part + 4.45), material="dark_inside") for i in range(12) for j in range(8)]
rack = [rack_body, upper, *holes]         # the wells are only drawn as dark spots; the foot of the rack is solid
rise = v["rack end wall top"]
for side in (-1, 1):                                    # the end walls stand higher in the middle: room for the barcode
    a = side * long / 2
    wall = bt.extrude("end wall", [(-short / 2 + 9, low_part - 1), (short / 2 - 9, low_part - 1), (short / 2 - 13, rise), (-short / 2 + 13, rise)], inset + 0.4,
                      (a + 0.2 if side < 0 else a - inset - 0.4, 0, 0), "x", material=RACK)
    rack.append(wall)
    for end in (-1, 1):
        if (side, end) == (-1, 1):
            continue                                    # corner A1 is cut off
        a, b = sorted((side * hx, side * (hx - v["rack corner length"])))
        c, d = sorted((end * hy, end * (hy - 1.6)))
        rack.append(span("corner", (a, b), (c, d), (deck_top - 1, v["rack corner top"]), material=RACK))
        a, b = sorted((side * hx, side * (hx - 1.6)))
        c, d = sorted((end * hy, end * (hy - v["rack corner length"])))
        rack.append(span("corner", (a, b), (c, d), (deck_top - 1, v["rack corner top"]), material=RACK))
rack.append(bt.panel("code field", 46, 6.5, (-long / 2 + 0.2, 0, 7), "-x", thick=0.1, corner=0.3, edge=0, material="print_white"))
x = -21
for i, width in enumerate((1, 2, 1, 1, 3, 1, 2, 2, 1, 1, 2, 1, 3, 1, 1, 2, 1)):     # an invented bar pattern, not a code of anybody
    rack.append(bt.panel("bar", width * 0.6, 5, (-long / 2 + 0.1, x, 7), "-x", thick=0.1, sink=0, corner=0, edge=0, material="print_black"))
    x += width * 0.6 + 1.6
for i in range(13):                                     # small posts stand between the tubes
    for j in range(9):
        rack.append(bt.cylinder("pin", v["rack pin radius"] * 0.9, v["rack pin top"] - low_part - 4, ((i - 6) * PITCH, (j - 4) * PITCH, low_part + 4), sides=6,
                                material=RACK))

tall, shoulder = v["tube height"], v["tube shoulder height"]
r_out, r_neck, r_foot, r_in = v["tube outer width"] / 2, v["tube neck width"] / 2, v["tube foot width"] / 2, v["tube inner width top"] / 2
r_low, round_r, under = v["tube inner width bottom"] / 2, v["tube inner bottom radius"], v["tube bottom thickness"]
outside = [(0, 0), (r_foot - 0.3, 0), (r_foot, 0.6), (r_foot + 0.75, 4.8), (r_out, shoulder - 1), (r_out, shoulder), (r_neck, shoulder), (r_neck, tall)]
hollow = [(r_in, tall), (r_low, under + round_r), (0.75 * round_r, under + 0.35 * round_r), (0, under)]
tube = [bt.revolve("tube", outside + hollow, sides=12, material=CLEAR)]
tube.append(bt.revolve("label", [(r_foot + 0.84, 5.2), (r_out - 0.02, shoulder - 3), (r_out - 0.4, shoulder - 3), (r_foot + 0.5, 5.2)], sides=12, material="print_black"))
tube.append(bt.revolve("thread", [(r_neck - 0.1, tall - 2.6), (r_neck + 0.05, tall - 2.2), (r_neck - 0.1, tall - 1.8)], sides=12, material=CLEAR))

tube.append(bt.cylinder("code foot", r_foot, 1.0, (0, 0, -0.02), sides=12, material="print_black"))
r_cap, ribs, cap_tall = v["cap width"] / 2, v["cap ribs"], v["cap height"]
outline = [((r_cap - (0.28 if i % 2 else 0)) * math.cos(math.pi * i / ribs), (r_cap - (0.28 if i % 2 else 0)) * math.sin(math.pi * i / ribs)) for i in range(2 * ribs)]
cap = bt.extrude("cap", outline, cap_tall, material=CAP)
narrow, star = v["cap socket width"][0] / 2, []
for i in range(16):
    r = narrow + 0.4 if i % 2 else narrow - 0.35
    star.append((r * math.cos(math.pi * i / 8), r * math.sin(math.pi * i / 8)))
bt.cut(cap, bt.extrude("socket", star, 10, (0, 0, cap_tall - v["cap socket depth"])), inside=CAP)
bt.cut(cap, bt.tube("ring for the tube", r_neck + 0.25, r_in - 0.25, 10, (0, 0, cap_tall - 1.0 - 10), sides=12), inside=CAP)
cap = [cap]

# ---------------------------------------------------------------------------------------------------- files
made, boxes = {}, {}
groups = {"body": body, "door": door, "tray": tray, "head": head, "drivers": drivers}
groups.update({f"lamp_{c}": things for c, things in lamps.items()})
groups.update({f"screen_{s}": [front_only(thing) for thing in things] for s, things in screens.items()})
for name, things in groups.items():
    low_corner, high_corner = bt.bounds(*things)
    corner = (0, 0, 0) if name == "body" else tuple(round(c, 2) for c in low_corner)
    made[name] = bt.export(name, things, HERE / f"{name}.glb", origin=corner)
    boxes[name.split("_")[0]] = (corner, [round(b - a, 2) for a, b in zip(low_corner, high_corner)])
for name, things in (("rack", rack), ("tube", tube), ("cap", cap)):
    size = next(item["size"] for item in spec["labware"] if item["name"] == name)
    made[name] = bt.export(name, things, HERE / f"{name}.glb", origin=(-size[0] / 2, -size[1] / 2, 0))

# Place and box of the parts follow from the shapes, so this script writes them into spec.json itself.
text = json.loads((HERE / "spec.json").read_text(encoding="utf-8"))
for part in text["parts"]:
    part["at"], part["size"] = list(boxes[part["name"]][0]), boxes[part["name"]][1]
(HERE / "spec.json").write_text(json.dumps(text, indent=1) + "\n", encoding="utf-8", newline="\n")

bt.measure(HERE)

# ---------------------------------------------------------------------------------------------------- pictures and checks
motion = {m["part"]: m for m in spec["motions"]}
floor, reach = v["tube floor above rack base"], motion["tray"]["to"]
cap_on = floor + v["tube height with cap"] - cap_tall                               # underside of a cap above the rack base
stroke = v["cap driver end z"] - seat - cap_on - cap_tall                           # how far the head goes down for this rack


def forward(lift):
    """How far the door stands in front of its closed place."""
    r, m = motion["door"]["arc"]["radius"], motion["door"]["arc"]["middle"]
    return math.sqrt(r * r - (lift - m) ** 2) - math.sqrt(r * r - m * m)


FULL = {}


def many(name, y_by, z):
    """All 96 tubes or caps as one thing, for pictures and checks."""
    if name not in FULL:
        FULL[name] = bt.join(f"{name}s", [bt.copy(made[name], by=(x, y, 0)) for x in COLUMNS for y in ROWS])
    return bt.copy(FULL[name], by=(0, y_by, z))


def posed(lift=0.0, out=0.0, down=0.0, below=0.0, colour="green", screen="home", rack_there=True, caps="tubes"):
    """The machine with its parts in these places. `caps` = on the "tubes", in the "head" or None."""
    things = [made["body"], bt.copy(made["door"], by=(0, -forward(lift), lift)), bt.copy(made["tray"], by=(0, -out, 0)),
              bt.copy(made["head"], by=(0, 0, -down)), made[f"lamp_{colour}"], made[f"screen_{screen}"],
              bt.copy(made["drivers"], by=(0, 0, -down - below))]
    if rack_there:
        things.append(bt.copy(made["rack"], by=(MIDDLE, CENTRE - out, seat + 0.02)))
        things.append(many("tube", -out, seat + floor))
    if caps:
        place = (-out, seat + cap_on + 0.02) if caps == "tubes" else (0, v["cap driver end z"] - cap_tall - down - below)
        things.append(many("cap", *place))
    return things


if "--check" in bt.arguments():
    from mathutils.bvhtree import BVHTree
    trees = {}

    def tree(name, thing):
        if name not in trees:
            trees[name] = BVHTree.FromPolygons([v_.co for v_ in thing.data.vertices], [tuple(p.vertices) for p in thing.data.polygons])
        return trees[name]

    def moved(name, by):
        """The collision tree of a thing somewhere else."""
        thing = FULL.get(name) or made[name]
        shift = [(v_.co.x + by[0], v_.co.y + by[1], v_.co.z + by[2]) for v_ in thing.data.vertices]
        return BVHTree.FromPolygons(shift, [tuple(p.vertices) for p in thing.data.polygons])

    many("tube", 0, 0), many("cap", 0, 0)
    end, way, bad, tried = motion["door"]["to"], v["driver way against the frame"], 0, 0

    def look(what, **places):
        """Do any two of these cut each other? places: name = shift."""
        global bad, tried
        found = {name: moved(name, by) for name, by in places.items()}
        names = [*found, "body"]
        for i, one in enumerate(names):
            for other in names[i + 1:]:
                if {one, other} in ({"tube", "cap"}, {"head", "drivers"}, {"rack", "tube"}):
                    continue                            # screwed together; one slides in the other; the rack has no real wells
                hits = len(found[one].overlap(found[other] if other in found else tree("body", made["body"])))
                tried, bad = tried + 1, bad + bool(hits)
                if hits:
                    print("CHECK", what, one, other, hits)

    def rack_at(out):
        return {"rack": (MIDDLE, CENTRE - out, seat + 0.08), "tube": (0, -out, seat + floor + 0.02)}

    for i in range(13):
        lift, out, down = end * i / 12, v["tray way to the extended stage"] * i / 12, (stroke - way) * i / 12
        up = {"head": (0, 0, 0), "drivers": (0, 0, 0)}
        look(f"door {lift:.1f}", door=(0, -forward(lift), lift), tray=(0, 0, 0), **up, **rack_at(0), cap=(0, 0, seat + cap_on + 0.02))
        look(f"tray {out:.1f}", door=(0, -forward(end), end), tray=(0, -out, 0), **up, **rack_at(out), cap=(0, -out, seat + cap_on + 0.02))
        look(f"head {down:.1f}", door=(0, 0, 0), tray=(0, 0, 0), head=(0, 0, -down), drivers=(0, 0, -down), **rack_at(0), cap=(0, 0, seat + cap_on - 0.05))
        low = way * i / 12 - 0.05
        look(f"drivers {low:.1f}", door=(0, 0, 0), tray=(0, 0, 0), head=(0, 0, way - stroke), drivers=(0, 0, way - stroke - low), **rack_at(0), cap=(0, 0, seat + cap_on - 0.05))
    look("head lowest", door=(0, 0, 0), tray=(0, 0, 0), head=(0, 0, -motion["head"]["to"]), drivers=(0, 0, -motion["head"]["to"] - way))
    print("CHECK pairs", tried, "with contact", bad)

if "--render" in bt.arguments():
    chosen = bt.arguments()[bt.arguments().index("--render") + 1:]
    end = motion["door"]["to"]
    pictures = {
        "closed": ((38, 18), dict(caps=None, rack_there=False)),
        "open": ((38, 24), dict(lift=end, out=reach)),
        "caps_in_head": ((-32, 12), dict(lift=end, out=reach, caps="head", screen="home_caps")),
        "decapping": ((0, 7), dict(down=stroke - v["driver way against the frame"], below=v["driver way against the frame"], screen="decapping")),
        "back": ((150, 18), dict(caps=None, rack_there=False)),
    }
    for file, (view, pose) in pictures.items():
        if not chosen or file in chosen:
            things = posed(**pose)
            bt.render(HERE / "preview" / f"{file}.png", view, things)
