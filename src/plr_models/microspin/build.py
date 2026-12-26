"""Builds the GLB files of the MicroSpin from spec.json. Start it with Blender, see ../common/README.md.

The machine is round, so everything is drawn around its vertical axis at x = 0, y = 0 and moved to its place at the end.
The front looks to -y. Angles here count from the front, positive to the right as seen by somebody in front of it.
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
R, TOP = v["body radius"], v["height with feet"]
COVER = TOP - v["cover thickness"]          # underside of the blue cover
SIDES = 144                                 # corners of a full circle: smooth, and still light
PIN_Y, PIN_Z, SEAT = v["bucket pin from axis"], v["bucket pin height"], v["plate seat height"]

bt.start()
NAVY = bt.paint("navy", bt.from_hex("#122a55"), roughness=0.42)
WHITE = bt.paint("shell_white", (0.80, 0.80, 0.80), roughness=0.38)
CHAMBER = bt.paint("chamber_black", (0.022, 0.024, 0.027), roughness=0.45)
STEEL = bt.paint("machined_steel", (0.42, 0.42, 0.42), metallic=0.85, roughness=0.42)
NICKEL = bt.paint("bucket_grey", (0.40, 0.41, 0.40), metallic=0.35, roughness=0.48)


def ring(name, outer, inner, low, high, first=-180, last=180, **more):
    """A pipe, or the part of it between two angles from the front."""
    sides = more.pop("sides", SIDES)
    return bt.tube(name, outer, inner, high - low, (0, 0, low), sides=sides, start=first - 90, end=last - 90, **more)


def around(thing, angle):
    """Turn something drawn at the front to its angle."""
    return bt.turn(thing, angle)


def opening(half, back, bottom, corner):
    """The cutter for the opening in the front and in the top, as one block that is open to both."""
    block = bt.plate("opening", (2 * half, 400, 400), (-half, -400 - back, bottom), corner=corner, axis="y")
    return block


# ---------------------------------------------------------------------------------------------------- body
half, bottom, back = v["opening half width"], v["opening bottom"], v["opening back from axis"]
strip, strip_half = v["seam strip angle"], v["seam strip width"] / 2
wall = v["wall thickness"]
body = []

front_panel = ring("front panel", R - 0.5, R - 0.5 - wall, v["skirt top"], COVER, -strip + strip_half, strip - strip_half, edge=0.6,
                   material=WHITE)
bt.cut(front_panel, opening(half, back, bottom, v["opening corner radius"]))
body.append(front_panel)
for first, last in ((strip + strip_half, 180 - strip_half), (-180 + strip_half, -strip - strip_half)):
    body.append(ring("side panel", R - 0.5, R - 0.5 - wall, v["skirt top"], COVER, first, last, edge=0.6, material=WHITE))
for angle in (-strip, strip, 180):          # the blue frame behind the panels shows between them
    body.append(ring("strip", R - 1.6, R - 6, v["skirt top"] - 1, COVER + 1, angle - 3, angle + 3, material=NAVY))

skirt_low, lip = v["foot height"], v["skirt lip half angle"]
body.append(ring("skirt", R - 1, R - 6, v["skirt side bottom"], v["skirt top"] - 0.6, edge=0.8, material=NAVY))
body.append(ring("skirt lip", R - 1, R - 6, skirt_low, v["skirt side bottom"] + 1, -lip, lip, edge=0.8, material=NAVY))
body.append(bt.cylinder("bottom plate", R - 5, 3, (0, 0, v["skirt side bottom"] + 1), sides=SIDES, material="dark_grey"))
body.append(bt.feet([(165 * math.sin(math.radians(a)), -165 * math.cos(math.radians(a))) for a in (0, 120, 240)], 26,
                    v["skirt side bottom"] + 2))

cover = bt.cylinder("cover", R, TOP - COVER, (0, 0, COVER), sides=SIDES, material=NAVY)
notch = bt.plate("notch", (2 * half, 400, 40), (-half, -400 - back, COVER - 10), corner=v["opening corner radius"], segments=8)
bt.soften(bt.cut(cover, notch, inside=NAVY), 1.6, 3, angle=50)
body.append(cover)

for angle in (v["screw angle inside"], v["screw angle outside"]):
    for side in (-1, 1):
        for height in v["screw heights"]:
            head = bt.cylinder("head", 4.4, 2.6, (0, 0, -0.2), edge=1.6, sides=16, material="brushed_steel")
            socket = bt.cylinder("socket", 1.7, 0.1, (0, 0, 2.42), sides=6, material="dark_inside")
            body.append(around(bt.on_surface(bt.join("screw", [head, socket]), (0, -R + 0.5, height)), side * angle))

for first, last in v["vent angles"]:
    for i in range(v["vent count"]):
        z = v["vent lowest edge"] + i * v["vent pitch"]
        deep = v["vent depth"]
        body.append(bt.revolve("vent", [(R - 2, z), (R + deep - 0.8, z), (R + deep, z + 0.8), (R + deep - 0.3, z + 2.5),
                                        (R + 2.2, z + 8.5), (R - 2, z + 11)], sides=SIDES, start=first - 90, end=last - 90,
                               material=WHITE))

middle = v["print centre height"]
for words, size, x, align, bold in (("HighRes", v["print height HighRes"], -89, "left", 0.3),
                                    ("MicroSpin", v["print height MicroSpin"], 89, "right", 0.0)):
    body.append(bt.wrap(bt.text(words, size, (x, -R + 0.5, middle), align=align, bold=bold), R - 0.5))

# The black spin chamber inside, with its own opening a little smaller than the one of the housing.
r_out, r_in, roof = v["chamber outer radius"], v["chamber inner radius"], v["chamber top"]
floor = v["chamber floor"]
chamber = bt.cylinder("chamber", r_out, roof - floor + 12, (0, 0, floor - 12), sides=96, material=CHAMBER)
bt.cut(chamber, bt.cylinder("inside", r_in, roof - floor - 11, (0, 0, floor), sides=96), inside=CHAMBER)
bt.cut(chamber, opening(half - 5, back - 8, bottom + 7, 14), inside=CHAMBER)
bt.soften(chamber, 1.5, 2, angle=50)
body.append(chamber)
body.append(bt.cylinder("bearing", 24, 21, (0, 0, floor - 1), edge=2, sides=40, top_radius=20, material=STEEL))
body.append(bt.cylinder("upper boss", 25, roof - 11 - 313, (0, 0, 313), edge=1, top_radius=44, sides=40, material="dark_metal"))
body.append(bt.cylinder("sleeve", R - 7, 3, (0, 0, bottom - 9), sides=SIDES, material=CHAMBER))
bt.cut(body[-1], bt.cylinder("hole", r_out - 1, 20, (0, 0, bottom - 15), sides=96), inside=CHAMBER)

# ---------------------------------------------------------------------------------------------------- door
wide, corner = v["door half width"], v["door corner from axis"]
r_door, plate_top, plate_thick = v["door front radius"], v["door plate top"], v["door plate thickness"]
end = math.asin(wide / r_door)
front_arc = [(r_door * math.sin(end * i / 16), -r_door * math.cos(end * i / 16)) for i in range(-16, 17)]
outline = [*front_arc, (wide, -corner), (v["door back half width"], v["door back behind axis"]),
           (-v["door back half width"], v["door back behind axis"]), (-wide, -corner)]
door = [bt.soften(bt.extrude("door plate", outline, plate_thick, (0, 0, plate_top - plate_thick), material=WHITE), 1.8, 3, 25)]
door.append(ring("door front", r_door, r_door - 4, v["door bottom"], plate_top - plate_thick - 0.6, -math.degrees(end),
                 math.degrees(end), edge=0.6, material=WHITE))
for angle in (-22, -7.5, 7.5, 22):
    door.append(around(bt.screw((0, -r_door + 14, plate_top), "z", 3.4, 0.6, up="y"), angle))
door.append(bt.cylinder("door hub", 17, 1.4, (0, 0, plate_top - 0.4), edge=0.5, sides=40, material="brushed_steel"))

# ---------------------------------------------------------------------------------------------------- rotor
low, high = v["rotor beam bottom"], v["rotor beam top"]
loop_in, loop_thick = v["bucket loop inner side"], v["bucket loop thickness"]
arm_in, arm_out = loop_in + loop_thick + 1.5, loop_in + loop_thick + 13.5
reach = PIN_Y + 13
quarter = [(27, 14), (58, 14)]
quarter += [(58 + (arm_in - 58) * math.sin(math.radians(a)), 14 + 44 * (1 - math.cos(math.radians(a)))) for a in range(10, 91, 10)]
quarter += [(arm_in, reach - 4), (arm_in + 4, reach), (arm_out - 5, reach), (arm_out, reach - 6)]
beam = [(x, -y) for x, y in quarter] + [(x, y) for x, y in reversed(quarter)]
beam += [(-x, y) for x, y in quarter] + [(-x, -y) for x, y in reversed(quarter)]
rotor = [bt.soften(bt.extrude("beam", beam, high - low, (0, 0, low), material=STEEL), 1.2, 2, 50)]
rotor.append(bt.cylinder("hub", 25, high - low + 1.5, (0, 0, low - 0.5), edge=1.2, sides=48, material=STEEL))
rotor.append(bt.cylinder("shaft", v["shaft radius"], low - floor - 19, (0, 0, floor + 20), sides=32, material="brushed_steel"))
rotor.append(bt.cylinder("shaft top", 9, 312 - high - 1, (0, 0, high + 1), sides=32, material="brushed_steel"))
for x in (-1, 1):
    for y in (-1, 1):
        rotor.append(bt.cylinder("pin", 8.2, arm_in - loop_in + 1, (x * (loop_in - 1), y * PIN_Y, PIN_Z), "x" if x > 0 else "-x",
                                 sides=28, material="brushed_steel"))
        rotor.append(bt.cylinder("pin head", v["bucket pin radius"], 5, (x * (loop_in - 6), y * PIN_Y, PIN_Z), "x" if x > 0 else "-x",
                                 edge=0.8, sides=28, material="brushed_steel"))


# ---------------------------------------------------------------------------------------------------- bucket
def bucket(name):
    """The bucket at the front, hanging down."""
    long, short, thick = v["bucket floor size"]
    under = SEAT - thick
    pieces = [bt.box("floor", (long, short, thick), (-long / 2, -PIN_Y - short / 2, under), 1.2, 1, material=NICKEL)]
    pieces.append(bt.plate("pad", (112, 72, 0.6), (-56, -PIN_Y - 36, SEAT - 0.5), corner=3, edge=0, material="mid_grey"))
    for x in (-34, 0, 34):
        pieces.append(bt.cylinder("hole", 2.6, 0.1, (x, -PIN_Y, SEAT + 0.05), sides=16, material="dark_inside"))
    # A bent strip: up from the floor in a curve, then straight up to the pin. Its slot runs down into the curve.
    outer, bend = loop_in + loop_thick, 22
    width = v["bucket loop width"]
    head = PIN_Z + width / 2
    curve = [math.radians(a) for a in range(0, 91, 10)]
    centre = (outer - bend, under + bend)
    strip = [(60, under), *[(centre[0] + bend * math.sin(a), centre[1] - bend * math.cos(a)) for a in curve], (outer, head)]
    strip += [(loop_in, head), *[(centre[0] + (bend - loop_thick) * math.sin(a), centre[1] - (bend - loop_thick) * math.cos(a))
                                 for a in reversed(curve)], (60, under + loop_thick)]
    leg = bt.extrude("leg", strip, width, (0, -PIN_Y - width / 2, 0), "y", material=NICKEL)
    slot = 17.4
    bt.cut(leg, bt.plate("slot", (60, slot, PIN_Z - under + 3), (loop_in - 14, -PIN_Y - slot / 2, under + 5.5), slot / 2, 0, "x", 8), inside=NICKEL)
    rounded = bt.plate("round head", (80, width, 160), (50, -PIN_Y - width / 2, head - 160), width / 2, 0, "x", 8, NICKEL)
    bt.soften(bt.common(leg, rounded), 1, 2, 50)
    pieces += [leg, bt.mirror(leg)]
    # Two tabs at every corner hold the plate.
    x0, y0, tall = 127.76 / 2 + 0.6, 85.48 / 2 + 0.6, v["corner tab height"]
    for x in (-1, 1):
        for y in (-1, 1):
            a, c = x * (x0 + 1.25), x * (x0 - 13)
            pieces.append(bt.box("tab", (13, 2.5, tall), (min(a, c) if x > 0 else c - 6.5, -PIN_Y + y * (y0 + 1.25) - 1.25, SEAT - 0.5),
                                 0.6, 1, material=NICKEL))
            pieces.append(bt.box("tab", (2.5, 13, tall), (a - 1.25, -PIN_Y + y * (y0 - 11) - 6.5, SEAT - 0.5), 0.6, 1, material=NICKEL))
    return pieces


bucket_1 = bucket("bucket_1")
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
    part["glb"] = f"{part['name']}.glb"
    part["at"], part["size"] = list(boxes[part["name"]][0]), boxes[part["name"]][1]
(HERE / "spec.json").write_text(json.dumps(text, indent=1) + "\n", encoding="utf-8", newline="\n")

motion = {m["part"]: m for m in spec["motions"]}


def posed(door_angle=0, rotor_angle=0, swing=0):
    """The machine with its parts at these angles, for a picture or a check."""
    things = [made["body"], bt.turn(bt.copy(made["door"]), door_angle, "-z", motion["door"]["pivot"])]
    things.append(bt.turn(bt.copy(made["rotor"]), rotor_angle, "z", motion["rotor"]["pivot"]))
    for name in ("bucket_1", "bucket_2"):
        one = bt.turn(bt.copy(made[name]), swing, motion[name]["axis"], motion[name]["pivot"])
        things.append(bt.turn(one, rotor_angle, "z", motion["rotor"]["pivot"]))
    return things


if "--check" in bt.arguments():
    for angle in (0, 20, 45, 70, 100, 129):
        things = posed(door_angle=angle)
        print("CHECK door", angle, "body", bt.overlaps(things[1], things[0]), "rotor", bt.overlaps(things[1], things[2]),
              "bucket", bt.overlaps(things[1], things[3]))
        bt.delete(*things[1:])
    for swing in (0, 15, 30, 45, 60, 75, 90):
        for angle in (0, 45, 90):
            things = posed(129, angle, swing)
            print("CHECK swing", swing, "rotor", angle, "bucket-body", bt.overlaps(things[3], things[0]), "bucket-rotor",
                  bt.overlaps(things[3], things[2]), "rotor-body", bt.overlaps(things[2], things[0]), "buckets",
                  bt.overlaps(things[3], things[4]))
            bt.delete(*things[1:])
if "--render" in bt.arguments():
    opened = motion["door"]["to"]
    for file, view, pose in (("closed", (30, 27), {}), ("open", (30, 32), {"door_angle": opened}), ("back", (150, 25), {})):
        things = posed(**pose)
        bt.render(HERE / "preview" / f"{file}.png", view, things)
        bt.delete(*things[1:])
