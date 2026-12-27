"""Builds the GLB files of the MicroSpin from spec.json. Start it with Blender, see ../common/README.md.

The machine is round, so everything is drawn around its vertical axis at x = 0, y = 0 and moved to its place at the end.
The front looks to -y. Angles here count from the front, positive to the right as seen by somebody in front of it.
All sizes that can be seen or touched come from spec.json; numbers here are only roundings and small gaps.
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
R, TOP = v["body radius"], v["height"]
PANEL = R - 0.5                             # outer face of the white panels; the cover stands 0.5 mm over
COVER = TOP - v["cover thickness"]          # underside of the blue cover
SIDES = 144                                 # corners of a full circle: smooth, and still light
PIN_Y, PIN_Z, SEAT = v["bucket pin from axis"], v["bucket pin height"], v["plate seat height"]

bt.start()
NAVY = bt.paint("navy", bt.from_hex("#0b2a50"), roughness=0.42, shine=0.35)
WHITE = bt.paint("shell_white", (0.80, 0.80, 0.80), roughness=0.38)
CHAMBER = bt.paint("chamber_black", (0.030, 0.032, 0.036), roughness=0.5)
STEEL = bt.paint("machined_steel", (0.36, 0.37, 0.38), metallic=0.6, roughness=0.45)
GREY = bt.paint("bucket_grey", (0.27, 0.29, 0.30), metallic=0.35, roughness=0.5)
PAD = bt.paint("bucket_pad", (0.17, 0.18, 0.19), metallic=0.2, roughness=0.6)
HOOD = bt.paint("vent_white", (0.66, 0.66, 0.66), roughness=0.5)          # the hoods shade themselves; the viewer knows no shadow
DOOR = bt.paint("door_white", (0.73, 0.73, 0.73), roughness=0.4)          # it lies 5 mm deeper than the panel around it
RIM = bt.paint("chamber_rim", (0.055, 0.058, 0.064), roughness=0.35, shine=0.6)


def rad(angle):
    return math.radians(angle)


def on_arc(radius, angle):
    return radius * math.sin(rad(angle)), -radius * math.cos(rad(angle))


def ring(name, outer, inner, low, high, first=-180, last=180, **more):
    """A pipe, or the part of it between two angles from the front."""
    sides = more.pop("sides", SIDES)
    return bt.tube(name, outer, inner, high - low, (0, 0, low), sides=sides, start=first - 90, end=last - 90, **more)


def opening(half, back, bottom, corner):
    """The cutter for an opening in the front and in the top, one block that is open to both. `back` = distance from the axis."""
    return bt.plate("opening", (2 * half, 400, 400), (-half, -400 - back, bottom), corner=corner, axis="y", segments=8)


def dark_inside(thing, test):
    """Blacken the faces that look into the housing: there is no light in there, but the viewer does not know that."""
    thing.data.materials.append(bt.material("dark_inside"))
    slot = len(thing.data.materials) - 1
    for face in thing.data.polygons:
        if test(face.center, face.normal):
            face.material_index = slot
    return thing


def inwards(centre, normal):
    return centre.x * normal.x + centre.y * normal.y < -0.7 * math.hypot(centre.x, centre.y)


# ---------------------------------------------------------------------------------------------------- housing
half, bottom, back = v["opening half width"], v["opening bottom"], v["notch back from axis"]
strip, strip_half = v["strip angle"], v["strip width"] / 2
wall = v["panel thickness"]
body = []

front_panel = ring("front panel", PANEL, PANEL - wall, v["skirt top"], COVER, -strip + strip_half, strip - strip_half, edge=0.6,
                   material=WHITE)
body.append(dark_inside(bt.cut(front_panel, opening(half, back, bottom, v["opening corner radius"])), inwards))
for first, last in ((strip + strip_half, 180 - strip_half), (-180 + strip_half, -strip - strip_half)):
    body.append(dark_inside(ring("side panel", PANEL, PANEL - wall, v["skirt top"], COVER, first, last, edge=0.6, material=WHITE), inwards))
for angle in (-strip, strip, 180):          # the blue frame behind the panels shows between them; the one at the back is a guess
    body.append(dark_inside(ring("strip", PANEL - 1.1, PANEL - wall - 0.2, v["skirt top"] - 1, COVER + 1, angle - 3, angle + 3, material=NAVY),
                            inwards))

low, side_low, step = v["skirt front bottom"], v["skirt side bottom"], v["skirt step angle"]
skirt = ring("skirt", PANEL - 0.5, PANEL - 6, low, v["skirt top"] - 0.6, material=NAVY)
layers = 7                                  # the front reaches down further, with a soft step at both ends
for i in range(layers):
    share = (i + 0.5) / layers
    begin = step + 1.9 * math.sin(math.pi * (share - 0.5))
    bt.cut(skirt, ring("gap", R + 5, R - 12, low - 2 if i == 0 else low + (side_low - low) * i / layers - 0.01,
                       low + (side_low - low) * (i + 1) / layers, begin, 360 - begin), inside=NAVY)
body.append(bt.soften(skirt, 0.8, 2, 60))
body.append(bt.cylinder("bottom plate", R - 5, 3, (0, 0, side_low + 1), sides=SIDES, material="dark_grey"))
body.append(bt.feet([on_arc(v["feet from axis"], a) for a in (0, 120, 240)], v["foot radius"], side_low + 2))

cover = bt.cylinder("cover", R, TOP - COVER, (0, 0, COVER), sides=SIDES, material=NAVY)
notch = bt.plate("notch", (2 * half, 400, 40), (-half, -400 - back, COVER - 10), corner=v["notch corner radius"], segments=8)
bt.soften(bt.cut(cover, notch, inside=NAVY), 1.2, 3, angle=50)
body.append(dark_inside(cover, lambda centre, normal: normal.z < -0.99))
edge = math.degrees(math.asin(half / R))
for side in (-1, 1):                        # small tongues of the cover at the front corners of the opening
    first, last = sorted((side * (edge - 0.9), side * (edge + 0.15)))
    body.append(ring("tongue", R - 0.3, R - 4.2, COVER - v["cover lip drop"], COVER + 0.6, first, last, sides=720, material=NAVY))

for angle in (v["screw angle inside"], v["screw angle outside"]):
    for side in (-1, 1):
        for height in v["screw heights"]:
            head = bt.cylinder("head", 4.4, 2.6, (0, 0, -0.2), edge=1.6, sides=16, material="brushed_steel")
            socket = bt.cylinder("socket", 1.7, 0.1, (0, 0, 2.42), sides=6, material="dark_inside")
            body.append(bt.turn(bt.on_surface(bt.join("screw", [head, socket]), (0, -PANEL, height)), side * angle))


def vent(first, last, z):
    """One hood of the side vents: it slopes outwards, looks down, and fades into the wall at both ends."""
    deep, tall = v["vent depth"], v["vent pitch"] - 1.2
    hood = bt.revolve("vent", [(R - 2, z + 1.5), (R + deep - 1.2, z + 1.5), (R + deep - 0.8, z), (R + deep, z + 0.6),
                               (R + deep - 0.2, z + 2.5), (R + deep * 0.62, z + tall * 0.6), (R + 0.6, z + tall - 0.6),
                               (R - 2, z + tall)], sides=2 * SIDES, start=first - 90, end=last - 90, material=HOOD)
    for vertex in hood.data.vertices:
        x, y, _ = vertex.co
        out, angle = math.hypot(x, y), math.degrees(math.atan2(x, -y))
        near_end = min(angle - first, last - angle) / 2.6
        if out > R - 1 and near_end < 1:
            keep = math.sqrt(max(0.0, 1 - (1 - max(near_end, 0)) ** 2))
            factor = (R - 1.5 + (out - R + 1.5) * keep) / out
            vertex.co.x, vertex.co.y = x * factor, y * factor
    return hood


for first, last in v["vent angles"]:
    for i in range(v["vent count"]):
        body.append(vent(first, last, v["vent lowest edge"] + i * v["vent pitch"]))
        z = v["vent lowest edge"] + i * v["vent pitch"]     # the dark air gap under each hood
        body.append(ring("air gap", PANEL + 0.15, PANEL - 1, z - 2.2, z + 1, first + 1.6, last - 1.6, material="black_plastic"))
dot_angle, dot_height = v["panel dot"]
body.append(bt.turn(bt.cylinder("dot", 2.4, 1.2, (0, -PANEL + 0.3, dot_height), "-y", 0.4, 20, material="light_grey"), dot_angle))


# ---------------------------------------------------------------------------------------------------- print
def square_letters(words, height, stroke):
    """Thin technical letters with rounded corners, drawn by ourselves: the maker's word is of that kind, no font here is.

    Every letter is a set of lines on a grid: 6 wide, capitals 10 high, small letters 7.
    """
    lines = {
        "H": (6, [[(0, 0), (0, 10)], [(6, 0), (6, 10)], [(0, 5.4), (6, 5.4)]]),
        "i": (0, [[(0, 0), (0, 7)], [(0, 8.9), (0, 10)]]),
        "g": (5, [[(5, 1), (1, 1), (0, 2), (0, 6), (1, 7), (4.2, 7), (5, 6.2), (5, -1.8), (4, -2.8), (0.8, -2.8)]]),
        "h": (5, [[(0, 0), (0, 10)], [(0, 7), (4, 7), (5, 6), (5, 0)]]),
        "R": (6, [[(0, 0), (0, 10), (5, 10), (6, 9), (6, 6), (5, 5), (0, 5)], [(3, 5), (6.2, 0)]]),
        "e": (5, [[(5, 0), (1, 0), (0, 1), (0, 6), (1, 7), (4, 7), (5, 6), (5, 4.4), (0, 2.8)]]),
        "s": (5, [[(4.9, 7), (1, 7), (0, 6), (0, 4.8), (5, 2.4), (5, 1), (4, 0), (0, 0)]]),
    }
    unit, x, pieces = height / 10, 0.0, []
    for letter in words:
        width, strokes = lines[letter]
        for line in strokes:
            points = [(x + a * unit, b * unit) for a, b in line]
            for (a, b), (c, d) in zip(points, points[1:]):
                long, turn = math.hypot(c - a, d - b), math.degrees(math.atan2(d - b, c - a))
                bar = bt.box("bar", (long + stroke * 0.7, stroke, 0.3), (-stroke * 0.35, -stroke / 2, -0.05), material="print_black")
                pieces.append(bt.move(bt.turn(bar, turn), (a, b, 0)))
        x += (width + 1.9) * unit
    return bt.on_surface(bt.join("letters", pieces), (0, 0, 0))


tall, base = v["print capital height"], v["print foot height"]
maker = bt.move(square_letters("HighRes", tall[0], 1.45), (0, -PANEL, base[0]))
name = bt.text(bt.serif("MicroSpin"), tall[1], (0, -PANEL, base[1] + tall[1] / 2), align="left", bold=-0.09,
               font="NotoSansMath-Regular.woff2")
for line, (left, right) in ((maker, v["print span HighRes"]), (name, v["print span MicroSpin"])):
    (x0, _, _), (x1, _, _) = bt.bounds(line)
    bt.move(bt.scale(line, ((right - left) / (x1 - x0), 1, 1), (x0, 0, 0)), (left - x0, 0, 0))
    body.append(bt.wrap(line, PANEL))

# ---------------------------------------------------------------------------------------------------- spin chamber
# Black, with its own opening behind the one of the housing. Its lower lip is what a gripper meets first.
r_out, r_in, roof, floor = v["chamber outer radius"], v["lip inner radius"], v["chamber roof top"], v["chamber floor"]
under_roof, chamber_back = v["chamber roof underside"], v["chamber opening back from axis"]
chamber = bt.cylinder("chamber", r_out, roof - floor + 12, (0, 0, floor - 12), sides=96, material=CHAMBER)
bt.cut(chamber, bt.cylinder("inside", r_in, under_roof - floor, (0, 0, floor), sides=96), inside=CHAMBER)
post, corner = v["chamber opening half width"], v["chamber roof corner radius"]
bt.cut(chamber, opening(post, 60, v["lip top"], v["chamber opening corner radius"]), inside=RIM)
bt.cut(chamber, bt.plate("roof opening", (2 * post, 400, 60), (-post, -400 - chamber_back, under_roof - 5), corner=corner, segments=8),
       inside=RIM)
seam_high, seam_low = v["chamber lid seam"]
bt.cut(chamber, ring("seam", r_out + 5, r_out - 2, seam_high - 0.7, seam_high + 0.7), inside="dark_inside")     # lid and wall are two pieces
for side in (-1, 1):
    bt.cut(chamber, bt.box("step", (4, 2.4, seam_high - seam_low), (side * post - 2, -math.sqrt(r_out ** 2 - post ** 2) + 5, seam_low)),
           inside="dark_inside")
bt.soften(chamber, 2.0, 3, angle=50)
web_long, web_high = v["chamber corner web"]
webs, web_y = [], -math.sqrt(r_in ** 2 - post ** 2)
curve = [rad(a) for a in range(0, 91, 9)]               # a hollow curve from the post up to the roof, on both sides of the opening
outline = [(web_y + web_long * (1 - math.cos(a)), under_roof - web_high * (1 - math.sin(a))) for a in curve]
outline += [(web_y + web_long, under_roof + 0.6), (web_y - 3, under_roof + 0.6), (web_y - 3, under_roof - web_high)]
for side in (-1, 1):
    web = bt.extrude("corner web", outline, 24, (post if side > 0 else -post - 24, 0, 0), "x", 0.5, material=CHAMBER)
    webs.append(bt.common(web, bt.cylinder("limit", r_in + 3, 60, (0, 0, under_roof - 50), sides=96)))
from_x, to_x, block_low = v["blocks under the roof"]
for side in (-1, 1):
    webs.append(bt.plate("block", (to_x - from_x, 16, under_roof - block_low + 0.5), (from_x if side > 0 else -to_x, -20, block_low), 3.5, 0.5, "y",
                         material="black_plastic"))
    webs += [bt.screw((side * x, y, roof), "z", 3.2, 1.0, up="y") for x, y in v["chamber lid screws"]]
sleeve = bt.cylinder("sleeve", R - 7, 3, (0, 0, v["door bottom"] - 6), sides=SIDES, material=CHAMBER)       # closes the gap below the door
bt.cut(sleeve, bt.cylinder("hole", r_out - 1, 20, (0, 0, v["door bottom"] - 15), sides=96), inside=CHAMBER)
chamber_parts = [chamber, sleeve, *webs]
x, y, r = v["floor fitting"]
chamber_parts.append(bt.cylinder("fitting", r, 3.5, (x, y, floor - 0.5), edge=1, sides=32, material=CHAMBER))
flange_radius, flange_top = v["shaft flange"]
chamber_parts.append(bt.cylinder("flange", flange_radius, flange_top - floor + 1, (0, 0, floor - 1), edge=1.5, sides=48, material=STEEL))

# The holder of the upper bearing: a flat plate that narrows downwards, a rib behind each edge, and a clamp around the shaft.
web, ribs, clamp = v["bearing plate"], v["bearing ribs"], v["bearing clamp"]
wide, narrow = web["top half width"], web["bottom half width"]
outline = [(narrow, web["bottom"]), (narrow, web["slant to"]), (wide, web["slant from"]), (wide, under_roof + 1)]
outline += [(-x, z) for x, z in reversed(outline)]
holder = [bt.extrude("web", outline, web["thickness"], (0, -chamber_back, 0), "y", 0.4, material=STEEL)]
top, foot, thick = ribs["top half width"], ribs["bottom half width"], ribs["width"]
rib = [(foot, ribs["bottom"]), (top, web["slant from"]), (top, under_roof + 1), (top - thick, under_roof + 1),
       (top - thick, web["slant from"] + 1), (foot - thick, ribs["bottom"])]
for side in (-1, 1):
    points = [(side * x, z) for x, z in rib]
    holder.append(bt.extrude("rib", points, 2 * chamber_back - 14, (0, -chamber_back + web["thickness"], 0), "y", 0.6, material=STEEL))
collar = bt.cylinder("clamp", clamp["radius"], clamp["top"] - clamp["bottom"], (0, 0, clamp["bottom"]), edge=1, sides=48, material=STEEL)
holder.append(bt.common(collar, bt.box("limit", (80, 2 * chamber_back - web["thickness"] - 0.2, 60),
                                       (-40, -chamber_back + web["thickness"] + 0.1, 300))))
bt.shade(chamber_parts, 0.5)
bolt = bt.cylinder("fitting bolt", 2.6, 1.5, (x, y, floor + 2.5), edge=0.5, sides=16, material="brushed_steel")
chamber_parts.append(bt.shade(bolt, 0.6))
bt.shade(holder, 0.28)
body += chamber_parts + holder

# ---------------------------------------------------------------------------------------------------- door
r_door, plate_low, plate_top = v["door front radius"], v["door plate bottom"], v["door plate top"]
end, side, waist, nose = v["door front half angle"], v["door side from axis"], v["door waist"], v["door nose radius"]
slant = v["door slanted edge angle"]
right = [on_arc(r_door - 1.6, end * i / 22) for i in range(1, 22)]                      # front edge, from the middle to the right
right += [on_arc(r_door - 2.4, end - 0.4), on_arc(r_door - 5, end), on_arc(r_door - 18, end)]
start = right[-1]
right += [((1 - a) ** 2 * start[0] + 2 * a * (1 - a) * (side + 1) + a * a * side,
           (1 - a) ** 2 * start[1] + 2 * a * (1 - a) * (waist - 9) + a * a * (waist + 6)) for a in (0.25, 0.5, 0.75, 1)]
across, along = math.sin(rad(slant)), -math.cos(rad(slant))                             # direction in which the slanted edge looks
tip = (side, (nose - side * across) / along)                                            # where the side meets the slanted edge
begin, stop = (side, tip[1] - 13), (tip[0] - 13 * along, tip[1] + 13 * across)
right += [tuple((1 - a) ** 2 * p + 2 * a * (1 - a) * q + a * a * w for p, q, w in zip(begin, tip, stop)) for a in (0, .2, .4, .6, .8, 1)]
right += [on_arc(nose, slant + (180 - slant) * i / 6) for i in range(6)]                # the round end about the axis
outline = [on_arc(r_door - 1.6, 0), *right, on_arc(nose, 180), *[(-x, y) for x, y in reversed(right)]]
door_plate = bt.extrude("door plate", outline, plate_top - plate_low, (0, 0, plate_low), material=WHITE)
opened = next(m["to"] for m in spec["motions"] if m["part"] == "door")
relief = bt.box("relief", (100, 90, v["door step height"] + 1), (-v["door step from axis"], -60, plate_low - 1))
bt.cut(door_plate, bt.turn(relief, opened), inside=WHITE)                               # seen when the door is open: room for the hub
door = [bt.soften(door_plate, 1.6, 3, 60)]
door.append(ring("door front", r_door, r_door - 4, v["door bottom"], plate_low - 0.5, -end, end, edge=0.8, material=DOOR))
for angle in v["door screw angles"]:
    door.append(bt.turn(bt.screw((0, -v["door screw radius"], plate_top), "z", 3.6, 0.5, up="y"), angle))
hub_low = v["door hub bottom"]
door.append(bt.cylinder("door hub", v["door hub radius"], plate_low + v["door step height"] - hub_low + 0.2, (0, 0, hub_low), edge=0.8,
                        sides=48, material="brushed_steel"))

# ---------------------------------------------------------------------------------------------------- rotor
low, high = v["rotor beam bottom"], v["rotor beam top"]
loop_in, loop_thick = v["bucket loop inner side"], v["bucket loop thickness"]
deep, hub, bow = v["rotor beam half width"], v["rotor hub radius"], v["rotor beam curve from"]
arm_in, arm_out = v["rotor arm inside"], v["rotor arm inside"] + v["rotor arm width"]
reach = PIN_Y + 13
quarter = [on_arc(hub, a) for a in (6, 14, 22, 30)]
quarter = [(x, -y) for x, y in quarter] + [(12.5, deep + 0.7), (17, deep), (bow, deep)]
quarter += [(bow + (arm_in - bow) * math.sin(rad(a)), deep + 40 * (1 - math.cos(rad(a)))) for a in range(10, 91, 10)]
quarter += [(arm_in, reach - 4), (arm_in + 4, reach), (arm_out - 5, reach), (arm_out, reach - 6)]
beam = [(x, -y) for x, y in quarter] + [(x, y) for x, y in reversed(quarter)]
beam += [(-x, y) for x, y in quarter] + [(-x, -y) for x, y in reversed(quarter)]
collar_radius, collar_low = v["shaft collar"]
rotor = [bt.soften(bt.extrude("beam", beam, high - low, (0, 0, low), material=STEEL), 1.0, 2, 50)]
rotor.append(bt.cylinder("shaft", v["shaft radius"], collar_low - flange_top - 0.5, (0, 0, flange_top + 0.5), edge=0.6, sides=36,
                         material=STEEL))
rotor.append(bt.cylinder("collar", collar_radius, low - collar_low + 0.5, (0, 0, collar_low - 0.2), sides=36, material=STEEL))
rotor.append(bt.cylinder("shaft top", v["shaft top radius"], clamp["bottom"] - high - 0.3, (0, 0, high - 0.2), sides=24, material=STEEL))
for y in (-1, 1):
    rotor.append(bt.cylinder("dowel", 2.4, 0.8, (0, y * (hub - 0.4), (low + high) / 2 - 0.5), "y" if y > 0 else "-y", 0.2, 16,
                             material="light_grey"))
bt.shade(rotor, 0.3)
pins = []
head_from = v["bucket pin heads apart"] / 2
for x in (-1, 1):
    for y in (-1, 1):
        way = "x" if x > 0 else "-x"
        pins.append(bt.cylinder("pin", 8.2, arm_in - head_from, (x * (head_from + 1), y * PIN_Y, PIN_Z), way, sides=28, material=STEEL))
        pins.append(bt.cylinder("pin head", v["bucket pin head radius"], loop_in - head_from - 0.8, (x * head_from, y * PIN_Y, PIN_Z), way,
                                edge=0.8, sides=28, material=STEEL))
rotor += bt.shade(pins, 0.65)                # they are the brightest thing in there, also in the videos


# ---------------------------------------------------------------------------------------------------- bucket
def bucket():
    """The bucket at the front, hanging down."""
    long, short, thick = v["bucket floor size"]
    pad_long, pad_short = v["bucket pad size"]
    under = SEAT - thick
    pieces = [bt.box("floor", (long, short, thick - 0.1), (-long / 2, -PIN_Y - short / 2, under), 1.2, 1, material=GREY)]
    pieces.append(bt.plate("pad", (pad_long, pad_short, 0.6), (-pad_long / 2, -PIN_Y - pad_short / 2, SEAT - 0.6), corner=3, edge=0,
                           material=PAD))
    for x in v["bucket floor holes"]:
        pieces.append(bt.cylinder("hole", 2.4, 0.1, (x, -PIN_Y, SEAT - 0.05), sides=16, material="dark_inside"))
    # A bent strip: up from the floor in a curve, then straight up to the pin. Its slot runs down into the curve.
    outer, bend, width = loop_in + loop_thick, v["bucket loop bend"], v["bucket loop width"]
    head = PIN_Z + width / 2
    curve = [rad(a) for a in range(0, 91, 10)]
    centre = (outer - bend, under + bend)
    strip = [(60, under), *[(centre[0] + bend * math.sin(a), centre[1] - bend * math.cos(a)) for a in curve], (outer, head)]
    strip += [(loop_in, head), *[(centre[0] + (bend - loop_thick) * math.sin(a), centre[1] - (bend - loop_thick) * math.cos(a))
                                 for a in reversed(curve)], (60, under + loop_thick)]
    leg = bt.extrude("leg", strip, width, (0, -PIN_Y - width / 2, 0), "y", material=GREY)
    slot = v["bucket slot width"]
    bt.cut(leg, bt.plate("slot", (60, slot, PIN_Z - under + 3), (loop_in - 14, -PIN_Y - slot / 2, under + 5.5), slot / 2, 0, "x", 8), inside=GREY)
    rounded = bt.plate("round head", (80, width, 160), (50, -PIN_Y - width / 2, head - 160), width / 2, 0, "x", 8, GREY)
    bt.soften(bt.common(leg, rounded), 1, 2, 50)
    pieces += [leg, bt.mirror(leg)]
    # Two tabs at every corner hold the plate.
    x0, y0, tall = 127.76 / 2 + 0.6, 85.48 / 2 + 0.6, v["corner tab height"] + 0.5
    for x in (-1, 1):
        for y in (-1, 1):
            along_x, along_y = (x * (x0 - 8.5), y * (y0 + 1.25)), (x * (x0 + 1.25), y * (y0 - 8.5))
            pieces.append(bt.box("tab", (13, 2.5, tall), (along_x[0] - 6.5, -PIN_Y + along_x[1] - 1.25, SEAT - 0.5), 0.6, 1, material=GREY))
            pieces.append(bt.box("tab", (2.5, 13, tall), (along_y[0] - 1.25, -PIN_Y + along_y[1] - 6.5, SEAT - 0.5), 0.6, 1, material=GREY))
    return pieces


bucket_1 = bt.shade(bucket(), 0.36)
bucket_2 = [bt.turn(bt.copy(piece), 180) for piece in bucket_1]

# ---------------------------------------------------------------------------------------------------- files
made, boxes = {}, {}
for name, pieces in (("body", body), ("door", door), ("rotor", rotor), ("bucket_1", bucket_1), ("bucket_2", bucket_2)):
    for piece in pieces:
        bt.move(piece, (R, R, 0))
    low_corner, high_corner = bt.bounds(*pieces)
    corner = (0, 0, 0) if name == "body" else tuple(round(c, 2) for c in low_corner)
    boxes[name] = (corner, [round(b - a, 2) for a, b in zip(low_corner, high_corner)])
    made[name] = bt.export(name, pieces, HERE / f"{name}.glb", origin=corner)

# Place and box of the parts follow from the shapes, so this script writes them into spec.json itself.
text = json.loads((HERE / "spec.json").read_text(encoding="utf-8"))
for part in text["parts"]:
    part["at"], part["size"] = list(boxes[part["name"]][0]), boxes[part["name"]][1]
(HERE / "spec.json").write_text(json.dumps(text, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
bt.measure(HERE)

motion = {m["part"]: m for m in spec["motions"]}


def posed(door_angle=0, rotor_angle=0, swing=0, more=()):
    """The machine with its parts at these angles, for a picture or a check. `more` hangs in bucket 1."""
    things = [made["body"], bt.turn(bt.copy(made["door"]), door_angle, "-z", motion["door"]["pivot"])]
    things.append(bt.turn(bt.copy(made["rotor"]), rotor_angle, "z", motion["rotor"]["pivot"]))
    for name, thing in (("bucket_1", made["bucket_1"]), ("bucket_2", made["bucket_2"]), *(("bucket_1", m) for m in more)):
        one = bt.turn(bt.copy(thing), swing, motion[name]["axis"], motion[name]["pivot"])
        things.append(bt.turn(one, rotor_angle, "z", motion["rotor"]["pivot"]))
    return things


if "--check" in bt.arguments():
    names, touching, looked = ("body", "door", "rotor", "bucket 1", "bucket 2", "plate"), [], 0
    plates = {h: bt.box(f"plate {h}", (127.76, 85.48, h), (R - 63.88, R - PIN_Y - 42.74, SEAT + 0.3)) for h in (14.35, 44.24, 65)}

    def look(pose, pairs, words):
        """Which of these pairs of parts cut each other in this pose."""
        global looked
        things = posed(**pose)
        for a, b in pairs:
            looked += 1
            if bt.overlaps(things[a], things[b]):
                touching.append(f"{words}: {names[a]} cuts {names[b]}")
        bt.delete(*things[1:])

    for angle in range(0, opened + 1, 7):
        look({"door_angle": angle}, ((1, 0), (1, 2), (1, 3), (1, 4)), f"door {angle}")
    for swing in range(0, 91, 5):
        for angle in (0, 45, 90):
            look({"door_angle": opened, "rotor_angle": angle, "swing": swing}, ((2, 0), (3, 0), (3, 2), (3, 4), (3, 1)),
                 f"swing {swing} rotor {angle}")
        for height, plate in plates.items():
            look({"swing": swing, "more": [plate]}, ((5, 0), (5, 1), (5, 2), (5, 4)), f"plate {height} swing {swing}")
    print(f"CHECK {looked} pairs, {len(touching)} cut each other", *touching, sep="\nCHECK ")
    bt.delete(*plates.values())
if "--render" in bt.arguments():
    for file, view, pose in (("closed", (30, 27), {}), ("open", (30, 32), {"door_angle": opened}), ("back", (150, 25), {})):
        things = posed(**pose)
        bt.render(HERE / "preview" / f"{file}.png", view, things)
        bt.delete(*things[1:])
    for file, pose in (("inside_open", {"door_angle": opened}), ("inside_spinning", {"door_angle": opened, "rotor_angle": 25, "swing": 90})):
        things = posed(**pose)
        bt.render(HERE / "preview" / f"{file}.png", (30, 35), things[1:])       # without the body
        bt.delete(*things[1:])
